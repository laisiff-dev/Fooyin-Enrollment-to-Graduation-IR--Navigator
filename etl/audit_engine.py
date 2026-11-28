# -*- coding: utf-8 -*-
"""
規則式法規檢核與校發 KPI 連動引擎（雙來源權威查驗版：Google 雲端硬碟完成報告 × 輔英科大官網 fy.edu.tw）
- 盤點 12 項修訂法規 + 1 項新訂《校務研究資料庫蒐集處理利用辦法》
- 交叉比對「Google 雲端硬碟《115完成IR議題》定稿報告」與「輔英科技大學官網各處室法規專區／教育部核定備查函號」：
  * 標示 4 項橘底優先未修法規（逾 10–11.2 年未修 3 項 + 學籍規則逾 3.9 年未修）
  * 核實校正 6 項已於 114–115 學年度經校內會議或教育部核定修訂之最新日期與文號，並聚焦下一輪 IR 條文增訂重點
- 全面引用 Google 雲端硬碟最新校務與深耕管考文件之權威 KPI 數據：
  1. 《★115-117學年度校務發展計畫書(定稿).docx》(2026-11-24，表1-3、表2-10)
  2. 《116年度校務發展及年度經費支用計畫書_1123版_檢核修正對照表.docx》(2026-11-25)
  3. 《研發與永續發展處115-117學年度發展計畫》(表3-14～表3-16)
  4. 《115年11月高教深耕計畫管考會議紀錄(修訂版)》(2026-11-26) 暨《高教深耕附錄1完善就學協助機制IR診斷報告》(2026-11-14)
"""
from __future__ import annotations
import math
from typing import Any, Dict, List


PROVENANCE_REGISTRY: Dict[str, Any] = {
    "last_synced_date": "2026-11-28",
    "drive_folder_ir_reports": {
        "name": "雲端硬碟／115完成IR議題（共13份定稿報告）",
        "folder_id": "1E8Zn-Bp9srP773V6e5k4px6keK0Khmt9",
        "verified_reports_count": 13,
    },
    "drive_kpi_authoritative_sources": [
        {
            "doc_id": "1fb-8lWx_AgEJsXDXe0twt2DMMaWftrib",
            "title": "★115-117學年度校務發展計畫書(定稿).docx（表1-3 學校基本資料、表2-10 六大主軸KPI總表）",
            "updated_date": "2026-11-24",
        },
        {
            "doc_id": "1Lm6c7b89aYEhgIzsr4LmWmXKJzcUqW0u",
            "title": "116年度校務發展及年度經費支用計畫書（1123版）檢核修正對照表.docx（55+項跨表校正）",
            "updated_date": "2026-11-25",
        },
        {
            "doc_id": "1JxbbpW51EPVkKtIOgiEL1tjH-1MZfdGH2tctJ618dH4",
            "title": "肆、研發與永續發展處115-117學年度發展計畫（表3-14～表3-16 量化指標）",
            "updated_date": "2026-11-24",
        },
        {
            "doc_id": "1Q7OVhqvJiLkXu3odvcp9j1zK4wc1kX7s7FADc1qC5TA",
            "title": "115年11月高教深耕計畫管考會議紀錄（修訂版，列管29項指標PDCA與經費動支率）",
            "updated_date": "2026-11-26",
        },
        {
            "doc_id": "1HxqPHzixrpFu_V_76GoiAVT3Fpaq0t4x",
            "title": "輔英科技大學高教深耕附錄1完善就學協助機制IR診斷與法規精進成果報告.docx",
            "updated_date": "2026-11-14",
        },
    ],
    "website_regulation_sources": [
        "輔英科技大學官網（fy.edu.tw）教務處／學務處／國際暨兩岸事務處／招生資訊網法規專區（2026-11-28 查驗）",
        "115年10月5日教育部核定新《輔英科技大學組織規程》暨秘書處 115.11.20 全校 362 項法規有效性盤點案",
    ],
    "key_reconciliations": [
        "《導師制度實施辦法》：官網確認已於 115.07.01 校務會議修正通過，並於 115.11.11 第5次行政會議提案五增訂640小時實習導師（校正舊稿 112.12.06）。",
        "《學生抵免學分要點》：官網確認最新於 115.10.08（115學年度第1次教務會議）修正通過（校正舊稿 112.10.25）。",
        "《激勵學習安心就學作業要點》：官網及雲端附錄1報告確認最新為 115.09.16 第3次行政會議修正版（校正舊稿 113.05.15）。",
        "《優秀新生獎獎勵要點》：官網確認最新於 114.12.31 第5次行政會議修正通過、適用115新生（更新原IR報告所引 113.11.13）。",
        "《外國學生招生規定》：官網確認最新於 114.10.30 招委會通過、114.12.05 教育部臺教文(五)字第1140125473號函核定（校正舊稿 113.04.10）。",
        "《優秀境外學生獎勵要點》：官網確認歷經5次修正，最新為 114.06.26（113學年度第10次行政會議）通過，已納國專部先修生（校正原報告誤引創設日 106.06.07）。",
        "《學生學籍規則（含專科部）》：官網確認最近一次為 111.10.26 臨時校務會議通過、111.12.22 教育部臺教技(四)字第1110117729號函備查（逾 3.9 年未修，改列橘底優先檢修）。",
        "校務發展計畫 KPI 全面對齊雲端 11/24 定稿《表1-3》與《表2-10》：115就學穩定率升至 90.72%、曠課率 114基準 13.53%→117目標 10.0%、經濟不利續學率 90.39%→92.00%、私校在學規模校正為 PR75 以上、境外生占全校比 9.28%→9.50%。",
    ],
}


REGULATIONS_12_PLUS_1: List[Dict[str, Any]] = [
    {
        "reg_id": "REG-01",
        "name": "學生學業成績預警實施要點",
        "last_amended": "104.09.30",
        "ir_report_cited_date": "104.09.30",
        "years_unamended": 11.2,
        "overdue_priority_orange": True,
        "recently_amended_114_115": False,
        "is_new": False,
        "issues": ["議題二", "議題三"],
        "committees": ["教務會議"],
        "status": "逾11年未修｜115-2優先審議",
        "web_verification": "輔英官網教務處法規專區確認：104.09.30 教務會議修正通過後迄今未修（全文5點）。",
        "drive_report_source": "雲端《就學穩定度追蹤IR報告》表六、《管道休退畢IR報告》表五",
        "key_amendment": "廢除第11週人工登錄；改為第4-6週缺曠≥10%自動紅燈、第8-10週期中<60分自動匯入、≥2科強制媒合SI同儕課輔，壓低64%未預警缺口。",
        "linked_kpis": ["KPI-3-1", "KPI-3-2"],
        "plan_codes": ["1-4-3", "3-1-2", "6-1-1"],
    },
    {
        "reg_id": "REG-02",
        "name": "英文畢業門檻實施要點",
        "last_amended": "105.04.29",
        "ir_report_cited_date": "105.04",
        "years_unamended": 10.6,
        "overdue_priority_orange": True,
        "recently_amended_114_115": False,
        "is_new": False,
        "issues": ["議題三"],
        "committees": ["教務會議"],
        "status": "逾10年未修｜115-2優先審議",
        "web_verification": "輔英官網外語教學中心／教務法規確認：105.04.29（104學年度第3次臨時教務會議）修訂通過，適用條文仍載95–104入學生。",
        "drive_report_source": "雲端《不同招生管道休退學與畢業率IR報告》表五（2026-11-15）",
        "key_amendment": "取消「先自費考校外英檢未通過始得修課」規定；大三起開放免費修習「專業職場醫護英語模組」雙軌並立，消除大四暑期延修瓶頸。",
        "linked_kpis": ["KPI-3-3"],
        "plan_codes": ["3-1-5", "6-1-1"],
    },
    {
        "reg_id": "REG-03",
        "name": "系招生基金管理要點",
        "last_amended": "105.11.30",
        "ir_report_cited_date": "105.11.30",
        "years_unamended": 10.0,
        "overdue_priority_orange": True,
        "recently_amended_114_115": False,
        "is_new": False,
        "issues": ["議題一"],
        "committees": ["招生委員會", "行政會議"],
        "status": "滿10年未修｜115-2優先審議",
        "web_verification": "輔英官網招服中心法規確認：105.11.30（105學年度第4次行政會議）訂定通過後迄今滿10年未修。",
        "drive_report_source": "雲端《新生生源與生源變化IR報告》表五（2026-11-15）",
        "key_amendment": "打破純人數齊頭核配與傳統餐費禮品限制，增列數位精準投放與微課程指導，提撥30%依「報名轉換率進步值×大一穩定率」IR績效動態加碼。",
        "linked_kpis": ["KPI-6-1", "KPI-6-4"],
        "plan_codes": ["6-1-1", "6-3-1"],
    },
    {
        "reg_id": "REG-07",
        "name": "學生學籍規則（含附設專科部學生學籍規則）",
        "last_amended": "111.10.26（111.12.22部備查）",
        "ir_report_cited_date": "現行學則第10/16-1/37/40條",
        "years_unamended": 3.9,
        "overdue_priority_orange": True,
        "recently_amended_114_115": False,
        "is_new": False,
        "issues": ["議題二", "議題三"],
        "committees": ["教務會議", "校務會議", "報教育部備查"],
        "status": "逾3.9年未修｜跨處室會辦中",
        "web_verification": "輔英官網教務法規確認：111.10.26（111學年度第2次臨時校務會議）修正通過、111.12.22 教育部臺教技(四)字第1110117729號函備查（大學部與專科部同批）。",
        "drive_report_source": "雲端《五階漏斗IR》表四、《就學穩定度IR》表六、《管道休退畢IR》表五",
        "key_amendment": "增訂第10-1條準大一數位預註冊與暑期先修微學分；第16-1條擴大運動績優校隊生彈性修業；第37條復學前30日個管與首次2/3減修；第40條開放大一日夜專案互轉。",
        "linked_kpis": ["KPI-3-2", "KPI-3-3"],
        "plan_codes": ["1-4-1", "2-2-4", "3-1-5", "6-1-1"],
    },
    {
        "reg_id": "REG-12",
        "name": "招生宣傳活動經費補助注意事項",
        "last_amended": "113.03.12",
        "ir_report_cited_date": "113.03.12",
        "years_unamended": 2.7,
        "overdue_priority_orange": False,
        "recently_amended_114_115": False,
        "is_new": False,
        "issues": ["議題一"],
        "committees": ["招生委員會", "行政會議"],
        "status": "逾2.7年待檢修｜排入115-2議程",
        "web_verification": "輔英官網招服中心法規確認：113.03.12（112學年度第14次招生委員會）修正通過，已逾2年檢討週期。",
        "drive_report_source": "雲端《新生生源與生源變化IR報告》表五（2026-11-15）",
        "key_amendment": "廢除至少二系聯辦附公文限制；對高報名低轉換校（道明、溪湖、屏女、屏中）與第I/II象限校開放單系機動申請體驗營，耗材費由80元調升至150元/人並改電子簽核。",
        "linked_kpis": ["KPI-6-1", "KPI-6-4"],
        "plan_codes": ["4-3-1", "6-1-1", "6-3-1"],
    },
    {
        "reg_id": "REG-04",
        "name": "優秀境外學生獎勵要點",
        "last_amended": "114.06.26",
        "ir_report_cited_date": "106.06.07（原報告引創設日）",
        "years_unamended": 1.4,
        "overdue_priority_orange": False,
        "recently_amended_114_115": True,
        "is_new": False,
        "issues": ["議題一", "議題二", "議題三"],
        "committees": ["獎助學金審查委員會", "行政會議"],
        "status": "114.06.26官網已修｜待增訂專班與華語緩衝",
        "web_verification": "【官網重大校正】輔英國際處法規確認：106.06.07創設後歷經5次修正，最新於 114.06.26（113學年度第10次行政會議）通過，已納入國際專修部先修生第2學期減免！",
        "drive_report_source": "雲端《生源變化IR》表五、《就學穩定度IR》表六、《管道休退畢IR》表五",
        "key_amendment": "官網114.06.26版已納國專部先修生，惟第2點仍排除「境外生專班」且第3點規定「無不及格科目」始續領；115-2續修納編新南向新型專班並改綁TOCFL A2華語出席≥85%保留50%緩衝。",
        "linked_kpis": ["KPI-6-1", "KPI-6-5"],
        "plan_codes": ["5-4-1", "6-1-1", "6-3-3"],
    },
    {
        "reg_id": "REG-11",
        "name": "外國學生招生規定",
        "last_amended": "114.12.05（教育部核定）",
        "ir_report_cited_date": "現行第7、8、10點",
        "years_unamended": 1.0,
        "overdue_priority_orange": False,
        "recently_amended_114_115": True,
        "is_new": False,
        "issues": ["議題三"],
        "committees": ["招生委員會", "報教育部核定"],
        "status": "114.12.05部核定新版｜待增訂口試把關",
        "web_verification": "輔英官網國際處法規確認：114.10.30（114學年度第6次招生委員會）修正通過、114.12.05 教育部臺教文(五)字第1140125473號函同意核定。",
        "drive_report_source": "雲端《不同招生管道休退學與畢業率IR報告》表五（2026-11-15）",
        "key_amendment": "針對一般外國生單招40%退學（21/24逾期未註冊），於第10點增訂同步視訊華語口試與財務實質查核，第7點明定本國缺額優先流用1+4國際專修部。",
        "linked_kpis": ["KPI-6-5"],
        "plan_codes": ["5-4-1", "6-3-3"],
    },
    {
        "reg_id": "REG-05",
        "name": "優秀新生獎獎勵要點",
        "last_amended": "114.12.31",
        "ir_report_cited_date": "113.11.13",
        "years_unamended": 0.9,
        "overdue_priority_orange": False,
        "recently_amended_114_115": True,
        "is_new": False,
        "issues": ["議題一", "議題二", "議題三"],
        "committees": ["招生委員會", "獎助學金審查委員會", "行政會議"],
        "status": "114.12.31官網已修｜115-2續修完免與階梯制",
        "web_verification": "輔英官網招生資訊網確認：最新於 114.12.31（114學年度第5次行政會議）修正通過（適用115新生；前次為 113.11.13 第3次行政會議）。",
        "drive_report_source": "雲端《生源變化IR》表五、《五階漏斗IR》表四、《管道休退畢IR》表五",
        "key_amendment": "114.12.31版仍限五專/二技自辦申請與班排前50%單一續領門檻；115-2增列五專完全免試與技優甄審、系統自動勾稽免申請、第一志願正取首日確認加發1萬，續領改及格學分＋出席≥80%階梯制。",
        "linked_kpis": ["KPI-6-4", "KPI-3-2"],
        "plan_codes": ["3-1-1", "6-1-1", "6-3-1"],
    },
    {
        "reg_id": "REG-06",
        "name": "早鳥新生入學獎勵辦法",
        "last_amended": "114.09（115招生適用版）",
        "ir_report_cited_date": "115現行招生規定",
        "years_unamended": 1.2,
        "overdue_priority_orange": False,
        "recently_amended_114_115": True,
        "is_new": False,
        "issues": ["議題一", "議題三"],
        "committees": ["招生委員會"],
        "status": "官網115現行版｜排入115-2招委會擴編",
        "web_verification": "輔英招生資訊網「下載專區＞新生獎勵」確認：現行版甄選8+2萬、申請/聯登/單招/運績8萬、進修獨招5千元，限一階放榜日前提送推薦表且續領須出席≥80%及班排前50%。",
        "drive_report_source": "雲端《生源變化IR》表五、《五階漏斗IR》表四（早鳥 OR=3.47 實證）",
        "key_amendment": "增設「一階通過後至二階報名前」第二波認養鎖定推薦軌（6萬元）；拉齊普高申請為8+2萬；納入五專完全免試與四技技優甄審；聯登綁定放榜7日內完成預選課。",
        "linked_kpis": ["KPI-6-4"],
        "plan_codes": ["6-3-1", "6-3-2"],
    },
    {
        "reg_id": "REG-08",
        "name": "導師制度實施辦法",
        "last_amended": "115.07.01（115.11.11續修提案）",
        "ir_report_cited_date": "115.11.11（115-5行政會議提案五）",
        "years_unamended": 0.4,
        "overdue_priority_orange": False,
        "recently_amended_114_115": True,
        "is_new": False,
        "issues": ["議題二", "議題三"],
        "committees": ["學生事務會議", "行政會議", "校務會議"],
        "status": "115.07.01校務會議已修｜115-2補交接單條款",
        "web_verification": "輔英官網學務處生輔中心確認：115.05.12學務會議、115.06.03第10次行政會議、115.07.01（114學年度第2次校務會議）修正通過；115.11.11第5次行政會議提案五增訂640小時實習導師。",
        "drive_report_source": "雲端《深耕附錄1法規精進IR報告》表四、《五階漏斗IR》表四、《就學穩定度IR》表六",
        "key_amendment": "銜接115.11.11新增「實習導師」制度，續增「招生認養教師→大一導師暑期數位交接單」、調升進修部大一與延修／實習導師費（250→600元）並賦予附錄1臨床實習弱勢生線上簽認權。",
        "linked_kpis": ["KPI-3-2", "KPI-5-1"],
        "plan_codes": ["3-1-2", "5-1-1", "5-3-5"],
    },
    {
        "reg_id": "REG-09",
        "name": "激勵學習安心就學作業要點",
        "last_amended": "115.09.16",
        "ir_report_cited_date": "115.09.16（教務處列管第83號）",
        "years_unamended": 0.2,
        "overdue_priority_orange": False,
        "recently_amended_114_115": True,
        "is_new": False,
        "issues": ["議題二", "議題三"],
        "committees": ["學生事務會議", "行政會議"],
        "status": "115.09.16行政會議已修｜115.11盤點續提鬆綁",
        "web_verification": "輔英官網暨雲端《附錄1 IR報告》雙重確認：115.09.16（115學年度第3次行政會議）最新修正通過（前次為 114.12.31 第5次行政會議）。",
        "drive_report_source": "雲端《高教深耕附錄1完善就學協助機制IR報告》表三（2026-11-14）",
        "key_amendment": "配合秘書處115.11.20法規盤點續修第2–6點：①開放外校大一新生S1申請定向微模組；②納編衛福部青(少)年家庭照顧者(Young Carers)並嚴守具正式學籍紅線；③廢除紙本核章改8/10小時階梯給薪與每月15日候補自動遞補；④增訂溯及計畫核定日生效授權條款。",
        "linked_kpis": ["KPI-5-1", "KPI-3-2"],
        "plan_codes": ["5-1-1", "6-1-1"],
    },
    {
        "reg_id": "REG-10",
        "name": "學生抵免學分要點",
        "last_amended": "115.10.08",
        "ir_report_cited_date": "現行第5點第3款、第6點",
        "years_unamended": 0.1,
        "overdue_priority_orange": False,
        "recently_amended_114_115": True,
        "is_new": False,
        "issues": ["議題二", "議題三"],
        "committees": ["教務會議"],
        "status": "115.10.08教務會議已修｜連動5+2與預研生",
        "web_verification": "輔英官網教務處註冊課務法規確認：最新於 115.10.08（115學年度第1次教務會議）修正通過（前次為 115.01.15 第2次教務會議、113.06.13）。",
        "drive_report_source": "雲端《就學穩定度IR》表六、《管道休退畢IR》表五（2026-11-15）",
        "key_amendment": "於115.10.08新版基礎上，增設「5+2醫專貫通聯盟（育英、樹人、慈惠、敏惠、仁德）入學前AI學分預審窗口」與復學/跨系S2專案補抵免，並配套制定《學碩五年一貫預研生實施要點》（5萬直升獎助）。",
        "linked_kpis": ["KPI-3-2", "KPI-6-4"],
        "plan_codes": ["2-2-4", "6-3-1", "6-3-2"],
    },
    {
        "reg_id": "REG-13",
        "name": "【新訂】校務研究資料庫蒐集處理利用辦法",
        "last_amended": "新訂草案（配合115.10.05新組織規程）",
        "ir_report_cited_date": "研發處策略 4-1、5-2 新訂",
        "years_unamended": 0.0,
        "overdue_priority_orange": False,
        "recently_amended_114_115": False,
        "is_new": True,
        "issues": ["議題一", "議題二"],
        "committees": ["行政會議"],
        "status": "配合新組織規程｜L2簽認制定中",
        "web_verification": "配合 115.10.05 教育部核定新《輔英科技大學組織規程》（校研室併入研發與永續發展處校務研究與永續發展中心），同步整備資料治理母法。",
        "drive_report_source": "雲端《研發與永續發展處115-117發展計畫》策略5-2、《AI與數位治理IR報告_最終修訂版》(2026-11-24)",
        "key_amendment": "明定跨處室資料倉儲串接授權、鹽值 SHA-256 去識別化、K>=3 匿名遮罩、報部前六大自動防呆檢核及「整體發展經費 IR 診斷小組」循證核配程序。",
        "linked_kpis": ["KPI-6-1", "KPI-6-2"],
        "plan_codes": ["6-1-1", "6-2-2", "6-6-6"],
    },
]


INSTITUTIONAL_KPIS_115_117: List[Dict[str, Any]] = [
    {
        "kpi_id": "KPI-3-2",
        "axis": "主軸三｜穩定保學核心（特色一）",
        "code": "表2-10 KPI 3-2 / 表1-3",
        "title": "全校學生就學穩定率",
        "baseline_114": 88.07,
        "current_115": 90.72,
        "target_116": 90.80,
        "target_117": 91.50,
        "plan_floor_note": "校發定稿表2-10底線維持 ≥85%｜IR實證挑戰 ≥91.5%",
        "unit": "%",
        "direction": "higher_better",
        "light": "green",
        "drive_source_doc": "★115-117校務發展計畫書(定稿) 表1-3、表2-10 ＆ 116計畫書1123版檢核對照表(序7/78)",
        "drive_updated_date": "2026-11-25",
        "note": "雲端最新校正：全校就學穩定率已由 113 學年 88.57%、114 學年 88.07% 躍升至 115 學年 90.72%（教育部學16表本國學士班以下升大二穩定率 114 世代更達 93.14% 創新高）！",
    },
    {
        "kpi_id": "KPI-3-1",
        "axis": "主軸一・三｜智慧學習預警（特色一）",
        "code": "表2-10 KPI 3-1 / 3-1-2",
        "title": "全校學生學期平均曠課節數比率",
        "baseline_114": 13.53,
        "current_115": 12.00,
        "target_116": 11.00,
        "target_117": 10.00,
        "plan_floor_note": "主動輔導完成率：114基準 88.69% → 115目標 90% → 117目標 92%",
        "unit": "%",
        "direction": "lower_better",
        "light": "yellow",
        "drive_source_doc": "★115-117校務發展計畫書(定稿) 表2-10 指標3-1 ＆ 歷學年期就學穩定度IR報告",
        "drive_updated_date": "2026-11-24",
        "note": "引用雲端校發定稿表2-10最新基準 13.53%（115目標 ≤12.0%、116目標 ≤11.0%、117目標 ≤10.0%）；配合《學業預警要點》前移至第4-6週缺曠≥10%自動亮紅燈，消除 S1 64.0% 未預警缺口。",
    },
    {
        "kpi_id": "KPI-3-3",
        "axis": "主軸三｜畢業門檻前置輔導（特色一）",
        "code": "表2-10 KPI 3-3 & 3-5",
        "title": "應屆畢業生畢業門檻前置清查與輔導率",
        "baseline_114": 85.00,
        "current_115": 90.00,
        "target_116": 91.00,
        "target_117": 92.00,
        "plan_floor_note": "CEFR A2 證照：114基準 890張 → 115目標 900張 → 116目標 905張 → 117目標 910張",
        "unit": "%",
        "direction": "higher_better",
        "light": "yellow",
        "drive_source_doc": "★115-117校務發展計畫書(定稿) 表2-10 指標3-3/3-5 ＆ 115年11月深耕管考會議紀錄",
        "drive_updated_date": "2026-11-26",
        "note": "對齊校發定稿表2-10指標3-3（114基準85%→115-117維持≥90%）；115/11/17深耕管考會議核定教務處於 11/19–12/02 加開英檢施測 365+ 人，並修訂《英文畢業門檻要點》降低日四技 18.84% 延修率。",
    },
    {
        "kpi_id": "KPI-5-1",
        "axis": "主軸五｜扶弱安心就學（特色三・深耕附錄1）",
        "code": "表2-10 KPI 5-1 / 5-1-1",
        "title": "經濟不利學生續學率（連動附錄1執行率）",
        "baseline_114": 90.39,
        "current_115": 91.00,
        "target_116": 91.50,
        "target_117": 92.00,
        "plan_floor_note": "獎助預算執行率：114基準 89.81%｜115/11附錄1實支 94.07% → 116-117目標 ≥92%–99%",
        "unit": "%",
        "direction": "higher_better",
        "light": "green",
        "drive_source_doc": "★115-117校發定稿 表2-10 指標5-1、116檢核表(序116) ＆ 深耕附錄1 IR報告",
        "drive_updated_date": "2026-11-25",
        "note": "校正對齊校發定稿表2-10基準 90.39%→92.00%（114-1受補助弱勢生穩定率達 98.5%）；115附錄1截至11月實支 8,352,073 元（94.07%），修訂 115.09.16 安心就學要點開放大一 S1 與 Young Carers。",
    },
    {
        "kpi_id": "KPI-6-1",
        "axis": "主軸六｜智慧法令治理（特色三）",
        "code": "表2-10 KPI 6-1 / 6-1-1",
        "title": "招生與保學關聯法規近2年檢核修訂率",
        "baseline_114": 41.67,
        "current_115": 58.33,
        "target_116": 84.62,
        "target_117": 100.00,
        "plan_floor_note": "秘書處 115.11.20 全校 362 項法規盤點｜表2-10目標：全校法規定期修訂一致率 100%",
        "unit": "%",
        "direction": "higher_better",
        "light": "yellow",
        "drive_source_doc": "★115-117校發定稿 表2-10 指標6-1、秘書處表3-28 ＆ 輔英官網法規專區查驗",
        "drive_updated_date": "2026-11-28",
        "note": "經官網與雲端雙重查驗：12項既有法規中已有 7 項（58.33%）於 114–115 完成修訂（含導師115.07、安心115.09、抵免115.10）；剩餘 4 項橘底優先與宣傳注意事項排入 115-2 邁向 100%！",
    },
    {
        "kpi_id": "KPI-6-2",
        "axis": "主軸六｜IR 雲地倉儲與數據品保（研永處表3-16）",
        "code": "表2-10 KPI 6-2 / 研永處#20",
        "title": "IR資料倉儲維運暨校基庫填報正確率",
        "baseline_114": 93.73,
        "current_115": 100.00,
        "target_116": 100.00,
        "target_117": 100.00,
        "plan_floor_note": "報部生源錯誤率由 6.27% 降至 0.00%｜新設 116 整體發展經費 IR 診斷小組",
        "unit": "%",
        "direction": "higher_better",
        "light": "green",
        "drive_source_doc": "研發與永續發展處115-117發展計畫 表3-16(#20) ＆ 研發處11月工作月累計表",
        "drive_updated_date": "2026-11-26",
        "note": "地端六大防呆檢核根除 721 筆附設國中誤植、校正 115 畢業滿3年流向表誤植與 116 經費計畫書 55+ 項數據，並於 115/11/25 創設「整體發展經費 IR 診斷小組」落實循證預算。",
    },
    {
        "kpi_id": "KPI-6-4",
        "axis": "主軸六｜精準生源與私校規模排名（特色三）",
        "code": "表2-10 KPI 6-4 / 6-3-1~2",
        "title": "日四技普高申請占比（支撐全校在學規模 PR75+）",
        "baseline_114": 24.30,
        "current_115": 41.72,
        "target_116": 43.00,
        "target_117": 45.00,
        "plan_floor_note": "115.10.15全校在學 7,215人（註冊率69.32%）｜表2-10定稿目標：穩定維持私校 PR75 以上",
        "unit": "%",
        "direction": "higher_better",
        "light": "green",
        "drive_source_doc": "★115-117校發定稿 表1-3、表2-10 指標6-4 ＆ 116計畫書1123版檢核對照表(序110/145)",
        "drive_updated_date": "2026-11-25",
        "note": "雲端最新校正：校發定稿表2-10已將規模指標由舊稿 PR80 校準為「穩定維持私立技專 PR75 以上」；116學年新闢保營、職安、高長普高申請名額，推升申請註冊由 141 人邁向 ≥190 人。",
    },
    {
        "kpi_id": "KPI-6-5",
        "axis": "主軸六｜國際專修與新南向（特色三）",
        "code": "表2-10 KPI 6-5 / 6-3-3",
        "title": "境外學生佔全校學生總數比率",
        "baseline_114": 9.28,
        "current_115": 8.50,
        "target_116": 9.00,
        "target_117": 9.50,
        "plan_floor_note": "114基準 9.28%（超越8%門檻）｜警訊：115新生境外僅62人(3.25%)、國專部0人",
        "unit": "%",
        "direction": "higher_better",
        "light": "red",
        "drive_source_doc": "★115-117校務發展計畫書(定稿) 表2-10 指標6-5 ＆ 116檢核對照表(序132/146)",
        "drive_updated_date": "2026-11-25",
        "note": "對齊校發定稿表2-10全校境外生占比口徑（114基準 9.28% → 115目標 8.50% → 116目標 9.00% → 117目標 9.50%）；惟 115 國專部新生 0 人亮紅燈，116 優先流用本國缺額重啟 1+4 國專部。",
    },
]


def compute_odds_ratio_ci(a_rec_in: int, b_rec_out: int, c_norec_in: int, d_norec_out: int) -> Dict[str, float]:
    """
    計算早鳥教師推薦勝算比 (Odds Ratio) 與 95% 信賴區間（Woolf logit method）
    實證基線：有推薦 N=127 (報到 78, 未報到 49, 61.42%) vs 無推薦 N=245 (報到 77, 未報到 168, 31.43%) -> OR = 3.47
    """
    a, b, c, d = max(a_rec_in, 1), max(b_rec_out, 1), max(c_norec_in, 1), max(d_norec_out, 1)
    odds_ratio = (a * d) / (b * c)
    se_ln_or = math.sqrt(1.0 / a + 1.0 / b + 1.0 / c + 1.0 / d)
    ci_low = math.exp(math.log(odds_ratio) - 1.96 * se_ln_or)
    ci_high = math.exp(math.log(odds_ratio) + 1.96 * se_ln_or)
    rate_rec = a / (a + b) * 100.0
    rate_norec = c / (c + d) * 100.0
    return {
        "rate_recommended_pct": round(rate_rec, 2),
        "rate_unrecommended_pct": round(rate_norec, 2),
        "odds_ratio": round(odds_ratio, 2),
        "ci95_low": round(ci_low, 2),
        "ci95_high": round(ci_high, 2),
    }


def evaluate_channel_red_lights(channels: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    名額流用動態控管規則：
    單一管道「連續兩年累計退學率逾 30%」或「應屆準時畢業率低於 35%（排除純延修彈性輔導專項後）」自動亮紅燈建議縮減名額。
    """
    evaluated: List[Dict[str, Any]] = []
    for ch in channels:
        item = dict(ch)
        dropout = float(item.get("dropout_pct", 0.0))
        grad = item.get("ontime_grad_pct")
        two_yr_high_dropout = bool(item.get("consecutive_2yr_dropout_gt30", dropout > 30.0))
        low_grad = grad is not None and float(grad) < 35.0

        if two_yr_high_dropout or (low_grad and item.get("quadrant") == "IV"):
            item["quota_alert_light"] = "red"
            item["quota_recommendation"] = "紅燈控管：建議縮減 15%–30% 名額並流用至第 I 象限優勢管道"
        elif item.get("quadrant") == "I":
            item["quota_alert_light"] = "green"
            item["quota_recommendation"] = "綠燈優勢：優先承接流用名額並擴編早鳥推薦配額"
        elif item.get("quadrant") == "III":
            item["quota_alert_light"] = "yellow"
            item["quota_recommendation"] = "黃燈輔導：維持專項規模，啟動彈性修業與雙軌畢業門檻"
        else:
            item["quota_alert_light"] = "yellow"
            item["quota_recommendation"] = "黃燈觀察：移撥 15%–20% 高流失缺額至普高申請或 1+4 國專部"
        evaluated.append(item)
    return evaluated
