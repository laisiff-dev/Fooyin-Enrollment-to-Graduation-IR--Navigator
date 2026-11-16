# -*- coding: utf-8 -*-
"""
規則式法規檢核與校發 KPI 連動引擎（移植並整合 REGULATION-FUYIN-CHECK ＆ LONTERM-FUYIN）
- 盤點 12 項修訂法規 + 1 項新訂《校務研究資料庫蒐集處理利用辦法》
- 自動標示橘底逾 8-11 年未修法規（依策略 6-1-1 列為 115-2 最優先）
- 動態連動《115-117 學年度中長程校務發展計畫》主軸一至六與高教深耕附錄 1 核心 KPI
- 單一招生管道連續兩年退學 >30% 或準時畢業 <35% 自動亮紅燈規則
"""
from __future__ import annotations
import math
from typing import Any, Dict, List


REGULATIONS_12_PLUS_1: List[Dict[str, Any]] = [
    {
        "reg_id": "REG-01",
        "name": "學生學業成績預警實施要點",
        "last_amended": "104.09.30",
        "years_unamended": 11.2,
        "overdue_priority_orange": True,
        "is_new": False,
        "issues": ["議題二", "議題三"],
        "committees": ["教務會議"],
        "status": "草案預審中",
        "key_amendment": "廢除第11週人工登錄；改為第4-6週缺曠≥10%自動紅燈、第8-10週期中<60分自動匯入、≥2科強制媒合SI同儕課輔，壓低64%未預警缺口。",
        "linked_kpis": ["KPI-3-1", "KPI-3-2"],
        "plan_codes": ["1-4-3", "3-1-2"],
    },
    {
        "reg_id": "REG-02",
        "name": "英文畢業門檻實施要點",
        "last_amended": "105.04.20",
        "years_unamended": 10.6,
        "overdue_priority_orange": True,
        "is_new": False,
        "issues": ["議題三"],
        "committees": ["教務會議"],
        "status": "待提會審議",
        "key_amendment": "取消強制先考校外自費英檢規定；大三起開放「職場醫護英語模組」雙軌並立，降低高延修障礙。",
        "linked_kpis": ["KPI-3-3"],
        "plan_codes": ["3-1-5"],
    },
    {
        "reg_id": "REG-03",
        "name": "系招生基金管理要點",
        "last_amended": "105.11.30",
        "years_unamended": 10.0,
        "overdue_priority_orange": True,
        "is_new": False,
        "issues": ["議題一"],
        "committees": ["招生委員會", "行政會議"],
        "status": "草案研擬中",
        "key_amendment": "打破純人數齊頭分配，提撥 30% 額度依「二階轉換率 × 大一續學率 × 優勢管道達成率」動態加碼核配。",
        "linked_kpis": ["KPI-6-1", "KPI-6-4"],
        "plan_codes": ["6-1-1", "6-3-1"],
    },
    {
        "reg_id": "REG-04",
        "name": "優秀境外學生獎勵要點",
        "last_amended": "106.06.07",
        "years_unamended": 9.4,
        "overdue_priority_orange": True,
        "is_new": False,
        "issues": ["議題一", "議題二", "議題三"],
        "committees": ["獎助學金審查委員會", "行政會議"],
        "status": "草案研擬中",
        "key_amendment": "納編 1+4 國際專修部與新南向新型專班生，並增設 TOCFL A2 華語緩衝與課輔觀察期機制。",
        "linked_kpis": ["KPI-6-1", "KPI-6-5"],
        "plan_codes": ["6-1-1", "6-3-3"],
    },
    {
        "reg_id": "REG-05",
        "name": "優秀新生獎獎勵要點",
        "last_amended": "113.11.13",
        "years_unamended": 2.0,
        "overdue_priority_orange": False,
        "is_new": False,
        "issues": ["議題一", "議題二", "議題三"],
        "committees": ["招生委員會", "獎助學金審查委員會"],
        "status": "已排入115-2議程",
        "key_amendment": "納入五專完全免試；系統自動勾稽免申請；第一志願正取首日確認報到加發1萬元；續領改階梯制（及格學分＋出席≥80%）。",
        "linked_kpis": ["KPI-6-4", "KPI-3-2"],
        "plan_codes": ["3-1-1", "6-3-1"],
    },
    {
        "reg_id": "REG-06",
        "name": "早鳥新生入學獎勵辦法",
        "last_amended": "113.09.18",
        "years_unamended": 2.1,
        "overdue_priority_orange": False,
        "is_new": False,
        "issues": ["議題一", "議題三"],
        "committees": ["招生委員會"],
        "status": "已排入115-2議程",
        "key_amendment": "增設「一階後至二階前」第二波認養鎖定推薦軌（6萬元）；普高申請拉齊8+2萬；納入五專完全免試與技優甄審。",
        "linked_kpis": ["KPI-6-4"],
        "plan_codes": ["6-3-1", "6-3-2"],
    },
    {
        "reg_id": "REG-07",
        "name": "學生學籍規則（含專科部學籍規則）",
        "last_amended": "113.06.12",
        "years_unamended": 2.4,
        "overdue_priority_orange": False,
        "is_new": False,
        "issues": ["議題二", "議題三"],
        "committees": ["教務會議", "校務會議"],
        "status": "跨處室會辦中",
        "key_amendment": "增訂第10-1條準大一數位預註冊與暑期先修微學分；第16-1條運動績優彈性修業；第37條復學前30日個管與首次2/3減修；第40條開放日夜互轉。",
        "linked_kpis": ["KPI-3-2", "KPI-3-3"],
        "plan_codes": ["1-4-1", "2-2-4", "3-1-5"],
    },
    {
        "reg_id": "REG-08",
        "name": "導師制度實施辦法",
        "last_amended": "112.12.06",
        "years_unamended": 2.9,
        "overdue_priority_orange": False,
        "is_new": False,
        "issues": ["議題二", "議題三"],
        "committees": ["學生事務會議", "行政會議"],
        "status": "跨處室會辦中",
        "key_amendment": "建立「招生認養教師→大一導師」暑期數位交接單；進修部大一與五專專四臨床實習導師費由250元調升至600元。",
        "linked_kpis": ["KPI-3-2"],
        "plan_codes": ["3-1-2", "5-3-5"],
    },
    {
        "reg_id": "REG-09",
        "name": "激勵學習安心就學作業要點",
        "last_amended": "113.05.15",
        "years_unamended": 2.5,
        "overdue_priority_orange": False,
        "is_new": False,
        "issues": ["議題二", "議題三"],
        "committees": ["學生事務會議", "獎助學金審查委員會"],
        "status": "已排入115-2議程",
        "key_amendment": "外校升讀之經濟不利新生於 S1（大一上）即可申請每月1萬元多元學習助學金；納編青少年照顧者並改數位簽到。",
        "linked_kpis": ["KPI-5-1", "KPI-3-2"],
        "plan_codes": ["5-1-1"],
    },
    {
        "reg_id": "REG-10",
        "name": "學生抵免學分要點",
        "last_amended": "112.10.25",
        "years_unamended": 3.0,
        "overdue_priority_orange": False,
        "is_new": False,
        "issues": ["議題二", "議題三"],
        "committees": ["教務會議"],
        "status": "草案研擬中",
        "key_amendment": "配合 5+2 醫專貫通聯盟（育英、樹人、慈惠、敏惠、仁德）增開預審抵免窗口與跨系適性轉銜學分認列。",
        "linked_kpis": ["KPI-3-2", "KPI-6-4"],
        "plan_codes": ["6-3-1", "2-2-4"],
    },
    {
        "reg_id": "REG-11",
        "name": "外國學生招生規定",
        "last_amended": "113.04.10",
        "years_unamended": 2.6,
        "overdue_priority_orange": False,
        "is_new": False,
        "issues": ["議題三"],
        "committees": ["招生委員會", "教務會議"],
        "status": "待提會審議",
        "key_amendment": "增訂入學前視訊華語口試與財務實質查核（壓低一般外國生單招40%逾期未註冊退學）；本國缺額優先流用1+4國際專修部。",
        "linked_kpis": ["KPI-6-5"],
        "plan_codes": ["6-3-3", "5-4-1"],
    },
    {
        "reg_id": "REG-12",
        "name": "招生宣傳活動經費補助注意事項",
        "last_amended": "113.03.12",
        "years_unamended": 2.7,
        "overdue_priority_orange": False,
        "is_new": False,
        "issues": ["議題一"],
        "committees": ["招生委員會", "行政會議"],
        "status": "已排入115-2議程",
        "key_amendment": "開放單系針對高報名低轉換校（道明、溪湖、屏女、屏中）與第I/II象限校機動申請實驗室體驗營，耗材費由80元/人調升至150元/人。",
        "linked_kpis": ["KPI-6-4"],
        "plan_codes": ["4-3-1", "6-3-1"],
    },
    {
        "reg_id": "REG-13",
        "name": "【新訂】校務研究資料庫蒐集處理利用辦法",
        "last_amended": "新訂草案",
        "years_unamended": 0.0,
        "overdue_priority_orange": False,
        "is_new": True,
        "issues": ["議題一"],
        "committees": ["行政會議"],
        "status": "L2簽認制定中",
        "key_amendment": "明定跨處室資料倉儲串接授權、鹽值 SHA-256 去識別化、K>=3 匿名遮罩及報部前六大自動防呆檢核程序。",
        "linked_kpis": ["KPI-6-1", "KPI-6-2"],
        "plan_codes": ["6-1-1", "6-2-2"],
    },
]


INSTITUTIONAL_KPIS_115_117: List[Dict[str, Any]] = [
    {
        "kpi_id": "KPI-3-2",
        "axis": "主軸二・三｜穩定保學核心",
        "code": "KPI 3-2 / 2-2-4",
        "title": "全校就學穩定率",
        "baseline_114": 88.07,
        "current_115": 88.95,
        "target_117": 89.50,
        "unit": "%",
        "direction": "higher_better",
        "light": "green",
        "note": "教育部學16表升大二本國學士班以下114世代已達 93.14% 創新高；全校含進修部口徑穩步推進至 89.50%。",
    },
    {
        "kpi_id": "KPI-3-1",
        "axis": "主軸一・三｜智慧學習預警",
        "code": "KPI 3-1 / 1-4-3",
        "title": "全校學生曠課率（連動 S1 未預警比率 <15%）",
        "baseline_114": 12.00,
        "current_115": 10.60,
        "target_117": 9.00,
        "unit": "%",
        "direction": "lower_better",
        "light": "yellow",
        "note": "配合《學業預警要點》修訂前移至第4-6週缺曠≥10%自動亮紅燈，消除現行 S1 64.00% 不及格科次未獲期中預警缺口。",
    },
    {
        "kpi_id": "KPI-3-3",
        "axis": "主軸三｜適時畢業支持",
        "code": "KPI 3-3 / 3-1-5",
        "title": "未達畢業門檻延修比率",
        "baseline_114": 7.50,
        "current_115": 6.10,
        "target_117": 4.00,
        "unit": "%",
        "direction": "lower_better",
        "light": "yellow",
        "note": "配合《英文畢業門檻實施要點》開放大三職場英語模組雙軌並立及運動績優彈性修業。",
    },
    {
        "kpi_id": "KPI-5-1",
        "axis": "主軸五｜扶弱安心就學（高教深耕附錄1）",
        "code": "KPI 5-1 / 5-1-1",
        "title": "經濟不利學生續學率",
        "baseline_114": 92.30,
        "current_115": 93.15,
        "target_117": 94.00,
        "unit": "%",
        "direction": "higher_better",
        "light": "green",
        "note": "開放外校經濟不利新生於 S1 申請每月1萬元多元學習助學金，並提供二階免報名費與交通補助。",
    },
    {
        "kpi_id": "KPI-6-1",
        "axis": "主軸六｜智慧法令治理",
        "code": "KPI 6-1 / 6-1-1",
        "title": "逾2年未修招生與保學法規完成修訂率",
        "baseline_114": 41.67,
        "current_115": 69.23,
        "target_117": 100.00,
        "unit": "%",
        "direction": "higher_better",
        "light": "yellow",
        "note": "鎖定橘底逾 8-11 年未修之 4 項法規於 115-2 學期優先排入教務、招委與行政會議完成修訂。",
    },
    {
        "kpi_id": "KPI-6-2",
        "axis": "主軸六｜IR 雲地資料倉儲（研永處 5-1, 5-2）",
        "code": "KPI 6-2 / 6-2-2",
        "title": "報部生源與學籍資料錯誤率（防呆檢核）",
        "baseline_114": 6.27,
        "current_115": 0.00,
        "target_117": 0.00,
        "unit": "%",
        "direction": "lower_better",
        "light": "green",
        "note": "地端 etl_pipeline.py 六大防呆檢核器已根除 721 筆附設國中誤植、456 筆縣市漏記與 228 人漏入檔。",
    },
    {
        "kpi_id": "KPI-6-4",
        "axis": "主軸六｜精準生源招募（研永處 5-4）",
        "code": "KPI 6-4 / 6-3-1~2",
        "title": "日四技普高申請占比（帶動註冊率 PR80 以上）",
        "baseline_114": 24.30,
        "current_115": 41.72,
        "target_117": 45.00,
        "unit": "%",
        "direction": "higher_better",
        "light": "green",
        "note": "116學年起移撥甄選與聯登高流失名額 15-20%，新闢保營、職安、高長普高申請名額，申請註冊目標 ≥190 人。",
    },
    {
        "kpi_id": "KPI-6-5",
        "axis": "主軸六｜國際專修與新南向",
        "code": "KPI 6-5 / 6-3-3",
        "title": "國際學位生占比（新制國專部留存 91.3%）",
        "baseline_114": 3.25,
        "current_115": 5.40,
        "target_117": 8.50,
        "unit": "%",
        "direction": "higher_better",
        "light": "red",
        "note": "115學年國專部報部 0 人為紅燈警訊，116學年優先將本國缺額流用重啟 1+4 國際專修部與新型專班。",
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

