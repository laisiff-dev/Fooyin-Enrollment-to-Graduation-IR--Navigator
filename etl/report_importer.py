# -*- coding: utf-8 -*-
"""
年度 IR 專責招生報告智慧解析與資料庫匯入引擎 (etl/report_importer.py)

用途：
1. 將每年完成之「IR 專責招生報告」（支援 .docx / .md / .txt / .csv / .json）解析為結構化診斷條目
2. 自動辨識報告內提及之 4 學院 16 系暨學士後護理系、關鍵量化指標（百分比／人數）、斷點分類與建議對策
3. 寫入「年度 IR 專責報告資料庫 (ir_report_database)」，作為後續各系「單系 IR 診斷單」之權威數據源！
"""
from __future__ import annotations
import csv
from datetime import date
import io
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Tuple
import xml.etree.ElementTree as ET
import zipfile

from .mappings import COLLEGES_AND_DEPTS, LEGACY_DEPT_MAP

# 建立系科關鍵字對照索引（全銜 + 簡稱 + 舊稱）
DEPT_KEYWORD_INDEX: List[Tuple[str, str, str]] = []
for _col in COLLEGES_AND_DEPTS:
    for _d in _col["departments"]:
        DEPT_KEYWORD_INDEX.append((_d["dept_name"], _d["dept_name"], _col["college_name"]))
        if len(_d["short_name"]) >= 2:
            DEPT_KEYWORD_INDEX.append((_d["short_name"], _d["dept_name"], _col["college_name"]))
for _old, _canon in LEGACY_DEPT_MAP.items():
    for _col in COLLEGES_AND_DEPTS:
        for _d in _col["departments"]:
            if _d["dept_name"] == _canon:
                DEPT_KEYWORD_INDEX.append((_old, _canon, _col["college_name"]))

# 依關鍵字長度由長至短排序，避免短詞誤匹配
DEPT_KEYWORD_INDEX.sort(key=lambda x: len(x[0]), reverse=True)

METRIC_RE = re.compile(r"(?:\d+(?:\.\d+)?%|\d{1,3}(?:,\d{3})*\s*人(?:次)?|OR\s*[=＝]\s*\d+(?:\.\d+)?)")
ACTION_TRIGGER_RE = re.compile(r"(建議|應|新闢|新設|移撥|調升|強化|開放|啟動|鎖定|增訂|復辦|媒合)")


def classify_issue_category(text: str) -> Tuple[str, str]:
    """依段落語意自動歸類診斷主題與建議派工時間節點"""
    if any(k in text for k in ("一階", "二階", "棄考", "早鳥", "書審", "視訊面試")):
        return ("前端漏斗斷點", "4月一階認養")
    if any(k in text for k in ("報到後放棄", "長庚", "弘光", "嘉藥", "備取", "微學分")):
        return ("競校流向攔截", "6月報到競合")
    if any(k in text for k in ("聯登", "志願", "72小時", "交接單", "暑期棄保")):
        return ("晚錄取固本交接", "8月暑期交接")
    if any(k in text for k in ("休學", "退學", "預警", "缺曠", "不及格", "復學", "UCAN", "留存")):
        return ("中端穩定保學", "9月智慧預警")
    if any(k in text for k in ("名額", "流用", "普高申請", "國專部", "法規", "要點", "辦法", "生源")):
        return ("名額流用與法規", "10月名額流用")
    return ("綜合招生診斷", "10月年度管考")


def extract_text_from_docx_bytes(raw_bytes: bytes) -> str:
    """免外部套件直接解析 Word (.docx) 內文段落"""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paragraphs: List[str] = []
    for p in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        line = "".join(
            t.text for t in p.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t") if t.text
        ).strip()
        if line:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def parse_unstructured_report_text(
    text: str,
    academic_year: str,
    report_id: str,
    report_title: str,
    topic_category: str = "綜合專責招生診斷",
) -> Dict[str, Any]:
    """從報告純文字／Markdown／Docx 段落自動抽取結構化診斷發現（Findings）"""
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if len(ln.strip()) >= 14]
    findings: List[Dict[str, Any]] = []
    seq = 1

    for ln in lines:
        metrics = METRIC_RE.findall(ln)
        has_action = bool(ACTION_TRIGGER_RE.search(ln))
        matched_depts: List[Tuple[str, str]] = []
        seen_depts = set()
        for kw, canon_dept, col_name in DEPT_KEYWORD_INDEX:
            if kw in ln and canon_dept not in seen_depts:
                seen_depts.add(canon_dept)
                matched_depts.append((canon_dept, col_name))

        # 篩選具備實證數據或明確院系建議之關鍵診斷句
        if not (metrics or (matched_depts and has_action)):
            continue

        cat_label, milestone = classify_issue_category(ln)
        # 若拆分問題與建議
        parts = re.split(r"[；;。]|(?=建議|應優先|擬請)", ln, maxsplit=1)
        issue_part = parts[0].strip()
        action_part = parts[1].strip() if len(parts) > 1 and len(parts[1].strip()) >= 6 else f"依{academic_year}學年度專責報告建議滾動修正招生與保學配套"

        targets = matched_depts if matched_depts else [("全校跨院系共通", "全校跨院專班")]
        for dept_name, col_name in targets[:2]:
            findings.append({
                "finding_id": f"{report_id}-F{seq:02d}",
                "report_id": report_id,
                "academic_year": str(academic_year),
                "report_title": report_title,
                "category": cat_label if topic_category == "綜合專責招生診斷" else topic_category,
                "college": col_name,
                "dept": dept_name,
                "evidence_metric": "、".join(metrics[:3]) if metrics else "質性制度診斷",
                "issue_summary": issue_part[:110],
                "recommended_action": action_part[:110],
                "suggested_milestone": milestone,
                "severity": "high" if any(k in ln for k in ("缺位", "流失", "棄考", "退學", "紅燈", "未預警", "減半")) else "medium",
            })
            seq += 1
            if seq > 25:
                break
        if seq > 25:
            break

    return {
        "report_meta": {
            "report_id": report_id,
            "academic_year": str(academic_year),
            "title": report_title,
            "topic": topic_category,
            "published_date": date.today().isoformat(),
            "findings_count": len(findings),
            "cohort_scope": f"{int(academic_year)-4}–{academic_year}學年度世代追蹤",
            "author_unit": "研發與永續發展處 校務研究與永續發展中心",
        },
        "findings": findings,
    }


def import_report_file(
    file_path: Path,
    academic_year: str = "115",
    report_id: str | None = None,
    report_title: str | None = None,
    topic_category: str = "綜合專責招生診斷",
) -> Dict[str, Any]:
    """統一檔案匯入口（支援 .docx / .md / .txt / .csv / .json）"""
    suffix = file_path.suffix.lower()
    rid = report_id or f"RPT-{academic_year}-{file_path.stem[:8].upper()}"
    rtitle = report_title or file_path.stem

    if suffix == ".json":
        payload = json.loads(file_path.read_text(encoding="utf-8"))
        if "report_meta" in payload and "findings" in payload:
            return payload

    if suffix == ".csv":
        raw_text = file_path.read_text(encoding="utf-8-sig")
        reader = csv.DictReader(io.StringIO(raw_text))
        findings = []
        for idx, row in enumerate(reader, start=1):
            findings.append({
                "finding_id": row.get("finding_id") or f"{rid}-F{idx:02d}",
                "report_id": rid,
                "academic_year": str(row.get("academic_year") or academic_year),
                "report_title": rtitle,
                "category": row.get("category") or topic_category,
                "college": row.get("college") or "護理學院",
                "dept": row.get("dept") or "全校跨院系共通",
                "evidence_metric": row.get("evidence_metric") or "實證指標",
                "issue_summary": row.get("issue_summary") or "",
                "recommended_action": row.get("recommended_action") or "",
                "suggested_milestone": row.get("suggested_milestone") or "10月名額流用",
                "severity": row.get("severity") or "high",
            })
        return {
            "report_meta": {
                "report_id": rid,
                "academic_year": str(academic_year),
                "title": rtitle,
                "topic": topic_category,
                "published_date": date.today().isoformat(),
                "findings_count": len(findings),
                "cohort_scope": f"{academic_year}學年度批次匯入",
                "author_unit": "校務研究與永續發展中心",
            },
            "findings": findings,
        }

    if suffix == ".docx":
        text = extract_text_from_docx_bytes(file_path.read_bytes())
    else:
        text = file_path.read_text(encoding="utf-8", errors="ignore")

    return parse_unstructured_report_text(
        text=text,
        academic_year=academic_year,
        report_id=rid,
        report_title=rtitle,
        topic_category=topic_category,
    )


def build_initial_ir_report_database() -> Dict[str, Any]:
    """
    建置預設歷年（114 基線 + 115 四份完成 IR 專責招生報告）結構化資料庫，
    每一筆診斷發現皆可直接查詢、篩選，並作為「單系 IR 診斷單」之關聯母庫！
    """
    reports = [
        {
            "report_id": "RPT-115-01",
            "academic_year": "115",
            "title": "111至115學年度新生生源與生源變化校務研究診斷報告",
            "topic": "議題一｜生源與生源變化",
            "published_date": "2026-10-28",
            "cohort_scope": "報部新生 11,498 人 × 四技報名 8,492 人次",
            "author_unit": "研發與永續發展處 校務研究與永續發展中心",
            "summary": "全校新生五年減 23.65%，二技占 45.61% 為支柱、五專完免躍升至 128 人；中北占報名 34.2% 惟轉換僅 8.0–8.8%，校正 721 筆附設國中誤植。",
        },
        {
            "report_id": "RPT-115-02",
            "academic_year": "115",
            "title": "111至115學年度歷學年期就學穩定度追蹤診斷報告",
            "topic": "議題二｜歷學年期就學穩定度",
            "published_date": "2026-11-02",
            "cohort_scope": "學籍歷程 106,777 筆 × S1 成績預警 9,070 人",
            "author_unit": "研發與永續發展處 校務研究與永續發展中心",
            "summary": "114世代升大二穩定率 93.14% 創新高；惟流失集中 S1 休學(45.44%)→S3 退學(34.22%)，且 S1 期末不及格有 64.00% 未獲期中預警。",
        },
        {
            "report_id": "RPT-115-03",
            "academic_year": "115",
            "title": "四技三大招生管道各階段人數變化五階漏斗 IR 診斷報告",
            "topic": "議題三A｜四技五階招生漏斗",
            "published_date": "2026-11-06",
            "cohort_scope": "申請16檔・甄選21檔・聯登5檔 共 9,043 人次",
            "author_unit": "研發與永續發展處 校務研究與永續發展中心",
            "summary": "三管道總轉換率 17.85%；鎖定一階棄考(60.1%)、報到放棄流向長庚(424人次)、聯登第4志願後棄保(38.35%)與5系普高申請缺位；早鳥推薦 OR=3.47。",
        },
        {
            "report_id": "RPT-115-04",
            "academic_year": "115",
            "title": "不同招生管道之休退學表現與畢業率診斷報告（修訂版）",
            "topic": "議題三B｜管道品質與準時畢業",
            "published_date": "2026-11-15",
            "cohort_scope": "111–115 世代 11,498 人休退與應屆準時畢業追蹤",
            "author_unit": "研發與永續發展處 校務研究與永續發展中心",
            "summary": "日四技普高申請退學 13.41%、準時畢業 69.27% 居第I象限優勢；每移轉百名高流失缺額至普高申請可淨增 30 名準時畢業生；外國生單招退學 40% 亮紅燈。",
        },
        {
            "report_id": "RPT-115-05",
            "academic_year": "115",
            "title": "高教深耕附錄1完善就學協助機制IR診斷與7部法規精進成果報告",
            "topic": "深耕扶弱｜安心就學與法規鬆綁",
            "published_date": "2026-11-14",
            "cohort_scope": "112–116 附錄1預算與 115.09.16 安心就學要點逐條檢核",
            "author_unit": "研發與永續發展處 校務研究與永續發展中心",
            "summary": "115附錄1執行率 94.07%（未支52.7萬），攔截未入學考生面試補助違規風險，配合秘書處 115.11.20 全校362項法規盤點提出安心就學等7部法規鬆綁。",
        },
        {
            "report_id": "RPT-115-06",
            "academic_year": "115",
            "title": "各專業系科國家考試考照率與教師教學評量關聯及滯後效應之校務研究",
            "topic": "後端品保｜國考考照率與滯後效應",
            "published_date": "2026-11-17",
            "cohort_scope": "109–114 學年度六大國考核心系科世代追蹤",
            "author_unit": "研發與永續發展處 校務研究與永續發展中心",
            "summary": "創新課程升至逾 20% 帶動四技護理（83.18%）與物治（46.88%，超全國+15.2%）呈 1–2 年正向滯後效應；鎖定保營（14.29%）與醫技（聽不懂3.88%）導入AI數位題庫與SI伴讀。",
        },
        {
            "report_id": "RPT-115-07",
            "academic_year": "115",
            "title": "115年度畢業滿1、3、5年學生就業調查IR深度分析報告",
            "topic": "後端流向｜畢業135就業與薪資",
            "published_date": "2026-11-14",
            "cohort_scope": "113–115 年流向庫（115年 N=6,480；27系科所）",
            "author_unit": "研發與永續發展處 校務研究與永續發展中心",
            "summary": "偵測並校正滿3年整體表100%誤植滿1年數據偏誤；還原滿1/3/5年就業率 81.22% / 98.84% / 99.43%、平均月薪 45,819 / 48,607 / 61,971 元，惟 UCAN 體感幫助率僅 1.63%。",
        },
        {
            "report_id": "RPT-114-01",
            "academic_year": "114",
            "title": "114學年度校務發展計畫基準與招生保學基線報告（對齊表1-3、表2-10）",
            "topic": "歷年基線｜生源與扶弱保學",
            "published_date": "2025-11-15",
            "cohort_scope": "113–114 學年度全校學籍（7,843人）與經濟不利生續學追蹤",
            "author_unit": "研發與永續發展處 校務研究與永續發展中心",
            "summary": "確立表2-10基準值：全校就學穩定率 88.07%、學期曠課率 13.53%、經濟不利生續學率 90.39%（預算執行89.81%）、境外生占比 9.28%。",
        },
    ]

    findings = [
        {
            "finding_id": "RPT-115-03-F01",
            "report_id": "RPT-115-03",
            "academic_year": "115",
            "report_title": "四技三大招生管道各階段人數變化五階漏斗 IR 診斷報告",
            "category": "競校流向攔截",
            "college": "護理學院",
            "dept": "護理系",
            "evidence_metric": "報到放棄 34.80%｜流向長庚 424 人次",
            "issue_summary": "申請入學正備取報到後放棄生以流向長庚科大（林口/嘉義校區護理系）占最大宗",
            "recommended_action": "備取倍率拉升至正取 2.0 倍＋第一志願正取首日報到加發 1 萬元＋強化附醫實習就業保證宣導",
            "suggested_milestone": "6月報到競合",
            "severity": "high",
        },
        {
            "finding_id": "RPT-115-03-F02",
            "report_id": "RPT-115-03",
            "academic_year": "115",
            "report_title": "四技三大招生管道各階段人數變化五階漏斗 IR 診斷報告",
            "category": "普高申請缺位",
            "college": "護理學院",
            "dept": "高齡及長期照護事業系",
            "evidence_metric": "申請名額 0 名｜甄選轉換率 25.7% (>全校19.8%)",
            "issue_summary": "111–115 學年度普高申請名額為 0，惟技高甄選轉換率達 25.7% 具高度吸引力",
            "recommended_action": "116 學年起由甄選/聯登高流失名額移撥新設 10 名普高申請名額，採書審＋視訊面試",
            "suggested_milestone": "10月名額流用",
            "severity": "high",
        },
        {
            "finding_id": "RPT-115-01-F01",
            "report_id": "RPT-115-01",
            "academic_year": "115",
            "report_title": "111至115學年度新生生源與生源變化校務研究診斷報告",
            "category": "高報名低轉換開發",
            "college": "醫學與健康學院",
            "dept": "物理治療系",
            "evidence_metric": "道明報名 190 轉換 13.2%｜運動績優留存 96.6%",
            "issue_summary": "普高申請報名踴躍且運動績優留存高達 96.6%(N=29)，高報名低轉換普高仍具轉化空間",
            "recommended_action": "117 學年普高申請擴額 +5 名(15→20人)，鎖定道明、屏中、屏女辦理物治實驗室體驗營",
            "suggested_milestone": "4月一階認養",
            "severity": "medium",
        },
        {
            "finding_id": "RPT-115-03-F03",
            "report_id": "RPT-115-03",
            "academic_year": "115",
            "report_title": "四技三大招生管道各階段人數變化五階漏斗 IR 診斷報告",
            "category": "普高申請缺位",
            "college": "醫學與健康學院",
            "dept": "保健營養系",
            "evidence_metric": "申請名額 0 名｜甄選轉換率 20.2%｜流向嘉藥弘光",
            "issue_summary": "普高申請長期缺位(0名)，導致社區普高對口生源直接流向嘉藥、弘光保營系",
            "recommended_action": "116 學年移撥新闢 15 名普高申請名額＋復辦技優甄審 5% 名額並強化國考營養師證照宣傳",
            "suggested_milestone": "10月名額流用",
            "severity": "high",
        },
        {
            "finding_id": "RPT-115-03-F04",
            "report_id": "RPT-115-03",
            "academic_year": "115",
            "report_title": "四技三大招生管道各階段人數變化五階漏斗 IR 診斷報告",
            "category": "普高申請缺位",
            "college": "環境與生命學院",
            "dept": "職業安全衛生系",
            "evidence_metric": "申請名額 0 名｜甄選轉換率 34.5% 全校前茅",
            "issue_summary": "甄選入學轉換率高達 34.5% 遠超全校均值(19.8%)，惟欠缺社區普高申請入學管道入口",
            "recommended_action": "116 學年新闢 12 名普高申請名額＋復辦技優甄審對接屏東高工與中正高工",
            "suggested_milestone": "10月名額流用",
            "severity": "high",
        },
        {
            "finding_id": "RPT-115-02-F01",
            "report_id": "RPT-115-02",
            "academic_year": "115",
            "report_title": "111至115學年度歷學年期就學穩定度追蹤診斷報告",
            "category": "中端穩定保學",
            "college": "環境與生命學院",
            "dept": "環境工程與科學系",
            "evidence_metric": "S1 未預警率 71.5%｜1科不及格退學翻 2.1 倍",
            "issue_summary": "大一上(S1)基礎數理單科紅燈效應明顯，期末不及格科次未於期中獲預警比率偏高",
            "recommended_action": "啟動第 4–6 週缺曠達 10% 自動紅燈推播＋第 8 週期中未滿 60 分達 2 科強制媒合 SI 同儕課輔",
            "suggested_milestone": "9月智慧預警",
            "severity": "high",
        },
        {
            "finding_id": "RPT-115-02-F02",
            "report_id": "RPT-115-02",
            "academic_year": "115",
            "report_title": "111至115學年度歷學年期就學穩定度追蹤診斷報告",
            "category": "晚錄取固本交接",
            "college": "人文與管理學院",
            "dept": "休閒與遊憩事業管理系",
            "evidence_metric": "聯登第4志願後棄保 38.35%｜休學工作因占 49.7%",
            "issue_summary": "聯登第 4 志願後晚錄取生與第 III 象限技高生於大一上因半工半讀休退風險偏高；且無普高申請名額",
            "recommended_action": "聯登放榜 72h 導師電訪試算減免＋S1 開放申請每月 1 萬多元學習助學金＋116 新闢 8 名普高申請",
            "suggested_milestone": "8月暑期交接",
            "severity": "high",
        },
        {
            "finding_id": "RPT-115-03-F05",
            "report_id": "RPT-115-03",
            "academic_year": "115",
            "report_title": "四技三大招生管道各階段人數變化五階漏斗 IR 診斷報告",
            "category": "普高申請缺位",
            "college": "人文與管理學院",
            "dept": "資訊科技與管理系",
            "evidence_metric": "申請名額 0 名｜S1 未預警率 72.8%",
            "issue_summary": "111–115 欠缺普高申請入口，且大一程式基礎科目需早期預警介入支持",
            "recommended_action": "116 學年新設 6 名普高申請名額（採學習歷程書審＋視訊面試）並導入暑期 AI 先修微學分",
            "suggested_milestone": "10月名額流用",
            "severity": "medium",
        },
        {
            "finding_id": "RPT-115-04-F01",
            "report_id": "RPT-115-04",
            "academic_year": "115",
            "report_title": "不同招生管道之休退學表現與畢業率診斷報告",
            "category": "境外專班轉型控管",
            "college": "全校跨院專班",
            "dept": "國際暨兩岸事務處×各系",
            "evidence_metric": "外國生單招退學 40.0%｜1+4國專部續學 91.3%",
            "issue_summary": "115 國專部報部 0 人，而舊制一般外國生單招逾期未註冊退學達 40%（21/24）觸發連兩年紅燈",
            "recommended_action": "修訂《外國學生招生規定》增訂視訊華語口試與財力查核；本國流用缺額優先重啟 1+4 國際專修部",
            "suggested_milestone": "10月名額流用",
            "severity": "high",
        },
        {
            "finding_id": "RPT-115-01-F02",
            "report_id": "RPT-115-01",
            "academic_year": "115",
            "report_title": "111至115學年度新生生源與生源變化校務研究診斷報告",
            "category": "5+2醫專貫通與五專完免",
            "college": "護理學院",
            "dept": "助產與婦嬰健康照護系",
            "evidence_metric": "二技支柱占 45.61%｜臺南專校 32.28% 返鄉回流",
            "issue_summary": "二技為本校最穩固生源且留存逾 95%，外縣市醫專五專生具高度返鄉回流與南下升讀潛力",
            "recommended_action": "與育英、樹人、慈惠、敏惠、仁德及臺南護專簽署 5+2 學分預審無縫抵免 MOU",
            "suggested_milestone": "6月報到競合",
            "severity": "medium",
        },
        {
            "finding_id": "RPT-115-05-F01",
            "report_id": "RPT-115-05",
            "academic_year": "115",
            "report_title": "高教深耕附錄1完善就學協助機制IR診斷與7部法規精進成果報告",
            "category": "深耕扶弱與法規鬆綁",
            "college": "全校跨院專班",
            "dept": "全校跨院系共通",
            "evidence_metric": "附錄1實支率 94.07%｜C2募款減 62.6%｜安心就學 115.09.16 版",
            "issue_summary": "115附錄1尚有52.7萬元未支餘額，且簡報擬補助未入學考生面試費具違規追繳風險；115.09.16版要點仍排除大一S1新生與Young Carers",
            "recommended_action": "配合115.11.20全校法規盤點續修安心就學要點開放大一S1與Young Carers、改階梯給薪與候補自動遞補，未入學考生補助改列校內自籌款",
            "suggested_milestone": "9月智慧預警",
            "severity": "high",
        },
        {
            "finding_id": "RPT-115-06-F01",
            "report_id": "RPT-115-06",
            "academic_year": "115",
            "report_title": "各專業系科國家考試考照率與教師教學評量關聯及滯後效應之校務研究",
            "category": "國考瓶頸科目輔導",
            "college": "醫學與健康學院",
            "dept": "保健營養系",
            "evidence_metric": "營養師通過率 14.29% (<全國23.47%)｜聽不懂比例 3.16%",
            "issue_summary": "四技護理(83.18%)與物治(46.88%)展現創新教學1–2年滯後正向突破，惟保營系國考通過率仍低於全國均值",
            "recommended_action": "鎖定大一至大三 3–5 門關鍵瓶頸科目導入「營養師練功坊」AI調適性數位題庫與考取證照學長姐隨班 SI 伴讀",
            "suggested_milestone": "9月智慧預警",
            "severity": "high",
        },
        {
            "finding_id": "RPT-115-07-F01",
            "report_id": "RPT-115-07",
            "academic_year": "115",
            "report_title": "115年度畢業滿1、3、5年學生就業調查IR深度分析報告",
            "category": "三實課程與核心證照",
            "college": "環境與生命學院",
            "dept": "應用化學及材料科學系",
            "evidence_metric": "滿1年課程相符度 55.0%｜UCAN全校幫助率僅 1.63%",
            "issue_summary": "全校滿3年就業率校正還原達98.84%（月薪48,607元），惟應化與生技初年學用相符度與核心證照需求偏低",
            "recommended_action": "配合116化材與生科整併，強制將經濟部 iPAS 淨零碳規劃管理師／化學乙級技術士嵌入大二大三必修並推動雙師專題銜接實習留用",
            "suggested_milestone": "10月名額流用",
            "severity": "high",
        },
        {
            "finding_id": "RPT-114-01-F01",
            "report_id": "RPT-114-01",
            "academic_year": "114",
            "report_title": "114學年度校務發展計畫基準與招生保學基線報告（對齊表1-3、表2-10）",
            "category": "經濟不利扶弱保學",
            "college": "護理學院",
            "dept": "健康事業管理系",
            "evidence_metric": "表2-10基準：就學穩定率 88.07%｜經濟不利續學率 90.39%",
            "issue_summary": "外校升讀之經濟不利大一新生於首學期(S1)因工讀適應壓力易產生休學念頭",
            "recommended_action": "修訂《激勵學習安心就學作業要點》，開放外校經濟不利新生於 S1 申請多元學習助學金並銜接第4週缺曠預警",
            "suggested_milestone": "9月智慧預警",
            "severity": "medium",
        },
    ]

    # 回填每份報告之納編發現筆數
    for r in reports:
        r["findings_count"] = sum(1 for f in findings if f["report_id"] == r["report_id"])

    # 預備一份「116學年度專責報告匯入示範樣本」，方便使用者於前端一鍵測試跨年度匯入→入庫→自動派單！
    sample_116_import_template = {
        "report_meta": {
            "report_id": "RPT-116-PREVIEW",
            "academic_year": "116",
            "title": "116學年度四技普高申請新闢名額與智慧預警成效期中專責報告（匯入示範）",
            "topic": "116年度追蹤｜漏斗改善與預警成效",
            "published_date": "2027-11-05",
            "cohort_scope": "112–116 學年度五世代滾動追蹤",
            "author_unit": "研發與永續發展處 校務研究與永續發展中心",
        },
        "findings": [
            {
                "finding_id": "RPT-116-PREVIEW-F01",
                "report_id": "RPT-116-PREVIEW",
                "academic_year": "116",
                "report_title": "116學年度四技普高申請新闢名額與智慧預警成效期中專責報告（匯入示範）",
                "category": "新闢名額成效檢核",
                "college": "醫學與健康學院",
                "dept": "保健營養系",
                "evidence_metric": "116新闢申請 15 名 → 一階報名 64 人次、註冊率 93.3%",
                "issue_summary": "116 首年新闢普高申請名額報名倍數達 4.2 倍，惟二階撞期仍有 22% 考生流向中部競校",
                "recommended_action": "117 學年申請名額由 15 名擴編至 22 名，並增開週六下午彈性面試梯次",
                "suggested_milestone": "10月名額流用",
                "severity": "medium",
            },
            {
                "finding_id": "RPT-116-PREVIEW-F02",
                "report_id": "RPT-116-PREVIEW",
                "academic_year": "116",
                "report_title": "116學年度四技普高申請新闢名額與智慧預警成效期中專責報告（匯入示範）",
                "category": "中端穩定保學",
                "college": "醫學與健康學院",
                "dept": "健康美容系",
                "evidence_metric": "大一 S1 缺曠紅燈 14.2%｜工作休學占 52%",
                "issue_summary": "進四技與日四技部分新生校外美容實務工讀時數過長，影響第 4–6 週出席穩定度",
                "recommended_action": "媒合校內產學實習工讀替代校外零工，並啟動大一導師雙週關懷與彈性修業輔導",
                "suggested_milestone": "9月智慧預警",
                "severity": "high",
            },
            {
                "finding_id": "RPT-116-PREVIEW-F03",
                "report_id": "RPT-116-PREVIEW",
                "academic_year": "116",
                "report_title": "116學年度四技普高申請新闢名額與智慧預警成效期中專責報告（匯入示範）",
                "category": "五專完免一條龍",
                "college": "護理學院",
                "dept": "護理系",
                "evidence_metric": "五專完免註冊 142 人｜專四實習留存升至 88.9%",
                "issue_summary": "五專完全免試持續成長，惟專四臨床實習初期(S7)跨縣市醫院適應壓力仍需強化支持",
                "recommended_action": "全面落實專四臨床實習雙導師制（導師費 600 元）並增設實習前 OSCA 模擬演練微學分",
                "suggested_milestone": "9月智慧預警",
                "severity": "medium",
            },
        ],
    }

    return {
        "reports": reports,
        "findings": findings,
        "sample_116_import": sample_116_import_template,
    }
