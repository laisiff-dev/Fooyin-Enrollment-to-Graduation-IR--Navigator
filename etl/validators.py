# -*- coding: utf-8 -*-
"""
地端自動化防呆 ETL 核心檢核器（對應《設計思考》一、底層資料倉儲與自動化防呆 ETL 設計）
1. 跨階段三軌主鍵與鹽值 SHA-256 單向雜湊去識別化
2. 報部前六大自動防呆檢核器 (Validators 1 ~ 6)
3. K-匿名化細胞遮罩 (K >= 3)
"""
from __future__ import annotations
import hashlib
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from .mappings import (
    CHANNEL_CANONICAL_MAP,
    COLLEGES_AND_DEPTS,
    COMPLETE_HIGH_SCHOOL_BASE2,
    HEADER_CLEAN_MAP,
    LEGACY_DEPT_MAP,
)

# 建立系名 -> 學院對照索引
DEPT_TO_COLLEGE: Dict[str, str] = {}
for col in COLLEGES_AND_DEPTS:
    for d in col["departments"]:
        DEPT_TO_COLLEGE[d["dept_name"]] = col["college_name"]

JUNIOR_HIGH_SUFFIX_RE = re.compile(r"(附設國民中學部|附設國中部|附設國中|國中部)$")
COMPETITOR_PARSE_RE = re.compile(
    r"(?P<univ>[\u4e00-\u9fa5A-Za-z]{2,14}(?:科技大學|大學|專科學校|技術學院))\s*[-\s／/]*(?P<dept>[\u4e00-\u9fa5A-Za-z0-9()（）系組學程科]+)?"
)

KAOHSIUNG_PINGTUNG = {"高雄市", "屏東縣"}
OFFSHORE_COUNTIES = {"澎湖縣", "金門縣", "連江縣"}


def salted_sha256(raw_identifier: str, salt: Optional[str] = None) -> str:
    """將學號或身分證號經地端鹽值 SHA-256 單向雜湊去識別化（不可逆）"""
    if not raw_identifier:
        return ""
    effective_salt = salt or os.environ.get("FOOYIN_IR_SALT", "FYUT_ONPREM_DEV_SALT_2026")
    digest = hashlib.sha256(f"{effective_salt}::{str(raw_identifier).strip().upper()}".encode("utf-8")).hexdigest()
    return f"HASH_{digest[:16]}"


class ThreeTrackLinker:
    """
    跨階段三軌主鍵串接與去識別化引擎：
    - 軌一（申請 16 檔 / 甄選 21 檔）：申請編號 / 統測報名序號 -> 註冊檔取得 8 碼註冊學號
    - 軌二（聯登 5 檔）：身分證號碼 比對 學生主檔 + (錄取系科 × 畢業學校) 比對 報部新生名單 雙鍵勾稽
    - 軌三（進入後端前）：學號與身分證經鹽值 SHA-256 單向雜湊，串接就學歷程、休退學、畢業與成績主檔
    """

    def __init__(self, salt: Optional[str] = None) -> None:
        self.salt = salt

    def link_records(
        self,
        stage_records: List[Dict[str, Any]],
        reg_lookup_by_serial: Dict[str, str],
        master_lookup_by_nid: Dict[str, str],
        moe_roster_composite: Dict[Tuple[str, str], List[str]],
    ) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
        linked: List[Dict[str, Any]] = []
        stats = {"track1_serial_matched": 0, "track2_dual_key_matched": 0, "unmatched_pre_enroll": 0}

        for rec in stage_records:
            row = dict(rec)
            student_id = str(row.get("student_id") or "").strip()
            serial = str(row.get("app_serial_no") or row.get("tcte_serial_no") or "").strip()
            nid = str(row.get("national_id") or "").strip()
            dept = str(row.get("admitted_dept") or "").strip()
            school = str(row.get("origin_school_name") or "").strip()

            # 軌一：申請編號 / 統測報名序號 -> 8碼學號
            if not student_id and serial and serial in reg_lookup_by_serial:
                student_id = reg_lookup_by_serial[serial]
                row["link_track"] = "TRACK_1_SERIAL"
                stats["track1_serial_matched"] += 1
            # 軌二：聯登無中繼檔 -> 身分證號 + (錄取系科 × 畢業學校) 雙鍵勾稽
            elif not student_id:
                matched_id = ""
                if nid and nid in master_lookup_by_nid:
                    candidate_id = master_lookup_by_nid[nid]
                    comp_candidates = moe_roster_composite.get((dept, school), [])
                    if not comp_candidates or candidate_id in comp_candidates:
                        matched_id = candidate_id
                elif (dept, school) in moe_roster_composite and len(moe_roster_composite[(dept, school)]) == 1:
                    matched_id = moe_roster_composite[(dept, school)][0]

                if matched_id:
                    student_id = matched_id
                    row["link_track"] = "TRACK_2_DUAL_KEY"
                    stats["track2_dual_key_matched"] += 1
                else:
                    row["link_track"] = "PRE_ENROLL_ONLY"
                    stats["unmatched_pre_enroll"] += 1

            # 軌三：進入後端前執行鹽值 SHA-256 單向雜湊並移除明文個資
            row["student_hash"] = salted_sha256(student_id, self.salt) if student_id else ""
            row["person_hash"] = salted_sha256(nid or serial, self.salt)
            row.pop("student_id", None)
            row.pop("national_id", None)
            linked.append(row)

        return linked, stats


# =====================================================================
# 報部前六大自動防呆檢核器 (Six Automated Pre-Reporting Poka-Yoke Validators)
# =====================================================================

def validator_1_school_program_cross_check(record: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """
    防呆檢核器一｜校名與學制交叉校正：
    對照《114_base2.xlsx》教育部 6 碼學校代碼與學程(等級)別，
    凡「錄取學制名稱」非「日五專」（或日二專國中畢例外無涉）者，
    自動剝離「附設國中／附設國中部」後綴（根除 721 筆完全中學誤植，達成 KPI 6-2-2 報部錯誤率 0%）。
    """
    row = dict(record)
    program = str(row.get("program_name") or "").strip()
    school_name = str(row.get("origin_school_name") or "").strip()
    moe_code = str(row.get("moe_school_code") or "").strip()
    fixed = False

    if program and program != "日五專":
        if JUNIOR_HIGH_SUFFIX_RE.search(school_name):
            cleaned = JUNIOR_HIGH_SUFFIX_RE.sub("", school_name).strip()
            # 若 114_base2 有對應 6 碼代碼，優先對齊教育部標準高中全銜
            if moe_code in COMPLETE_HIGH_SCHOOL_BASE2:
                cleaned = COMPLETE_HIGH_SCHOOL_BASE2[moe_code]["school_name"]
            row["origin_school_name"] = cleaned
            row["v1_complete_hs_fixed"] = True
            fixed = True
    return row, fixed


def clean_excel_header(raw_header: str) -> str:
    """清除原始 Excel 表頭換行與頭尾空白並映射至標準欄位名"""
    compact = re.sub(r"[\r\n\t]+", "", str(raw_header)).strip()
    compact_nospace = re.sub(r"\s+", "", compact)
    return HEADER_CLEAN_MAP.get(compact_nospace, HEADER_CLEAN_MAP.get(compact, compact))


def validator_2_normalize_headers_and_channels(raw_record: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, bool]]:
    """
    防呆檢核器二｜跨年表頭與管道／系科歸戶字典：
    1. 自動清除表頭換行與尾端空白（如 '入學前學校名稱\\n(整理)'、'110-114 (整理) '、'身分證統一編號 '）
    2. 將「運動績優／運動績優單獨招生（219 人）」等異名管道歸戶
    3. 將歷年整併系科統一對齊現行 4 學院 16 系暨學士後護理系
    """
    cleaned: Dict[str, Any] = {}
    header_fixed = False
    for k, v in raw_record.items():
        std_k = clean_excel_header(k)
        if std_k != k:
            header_fixed = True
        cleaned[std_k] = v.strip() if isinstance(v, str) else v

    channel_fixed = False
    raw_ch = str(cleaned.get("admission_channel") or "").strip()
    if raw_ch in CHANNEL_CANONICAL_MAP:
        canon_ch = CHANNEL_CANONICAL_MAP[raw_ch]
        if canon_ch != raw_ch:
            channel_fixed = True
        cleaned["admission_channel"] = canon_ch

    dept_fixed = False
    raw_dept = str(cleaned.get("admitted_dept") or "").strip()
    if raw_dept in LEGACY_DEPT_MAP:
        cleaned["admitted_dept"] = LEGACY_DEPT_MAP[raw_dept]
        dept_fixed = True
    if cleaned.get("admitted_dept") in DEPT_TO_COLLEGE:
        cleaned["college_name"] = DEPT_TO_COLLEGE[cleaned["admitted_dept"]]

    return cleaned, {
        "header_fixed": header_fixed,
        "channel_fixed": channel_fixed,
        "dept_fixed": dept_fixed,
    }


def validator_3_impute_overseas_and_reconcile(
    records: List[Dict[str, Any]],
    moe_reported_count: int,
    campus_enrolled_count: int,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    防呆檢核器三｜境外與漏記縣市補值暨母體筆數勾稽：
    1. 串聯「境外生」與「入學管道」自動補齊漏記縣市與新南向專班原畢校名（對應 456 筆補值）
    2. 自動比對報部母體與校內在學檔筆數（攔截如 115 初版漏入檔 228 人落差）
    """
    out: List[Dict[str, Any]] = []
    imputed_count = 0

    for rec in records:
        row = dict(rec)
        county = str(row.get("origin_school_county") or "").strip()
        school = str(row.get("origin_school_name") or "").strip()
        overseas = str(row.get("overseas_flag") or "").strip().upper() in {"Y", "1", "TRUE", "是", "境外"}
        channel = str(row.get("admission_channel") or "").strip()

        if not county or county in {"NA", "空白", "未填"}:
            if overseas or any(k in channel for k in ("新南向", "外國生", "僑生", "國際專修部", "海青")):
                row["origin_school_county"] = "境外生源"
                if not school or school in {"NA", "空白", "未填"}:
                    row["origin_school_name"] = (
                        "新南向合作海外高中職/專校" if "新南向" in channel else "海外原畢學校(境外歸戶)"
                    )
                imputed_count += 1
            elif school:
                # 依校名前綴推斷縣市
                for prefix in ("高雄市", "屏東縣", "臺南市", "嘉義縣", "嘉義市", "雲林縣", "彰化縣", "南投縣", "澎湖縣", "臺東縣"):
                    if school.startswith(prefix[:2]):
                        row["origin_school_county"] = prefix
                        imputed_count += 1
                        break

        out.append(row)

    discrepancy = moe_reported_count - campus_enrolled_count
    reconcile_report = {
        "imputed_records": imputed_count,
        "moe_reported_count": moe_reported_count,
        "campus_enrolled_count": campus_enrolled_count,
        "count_discrepancy": discrepancy,
        "roster_gap_alert": discrepancy != 0,
        "alert_message": (
            f"攔截母體筆數落差 {discrepancy} 人（報部 {moe_reported_count} vs 在學檔 {campus_enrolled_count}），請立即補齊入檔！"
            if discrepancy != 0
            else "報部母體與校內在學檔筆數完全一致 (誤差 0 人)"
        ),
    }
    return out, reconcile_report


def validator_4_classify_dual_geography_flow(record: Dict[str, Any]) -> str:
    """
    防呆檢核器四｜雙地理欄位分離「返鄉回流」與「真實跨區南下」：
    交叉運算「入學前學校縣市 × 新生戶籍地縣市」：
    - 兩者皆高屏 -> 在地就學(高屏核心)
    - 原校非高屏、戶籍在高屏 -> 跨區讀五專/高中後返鄉回流（如臺南專校升二技 32.28% 戶籍原在高屏）
    - 戶籍離島、原校在本島非高屏 -> 離島赴本島五專再升學（如澎湖二段式升學）
    - 原校與戶籍皆非高屏 -> 真實跨區南下就讀（如仁德醫專高屏戶籍僅 1.49%）
    """
    school_county = str(record.get("origin_school_county") or "").strip()
    home_county = str(record.get("household_county") or "").strip()

    if school_county == "境外生源":
        return "境外專班與國際生"
    if school_county in KAOHSIUNG_PINGTUNG and home_county in KAOHSIUNG_PINGTUNG:
        return "在地就學(高屏核心)"
    if school_county not in KAOHSIUNG_PINGTUNG and home_county in KAOHSIUNG_PINGTUNG:
        return "返鄉回流(外縣市原校×高屏戶籍)"
    if home_county in OFFSHORE_COUNTIES and school_county not in OFFSHORE_COUNTIES:
        return "二段式升學(離島戶籍×本島原校)"
    if school_county in OFFSHORE_COUNTIES:
        return "離島直招高忠誠生源"
    return "真實跨區南下(外縣市原校×外縣市戶籍)"


def validator_5_simpson_paradox_guard(
    regional_program_stats: List[Dict[str, Any]],
    baseline_region: str = "高屏區",
) -> Dict[str, Any]:
    """
    防呆檢核器五｜強制學制分層防範辛普森悖論 (Simpson's Paradox Guard)：
    檢驗合併全學制區域留存率是否掩蓋特定學制（如日四技、日五專）之跨區高退學風險。
    """
    by_region: Dict[str, Dict[str, float]] = {}
    by_prog_region: Dict[Tuple[str, str], Dict[str, float]] = {}

    for item in regional_program_stats:
        reg = item["region"]
        prog = item["program"]
        n = float(item["enrolled"])
        retained = float(item["retained"])
        by_region.setdefault(reg, {"n": 0.0, "ret": 0.0})
        by_region[reg]["n"] += n
        by_region[reg]["ret"] += retained
        by_prog_region[(prog, reg)] = {
            "n": n,
            "retention_pct": round(retained / n * 100.0, 2) if n else 0.0,
            "dropout_pct": round((1.0 - retained / n) * 100.0, 2) if n else 0.0,
        }

    pooled_rates = {
        reg: round(v["ret"] / v["n"] * 100.0, 2) for reg, v in by_region.items() if v["n"] > 0
    }
    base_pooled = pooled_rates.get(baseline_region, 0.0)

    paradox_warnings: List[Dict[str, Any]] = []
    for reg, p_rate in pooled_rates.items():
        if reg == baseline_region:
            continue
        # 若全校合併留存率與高屏差距 < 1.5 個百分點（看似無差異），但日四技內部退學率高出 >= 4 個百分點 -> 觸發辛普森悖論警報
        d4_reg = by_prog_region.get(("日四技", reg))
        d4_base = by_prog_region.get(("日四技", baseline_region))
        if d4_reg and d4_base:
            pooled_diff = abs(p_rate - base_pooled)
            d4_dropout_gap = round(d4_reg["dropout_pct"] - d4_base["dropout_pct"], 2)
            if pooled_diff <= 2.0 and d4_dropout_gap >= 4.0:
                paradox_warnings.append({
                    "region": reg,
                    "pooled_retention_pct": p_rate,
                    "baseline_pooled_retention_pct": base_pooled,
                    "day_4yr_dropout_pct": d4_reg["dropout_pct"],
                    "baseline_day_4yr_dropout_pct": d4_base["dropout_pct"],
                    "dropout_excess_pp": d4_dropout_gap,
                    "reason": (
                        f"{reg}全校合併留存 {p_rate}% 看似貼近{baseline_region} ({base_pooled}%)，"
                        f"但控制學制後日四技退學率達 {d4_reg['dropout_pct']}%（高出 +{d4_dropout_gap} pp），"
                        "係受二技高留存拉高平均所致，前端篩選器已強制鎖定學制分層！"
                    ),
                })

    return {
        "pooled_retention_pct": pooled_rates,
        "stratified_by_program": {f"{k[0]}::{k[1]}": v for k, v in by_prog_region.items()},
        "paradox_detected": len(paradox_warnings) > 0,
        "warnings": paradox_warnings,
    }


def validator_6_align_semester_and_competitors(
    entry_year: int,
    record_year: int,
    record_term: int,
    program_name: str,
    status: str,
    competitor_raw: str = "",
) -> Dict[str, Any]:
    """
    防呆檢核器六｜相對學期 S1-S8 對齊與競校代碼正規表達式拆解：
    1. 將入學後學期標準化為 S1（一上）至 S8（四下）
    2. 二技與碩士班於 S4 後畢業者歸入「正向留存／已畢業」，避免假性流失
    3. 拆解申請報到檔「已報到校系(組)學程」複合字串，統計競校流向
    """
    rel_idx = (record_year - entry_year) * 2 + record_term
    rel_semester = f"S{max(1, min(rel_idx, 10))}"

    two_year_programs = {"日二技", "進二技", "碩士班", "碩專班", "日二專", "學士後護理"}
    if status in {"畢業", "應屆畢業", "已畢業"} or (
        program_name in two_year_programs and rel_idx >= 4 and status == "畢業離校"
    ):
        aligned_retention_state = "正向留存／已畢業"
        is_retained_positive = True
    elif status in {"在學", "正式在學", "復學在學"}:
        aligned_retention_state = "在學留存"
        is_retained_positive = True
    elif status in {"休學", "仍在休學"}:
        aligned_retention_state = "休學個管中"
        is_retained_positive = False
    else:
        aligned_retention_state = "退學流失"
        is_retained_positive = False

    competitor_univ = ""
    competitor_dept = ""
    if competitor_raw:
        m = COMPETITOR_PARSE_RE.search(str(competitor_raw).strip())
        if m:
            competitor_univ = m.group("univ") or ""
            competitor_dept = (m.group("dept") or "").strip()

    return {
        "relative_semester": rel_semester,
        "aligned_retention_state": aligned_retention_state,
        "is_retained_positive": is_retained_positive,
        "competitor_univ": competitor_univ,
        "competitor_dept": competitor_dept,
    }


def apply_k_anonymity(cell_count: int, k: int = 3) -> Dict[str, Any]:
    """
    雲地分流 K-匿名化保護（單一細格 < 3 人且 > 0 人自動遮罩，防止間接識別個資）
    """
    if 0 < cell_count < k:
        return {"value": None, "display": f"<{k}", "masked": True}
    return {"value": cell_count, "display": str(cell_count), "masked": False}

