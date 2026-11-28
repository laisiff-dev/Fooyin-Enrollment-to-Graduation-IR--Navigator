# -*- coding: utf-8 -*-
"""
輔英科技大學全週期招生與保學決策導航系統 (v2.4) — 完整操作流程教學影片自動產製管線
產出項目：
1. video/輔英全週期招生保學決策導航系統_完整操作教學.mp4
   (1920x1080 Full HD, 10fps, H.264 + AAC 臺灣繁中神經語音 + 內嵌高對比微軟正黑體字幕 + 游標聚光燈動畫)
2. video/operation_guide_zhTW.srt (毫秒級精準對齊標準 SRT 字幕檔)
3. video/operation_guide_zhTW.vtt (HTML5 WebVTT 網頁播放器外掛字幕檔)
4. video/chapter_timestamps.json (供 index.html 播放器章節按鈕精準跳轉對齊)

分拆為兩階段以符合最小權限原則：
  python scripts/generate_tutorial_video.py --step tts     (逐句合成 edge-tts 臺灣繁中語音並記錄精確毫秒長度)
  python scripts/generate_tutorial_video.py --step render  (Playwright 1080p 實境操作截圖 + 逐句畫面同步 + FFmpeg 壓製)
"""
from __future__ import annotations
import argparse
import asyncio
import json
import math
import os
from pathlib import Path
import re
import subprocess
from typing import Any, Dict, List, Tuple

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
VIDEO_DIR = ROOT_DIR / "video"
CACHE_DIR = VIDEO_DIR / "build_cache_v24"

VOICE_NAME = "zh-TW-HsiaoChenNeural"
FPS = 10
WIDTH, HEIGHT = 1920, 1080
PAUSE_BETWEEN_CUES = 0.18
PAUSE_BETWEEN_SCENES = 0.50

# 十大章節完整操作流程腳本（每句字幕各自綁定對應之畫面動作 key_idx，達成語音、字幕、畫面 100% 毫秒級同步！）
SCENES: List[Dict[str, Any]] = [
    {
        "id": "01_intro",
        "short_btn": "開場與導覽入口",
        "chapter": "開場總覽｜雲地分流 SSOT 架構與四大導覽入口",
        "cues": [
            {"shot": 0, "text": "歡迎使用「輔英科技大學全週期招生與保學決策導航系統」二點四雙來源查驗版。"},
            {"shot": 0, "text": "本系統採地端六大防呆去識別化清洗、雲端 K 大於等於三純統計視覺化架構，頂部跑馬燈即時推播關鍵預警。"},
            {"shot": 1, "text": "初次操作時，可點擊右上角「操作步驟圖解」，查閱分角色標準作業流程與動態圖解手冊；"},
            {"shot": 2, "text": "或點擊「啟動介面動態導覽」，跟著藍色聚光燈一步一步完成全系統實境操作教學。"},
        ],
    },
    {
        "id": "02_drilldown",
        "short_btn": "四層鑽取與分層鎖",
        "chapter": "步驟一｜頂部四層鑽取控制列與強制學制分層鎖",
        "cues": [
            {"shot": 0, "text": "畫面頂部設有全域連動之「學院、系科與強制學制分層」控制列。"},
            {"shot": 1, "text": "依序選擇第二層「醫學與健康學院」與第三層「保健營養系」，系統自動標示普高申請名額缺位系科；"},
            {"shot": 2, "text": "下方指標橫幅、五階漏斗與單系診斷單會立即同步切換至該系專屬數據視角。"},
            {"shot": 3, "text": "右側「強制學制分層鎖」可鎖定日四技、日二技或日五專獨立比較，防止跨學制合併造成辛普森悖論。"},
        ],
    },
    {
        "id": "03_m1_gis",
        "short_btn": "M1 生源與 GIS 圖台",
        "chapter": "步驟二｜M1 全學制生源消長與八縣市 GIS 圖台",
        "cues": [
            {"shot": 0, "text": "在模組一「生源消長與八縣市 GIS 圖台」，上方呈現五年一萬一千四百九十八名新生趨勢與區域轉換漏斗。"},
            {"shot": 1, "text": "圖台右上角支援國土測繪電子地圖、衛星影像與免網路戰略同心圓雷達切換，並可依距離圈或戰略分群篩選；"},
            {"shot": 2, "text": "篩選「高報名低轉換潛力校」並點擊道明中學，右側即顯示一百九十人次報名、轉換率與四十八小時認養方案；"},
            {"shot": 3, "text": "下方雙地理交叉表更精準區分臺南專校百分之三十二返鄉回流與苗栗仁德真實跨區南下生源。"},
        ],
    },
    {
        "id": "04_m2_funnel",
        "short_btn": "M2 漏斗・桑基與早鳥",
        "chapter": "步驟三｜M2 四技五階漏斗、競校桑基圖與早鳥檢定",
        "cues": [
            {"shot": 0, "text": "切換至模組二「四技五階漏斗」，當頂部選取職業安全衛生系時，上方即展開該系五階轉換斷點與擴額建議。"},
            {"shot": 1, "text": "將滑鼠移至左下方競校流向桑基圖色帶，可追蹤正備取放棄生流向長庚四百二十四人次、弘光與嘉藥分布；"},
            {"shot": 2, "text": "右下方早鳥教師推薦勝算比達三點四七倍，按住覆蓋率與回測校正滑桿向右拖曳至百分之七十，"},
            {"shot": 3, "text": "即可即時試算一一六學年預估註冊人數，並對照下方聯登第四志願後高棄保分界啟動七十二小時關懷。"},
        ],
    },
    {
        "id": "05_m3_retention",
        "short_btn": "M3 穩定度與智慧預警",
        "chapter": "步驟四｜M3 雙軌就學穩定度、四象限與三階段預警",
        "cues": [
            {"shot": 0, "text": "進入模組三「就學穩定度與智慧預警」，左圖呈現 S1 至 S8 跨學期留存曲線，定位大一休學轉大二退學攔截點；"},
            {"shot": 1, "text": "右上按鈕可一鍵切換教育部學十六表升大二穩定率口徑，一一四世代已達百分之九十三點一四創新高。"},
            {"shot": 2, "text": "右圖生源學校四象限散佈圖，協助區分右上體驗營標竿學校與右下需家族共讀支持之高流失學校；"},
            {"shot": 3, "text": "下方單科紅燈預警表揭露百分之六十四不及格未獲期中預警缺口，串聯第四週缺曠紅燈與第八週同儕課輔。"},
        ],
    },
    {
        "id": "06_m4_simulator",
        "short_btn": "M4 名額模擬與國考就業",
        "chapter": "步驟五｜M4 名額流用模擬器與畢業國考薪資實證",
        "cues": [
            {"shot": 0, "text": "在模組四「名額流用動態模擬器」，可自由拖曳上方四組滑桿，模擬移撥普高申請與重啟一加四國際專修部名額；"},
            {"shot": 1, "text": "拖曳後下方四張燈號卡即時算出普高申請註冊人數、準時畢業淨增人數、退學減少與百分之三十動態招生基金。"},
            {"shot": 2, "text": "左下優勢選才四象限圖可依學制篩選，自動將連續兩年退學逾百分之三十之管道標示紅燈控管；"},
            {"shot": 3, "text": "右下已實質串聯雲端畢業一三五年就業調查與國考報告，呈現護理師考照率百分之八十三點一八與滿三年薪資實證。"},
        ],
    },
    {
        "id": "07_m5_regulation",
        "short_btn": "M5 官網×雲端法規與KPI",
        "chapter": "步驟六｜M5 雙來源法規查驗與表 2-10 最新校發 KPI",
        "cues": [
            {"shot": 0, "text": "切換至模組五「法規修訂與校發 KPI 看板」，頂部面板完整揭露雲端硬碟最新定稿計畫與輔英官網雙重查驗紀錄。"},
            {"shot": 1, "text": "八張 KPI 卡片全面引用雲端校發定稿表二之十最新數據，如一一五就學穩定率百分之九十點七二與私校規模 PR 七十五以上，底部皆附雲端出處。"},
            {"shot": 2, "text": "下方總表同時列出雲端報告引用日與官網最新核定文號，可下拉篩選四項橘底優先未修法規，或七項一一四至一一五官網已修法規；"},
            {"shot": 3, "text": "直接勾選表格左側「模擬通過」核取方塊，上方 KPI 六之一法規修訂率立即由百分之五十八點三三跳升至百分之一百綠燈！"},
        ],
    },
    {
        "id": "08_m6_import",
        "short_btn": "M6 專責報告匯入口",
        "chapter": "步驟七｜M6 年度 IR 專責報告匯入口與診斷發現母庫",
        "cues": [
            {"shot": 0, "text": "進入模組六上方「年度 IR 專責招生報告匯入口」，右側已歸檔歷年八份完成之生源、穩定度、深耕與國考就業專責報告。"},
            {"shot": 1, "text": "每年完成新報告時，可直接拖放 Word docx、CSV、JSON 或貼上結論段落，點擊「載入一一六學年報告範例」即可預覽結構化發現；"},
            {"shot": 2, "text": "勾選「入庫同時自動派發為單系診斷單」並點擊確認寫入，系統即於瀏覽器本機完成建檔，原始報告絕不外流；"},
            {"shot": 3, "text": "寫入後下方「診斷發現資料庫」立即同步擴充，支援依來源報告篩選或勾選多筆批次轉立單系診斷單。"},
        ],
    },
    {
        "id": "09_m6_tickets",
        "short_btn": "M6 診斷單溯源與派工",
        "chapter": "步驟八｜M6 單系診斷單雙向溯源、全學年派工與匯出列印",
        "cues": [
            {"shot": 0, "text": "在「單系 IR 診斷單號追蹤制」，每張診斷單皆附帶藍色來源報告溯源膠囊，點擊即可反查原始報告數據依據；"},
            {"shot": 1, "text": "亦可由下拉選單直接選取資料庫診斷條目，自動帶入院系、量化證據與對策，一鍵立案追蹤執行狀態。"},
            {"shot": 2, "text": "頁面下方整合四月、六月、八月、九月與十月全學年派工時間軸，以及雜湊去識別化之暑期導師數位交接單；"},
            {"shot": 3, "text": "完成檢視後，點擊匯出資料庫 JSON、無亂碼 CSV 報表或右上角「列印單系診斷單」，即可攜回院系會議簽認管考。"},
        ],
    },
    {
        "id": "10_outro",
        "short_btn": "單頁演練與總結",
        "chapter": "結語｜單頁虛擬游標自動演練與全週期校務治理閉環",
        "cues": [
            {"shot": 0, "text": "此外，六大模組上方皆設有「本頁操作三步驟」膠囊與「動態示範」按鈕，隨時點擊即可召喚虛擬游標自動演練。"},
            {"shot": 1, "text": "串聯雲端硬碟最新實證報告、輔英官網最新法規與中長程校發 KPI，"},
            {"shot": 2, "text": "共同打造輔英科技大學「招得進、留得住、學得好、流向好」之智慧校務治理閉環！感謝您的觀看。"},
        ],
    },
]


def get_ffmpeg() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def probe_audio_duration(audio_path: Path) -> float:
    """使用 ffmpeg -i 解析音訊精確秒數"""
    proc = subprocess.run(
        [get_ffmpeg(), "-i", str(audio_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        return 4.0
    h, m_min, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return h * 3600 + m_min * 60 + s


async def generate_tts_all() -> None:
    """逐句合成臺灣繁中神經語音，取得每一句字幕之毫秒級真實音訊長度"""
    import edge_tts

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(3)
    tasks = []

    async def synth_one(s_idx: int, c_idx: int, sid: str, text: str) -> Tuple[int, int, Path, float]:
        mp3_path = CACHE_DIR / f"{sid}_c{c_idx:02d}.mp3"
        async with sem:
            for attempt in range(3):
                try:
                    comm = edge_tts.Communicate(text=text, voice=VOICE_NAME, rate="+5%")
                    await comm.save(str(mp3_path))
                    break
                except Exception as exc:
                    if attempt == 2:
                        raise exc
                    await asyncio.sleep(1.0)
        dur = probe_audio_duration(mp3_path)
        print(f"  [TTS] {mp3_path.name}: {dur:.2f}s | {text[:26]}...")
        return (s_idx, c_idx, mp3_path, round(dur, 3))

    for s_idx, scene in enumerate(SCENES):
        sid = scene["id"]
        for c_idx, cue in enumerate(scene["cues"]):
            tasks.append(synth_one(s_idx, c_idx, sid, cue["text"]))

    results = await asyncio.gather(*tasks)
    results.sort(key=lambda x: (x[0], x[1]))

    meta_scenes: List[Dict[str, Any]] = []
    for s_idx, scene in enumerate(SCENES):
        scene_cues = [r for r in results if r[0] == s_idx]
        meta_scenes.append({
            "id": scene["id"],
            "short_btn": scene["short_btn"],
            "chapter": scene["chapter"],
            "cues": [
                {
                    "cue_idx": c_idx,
                    "shot": scene["cues"][c_idx]["shot"],
                    "text": scene["cues"][c_idx]["text"],
                    "audio": str(mp3_path),
                    "speak_dur": dur,
                    "pad_after": PAUSE_BETWEEN_SCENES if c_idx == len(scene_cues) - 1 else PAUSE_BETWEEN_CUES,
                }
                for _, c_idx, mp3_path, dur in scene_cues
            ],
        })

    (CACHE_DIR / "tts_meta_v24.json").write_text(
        json.dumps(meta_scenes, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[OK] Synthesized {len(results)} cue audio files across {len(SCENES)} chapters.")


def format_srt_time(sec: float) -> str:
    ms = int(round((sec - int(sec)) * 1000))
    if ms >= 1000:
        sec += 1.0
        ms -= 1000
    total_s = int(sec)
    s = total_s % 60
    m = (total_s // 60) % 60
    h = total_s // 3600
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def format_vtt_time(sec: float) -> str:
    return format_srt_time(sec).replace(",", ".")


def format_mmss(sec: float) -> str:
    total_s = int(sec)
    return f"{total_s // 60:02d}:{total_s % 60:02d}"


def build_exact_timeline(meta_scenes: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], float]:
    """依據每句真實 MP3 秒數建立 100% 精準對齊之字幕軌與章節時間軸"""
    flat_cues: List[Dict[str, Any]] = []
    chapters: List[Dict[str, Any]] = []
    cur_t = 0.0

    for s_idx, sc in enumerate(meta_scenes):
        scene_start = round(cur_t, 3)
        for c in sc["cues"]:
            start_s = round(cur_t, 3)
            end_s = round(cur_t + float(c["speak_dur"]), 3)
            pad_after = float(c["pad_after"])
            flat_cues.append({
                "scene_idx": s_idx,
                "scene_id": sc["id"],
                "chapter": sc["chapter"],
                "shot": int(c["shot"]),
                "text": c["text"],
                "audio": c["audio"],
                "start": start_s,
                "end": end_s,
                "win_end": round(end_s + pad_after, 3),
                "pad_after": pad_after,
            })
            cur_t = end_s + pad_after

        chapters.append({
            "scene_idx": s_idx,
            "id": sc["id"],
            "short_btn": sc["short_btn"],
            "chapter": sc["chapter"],
            "start": scene_start,
            "mmss": format_mmss(scene_start),
            "end": round(cur_t, 3),
        })

    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    srt_lines: List[str] = []
    vtt_lines: List[str] = ["WEBVTT", ""]

    for i, c in enumerate(flat_cues, start=1):
        srt_lines.extend([
            str(i),
            f"{format_srt_time(c['start'])} --> {format_srt_time(c['end'])}",
            c["text"],
            "",
        ])
        vtt_lines.extend([
            str(i),
            f"{format_vtt_time(c['start'])} --> {format_vtt_time(c['end'])}",
            c["text"],
            "",
        ])

    (VIDEO_DIR / "operation_guide_zhTW.srt").write_text("\n".join(srt_lines), encoding="utf-8")
    (VIDEO_DIR / "operation_guide_zhTW.vtt").write_text("\n".join(vtt_lines), encoding="utf-8")
    (VIDEO_DIR / "chapter_timestamps.json").write_text(
        json.dumps({"total_duration": round(cur_t, 3), "chapters": chapters}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return flat_cues, chapters, round(cur_t, 3)


def capture_ui_keyframes() -> Dict[str, List[Tuple[Path, Tuple[int, int], Tuple[int, int, int, int] | None]]]:
    """
    使用 Playwright 1920x1080 開啟最新 v2.4 index.html，
    逐一操作十大章節全部 38 個真實互動狀態（含 M5 官網×雲端雙查驗與 M6 專責報告匯入庫）並擷取座標！
    """
    from playwright.sync_api import sync_playwright

    shots_dir = CACHE_DIR / "shots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    file_url = (ROOT_DIR / "index.html").resolve().as_uri()
    result: Dict[str, List[Tuple[Path, Tuple[int, int], Tuple[int, int, int, int] | None]]] = {}

    def grab(page, name: str, selector: str | None = None, scroll_top: bool = False) -> Tuple[Path, Tuple[int, int], Tuple[int, int, int, int] | None]:
        out = shots_dir / f"{name}.png"
        bbox = None
        cursor = (960, 500)
        if scroll_top:
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(120)
        if selector:
            loc = page.locator(selector).first
            try:
                if not scroll_top:
                    loc.scroll_into_view_if_needed(timeout=2000)
                    page.wait_for_timeout(160)
                b = loc.bounding_box()
                if b:
                    bx, by, bw, bh = int(b["x"]), int(b["y"]), int(b["width"]), int(b["height"])
                    bbox = (bx, by, bw, bh)
                    cursor = (
                        min(1870, max(50, bx + min(bw // 2, 240))),
                        min(960, max(45, by + min(bh // 2, 95))),
                    )
            except Exception:
                pass
        page.screenshot(path=str(out), full_page=False)
        return (out, cursor, bbox)

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)
        except Exception:
            browser = p.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        page = context.new_page()
        page.goto(file_url, wait_until="domcontentloaded")
        page.wait_for_timeout(700)

        # 切換內建戰略同心圓雷達確保離線環境下圖台 100% 飽滿清晰
        page.click('[data-map-mode="radar_svg"]')
        page.wait_for_timeout(200)

        # 01_intro (shots 0, 1, 2)
        s01_0 = grab(page, "s01_0", ".header-top-row", scroll_top=True)
        page.click("#btn-open-guide")
        page.wait_for_timeout(300)
        s01_1 = grab(page, "s01_1", ".guide-modal-dialog")
        page.click("#btn-close-guide")
        page.wait_for_timeout(200)
        page.click("#btn-start-tour")
        page.wait_for_timeout(320)
        s01_2 = grab(page, "s01_2", "#tour-popover")
        page.click("#btn-tour-close")
        page.wait_for_timeout(200)
        result["01_intro"] = [s01_0, s01_1, s01_2]

        # 02_drilldown (shots 0, 1, 2, 3)
        s02_0 = grab(page, "s02_0", "#drilldown-bar", scroll_top=True)
        page.select_option("#sel-college", "COL_MHS")
        page.wait_for_timeout(180)
        page.select_option("#sel-dept", "HN")
        page.wait_for_timeout(220)
        s02_1 = grab(page, "s02_1", "#sel-dept", scroll_top=True)
        s02_2 = grab(page, "s02_2", "#context-banner", scroll_top=True)
        page.select_option("#sel-program", "日四技")
        page.wait_for_timeout(200)
        s02_3 = grab(page, "s02_3", "#sel-program", scroll_top=True)
        page.select_option("#sel-college", "ALL")
        page.select_option("#sel-program", "ALL_STRATIFIED")
        page.wait_for_timeout(180)
        result["02_drilldown"] = [s02_0, s02_1, s02_2, s02_3]

        # 03_m1_gis (shots 0, 1, 2, 3)
        page.click('[data-tab="tab-source"]')
        page.wait_for_timeout(200)
        s03_0 = grab(page, "s03_0", "#chart-regional-funnel", scroll_top=True)
        s03_1 = grab(page, "s03_1", "#gis-card")
        page.select_option("#sel-gis-segment", "高報名低轉換潛力校")
        page.wait_for_timeout(220)
        dm_row = page.locator('[data-row-school="SCH-DM"]')
        if dm_row.count() > 0:
            dm_row.click()
            page.wait_for_timeout(220)
        s03_2 = grab(page, "s03_2", "#gis-school-detail")
        s03_3 = grab(page, "s03_3", "#tbody-dual-geo")
        result["03_m1_gis"] = [s03_0, s03_1, s03_2, s03_3]

        # 04_m2_funnel (shots 0, 1, 2, 3)
        page.click('[data-tab="tab-funnel"]')
        page.select_option("#sel-college", "COL_ELS")
        page.wait_for_timeout(150)
        page.select_option("#sel-dept", "OSH")
        page.wait_for_timeout(240)
        s04_0 = grab(page, "s04_0", "#funnel-pipelines-grid", scroll_top=True)
        s04_1 = grab(page, "s04_1", "#sankey-card")
        s04_2 = grab(page, "s04_2", "#eb-card")
        page.eval_on_selector("#slider-eb-cov", "el => { el.value = '70'; el.dispatchEvent(new Event('input', {bubbles:true})); }")
        page.eval_on_selector("#slider-delta-r", "el => { el.value = '4.5'; el.dispatchEvent(new Event('input', {bubbles:true})); }")
        page.wait_for_timeout(220)
        s04_3 = grab(page, "s04_3", "#eb-sim-result")
        page.select_option("#sel-college", "ALL")
        result["04_m2_funnel"] = [s04_0, s04_1, s04_2, s04_3]

        # 05_m3_retention (shots 0, 1, 2, 3)
        page.click('[data-tab="tab-retention"]')
        page.wait_for_timeout(220)
        s05_0 = grab(page, "s05_0", "#s1s8-card", scroll_top=True)
        moe_btn = page.locator('[data-ret-mode="MOE_TABLE16"]')
        if moe_btn.count() > 0:
            moe_btn.click()
            page.wait_for_timeout(220)
        s05_1 = grab(page, "s05_1", "#s1s8-card", scroll_top=True)
        long_btn = page.locator('[data-ret-mode="LONGITUDINAL"]')
        if long_btn.count() > 0:
            long_btn.click()
            page.wait_for_timeout(180)
        s05_2 = grab(page, "s05_2", "#school-quad-card", scroll_top=True)
        s05_3 = grab(page, "s05_3", "#early-warn-card")
        result["05_m3_retention"] = [s05_0, s05_1, s05_2, s05_3]

        # 06_m4_simulator (shots 0, 1, 2, 3)
        page.click('[data-tab="tab-simulator"]')
        page.wait_for_timeout(200)
        page.eval_on_selector("#sim-shift-gen", "el => { el.value = '40'; el.dispatchEvent(new Event('input', {bubbles:true})); }")
        page.wait_for_timeout(150)
        s06_0 = grab(page, "s06_0", "#whatif-card", scroll_top=True)
        page.eval_on_selector("#sim-shift-gen", "el => { el.value = '85'; el.dispatchEvent(new Event('input', {bubbles:true})); }")
        page.eval_on_selector("#sim-shift-intl", "el => { el.value = '45'; el.dispatchEvent(new Event('input', {bubbles:true})); }")
        page.wait_for_timeout(220)
        s06_1 = grab(page, "s06_1", "#whatif-results", scroll_top=True)
        page.select_option("#sel-channel-prog", "日四技")
        page.wait_for_timeout(220)
        s06_2 = grab(page, "s06_2", "#channel-quad-card")
        page.select_option("#sel-channel-prog", "ALL")
        page.wait_for_timeout(180)
        s06_3 = grab(page, "s06_3", "#tbody-alumni-135")
        result["06_m4_simulator"] = [s06_0, s06_1, s06_2, s06_3]

        # 07_m5_regulation (shots 0, 1, 2, 3) — 展示最新雙來源查驗面板、表2-10 KPI 與勾選衝上 100%！
        page.click('[data-tab="tab-regulation"]')
        page.wait_for_timeout(220)
        s07_0 = grab(page, "s07_0", "#provenance-audit-card", scroll_top=True)
        s07_1 = grab(page, "s07_1", "#kpi-cards-115-117")
        page.select_option("#sel-reg-issue", "OVERDUE_ORANGE")
        page.wait_for_timeout(200)
        s07_2 = grab(page, "s07_2", "#reg-table-card")
        page.select_option("#sel-reg-issue", "ALL")
        page.wait_for_timeout(150)
        for rid in ("REG-01", "REG-02", "REG-03", "REG-07", "REG-12"):
            chk = page.locator(f'[data-reg-check="{rid}"]')
            if chk.count() > 0:
                chk.check()
        page.wait_for_timeout(240)
        s07_3 = grab(page, "s07_3", "#kpi-cards-115-117", scroll_top=True)
        result["07_m5_regulation"] = [s07_0, s07_1, s07_2, s07_3]

        # 08_m6_import (shots 0, 1, 2, 3) — 展示年度 IR 專責報告匯入口與診斷發現母庫！
        page.click('[data-tab="tab-workflow"]')
        page.wait_for_timeout(220)
        s08_0 = grab(page, "s08_0", "#report-import-hub", scroll_top=True)
        page.click("#btn-load-116-sample")
        page.wait_for_timeout(280)
        s08_1 = grab(page, "s08_1", "#import-preview-panel")
        s08_2 = grab(page, "s08_2", "#btn-commit-import")
        page.click("#btn-commit-import")
        page.wait_for_timeout(280)
        s08_3 = grab(page, "s08_3", "#findings-db-card")
        result["08_m6_import"] = [s08_0, s08_1, s08_2, s08_3]

        # 09_m6_tickets (shots 0, 1, 2, 3) — 展示單系診斷單溯源、資料庫帶入、時間軸與匯出列印！
        s09_0 = grab(page, "s09_0", "#ticket-card")
        sel_f = page.locator("#sel-ticket-from-finding")
        if sel_f.count() > 0:
            opts = sel_f.locator("option").all()
            if len(opts) > 1:
                val = opts[1].get_attribute("value")
                if val:
                    sel_f.select_option(val)
                    page.wait_for_timeout(220)
        s09_1 = grab(page, "s09_1", "#sel-ticket-from-finding")
        s09_2 = grab(page, "s09_2", "#timeline-card")
        s09_3 = grab(page, "s09_3", "#btn-print-sheet", scroll_top=True)
        result["09_m6_tickets"] = [s09_0, s09_1, s09_2, s09_3]

        # 10_outro (shots 0, 1, 2)
        page.click('[data-tab="tab-regulation"]')
        page.wait_for_timeout(200)
        s10_0 = grab(page, "s10_0", '[data-demo-action="m5"]', scroll_top=True)
        page.click('[data-demo-action="m5"]')
        page.wait_for_timeout(800)
        s10_1 = grab(page, "s10_1", "#live-demo-toast")
        page.click('[data-demo-action="m5"]')  # 停止自動演練
        page.wait_for_timeout(180)
        page.click('[data-tab="tab-source"]')
        page.wait_for_timeout(200)
        s10_2 = grab(page, "s10_2", ".brand-block", scroll_top=True)
        result["10_outro"] = [s10_0, s10_1, s10_2]

        browser.close()

    return result


def load_fonts() -> Dict[str, ImageFont.FreeTypeFont]:
    bold_path = "C:/Windows/Fonts/msjhbd.ttc"
    reg_path = "C:/Windows/Fonts/msjh.ttc"
    if not os.path.exists(bold_path):
        bold_path = reg_path
    return {
        "chapter": ImageFont.truetype(bold_path, 23),
        "sub": ImageFont.truetype(bold_path, 32),
        "sub_small": ImageFont.truetype(bold_path, 27),
    }


def draw_hud_and_subtitle(
    base_img: Image.Image,
    chapter_text: str,
    subtitle_text: str,
    scene_idx: int,
    total_scenes: int,
    global_progress: float,
    cursor_xy: Tuple[int, int],
    highlight_bbox: Tuple[int, int, int, int] | None,
    pulse_phase: float,
    click_flash: float,
    fonts: Dict[str, ImageFont.FreeTypeFont],
) -> Image.Image:
    """繪製動態呼吸聚光框、平滑游標與點擊波紋、右上章節膠囊、自適應字幕盒與總進度條"""
    frame = base_img.convert("RGBA")
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # 1. 目標區塊呼吸聚光燈外框
    if highlight_bbox:
        bx, by, bw, bh = highlight_bbox
        pad = int(6 + 4 * math.sin(pulse_phase * math.pi * 2))
        x1, y1 = max(4, bx - pad), max(4, by - pad)
        x2, y2 = min(WIDTH - 4, bx + bw + pad), min(HEIGHT - 125, by + bh + pad)
        if x2 > x1 + 20 and y2 > y1 + 18:
            draw.rounded_rectangle([x1, y1, x2, y2], radius=12, outline=(14, 165, 233, 230), width=4)
            draw.rounded_rectangle([x1 - 3, y1 - 3, x2 + 3, y2 + 3], radius=14, outline=(45, 212, 191, 115), width=3)

    # 2. 虛擬滑鼠游標 + 抵達目標點擊金色擴散波紋
    cx, cy = cursor_xy
    if click_flash > 0.01:
        flash_r = int(14 + 34 * (1.0 - click_flash))
        alpha = int(210 * click_flash)
        draw.ellipse([cx - flash_r, cy - flash_r, cx + flash_r, cy + flash_r], outline=(251, 191, 36, alpha), width=4)
    ripple_r = int(15 + 10 * (0.5 + 0.5 * math.sin(pulse_phase * math.pi * 2)))
    draw.ellipse([cx - ripple_r, cy - ripple_r, cx + ripple_r, cy + ripple_r], outline=(14, 165, 233, 185), width=3)
    pointer_poly = [
        (cx, cy),
        (cx + 26, cy + 14),
        (cx + 14, cy + 18),
        (cx + 21, cy + 31),
        (cx + 15, cy + 34),
        (cx + 9, cy + 21),
        (cx, cy + 28),
    ]
    draw.polygon(pointer_poly, fill=(14, 165, 233, 248), outline=(255, 255, 255, 255))

    # 3. 右上懸浮章節膠囊標籤
    chap_label = f"完整操作教學 ({scene_idx + 1}/{total_scenes})｜{chapter_text}"
    tb = draw.textbbox((0, 0), chap_label, font=fonts["chapter"])
    pill_w = (tb[2] - tb[0]) + 56
    pill_x1 = WIDTH - pill_w - 24
    pill_y1 = 12
    draw.rounded_rectangle(
        [pill_x1, pill_y1, pill_x1 + pill_w, pill_y1 + 42],
        radius=21,
        fill=(15, 23, 42, 232),
        outline=(56, 189, 248, 215),
        width=2,
    )
    tri_x, tri_y = pill_x1 + 19, pill_y1 + 13
    draw.polygon([(tri_x, tri_y), (tri_x + 13, tri_y + 8), (tri_x, tri_y + 16)], fill=(56, 189, 248, 255))
    draw.text((pill_x1 + 39, pill_y1 + 7), chap_label, font=fonts["chapter"], fill=(248, 250, 252, 255))

    # 4. 底部廣播級高對比字幕盒（過長字句自動切換 27px 字級確保絕不超出邊界）
    if subtitle_text:
        sub_font = fonts["sub"]
        sb = draw.textbbox((0, 0), subtitle_text, font=sub_font)
        sw = sb[2] - sb[0]
        if sw > WIDTH - 140:
            sub_font = fonts["sub_small"]
            sb = draw.textbbox((0, 0), subtitle_text, font=sub_font)
            sw = sb[2] - sb[0]
        sh = sb[3] - sb[1]
        box_w = min(WIDTH - 64, sw + 60)
        box_h = sh + 28
        bx1 = (WIDTH - box_w) // 2
        by1 = HEIGHT - box_h - 22
        draw.rounded_rectangle(
            [bx1, by1, bx1 + box_w, by1 + box_h],
            radius=14,
            fill=(11, 17, 32, 232),
            outline=(56, 189, 248, 175),
            width=2,
        )
        tx = (WIDTH - sw) // 2
        ty = by1 + 10
        draw.text((tx + 2, ty + 2), subtitle_text, font=sub_font, fill=(0, 0, 0, 225))
        draw.text((tx, ty), subtitle_text, font=sub_font, fill=(255, 255, 255, 255))

    # 5. 底部 6px 全片播放進度條
    draw.rectangle([0, HEIGHT - 6, WIDTH, HEIGHT], fill=(15, 23, 42, 195))
    draw.rectangle([0, HEIGHT - 6, int(WIDTH * global_progress), HEIGHT], fill=(14, 165, 233, 255))

    composed = Image.alpha_composite(frame, overlay)
    return composed.convert("RGB")


def render_final_video() -> None:
    meta_path = CACHE_DIR / "tts_meta_v24.json"
    if not meta_path.exists():
        raise RuntimeError("Missing tts_meta_v24.json — run with --step tts first!")

    meta_scenes = json.loads(meta_path.read_text(encoding="utf-8"))
    flat_cues, chapters, total_duration = build_exact_timeline(meta_scenes)
    print(f"[Timeline] Total duration: {total_duration:.2f}s ({format_mmss(total_duration)}) | {len(chapters)} chapters | {len(flat_cues)} cues")

    print("[Playwright] Capturing 1920x1080 live UI keyframes across all 10 chapters...")
    keyframes = capture_ui_keyframes()
    fonts = load_fonts()

    img_cache: Dict[Path, Image.Image] = {}
    for shots in keyframes.values():
        for img_path, _, _ in shots:
            if img_path not in img_cache:
                img_cache[img_path] = Image.open(img_path).convert("RGBA")

    # 串接 38 段逐句真實音訊（每句尾端精準補上對應之 0.18s / 0.50s 自然停頓）
    ffmpeg_exe = get_ffmpeg()
    concat_audio_wav = CACHE_DIR / "full_narration_v24.wav"
    cmd_audio = [ffmpeg_exe, "-y"]
    filter_parts = []
    for idx, c in enumerate(flat_cues):
        cmd_audio.extend(["-i", c["audio"]])
        filter_parts.append(f"[{idx}:a]apad=pad_dur={c['pad_after']:.2f}[a{idx}]")
    joined_labels = "".join(f"[a{i}]" for i in range(len(flat_cues)))
    filter_complex = ";".join(filter_parts) + f";{joined_labels}concat=n={len(flat_cues)}:v=0:a=1[outa]"
    cmd_audio.extend(["-filter_complex", filter_complex, "-map", "[outa]", "-ar", "24000", "-ac", "1", str(concat_audio_wav)])
    subprocess.run(cmd_audio, check=True, capture_output=True)
    print(f"[Audio] Combined exact narration track: {concat_audio_wav.name}")

    out_mp4 = VIDEO_DIR / "輔英全週期招生保學決策導航系統_完整操作教學.mp4"
    total_frames = int(math.ceil(total_duration * FPS))

    cmd_video = [
        ffmpeg_exe,
        "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{WIDTH}x{HEIGHT}",
        "-pix_fmt", "rgb24",
        "-r", str(FPS),
        "-i", "-",
        "-i", str(concat_audio_wav),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "fast",
        "-crf", "21",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ]

    print(f"[Encode] Rendering {total_frames} frames @ {FPS}fps -> {out_mp4.name} ...")
    proc = subprocess.Popen(cmd_video, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    cue_ptr = 0
    prev_xy = (960, 500)
    last_shot_key = ("", -1)
    shot_enter_t = 0.0

    for f_no in range(total_frames):
        t = f_no / FPS
        while cue_ptr < len(flat_cues) - 1 and t >= flat_cues[cue_ptr]["win_end"]:
            cue_ptr += 1

        cur_cue = flat_cues[cue_ptr]
        sid = cur_cue["scene_id"]
        shots = keyframes[sid]
        shot_idx = min(len(shots) - 1, max(0, cur_cue["shot"]))
        img_path, target_xy, bbox = shots[shot_idx]

        shot_key = (sid, shot_idx)
        if shot_key != last_shot_key:
            # 切換至新畫面動作時，記錄前一個游標位置並啟動平滑滑動與點擊閃光
            if last_shot_key[0]:
                prev_shots = keyframes[last_shot_key[0]]
                prev_xy = prev_shots[min(len(prev_shots) - 1, last_shot_key[1])][1]
            shot_enter_t = t
            last_shot_key = shot_key

        elapsed_in_shot = max(0.0, t - shot_enter_t)
        glide_dur = 0.65
        interp = min(1.0, elapsed_in_shot / glide_dur)
        eased = 1.0 - (1.0 - interp) ** 3
        cx = int(prev_xy[0] + (target_xy[0] - prev_xy[0]) * eased)
        cy = int(prev_xy[1] + (target_xy[1] - prev_xy[1]) * eased)

        # 游標抵達瞬間觸發 0.45 秒點擊金色光圈
        click_flash = 0.0
        if glide_dur <= elapsed_in_shot <= glide_dur + 0.45:
            click_flash = 1.0 - (elapsed_in_shot - glide_dur) / 0.45

        active_sub = cur_cue["text"] if cur_cue["start"] <= t <= cur_cue["end"] + 0.12 else ""

        rgb_frame = draw_hud_and_subtitle(
            base_img=img_cache[img_path],
            chapter_text=cur_cue["chapter"],
            subtitle_text=active_sub,
            scene_idx=cur_cue["scene_idx"],
            total_scenes=len(SCENES),
            global_progress=t / max(0.1, total_duration),
            cursor_xy=(cx, cy),
            highlight_bbox=bbox,
            pulse_phase=t * 0.9,
            click_flash=click_flash,
            fonts=fonts,
        )
        proc.stdin.write(rgb_frame.tobytes())
        if f_no % (FPS * 20) == 0:
            print(f"  -> Progress: {t:.1f}s / {total_duration:.1f}s ({int(t / total_duration * 100)}%)")

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg exited with code {ret}")

    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"[DONE] Video saved: {out_mp4} ({size_mb:.2f} MB)")
    for ch in chapters:
        print(f"  Chapter {ch['scene_idx']+1:02d} [{ch['mmss']} / {ch['start']:.1f}s] {ch['short_btn']}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", choices=["tts", "render", "all"], default="all")
    args = parser.parse_args()

    if args.step in ("tts", "all"):
        asyncio.run(generate_tts_all())
    if args.step in ("render", "all"):
        render_final_video()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
