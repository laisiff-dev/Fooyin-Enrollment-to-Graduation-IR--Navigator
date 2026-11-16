# -*- coding: utf-8 -*-
"""
標準映射字典與地理基準設定（對應「防呆檢核器一、二、三、四」與 4 學院 16 系暨學士後護理系）
"""
from __future__ import annotations
import math

# 輔英科技大學（高雄市大寮區進學路 151 號）圓心座標
FOOYIN_CENTER = {
    "name": "輔英科技大學",
    "lat": 22.6015,
    "lng": 120.3895,
    "address": "高雄市大寮區進學路151號",
}

# 現行 4 學院 16 系暨學士後護理系（共 17 個教學單位）標準架構
COLLEGES_AND_DEPTS = [
    {
        "college_id": "COL_NUR",
        "college_name": "護理學院",
        "short_name": "護理學院",
        "share_5yr_pct": 55.37,
        "y111": 1391,
        "y115": 1114,
        "change_pct": -19.91,
        "sophomore_retention_pct": 94.29,
        "departments": [
            {
                "dept_id": "NUR",
                "dept_name": "護理系",
                "short_name": "護理",
                "programs": ["日四技", "日二技", "進二技", "日五專", "碩士班"],
                "has_general_hs_app": True,
                "is_licensed_exam_dept": True,
                "app_s1": 1820, "app_s2": 785, "app_s3": 740, "app_s4": 268, "app_s5": 249,
                "sel_s1": 640, "sel_s2": 325, "sel_s5": 148,
                "uni_admit": 112, "uni_reg": 86,
                "retention_s3_pct": 94.8, "dropout_pct": 8.2, "ontime_grad_pct": 82.4,
                "s1_unwarned_fail_pct": 52.1, "early_bird_cov_pct": 41.0,
            },
            {
                "dept_id": "PBN",
                "dept_name": "學士後護理系",
                "short_name": "學後護",
                "programs": ["學士後護理"],
                "has_general_hs_app": False,
                "is_licensed_exam_dept": True,
                "app_s1": 0, "app_s2": 0, "app_s3": 0, "app_s4": 0, "app_s5": 0,
                "sel_s1": 0, "sel_s2": 0, "sel_s5": 0,
                "uni_admit": 0, "uni_reg": 0,
                "retention_s3_pct": 85.71, "dropout_pct": 12.79, "ontime_grad_pct": 84.5,
                "s1_unwarned_fail_pct": 48.0, "early_bird_cov_pct": 0.0,
            },
            {
                "dept_id": "MID",
                "dept_name": "助產與婦嬰健康照護系",
                "short_name": "助產",
                "programs": ["日二技", "進二技"],
                "has_general_hs_app": False,
                "is_licensed_exam_dept": True,
                "app_s1": 0, "app_s2": 0, "app_s3": 0, "app_s4": 0, "app_s5": 0,
                "sel_s1": 0, "sel_s2": 0, "sel_s5": 0,
                "uni_admit": 0, "uni_reg": 0,
                "retention_s3_pct": 95.6, "dropout_pct": 4.8, "ontime_grad_pct": 89.2,
                "s1_unwarned_fail_pct": 44.5, "early_bird_cov_pct": 38.0,
            },
            {
                "dept_id": "HBM",
                "dept_name": "健康事業管理系",
                "short_name": "健管",
                "programs": ["日四技", "日二技", "進二技", "碩士班"],
                "has_general_hs_app": True,
                "is_licensed_exam_dept": False,
                "app_s1": 540, "app_s2": 218, "app_s3": 206, "app_s4": 74, "app_s5": 68,
                "sel_s1": 215, "sel_s2": 98, "sel_s5": 42,
                "uni_admit": 46, "uni_reg": 34,
                "retention_s3_pct": 88.9, "dropout_pct": 15.4, "ontime_grad_pct": 66.8,
                "s1_unwarned_fail_pct": 61.2, "early_bird_cov_pct": 35.5,
            },
            {
                "dept_id": "ELD",
                "dept_name": "高齡及長期照護事業系",
                "short_name": "高長",
                "programs": ["日四技", "日二技", "進二技", "碩士班"],
                "has_general_hs_app": False,
                "missing_general_hs_quota": True,
                "is_licensed_exam_dept": False,
                "app_s1": 0, "app_s2": 0, "app_s3": 0, "app_s4": 0, "app_s5": 0,
                "sel_s1": 148, "sel_s2": 76, "sel_s5": 38,
                "uni_admit": 35, "uni_reg": 25,
                "retention_s3_pct": 87.4, "dropout_pct": 16.9, "ontime_grad_pct": 64.2,
                "s1_unwarned_fail_pct": 63.8, "early_bird_cov_pct": 32.0,
            },
        ],
    },
    {
        "college_id": "COL_MHS",
        "college_name": "醫學與健康學院",
        "short_name": "醫健學院",
        "share_5yr_pct": 22.06,
        "y111": 537,
        "y115": 418,
        "change_pct": -22.16,
        "sophomore_retention_pct": 91.64,
        "departments": [
            {
                "dept_id": "PT",
                "dept_name": "物理治療系",
                "short_name": "物治",
                "programs": ["日四技", "日二技"],
                "has_general_hs_app": True,
                "is_licensed_exam_dept": True,
                "app_s1": 1280, "app_s2": 512, "app_s3": 485, "app_s4": 158, "app_s5": 146,
                "sel_s1": 390, "sel_s2": 188, "sel_s5": 82,
                "uni_admit": 58, "uni_reg": 46,
                "retention_s3_pct": 93.8, "dropout_pct": 9.6, "ontime_grad_pct": 76.5,
                "s1_unwarned_fail_pct": 55.4, "early_bird_cov_pct": 44.2,
            },
            {
                "dept_id": "MLBT",
                "dept_name": "醫學檢驗生物技術系",
                "short_name": "醫技",
                "programs": ["日四技", "日二技", "日五專", "碩士班"],
                "has_general_hs_app": True,
                "is_licensed_exam_dept": True,
                "app_s1": 810, "app_s2": 318, "app_s3": 302, "app_s4": 98, "app_s5": 90,
                "sel_s1": 245, "sel_s2": 114, "sel_s5": 48,
                "uni_admit": 48, "uni_reg": 36,
                "retention_s3_pct": 91.2, "dropout_pct": 12.8, "ontime_grad_pct": 71.4,
                "s1_unwarned_fail_pct": 58.9, "early_bird_cov_pct": 36.8,
            },
            {
                "dept_id": "HN",
                "dept_name": "保健營養系",
                "short_name": "保營",
                "programs": ["日四技", "日二技", "碩士班"],
                "has_general_hs_app": False,
                "missing_general_hs_quota": True,
                "is_licensed_exam_dept": True,
                "app_s1": 0, "app_s2": 0, "app_s3": 0, "app_s4": 0, "app_s5": 0,
                "sel_s1": 228, "sel_s2": 108, "sel_s5": 46,
                "uni_admit": 44, "uni_reg": 33,
                "retention_s3_pct": 90.4, "dropout_pct": 14.2, "ontime_grad_pct": 68.9,
                "s1_unwarned_fail_pct": 60.5, "early_bird_cov_pct": 33.5,
            },
            {
                "dept_id": "HB",
                "dept_name": "健康美容系",
                "short_name": "健美",
                "programs": ["日四技", "日二技", "進四技"],
                "has_general_hs_app": True,
                "is_licensed_exam_dept": False,
                "app_s1": 420, "app_s2": 162, "app_s3": 152, "app_s4": 54, "app_s5": 49,
                "sel_s1": 210, "sel_s2": 92, "sel_s5": 36,
                "uni_admit": 42, "uni_reg": 29,
                "retention_s3_pct": 85.2, "dropout_pct": 19.8, "ontime_grad_pct": 56.4,
                "s1_unwarned_fail_pct": 67.2, "early_bird_cov_pct": 31.0,
            },
        ],
    },
    {
        "college_id": "COL_ELS",
        "college_name": "環境與生命學院",
        "short_name": "環生學院",
        "share_5yr_pct": 10.36,
        "y111": 264,
        "y115": 215,
        "change_pct": -18.56,
        "sophomore_retention_pct": 76.46,
        "departments": [
            {
                "dept_id": "EES",
                "dept_name": "環境工程與科學系",
                "short_name": "環工",
                "programs": ["日四技", "日五專", "進四技", "碩士班"],
                "has_general_hs_app": True,
                "is_licensed_exam_dept": False,
                "app_s1": 265, "app_s2": 98, "app_s3": 92, "app_s4": 31, "app_s5": 28,
                "sel_s1": 112, "sel_s2": 48, "sel_s5": 19,
                "uni_admit": 36, "uni_reg": 25,
                "retention_s3_pct": 78.4, "dropout_pct": 23.6, "ontime_grad_pct": 49.5,
                "s1_unwarned_fail_pct": 71.5, "early_bird_cov_pct": 28.4,
            },
            {
                "dept_id": "OSH",
                "dept_name": "職業安全衛生系",
                "short_name": "職安",
                "programs": ["日四技", "日二技", "進四技", "進二技"],
                "has_general_hs_app": False,
                "missing_general_hs_quota": True,
                "is_licensed_exam_dept": False,
                "app_s1": 0, "app_s2": 0, "app_s3": 0, "app_s4": 0, "app_s5": 0,
                "sel_s1": 116, "sel_s2": 62, "sel_s5": 40,
                "uni_admit": 42, "uni_reg": 31,
                "retention_s3_pct": 80.2, "dropout_pct": 21.2, "ontime_grad_pct": 54.8,
                "s1_unwarned_fail_pct": 68.4, "early_bird_cov_pct": 30.5,
            },
            {
                "dept_id": "ACMS",
                "dept_name": "應用化學及材料科學系",
                "short_name": "應化",
                "programs": ["日四技", "日五專"],
                "has_general_hs_app": True,
                "is_licensed_exam_dept": False,
                "app_s1": 215, "app_s2": 78, "app_s3": 74, "app_s4": 24, "app_s5": 22,
                "sel_s1": 68, "sel_s2": 28, "sel_s5": 11,
                "uni_admit": 24, "uni_reg": 16,
                "retention_s3_pct": 74.2, "dropout_pct": 25.8, "ontime_grad_pct": 46.2,
                "s1_unwarned_fail_pct": 74.0, "early_bird_cov_pct": 26.0,
            },
            {
                "dept_id": "BTGI",
                "dept_name": "生物科技與綠色產業系",
                "short_name": "生技",
                "programs": ["日四技", "碩士班"],
                "has_general_hs_app": True,
                "is_licensed_exam_dept": False,
                "app_s1": 195, "app_s2": 72, "app_s3": 68, "app_s4": 21, "app_s5": 19,
                "sel_s1": 58, "sel_s2": 24, "sel_s5": 9,
                "uni_admit": 20, "uni_reg": 13,
                "retention_s3_pct": 73.1, "dropout_pct": 26.4, "ontime_grad_pct": 45.8,
                "s1_unwarned_fail_pct": 75.2, "early_bird_cov_pct": 25.5,
            },
        ],
    },
    {
        "college_id": "COL_HM",
        "college_name": "人文與管理學院",
        "short_name": "人管學院",
        "share_5yr_pct": 12.20,
        "y111": 307,
        "y115": 161,
        "change_pct": -47.56,
        "sophomore_retention_pct": 82.29,
        "departments": [
            {
                "dept_id": "ITM",
                "dept_name": "資訊科技與管理系",
                "short_name": "資科管",
                "programs": ["日四技", "進四技"],
                "has_general_hs_app": False,
                "missing_general_hs_quota": True,
                "is_licensed_exam_dept": False,
                "app_s1": 0, "app_s2": 0, "app_s3": 0, "app_s4": 0, "app_s5": 0,
                "sel_s1": 74, "sel_s2": 32, "sel_s5": 12,
                "uni_admit": 26, "uni_reg": 17,
                "retention_s3_pct": 78.6, "dropout_pct": 24.5, "ontime_grad_pct": 47.1,
                "s1_unwarned_fail_pct": 72.8, "early_bird_cov_pct": 24.8,
            },
            {
                "dept_id": "LRM",
                "dept_name": "休閒與遊憩事業管理系",
                "short_name": "休憩",
                "programs": ["日四技", "進四技", "進二技"],
                "has_general_hs_app": False,
                "missing_general_hs_quota": True,
                "is_licensed_exam_dept": False,
                "app_s1": 0, "app_s2": 0, "app_s3": 0, "app_s4": 0, "app_s5": 0,
                "sel_s1": 114, "sel_s2": 52, "sel_s5": 28,
                "uni_admit": 32, "uni_reg": 21,
                "retention_s3_pct": 81.5, "dropout_pct": 22.8, "ontime_grad_pct": 44.6,
                "s1_unwarned_fail_pct": 70.4, "early_bird_cov_pct": 29.0,
            },
            {
                "dept_id": "CCEI",
                "dept_name": "幼兒保育暨產業系",
                "short_name": "幼保",
                "programs": ["日四技", "日二技", "進二技", "碩士班"],
                "has_general_hs_app": True,
                "is_licensed_exam_dept": False,
                "app_s1": 195, "app_s2": 62, "app_s3": 58, "app_s4": 17, "app_s5": 14,
                "sel_s1": 68, "sel_s2": 31, "sel_s5": 13,
                "uni_admit": 16, "uni_reg": 12,
                "retention_s3_pct": 86.4, "dropout_pct": 16.5, "ontime_grad_pct": 61.2,
                "s1_unwarned_fail_pct": 62.1, "early_bird_cov_pct": 33.0,
            },
            {
                "dept_id": "AFL",
                "dept_name": "應用外語系",
                "short_name": "應外",
                "programs": ["日四技", "日五專"],
                "has_general_hs_app": True,
                "is_licensed_exam_dept": False,
                "app_s1": 120, "app_s2": 34, "app_s3": 32, "app_s4": 10, "app_s5": 8,
                "sel_s1": 46, "sel_s2": 15, "sel_s5": 8,
                "uni_admit": 10, "uni_reg": 7,
                "retention_s3_pct": 83.2, "dropout_pct": 18.2, "ontime_grad_pct": 58.0,
                "s1_unwarned_fail_pct": 64.5, "early_bird_cov_pct": 27.5,
            },
        ],
    },
]

# 歷年整併／更名系科與五專科別對齊字典（防呆檢核器二）
LEGACY_DEPT_MAP = {
    "生物科技系": "生物科技與綠色產業系",
    "生技系": "生物科技與綠色產業系",
    "幼兒保育系": "幼兒保育暨產業系",
    "幼保系": "幼兒保育暨產業系",
    "護理科": "護理系",
    "醫學檢驗生物技術科": "醫學檢驗生物技術系",
    "醫技科": "醫學檢驗生物技術系",
    "環境工程與科學科": "環境工程與科學系",
    "應用外語科": "應用外語系",
    "高齡全程照顧人才培育中心": "高齡及長期照護事業系",
    "健康美容學位學程": "健康美容系",
    "助產系": "助產與婦嬰健康照護系",
}

# 跨年原始 Excel 髒表頭標準化字典（防呆檢核器二）
HEADER_CLEAN_MAP = {
    "入學前學校名稱(整理)": "origin_school_name",
    "入學前學校名稱": "origin_school_name",
    "畢業學校": "origin_school_name",
    "110-114(整理)": "cohort_group",
    "身分證統一編號": "national_id",
    "身分證號碼": "national_id",
    "註冊學號": "student_id",
    "學號": "student_id",
    "申請編號": "app_serial_no",
    "統測報名序號": "tcte_serial_no",
    "錄取學制名稱": "program_name",
    "錄取系科": "admitted_dept",
    "入學管道": "admission_channel",
    "入學前學校縣市": "origin_school_county",
    "新生戶籍地縣市": "household_county",
    "已報到校系(組)學程": "competitor_checkin_raw",
    "境外生": "overseas_flag",
}

# 入學管道歸戶字典（解決「運動績優／運動績優單獨招生 219 人」等跨年異名）
CHANNEL_CANONICAL_MAP = {
    "運動績優": "運動績優單獨招生",
    "運動績優單招": "運動績優單獨招生",
    "運動績優單獨招生": "運動績優單獨招生",
    "四技申請入學": "申請入學(普高)",
    "高中生申請入學": "申請入學(普高)",
    "申請入學": "申請入學(普高)",
    "四技甄選入學": "甄選入學(技高)",
    "甄選入學": "甄選入學(技高)",
    "四技聯合登記分發": "聯合登記分發",
    "聯合登記分發": "聯合登記分發",
    "五專完全免試": "五專完全免試入學",
    "完全免試": "五專完全免試入學",
    "五專優先免試": "五專優先免試入學",
    "優先免試": "五專優先免試入學",
    "外國學生申請入學": "一般外國生單招",
    "外國生單招": "一般外國生單招",
    "國際專修部": "1+4國際專修部",
    "新南向國際學生產學合作專班": "新南向產學合作國際專班",
}

# 教育部 114_base2 完全中學代碼對照範例（防呆檢核器一：非日五專剝離「附設國中／附設國中部」）
COMPLETE_HIGH_SCHOOL_BASE2 = {
    "120309": {"school_name": "高雄市私立道明高級中學", "county": "高雄市", "type": "完全中學"},
    "513301": {"school_name": "高雄市立林園高級中學", "county": "高雄市", "type": "完全中學"},
    "513302": {"school_name": "高雄市立仁武高級中學", "county": "高雄市", "type": "完全中學"},
    "513303": {"school_name": "高雄市立文山高級中學", "county": "高雄市", "type": "完全中學"},
    "513304": {"school_name": "高雄市立瑞祥高級中學", "county": "高雄市", "type": "完全中學"},
    "121305": {"school_name": "高雄市私立復華高級中學", "county": "高雄市", "type": "完全中學"},
    "510306": {"school_name": "高雄市立中正高級中學", "county": "高雄市", "type": "完全中學"},
    "433301": {"school_name": "屏東縣立大同高級中學", "county": "屏東縣", "type": "完全中學"},
    "070319": {"school_name": "國立溪湖高級中學", "county": "彰化縣", "type": "高級中等學校"},
    "111308": {"school_name": "臺南市私立立仁高級中學", "county": "臺南市", "type": "完全中學"},
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """計算生源學校與輔英科大圓心之 Haversine 直線距離 (km)"""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return round(2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)), 2)


def classify_distance_ring(distance_km: float) -> str:
    """四重同心圓篩選分類（移植並升級 student-number-campus）"""
    if distance_km <= 5.0:
        return "0-5km"
    if distance_km <= 10.0:
        return "5-10km"
    if distance_km <= 50.0:
        return "10-50km"
    return "50-100km+"

