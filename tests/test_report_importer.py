# -*- coding: utf-8 -*-
"""
年度 IR 專責招生報告匯入器與診斷單關聯資料庫單元測試 (tests/test_report_importer.py)
"""
from __future__ import annotations
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from etl.report_importer import (
    build_initial_ir_report_database,
    import_report_file,
    parse_unstructured_report_text,
)


class TestAnnualIRReportImporter(unittest.TestCase):
    def test_parse_unstructured_report_extracts_depts_metrics_and_actions(self) -> None:
        raw_text = (
            "保健營養系111–115普高申請名額為0，甄選轉換率20.2%，正備取放棄生流向嘉藥；"
            "建議116學年移撥新闢15名普高申請名額並辦理實驗室體驗營。\n"
            "環境工程與科學系大一上S1未預警比率71.5%，單科不及格退學率翻2.1倍；"
            "建議啟動第4-6週缺曠達10%自動紅燈與期中SI同儕課輔。"
        )
        res = parse_unstructured_report_text(
            text=raw_text,
            academic_year="116",
            report_id="RPT-116-TEST",
            report_title="116學年度測試專責報告",
        )
        self.assertEqual(res["report_meta"]["academic_year"], "116")
        self.assertGreaterEqual(len(res["findings"]), 2)
        depts = {f["dept"] for f in res["findings"]}
        self.assertIn("保健營養系", depts)
        self.assertIn("環境工程與科學系", depts)

    def test_import_csv_report_file(self) -> None:
        csv_content = (
            "college,dept,evidence_metric,issue_summary,recommended_action,suggested_milestone\n"
            "護理學院,護理系,報到放棄34.8%,流向長庚林口與嘉義校區,備取拉至2.0倍並首日報到加發1萬,6月報到競合\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "116_report.csv"
            p.write_text(csv_content, encoding="utf-8-sig")
            imported = import_report_file(p, academic_year="116", report_id="RPT-116-CSV")
            self.assertEqual(len(imported["findings"]), 1)
            self.assertEqual(imported["findings"][0]["dept"], "護理系")
            self.assertEqual(imported["findings"][0]["report_id"], "RPT-116-CSV")

    def test_import_docx_if_present(self) -> None:
        docx_path = ROOT_DIR / "設計思考.docx"
        if docx_path.exists():
            imported = import_report_file(docx_path, academic_year="115", report_id="RPT-115-DOCX")
            self.assertGreater(len(imported["findings"]), 3)

    def test_ssot_database_links_tickets_to_reports_and_findings(self) -> None:
        ssot = json.loads((ROOT_DIR / "data" / "ssot_ir_data.json").read_text(encoding="utf-8"))
        self.assertIn("ir_report_database", ssot)
        db = ssot["ir_report_database"]
        report_ids = {r["report_id"] for r in db["reports"]}
        finding_ids = {f["finding_id"] for f in db["findings"]}
        self.assertGreaterEqual(len(report_ids), 5)
        self.assertGreaterEqual(len(finding_ids), 10)

        for ticket in ssot["annual_workflow"]["diagnostic_tickets"]:
            self.assertIn("source_report_id", ticket)
            self.assertIn(ticket["source_report_id"], report_ids)
            self.assertIn(ticket["finding_id"], finding_ids)


if __name__ == "__main__":
    unittest.main()
