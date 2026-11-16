// ==========================================================================
// Fooyin IR Navigator — High-Precision Interactive SVG Chart Engine
// 支援四象限散佈圖、競校流向桑基圖(Sankey)、五階漏斗圖、S1-S8留存曲線與離線GIS雷達圖
// ==========================================================================

window.FooyinCharts = (function () {
  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // 1. 111-115 全校報部新生消長柱狀折線圖
  function renderCohortTrendSVG(cohorts) {
    const w = 560, h = 230, padL = 52, padR = 24, padT = 28, padB = 40;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;
    const maxVal = 2800;
    const stepX = plotW / cohorts.length;

    let bars = "";
    let polyPoints = [];
    cohorts.forEach((c, idx) => {
      const cx = padL + stepX * idx + stepX / 2;
      const barW = 44;
      const barH = (c.enrolled / maxVal) * plotH;
      const y = padT + plotH - barH;
      const fill = idx === cohorts.length - 1 ? "#0284c7" : "#0f4c81";
      polyPoints.push(`${cx},${y}`);
      const diffLabel = c.yoy_diff === 0 ? "基準年" : (c.yoy_diff > 0 ? `+${c.yoy_diff}` : `${c.yoy_diff}`);
      const tipText = `${c.year}學年度報部新生：${c.enrolled.toLocaleString()} 人（較前一年 ${diffLabel}）`;
      bars += `
        <rect x="${cx - barW / 2}" y="${y}" width="${barW}" height="${barH}" rx="6" fill="${fill}" opacity="0.88" data-tip="${esc(tipText)}">
          <title>${esc(tipText)}</title>
        </rect>
        <text x="${cx}" y="${y - 7}" text-anchor="middle" font-size="12" font-weight="700" fill="currentColor">${c.enrolled.toLocaleString()}</text>
        <text x="${cx}" y="${padT + plotH + 18}" text-anchor="middle" font-size="12" font-weight="600" fill="currentColor">${esc(c.year)}學年</text>
        <text x="${cx}" y="${padT + plotH + 33}" text-anchor="middle" font-size="10.5" fill="#64748b">${esc(diffLabel)}</text>
      `;
    });

    return `
      <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="111至115學年度全校新生趨勢圖">
        <line x1="${padL}" y1="${padT + plotH}" x2="${w - padR}" y2="${padT + plotH}" stroke="#94a3b8" stroke-width="1"/>
        <line x1="${padL}" y1="${padT + plotH * 0.28}" x2="${w - padR}" y2="${padT + plotH * 0.28}" stroke="#cbd5e1" stroke-dasharray="4 4"/>
        ${bars}
        <polyline fill="none" stroke="#0d9488" stroke-width="2.5" points="${polyPoints.join(" ")}"/>
      </svg>
    `;
  }

  // 2. 分區報名占比 vs 報名→就讀轉換率雙軌橫條圖
  function renderRegionalFunnelSVG(regions) {
    const rowH = 38;
    const w = 600, padT = 26, padB = 14, labelW = 135;
    const h = padT + regions.length * rowH + padB;

    let rows = "";
    regions.forEach((r, i) => {
      const y = padT + i * rowH;
      const appW = (r.app_share_pct / 45.0) * 185;
      const convW = (r.conversion_pct / 26.0) * 185;
      const convColor = r.conversion_pct >= 20 ? "#15803d" : (r.conversion_pct < 10 ? "#c2410c" : "#0284c7");

      const appTip = `${r.region} 四技報名：${r.applications.toLocaleString()} 人次（占全校 ${r.app_share_pct}%）｜${r.insight}`;
      const convTip = `${r.region} 報名→就讀轉換率：${r.conversion_pct}%（實際就讀 ${r.enrolled} 人）｜${r.insight}`;
      rows += `
        <text x="6" y="${y + 18}" font-size="12" font-weight="700" fill="currentColor">${esc(r.region)}</text>
        <rect x="${labelW}" y="${y + 6}" width="${appW}" height="14" rx="4" fill="#64748b" opacity="0.72" data-tip="${esc(appTip)}">
          <title>${esc(appTip)}</title>
        </rect>
        <text x="${labelW + appW + 5}" y="${y + 17}" font-size="11" fill="currentColor">${r.applications.toLocaleString()} (${r.app_share_pct}%)</text>

        <rect x="375" y="${y + 6}" width="${convW}" height="14" rx="4" fill="${convColor}" data-tip="${esc(convTip)}">
          <title>${esc(convTip)}</title>
        </rect>
        <text x="${375 + convW + 5}" y="${y + 17}" font-size="11.5" font-weight="700" fill="${convColor}">${r.conversion_pct}% (${r.enrolled}人)</text>
      `;
    });

    return `
      <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="六大分區報名與轉換率對照">
        <text x="${labelW}" y="16" font-size="11.5" font-weight="700" fill="#64748b">四技報名人次（占比）</text>
        <text x="375" y="16" font-size="11.5" font-weight="700" fill="#0f4c81">報名→就讀轉換率（就讀人數）</text>
        ${rows}
      </svg>
    `;
  }

  // 3. 競校流向桑基圖 (Sankey Diagram — 對應模組二：長庚424、弘光58、嘉藥45等)
  function renderCompetitorSankeySVG(sankeyData) {
    const w = 680, h = 320;
    const flows = sankeyData.flows;
    const sources = {};
    const targets = {};

    flows.forEach(f => {
      sources[f.source_group] = (sources[f.source_group] || 0) + f.count;
      targets[f.target] = (targets[f.target] || 0) + f.count;
    });

    const total = Object.values(sources).reduce((a, b) => a + b, 0);
    const usableH = 245;
    const srcX = 22, srcW = 18, tgtX = 450, tgtW = 18;

    const srcColors = {
      "護理與助產學群流失": "#0f4c81",
      "醫健(物治/保營/醫技)流失": "#0d9488",
      "環生與人管學群流失": "#d97706"
    };

    const tgtColors = {
      "長庚科技大學(林口/嘉義)": "#dc2626",
      "弘光科技大學": "#ea580c",
      "嘉南藥理大學": "#d97706",
      "中臺科技大學": "#0284c7",
      "中華醫事科技大學": "#4f46e5",
      "美和科技大學": "#7c3aed",
      "國立科大及其他校院": "#475569"
    };

    let curY = 26;
    const srcLayout = {};
    Object.entries(sources).forEach(([name, val]) => {
      const bh = Math.max(24, (val / total) * usableH);
      srcLayout[name] = { y: curY, h: bh, offset: 0, val };
      curY += bh + 18;
    });

    let curTY = 18;
    const tgtLayout = {};
    Object.entries(targets).forEach(([name, val]) => {
      const bh = Math.max(14, (val / total) * usableH);
      tgtLayout[name] = { y: curTY, h: bh, offset: 0, val };
      curTY += bh + 10;
    });

    let paths = "";
    flows.forEach((f, fIdx) => {
      const s = srcLayout[f.source_group];
      const t = tgtLayout[f.target];
      const strokeW = Math.max(3, (f.count / total) * usableH);
      const y1 = s.y + s.offset + strokeW / 2;
      const y2 = t.y + t.offset + strokeW / 2;
      s.offset += strokeW;
      t.offset += strokeW;
      const c = tgtColors[f.target] || "#64748b";
      const midX = (srcX + srcW + tgtX) / 2;
      const tip = `${f.source_group} → ${f.target}：${f.count} 人次（${f.highlight}）`;
      paths += `
        <path d="M ${srcX + srcW} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${tgtX} ${y2}"
              fill="none" stroke="${c}" stroke-width="${strokeW}" stroke-opacity="0.36"
              data-tip="${esc(tip)}" data-sankey-idx="${fIdx}">
          <title>${esc(tip)}</title>
        </path>
      `;
    });

    let nodes = "";
    Object.entries(srcLayout).forEach(([name, b]) => {
      const c = srcColors[name] || "#0f4c81";
      nodes += `
        <rect x="${srcX}" y="${b.y}" width="${srcW}" height="${b.h}" rx="4" fill="${c}"/>
        <text x="${srcX + srcW + 8}" y="${b.y + b.h / 2 + 4}" font-size="12" font-weight="700" fill="currentColor">${esc(name)} (${b.val})</text>
      `;
    });

    Object.entries(tgtLayout).forEach(([name, b]) => {
      const c = tgtColors[name] || "#475569";
      nodes += `
        <rect x="${tgtX}" y="${b.y}" width="${tgtW}" height="${b.h}" rx="4" fill="${c}"/>
        <text x="${tgtX + tgtW + 8}" y="${b.y + b.h / 2 + 4}" font-size="12" font-weight="700" fill="currentColor">${esc(name)}：${b.val} 人次</text>
      `;
    });

    return `
      <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="正備取放棄與競校流向桑基圖">
        ${paths}
        ${nodes}
      </svg>
    `;
  }

  // 4. S1-S8 跨學期縱貫留存曲線圖
  function renderRetentionCurveSVG(curveData) {
    const w = 640, h = 265, padL = 48, padR = 28, padT = 26, padB = 42;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;
    const minY = 65, maxY = 100;

    const toX = i => padL + (i / (curveData.length - 1)) * plotW;
    const toY = val => padT + plotH - ((val - minY) / (maxY - minY)) * plotH;

    const series = [
      { key: "day_2yr_pct", label: "日二技 (S4後畢業歸正向留存)", color: "#15803d" },
      { key: "day_5yr_pct", label: "日五專 (S7-S8專四實習期需關懷)", color: "#0284c7" },
      { key: "all_school_pct", label: "111世代全校平均 (S1→S3前陡後緩)", color: "#0f4c81" },
      { key: "day_4yr_pct", label: "日四技 (大一保學優先改善)", color: "#dc2626" },
    ];

    let grid = "";
    [70, 80, 90, 100].forEach(val => {
      const y = toY(val);
      grid += `
        <line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="#cbd5e1" stroke-dasharray="3 3"/>
        <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="#64748b">${val}%</text>
      `;
    });

    let xLabels = "";
    curveData.forEach((d, i) => {
      const x = toX(i);
      xLabels += `<text x="${x}" y="${padT + plotH + 20}" text-anchor="middle" font-size="11" font-weight="600" fill="currentColor">${esc(d.sem.split(" ")[0])}</text>`;
    });

    let lines = "";
    series.forEach((s, sIdx) => {
      const pts = curveData.map((d, i) => `${toX(i)},${toY(d[s.key])}`).join(" ");
      lines += `<polyline fill="none" stroke="${s.color}" stroke-width="2.6" points="${pts}"/>`;
      curveData.forEach((d, i) => {
        const tip = `${s.label}｜${d.sem}：留存率 ${d[s.key]}%`;
        lines += `
          <circle cx="${toX(i)}" cy="${toY(d[s.key])}" r="5.5" fill="${s.color}" stroke="#ffffff" stroke-width="1.5"
                  data-tip="${esc(tip)}" data-ret-node="${esc(s.key)}-${i}">
            <title>${esc(tip)}</title>
          </circle>
        `;
      });
      const lx = padL + (sIdx % 2) * 290;
      const ly = 12 + Math.floor(sIdx / 2) * 14;
      lines += `
        <circle cx="${lx}" cy="${ly - 3}" r="4" fill="${s.color}"/>
        <text x="${lx + 8}" y="${ly}" font-size="11" font-weight="600" fill="currentColor">${esc(s.label)}</text>
      `;
    });

    // 標示 S1->S3 關鍵流失區間
    const s1x = toX(0), s3x = toX(2);
    return `
      <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="S1至S8跨學期縱貫留存率曲線">
        <rect x="${s1x}" y="${padT}" width="${s3x - s1x}" height="${plotH}" fill="#fee2e2" opacity="0.32"/>
        <text x="${(s1x + s3x) / 2}" y="${padT + plotH - 8}" text-anchor="middle" font-size="11" font-weight="700" fill="#b91c1c">S1休學→S3退學黃金攔截區 (-10.01pp)</text>
        ${grid}
        ${xLabels}
        ${lines}
      </svg>
    `;
  }

  // 5. 通用互動四象限散佈圖 (移植並升級 -deep-education/FourQuadrantView.jsx)
  function renderFourQuadrantSVG(points, config) {
    const w = 640, h = 340, padL = 56, padR = 26, padT = 28, padB = 44;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;

    const { xMin, xMax, yMin, yMax, xCut, yCut, xLabel, yLabel, qLabels, invertX } = config;
    const mapX = val => {
      const clamped = Math.max(xMin, Math.min(xMax, val));
      const ratio = (clamped - xMin) / (xMax - xMin);
      return invertX ? padL + (1 - ratio) * plotW : padL + ratio * plotW;
    };
    const mapY = val => {
      const clamped = Math.max(yMin, Math.min(yMax, val));
      return padT + plotH - ((clamped - yMin) / (yMax - yMin)) * plotH;
    };

    const cx = mapX(xCut);
    const cy = mapY(yCut);

    let circles = "";
    points.forEach((p, idx) => {
      const px = mapX(p.x);
      const py = mapY(p.y);
      const r = Math.max(6, Math.min(14, Math.sqrt(p.size || 25) * 0.78));
      circles += `
        <g class="quad-point">
          <circle cx="${px}" cy="${py}" r="${r}" fill="${p.color}" fill-opacity="0.86" stroke="#ffffff" stroke-width="1.6"
                  data-tip="${esc(p.tooltip)}" data-quad-idx="${idx}">
            <title>${esc(p.tooltip)}</title>
          </circle>
          <text x="${px}" y="${py - r - 4}" text-anchor="middle" font-size="10.5" font-weight="600" fill="currentColor">${esc(p.shortLabel)}</text>
        </g>
      `;
    });

    return `
      <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(xLabel)}與${esc(yLabel)}四象限圖">
        <rect x="${padL}" y="${padT}" width="${plotW}" height="${plotH}" fill="none" stroke="#94a3b8" stroke-width="1"/>
        <!-- 優勢象限底色 -->
        <rect x="${invertX ? cx : cx}" y="${padT}" width="${padL + plotW - cx}" height="${cy - padT}" fill="#dcfce7" opacity="0.38"/>
        <rect x="${padL}" y="${cy}" width="${cx - padL}" height="${padT + plotH - cy}" fill="#fee2e2" opacity="0.28"/>

        <line x1="${cx}" y1="${padT}" x2="${cx}" y2="${padT + plotH}" stroke="#0f4c81" stroke-width="1.6" stroke-dasharray="5 4"/>
        <line x1="${padL}" y1="${cy}" x2="${padL + plotW}" y2="${cy}" stroke="#0f4c81" stroke-width="1.6" stroke-dasharray="5 4"/>

        <text x="${padL + plotW - 8}" y="${padT + 16}" text-anchor="end" font-size="11" font-weight="700" fill="#15803d">${esc(qLabels.topRight)}</text>
        <text x="${padL + 8}" y="${padT + 16}" font-size="11" font-weight="700" fill="#0284c7">${esc(qLabels.topLeft)}</text>
        <text x="${padL + plotW - 8}" y="${padT + plotH - 8}" text-anchor="end" font-size="11" font-weight="700" fill="#b45309">${esc(qLabels.bottomRight)}</text>
        <text x="${padL + 8}" y="${padT + plotH - 8}" font-size="11" font-weight="700" fill="#b91c1c">${esc(qLabels.bottomLeft)}</text>

        <text x="${padL + plotW / 2}" y="${h - 10}" text-anchor="middle" font-size="12" font-weight="700" fill="currentColor">${esc(xLabel)}（切點：${xCut}）</text>
        <text x="16" y="${padT + plotH / 2}" text-anchor="middle" font-size="12" font-weight="700" fill="currentColor" transform="rotate(-90 16 ${padT + plotH / 2})">${esc(yLabel)}（切點：${yCut}%）</text>

        ${circles}
      </svg>
    `;
  }

  // 6. 內建高精細 Haversine 四重同心圓戰略雷達圖（支援一鍵切換或無外網自動啟用，100% 零破圖）
  function renderOfflineGisRadarSVG(schools, center, selectedId) {
    const w = 680, h = 470, cx = 335, cy = 265;
    const rings = [
      { r: 52, label: "0–5 km 大寮核心圈", stroke: "#0d9488" },
      { r: 98, label: "5–10 km 鳳山・小港・林園圈", stroke: "#0284c7" },
      { r: 156, label: "10–50 km 高屏南都會圈", stroke: "#0f4c81" },
      { r: 212, label: "50–100+ km 中彰投雲嘉・澎湖・花東圈", stroke: "#64748b" }
    ];

    let ringSvg = rings.map(rg => `
      <circle cx="${cx}" cy="${cy}" r="${rg.r}" fill="none" stroke="${rg.stroke}" stroke-width="1.3" stroke-dasharray="5 4" opacity="0.72"/>
      <text x="${cx + 6}" y="${cy - rg.r + 13}" font-size="10.5" font-weight="700" fill="${rg.stroke}">${rg.label}</text>
    `).join("");

    let selectedOverlay = "";
    let dots = schools.map(s => {
      if (s.id === "SCH-FY5") return "";
      const dLat = s.lat - center.lat;
      const dLng = s.lng - center.lng;
      const angle = Math.atan2(-dLat, dLng);
      const distR = s.distance_km <= 5 ? Math.max(18, (s.distance_km / 5) * 52)
        : s.distance_km <= 10 ? 52 + ((s.distance_km - 5) / 5) * 46
        : s.distance_km <= 50 ? 98 + ((s.distance_km - 10) / 40) * 58
        : Math.min(216, 156 + ((s.distance_km - 50) / 190) * 56);
      const px = cx + Math.cos(angle) * distR;
      const py = cy + Math.sin(angle) * distR;
      const color = s.quadrant === "5+2聯盟" || s.quadrant === "校內貫通" ? "#0d9488"
        : s.quadrant === "I" ? "#15803d"
        : s.quadrant === "II" ? "#0284c7"
        : s.quadrant === "III" ? "#dc2626" : "#d97706";
      const r = Math.max(6, Math.min(13, Math.sqrt(s.apps_5yr) * 0.55));
      const isSel = s.id === selectedId;
      const shortName = s.name.replace(/國立|高雄市立|高雄市私立|屏東縣私立|臺南市私立|雲林縣私立|連江縣立|高級中學|高級工業職業學校|高級家事商業職業學校|高級商工職業學校|高級海事水產職業學校|醫護管理專科學校|護理專科學校|職業學校/g, "");

      if (isSel) {
        selectedOverlay = `
          <circle cx="${px}" cy="${py}" r="${r + 7}" fill="none" stroke="#0284c7" stroke-width="2.5" stroke-dasharray="3 2"/>
          <rect x="${Math.min(w - 175, Math.max(8, px - 82))}" y="${Math.max(28, py - r - 30)}" width="164" height="22" rx="5" fill="#0f4c81"/>
          <text x="${Math.min(w - 93, Math.max(90, px))}" y="${Math.max(43, py - r - 15)}" text-anchor="middle" font-size="11" font-weight="700" fill="#ffffff">${esc(shortName)} (${s.distance_km}km)</text>
        `;
      }

      const radarTip = `${s.name}｜距離 ${s.distance_km} km｜報名 ${s.apps_5yr} → 就讀 ${s.enrolled_display}｜留存 ${s.retention_pct}%`;
      return `
        <g data-school-id="${esc(s.id)}" style="cursor:pointer">
          <circle cx="${px}" cy="${py}" r="${r}" fill="${color}" stroke="#ffffff" stroke-width="${isSel ? 2.5 : 1.5}" data-tip="${esc(radarTip)}">
            <title>${esc(radarTip)}</title>
          </circle>
          ${(s.apps_5yr >= 130 || isSel) && !isSel ? `<text x="${px}" y="${py - r - 3}" text-anchor="middle" font-size="10" font-weight="700" fill="currentColor">${esc(shortName)}</text>` : ""}
        </g>
      `;
    }).join("");

    return `
      <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:100%;background:radial-gradient(circle at 50% 56%, var(--bg-surface) 0%, var(--bg-elevated) 100%);border-radius:8px;">
        <!-- 方位十字基準線 -->
        <line x1="${cx}" y1="36" x2="${cx}" y2="${h - 16}" stroke="#cbd5e1" stroke-width="1" stroke-dasharray="3 3"/>
        <line x1="24" y1="${cy}" x2="${w - 24}" y2="${cy}" stroke="#cbd5e1" stroke-width="1" stroke-dasharray="3 3"/>
        <text x="${cx}" y="24" text-anchor="middle" font-size="11.5" font-weight="800" fill="#64748b">▲ 北（臺南・雲嘉・中彰投・苗栗方向）</text>
        <text x="26" y="${cy - 8}" font-size="11" font-weight="700" fill="#64748b">◀ 西（高雄市區・澎湖離島）</text>
        <text x="${w - 26}" y="${cy - 8}" text-anchor="end" font-size="11" font-weight="700" fill="#64748b">東（屏東・潮州・臺東）▶</text>
        <text x="${cx + 85}" y="${h - 14}" font-size="11" font-weight="700" fill="#64748b">▼ 南（林園・東港）</text>

        ${ringSvg}
        ${dots}

        <!-- 輔英科大圓心基準 -->
        <circle cx="${cx}" cy="${cy}" r="9" fill="#0f4c81" stroke="#ffffff" stroke-width="2.5"/>
        <text x="${cx}" y="${cy + 22}" text-anchor="middle" font-size="11.5" font-weight="800" fill="#0f4c81">★ 輔英科大(圓心)</text>
        ${selectedOverlay}
      </svg>
    `;
  }

  return {
    renderCohortTrendSVG,
    renderRegionalFunnelSVG,
    renderCompetitorSankeySVG,
    renderRetentionCurveSVG,
    renderFourQuadrantSVG,
    renderOfflineGisRadarSVG,
  };
})();

