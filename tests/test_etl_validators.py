# -*- coding: utf-8 -*-
"""
地端防呆 ETL 與法規檢核引擎單元測試 (Unit Tests)
驗證：
1. 三軌主鍵串接與鹽值 SHA-256 單向雜湊（無明文個資外洩）
2. 六大自動防呆檢核器（附設國中剝離、五專保留、髒表頭與運動績優歸戶、境外補值與母體落差攔截、
   雙地理返鄉回流 vs 真實跨區南下、強制學制分層辛普森悖論偵測、S1-S8 二技畢業正向留存與競校 Regex）
3. K-匿名化細格遮罩 (K >= 3)
4. 早鳥推薦勝算比 (OR=3.47) 與管道紅燈規則
"""
from __future__ import annotations
from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from etl.audit_engine import compute_odds_ratio_ci, evaluate_channel_red_lights
from etl.mappings import classify_distance_ring, haversine_km
from etl.validators import (
    ThreeTrackLinker,
    apply_k_anonymity,
    validator_1_school_program_cross_check,
    validator_2_normalize_headers_and_channels,
    validator_3_impute_overseas_and_reconcile,
    validator_4_classify_dual_geography_flow,
    validator_5_simpson_paradox_guard,
    validator_6_align_semester_and_competitors,
)


class TestPokaYokeValidators(unittest.TestCase):
    def test_validator_1_strips_junior_high_for_non_5yr_only(self) -> None:
        # 日四技誤植「附設國中部」-> 應自動剝離
        r_d4, fixed_d4 = validator_1_school_program_cross_check({
            "program_name": "日四技",
            "origin_school_name": "高雄市私立道明高級中學附設國中部",
            "moe_school_code": "120309",
        })
        self.assertTrue(fixed_d4)
        self.assertEqual(r_d4["origin_school_name"], "高雄市私立道明高級中學")

        # 日五專招收國中畢業生 -> 「附設國中部」為真實學歷，絕不可誤剝離
        r_f5, fixed_f5 = validator_1_school_program_cross_check({
            "program_name": "日五專",
            "origin_school_name": "高雄市立林園高級中學附設國中部",
            "moe_school_code": "513301",
        })
        self.assertFalse(fixed_f5)
        self.assertEqual(r_f5["origin_school_name"], "高雄市立林園高級中學附設國中部")

    def test_validator_2_dirty_headers_sports_channel_and_legacy_dept(self) -> None:
        cleaned, flags = validator_2_normalize_headers_and_channels({
            "入學前學校名稱\n(整理)": " 國立岡山高級中學 ",
            "身分證統一編號 ": " E123456789 ",
            "入學管道": "運動績優",
            "錄取系科": "生物科技系",
        })
        self.assertTrue(flags["header_fixed"])
        self.assertTrue(flags["channel_fixed"])
        self.assertTrue(flags["dept_fixed"])
        self.assertEqual(cleaned["origin_school_name"], "國立岡山高級中學")
        self.assertEqual(cleaned["admission_channel"], "運動績優單獨招生")
        self.assertEqual(cleaned["admitted_dept"], "生物科技與綠色產業系")
        self.assertEqual(cleaned["college_name"], "環境與生命學院")

    def test_validator_3_overseas_imputation_and_roster_gap_alert(self) -> None:
        rows, report = validator_3_impute_overseas_and_reconcile(
            [{"origin_school_county": "空白", "origin_school_name": "NA", "overseas_flag": "Y", "admission_channel": "新南向產學合作國際專班"}],
            moe_reported_count=1908,
            campus_enrolled_count=1680,  # 模擬 115 初版漏入檔 228 人
        )
        self.assertEqual(rows[0]["origin_school_county"], "境外生源")
        self.assertTrue(report["roster_gap_alert"])
        self.assertEqual(report["count_discrepancy"], 228)

    def test_validator_4_dual_geography_return_vs_cross_region(self) -> None:
        # 臺南讀五專、戶籍在高雄 -> 返鄉回流
        self.assertIn(
            "返鄉回流",
            validator_4_classify_dual_geography_flow({"origin_school_county": "臺南市", "household_county": "高雄市"}),
        )
        # 苗栗仁德讀五專、戶籍在臺中 -> 真實跨區南下
        self.assertIn(
            "真實跨區南下",
            validator_4_classify_dual_geography_flow({"origin_school_county": "苗栗縣", "household_county": "臺中市"}),
        )
        # 澎湖戶籍、本島讀五專 -> 二段式升學
        self.assertIn(
            "二段式升學",
            validator_4_classify_dual_geography_flow({"origin_school_county": "臺南市", "household_county": "澎湖縣"}),
        )

    def test_validator_5_simpson_paradox_detected(self) -> None:
        res = validator_5_simpson_paradox_guard([
            {"region": "高屏區", "program": "日四技", "enrolled": 1720, "retained": 1399},
            {"region": "高屏區", "program": "日二技", "enrolled": 2180, "retained": 2110},
            {"region": "高屏區", "program": "進四技", "enrolled": 380, "retained": 107},
            {"region": "中彰投苗區", "program": "日四技", "enrolled": 198, "retained": 150},
            {"region": "中彰投苗區", "program": "日二技", "enrolled": 252, "retained": 239},
        ])
        self.assertTrue(res["paradox_detected"])
        self.assertGreaterEqual(len(res["warnings"]), 1)

    def test_validator_6_s4_two_yr_grad_and_competitor_regex(self) -> None:
        res = validator_6_align_semester_and_competitors(
            entry_year=111,
            record_year=113,
            record_term=1,
            program_name="日二技",
            status="畢業離校",
            competitor_raw="長庚科技大學 護理系",
        )
        self.assertEqual(res["relative_semester"], "S5")
        self.assertEqual(res["aligned_retention_state"], "正向留存／已畢業")
        self.assertTrue(res["is_retained_positive"])
        self.assertEqual(res["competitor_univ"], "長庚科技大學")

    def test_three_track_linker_and_k_anonymity(self) -> None:
        linker = ThreeTrackLinker(salt="UNIT_TEST_SALT")
        linked, stats = linker.link_records(
            [
                {"app_serial_no": "A01", "admitted_dept": "護理系", "origin_school_name": "岡山高中"},
                {"national_id": "E111222333", "admitted_dept": "物理治療系", "origin_school_name": "屏東女中"},
            ],
            reg_lookup_by_serial={"A01": "B1150010"},
            master_lookup_by_nid={"E111222333": "B1150020"},
            moe_roster_composite={("物理治療系", "屏東女中"): ["B1150020"]},
        )
        self.assertEqual(stats["track1_serial_matched"], 1)
        self.assertEqual(stats["track2_dual_key_matched"], 1)
        for row in linked:
            self.assertNotIn("student_id", row)
            self.assertNotIn("national_id", row)
            self.assertTrue(row["student_hash"].startswith("HASH_"))

        self.assertTrue(apply_k_anonymity(2, k=3)["masked"])
        self.assertEqual(apply_k_anonymity(2, k=3)["display"], "<3")
        self.assertFalse(apply_k_anonymity(3, k=3)["masked"])

    def test_odds_ratio_and_red_lights_and_haversine(self) -> None:
        or_res = compute_odds_ratio_ci(78, 49, 77, 168)
        self.assertAlmostEqual(or_res["odds_ratio"], 3.47, places=2)
        self.assertAlmostEqual(or_res["rate_recommended_pct"], 61.42, places=2)

        ch = evaluate_channel_red_lights([
            {"channel": "一般外國生單招", "dropout_pct": 40.0, "ontime_grad_pct": 31.0, "quadrant": "IV", "consecutive_2yr_dropout_gt30": True}
        ])
        self.assertEqual(ch[0]["quota_alert_light"], "red")

        d = haversine_km(22.6015, 120.3895, 22.6046, 120.3958)
        self.assertEqual(classify_distance_ring(d), "0-5km")


if __name__ == "__main__":
    unittest.main()

