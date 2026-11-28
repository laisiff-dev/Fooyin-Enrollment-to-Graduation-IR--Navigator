# -*- coding: utf-8 -*-
"""
前端視覺化決策中樞完整性與契約一致性測試 (Frontend & SSOT Contract Integrity Tests)
"""
from __future__ import annotations
import json
from pathlib import Path
import re
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent


class TestFrontendAndSSOTIntegrity(unittest.TestCase):
    def test_all_dom_ids_referenced_in_js_exist_in_html(self) -> None:
        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        app_js = (ROOT_DIR / "js" / "app.js").read_text(encoding="utf-8")

        # 包含 index.html 靜態 ID 與 app.js 動態渲染之內嵌元件 ID
        static_ids = set(re.findall(r'id="([^"]+)"', html))
        dynamic_ids = set(re.findall(r'id="([^"]+)"', app_js))
        all_defined_ids = static_ids | dynamic_ids

        queried_ids = set(re.findall(r'getElementById\("([^"]+)"\)', app_js))
        missing = queried_ids - all_defined_ids
        self.assertEqual(missing, set(), f"Missing DOM IDs in index.html: {missing}")

        # 驗證實境動態導覽 TOUR_STEPS 所有 targetId 皆存在於 index.html
        tour_targets = set(re.findall(r'targetId:\s*"([^"]+)"', app_js))
        self.assertGreaterEqual(len(tour_targets), 7)
        self.assertEqual(tour_targets - static_ids, set(), f"Missing tour target IDs: {tour_targets - static_ids}")

        # 驗證 MODULE_DEMO_SCRIPTS 所有 highlightCardAndPill 目標卡片與 data-step-demo 步驟膠囊皆存在
        card_targets = set(re.findall(r'highlightCardAndPill\("([^"]+)"', app_js))
        self.assertEqual(card_targets - all_defined_ids, set(), f"Missing demo card IDs: {card_targets - all_defined_ids}")

        html_step_pills = set(re.findall(r'data-step-demo="([^"]+)"', html))
        js_step_pills = set(re.findall(r'pill:\s*"([^"]+)"', app_js))
        self.assertEqual(len(html_step_pills), 18)
        self.assertEqual(js_step_pills - html_step_pills, set(), f"Missing step pills: {js_step_pills - html_step_pills}")

        # 驗證已徹底移除會因 file:// 無 Referer 觸發 403 Access blocked 之 tile.openstreetmap.org
        self.assertNotIn("tile.openstreetmap.org", app_js)
        self.assertNotIn("tile.openstreetmap.org", html)
        self.assertIn("wmts.nlsc.gov.tw", app_js)

    def test_ssot_contract_completeness_and_privacy(self) -> None:
        ssot_path = ROOT_DIR / "data" / "ssot_ir_data.json"
        self.assertTrue(ssot_path.exists())
        data = json.loads(ssot_path.read_text(encoding="utf-8"))

        # 驗證五大契約鍵值與年度報告資料庫齊備
        for key in (
            "meta",
            "hierarchy",
            "source_matrix_8counties",
            "funnel_5stage",
            "retention_s1_s8",
            "school_quadrant",
            "channel_quadrant",
            "quota_simulator",
            "regulation_kpi_links",
            "annual_workflow",
            "ir_report_database",
        ):
            self.assertIn(key, data)

        # 驗證 4 學院 與 16 系 + 學士後護理系 = 17 教學單位
        colleges = data["hierarchy"]["colleges"]
        self.assertEqual(len(colleges), 4)
        total_depts = sum(len(c["departments"]) for c in colleges)
        self.assertEqual(total_depts, 17)

        # 驗證 12+1 項法規（含 4 項橘底優先未修法規，且每筆皆具備輔英官網與雲端報告雙來源查驗欄位）
        regs = data["regulation_kpi_links"]["regulations"]
        self.assertEqual(len(regs), 13)
        orange_overdue = [r for r in regs if r["overdue_priority_orange"]]
        self.assertEqual(len(orange_overdue), 4)
        for r in regs:
            self.assertTrue(r.get("web_verification"), f"Missing web_verification on {r['reg_id']}")
            self.assertTrue(r.get("drive_report_source"), f"Missing drive_report_source on {r['reg_id']}")

        # 驗證 KPI 全面引用雲端硬碟最新定稿文件（具備 drive_source_doc、drive_updated_date 與 target_116）
        kpis = data["regulation_kpi_links"]["kpis"]
        self.assertGreaterEqual(len(kpis), 8)
        for k in kpis:
            self.assertIn("target_116", k)
            self.assertTrue(k.get("drive_source_doc"), f"Missing drive_source_doc on {k['kpi_id']}")
            self.assertTrue(k.get("drive_updated_date"), f"Missing drive_updated_date on {k['kpi_id']}")
        self.assertIn("provenance_registry", data["regulation_kpi_links"])

        # 驗證 K-匿名化細格遮罩生效 (單一細格 <3 人自動遮罩為 "<3" 且 value 為 None)
        masked_schools = [s for s in data["source_matrix_8counties"]["gis_schools"] if s["k_masked"]]
        self.assertGreaterEqual(len(masked_schools), 1)
        self.assertIsNone(masked_schools[0]["enrolled_k_safe"])
        self.assertEqual(masked_schools[0]["enrolled_display"], "<3")

        # 驗證無任何身分證字號格式明文外洩
        raw_text = ssot_path.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\b[A-Z][12]\d{8}\b", raw_text))

    def test_tutorial_video_subtitles_and_chapter_alignment(self) -> None:
        mp4 = ROOT_DIR / "video" / "輔英全週期招生保學決策導航系統_完整操作教學.mp4"
        srt = ROOT_DIR / "video" / "operation_guide_zhTW.srt"
        vtt = ROOT_DIR / "video" / "operation_guide_zhTW.vtt"
        ch_json = ROOT_DIR / "video" / "chapter_timestamps.json"

        self.assertTrue(mp4.exists() and mp4.stat().st_size > 5_000_000)
        self.assertTrue(srt.exists() and srt.stat().st_size > 2_000)
        self.assertTrue(vtt.exists() and vtt.read_text(encoding="utf-8").startswith("WEBVTT"))
        self.assertTrue(ch_json.exists())

        ch_meta = json.loads(ch_json.read_text(encoding="utf-8"))
        self.assertEqual(len(ch_meta["chapters"]), 10)
        self.assertGreater(ch_meta["total_duration"], 360.0)

        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        seek_buttons = re.findall(r'data-video-seek="([^"]+)"', html)
        self.assertEqual(len(seek_buttons), 10)


if __name__ == "__main__":
    unittest.main()

