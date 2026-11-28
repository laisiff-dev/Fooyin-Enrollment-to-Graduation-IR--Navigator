// ==========================================================================
// Fooyin Enrollment-to-Graduation IR Navigator — Main Application Controller
// 整合五大核心決策模組、四層鑽取架構、強制學制分層鎖、免金鑰 GIS 與動態模擬器
// ==========================================================================

(function () {
  const DATA = window.FOOYIN_SSOT_DATA;
  if (!DATA) {
    console.error("Missing window.FOOYIN_SSOT_DATA — run python etl/etl_pipeline.py first.");
    return;
  }

  const STORAGE_KEY_DB = "FYIR_REPORT_TICKET_DB_V24";
  const initialReportDb = DATA.ir_report_database || { reports: [], findings: [], sample_116_import: null };

  function loadPersistedDb() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY_DB);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed.reports) && Array.isArray(parsed.findings) && Array.isArray(parsed.tickets)) {
          return parsed;
        }
      }
    } catch (e) {
      console.warn("localStorage unavailable or invalid, falling back to SSOT baseline.", e);
    }
    return {
      reports: JSON.parse(JSON.stringify(initialReportDb.reports || [])),
      findings: JSON.parse(JSON.stringify(initialReportDb.findings || [])),
      tickets: JSON.parse(JSON.stringify(DATA.annual_workflow.diagnostic_tickets || [])),
    };
  }

  const persisted = loadPersistedDb();

  const state = {
    activeTab: "tab-source",
    collegeId: "ALL",
    deptId: "ALL",
    programFilter: "ALL_STRATIFIED",
    gisRing: "ALL",
    gisSegment: "ALL",
    gisMapMode: "nlsc_emap", // nlsc_emap | nlsc_photo | esri_street | radar_svg
    selectedSchoolId: "SCH-DM",
    retentionMode: "LONGITUDINAL", // LONGITUDINAL | MOE_TABLE16
    channelProgFilter: "ALL",
    regIssueFilter: "ALL",
    regSimulatedDone: new Set(),
    reports: persisted.reports,
    findings: persisted.findings,
    tickets: persisted.tickets,
    dbYearFilter: "ALL",
    findingReportFilter: "ALL",
    ticketYearFilter: "ALL",
    selectedFindingIds: new Set(),
    pendingImportBundle: null,
    selectedDbFindingForForm: null,
    leafletMap: null,
    leafletLayerGroup: null,
    leafletBaseLayers: {},
    tourIndex: -1,
  };

  function savePersistedDb() {
    try {
      localStorage.setItem(STORAGE_KEY_DB, JSON.stringify({
        reports: state.reports,
        findings: state.findings,
        tickets: state.tickets,
      }));
    } catch (e) {
      console.warn("Unable to persist DB to localStorage:", e);
    }
  }

  function esc(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // UTF-8 BOM CSV 匯出函式（相容移植並升級 STUDENT-ENROLLED-2-ND）
  function exportCsvWithBom(filename, headers, rows) {
    const csvCell = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const content = "\uFEFF" + [headers.map(csvCell).join(","), ...rows.map(r => r.map(csvCell).join(","))].join("\r\n");
    const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  function findSelectedContext() {
    if (state.collegeId === "ALL") {
      return { level: 1, title: "Tier 1 全校總覽（4 學院・16 系暨學士後護理系）", college: null, dept: null };
    }
    const col = DATA.hierarchy.colleges.find(c => c.college_id === state.collegeId);
    if (!col) return { level: 1, title: "Tier 1 全校總覽", college: null, dept: null };
    if (state.deptId === "ALL") {
      return { level: 2, title: `Tier 2 學院鑽取｜${col.college_name}`, college: col, dept: null };
    }
    const dept = col.departments.find(d => d.dept_id === state.deptId);
    if (!dept) return { level: 2, title: `Tier 2 學院鑽取｜${col.college_name}`, college: col, dept: null };
    return { level: 3, title: `Tier 3 單系深度診斷｜${col.short_name} ＞ ${dept.dept_name}`, college: col, dept };
  }

  // 初始化上方四層鑽取選單與頁籤
  function initGlobalControls() {
    const colSelect = document.getElementById("sel-college");
    const deptSelect = document.getElementById("sel-dept");
    const progSelect = document.getElementById("sel-program");

    DATA.hierarchy.colleges.forEach(c => {
      const opt = document.createElement("option");
      opt.value = c.college_id;
      opt.textContent = `${c.college_name} (${c.share_5yr_pct}%)`;
      colSelect.appendChild(opt);
    });

    function syncDeptDropdown() {
      deptSelect.innerHTML = `<option value="ALL">全部系科（院總覽）</option>`;
      const cols = state.collegeId === "ALL"
        ? DATA.hierarchy.colleges
        : DATA.hierarchy.colleges.filter(c => c.college_id === state.collegeId);
      cols.forEach(c => {
        c.departments.forEach(d => {
          const opt = document.createElement("option");
          opt.value = d.dept_id;
          opt.dataset.college = c.college_id;
          opt.textContent = `${d.dept_name}${d.missing_general_hs_quota ? " [普高申請缺位]" : ""}`;
          deptSelect.appendChild(opt);
        });
      });
      deptSelect.value = state.deptId;
    }

    colSelect.addEventListener("change", () => {
      state.collegeId = colSelect.value;
      state.deptId = "ALL";
      syncDeptDropdown();
      renderContextBanner();
      renderFunnelModule();
      renderWorkflowModule();
    });

    deptSelect.addEventListener("change", () => {
      const selectedOpt = deptSelect.options[deptSelect.selectedIndex];
      if (deptSelect.value !== "ALL" && selectedOpt && selectedOpt.dataset.college) {
        state.collegeId = selectedOpt.dataset.college;
        colSelect.value = state.collegeId;
      }
      state.deptId = deptSelect.value;
      renderContextBanner();
      renderFunnelModule();
      renderWorkflowModule();
    });

    progSelect.addEventListener("change", () => {
      state.programFilter = progSelect.value;
      renderContextBanner();
      renderRetentionModule();
    });

    syncDeptDropdown();

    // 頁籤切換
    document.querySelectorAll(".nav-tab").forEach(btn => {
      btn.addEventListener("click", () => {
        switchTab(btn.dataset.tab);
      });
    });

    // 跑馬燈點擊跳轉
    document.querySelectorAll(".ticker-item").forEach(item => {
      item.addEventListener("click", () => {
        if (item.dataset.targetTab) switchTab(item.dataset.targetTab);
      });
    });

    // 深淺色主題切換
    document.getElementById("btn-theme").addEventListener("click", () => {
      const root = document.documentElement;
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
    });

    // 全庫統計匯出 CSV
    document.getElementById("btn-export-dept-csv").addEventListener("click", () => {
      const headers = [
        "學院", "系科代碼", "系科名稱", "現有學制", "普高申請名額狀態",
        "申請S1一階", "申請S5註冊", "甄選S1一階", "甄選S5註冊", "聯登分發", "聯登註冊",
        "升大二穩定率(%)", "累計退學率(%)", "應屆準時畢業率(%)", "S1期中未預警率(%)"
      ];
      const rows = [];
      DATA.hierarchy.colleges.forEach(c => {
        c.departments.forEach(d => {
          rows.push([
            c.college_name, d.dept_id, d.dept_name, d.programs.join("/"),
            d.missing_general_hs_quota ? "缺位(建議116新闢)" : (d.has_general_hs_app ? "已設名額" : "非四技學制"),
            d.app_s1, d.app_s5, d.sel_s1, d.sel_s5, d.uni_admit, d.uni_reg,
            d.retention_s3_pct, d.dropout_pct, d.ontime_grad_pct, d.s1_unwarned_fail_pct
          ]);
        });
      });
      exportCsvWithBom("輔英科大_4院16系暨學後護_全週期IR指標總表.csv", headers, rows);
    });

    // 列印單系診斷單
    document.getElementById("btn-print-sheet").addEventListener("click", () => {
      window.print();
    });

    // 快速前往「年度 IR 報告匯入口」
    const quickImpBtn = document.getElementById("btn-quick-import");
    if (quickImpBtn) {
      quickImpBtn.addEventListener("click", () => {
        switchTab("tab-workflow");
        const hub = document.getElementById("report-import-hub");
        if (hub) {
          hub.scrollIntoView({ behavior: "smooth", block: "start" });
          hub.classList.add("demo-focus-pulse");
          setTimeout(() => hub.classList.remove("demo-focus-pulse"), 1800);
        }
      });
    }
  }

  function switchTab(tabId) {
    state.activeTab = tabId;
    document.querySelectorAll(".nav-tab").forEach(b => b.classList.toggle("active", b.dataset.tab === tabId));
    document.querySelectorAll(".tab-pane").forEach(p => p.classList.toggle("active", p.id === tabId));
    if (tabId === "tab-source" && state.leafletMap) {
      setTimeout(() => state.leafletMap.invalidateSize(), 120);
    }
  }

  // 渲染上方四層鑽取動態指標橫幅
  function renderContextBanner() {
    const ctx = findSelectedContext();
    const el = document.getElementById("context-banner");

    let metricsHtml = "";
    if (ctx.level === 1) {
      metricsHtml = `
        <div class="mini-stat"><span class="mini-stat-label">111–115 報部新生母體</span><span class="mini-stat-val">11,498 人</span></div>
        <div class="mini-stat"><span class="mini-stat-label">115 新生規模 (5年變化)</span><span class="mini-stat-val">1,908 人 (-23.65%)</span></div>
        <div class="mini-stat"><span class="mini-stat-label">114 世代升大二穩定率</span><span class="mini-stat-val" style="color:var(--status-green)">93.14% (新高)</span></div>
        <div class="mini-stat"><span class="mini-stat-label">四技三管道總轉換率</span><span class="mini-stat-val">17.85% (1,614/9,043)</span></div>
        <div class="mini-stat"><span class="mini-stat-label">報部防呆錯誤率</span><span class="mini-stat-val" style="color:var(--status-green)">0.00% (K≥3遮罩)</span></div>
      `;
    } else if (ctx.level === 2 && ctx.college) {
      const c = ctx.college;
      const depts = c.departments;
      const appS5 = depts.reduce((s, d) => s + d.app_s5, 0);
      const selS5 = depts.reduce((s, d) => s + d.sel_s5, 0);
      const uniReg = depts.reduce((s, d) => s + d.uni_reg, 0);
      metricsHtml = `
        <div class="mini-stat"><span class="mini-stat-label">全校新生占比 (5年)</span><span class="mini-stat-val">${c.share_5yr_pct}%</span></div>
        <div class="mini-stat"><span class="mini-stat-label">111 → 115 新生變化</span><span class="mini-stat-val">${c.y111} → ${c.y115} (${c.change_pct}%)</span></div>
        <div class="mini-stat"><span class="mini-stat-label">學院升二年級穩定率</span><span class="mini-stat-val">${c.sophomore_retention_pct}%</span></div>
        <div class="mini-stat"><span class="mini-stat-label">四技累計註冊 (申/甄/聯)</span><span class="mini-stat-val">${appS5} / ${selS5} / ${uniReg} 人</span></div>
      `;
    } else if (ctx.dept) {
      const d = ctx.dept;
      const appConv = d.app_s1 > 0 ? ((d.app_s5 / d.app_s1) * 100).toFixed(1) + "%" : "未設普高申請";
      const selConv = d.sel_s1 > 0 ? ((d.sel_s5 / d.sel_s1) * 100).toFixed(1) + "%" : "—";
      metricsHtml = `
        <div class="mini-stat"><span class="mini-stat-label">涵蓋學制</span><span class="mini-stat-val">${esc(d.programs.join("・"))}</span></div>
        <div class="mini-stat"><span class="mini-stat-label">申請入學轉換 (S1→S5)</span><span class="mini-stat-val">${appConv}</span></div>
        <div class="mini-stat"><span class="mini-stat-label">甄選轉換率 (S1→S5)</span><span class="mini-stat-val">${selConv}</span></div>
        <div class="mini-stat"><span class="mini-stat-label">升大二穩定 / 準時畢業</span><span class="mini-stat-val">${d.retention_s3_pct}% / ${d.ontime_grad_pct}%</span></div>
        <div class="mini-stat"><span class="mini-stat-label">S1 期中未預警率</span><span class="mini-stat-val" style="color:var(--status-red)">${d.s1_unwarned_fail_pct}%</span></div>
      `;
    }

    el.innerHTML = `
      <div>
        <div class="context-breadcrumb">${esc(ctx.title)}</div>
        <div style="font-size:12px;color:var(--text-muted);margin-top:2px;">
          當前學制分層檢視口徑：<strong>${esc(document.getElementById("sel-program").selectedOptions[0].textContent)}</strong>
          ｜ 資料範圍：111–115 學年度 SSOT 去識別化統計庫
        </div>
      </div>
      <div class="context-metrics">${metricsHtml}</div>
    `;
  }

  // ========================================================================
  // 模組一：全學制生源消長與 8 縣市 GIS 精準投放圖台
  // ========================================================================
  function renderSourceModule() {
    const src = DATA.source_matrix_8counties;
    document.getElementById("chart-cohort-trend").innerHTML = window.FooyinCharts.renderCohortTrendSVG(src.cohorts_111_115);
    document.getElementById("chart-regional-funnel").innerHTML = window.FooyinCharts.renderRegionalFunnelSVG(src.regional_funnel);

    // 9大學制彙整表
    const progTbody = document.getElementById("tbody-programs");
    progTbody.innerHTML = src.programs_summary.map(p => {
      const chgBadge = p.change_pct >= 0
        ? `<span class="badge badge-green">+${p.change_pct}%</span>`
        : (p.change_pct <= -40 ? `<span class="badge badge-red">${p.change_pct}%</span>` : `<span class="badge badge-yellow">${p.change_pct}%</span>`);
      const retBadge = p.retention_pct >= 90
        ? `<span class="badge badge-green">${p.retention_pct}%</span>`
        : (p.retention_pct < 75 ? `<span class="badge badge-red">${p.retention_pct}%</span>` : `<span class="badge badge-blue">${p.retention_pct}%</span>`);
      return `
        <tr>
          <td><strong>${esc(p.program)}</strong></td>
          <td class="num">${p.y111.toLocaleString()}</td>
          <td class="num"><strong>${p.y115.toLocaleString()}</strong></td>
          <td class="num">${p.total_5yr.toLocaleString()} (${p.share_pct}%)</td>
          <td class="num">${chgBadge}</td>
          <td class="num">${retBadge}</td>
          <td><span style="font-size:12px;color:var(--text-secondary)">${esc(p.tag)}</span></td>
        </tr>
      `;
    }).join("");

    // 雙地理欄位分離返鄉回流卡片
    document.getElementById("dual-geo-cards").innerHTML = src.dual_geography_cases.map(c => `
      <div class="card" style="padding:14px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <span class="badge ${c.type === "返鄉回流" ? "badge-green" : (c.type === "真實跨區南下" ? "badge-blue" : "badge-purple")}">${esc(c.type)}</span>
          <span style="font-family:var(--font-mono);font-size:12px;font-weight:700;">高屏/離島原籍占比：${c.kh_pt_household_pct}%</span>
        </div>
        <h4 style="margin:4px 0;font-size:14px;">${esc(c.title)}</h4>
        <div style="font-size:12px;color:var(--text-muted);margin-bottom:6px;">對象：${esc(c.origin_school)}（5年升讀 ${c.school_enrolled} 人，原籍對映 ${c.kh_pt_household} 人）</div>
        <div style="font-size:12.5px;color:var(--text-secondary);">${esc(c.strategy)}</div>
      </div>
    `).join("");

    initGisMapAndControls();
  }

  function getFilteredGisSchools() {
    return DATA.source_matrix_8counties.gis_schools.filter(s => {
      const matchRing = state.gisRing === "ALL" || s.distance_ring === state.gisRing;
      const matchSeg = state.gisSegment === "ALL" || s.segment === state.gisSegment;
      return matchRing && matchSeg;
    });
  }

  function schoolMarkerColor(s) {
    if (s.quadrant === "校內貫通" || s.quadrant === "5+2聯盟") return "#0d9488";
    if (s.quadrant === "I") return "#15803d";
    if (s.quadrant === "II") return "#0284c7";
    if (s.quadrant === "III") return "#dc2626";
    return "#d97706";
  }

  function setGisMapMode(mode) {
    state.gisMapMode = mode;
    document.querySelectorAll(".map-mode-btn").forEach(btn => {
      btn.classList.toggle("active", btn.dataset.mapMode === mode);
    });

    const mapEl = document.getElementById("gis-map");
    const radarEl = document.getElementById("gis-radar-view");

    if (mode === "radar_svg" || !state.leafletMap) {
      mapEl.style.display = "none";
      radarEl.style.display = "block";
      refreshGisMarkersAndList();
      return;
    }

    radarEl.style.display = "none";
    mapEl.style.display = "block";

    Object.entries(state.leafletBaseLayers).forEach(([k, layer]) => {
      if (k === mode) {
        if (!state.leafletMap.hasLayer(layer)) state.leafletMap.addLayer(layer);
      } else if (state.leafletMap.hasLayer(layer)) {
        state.leafletMap.removeLayer(layer);
      }
    });
    setTimeout(() => state.leafletMap.invalidateSize(), 80);
    refreshGisMarkersAndList();
  }

  function initGisMapAndControls() {
    const ringSel = document.getElementById("sel-gis-ring");
    const segSel = document.getElementById("sel-gis-segment");

    ringSel.addEventListener("change", () => {
      state.gisRing = ringSel.value;
      refreshGisMarkersAndList();
    });
    segSel.addEventListener("change", () => {
      state.gisSegment = segSel.value;
      refreshGisMarkersAndList();
    });

    document.querySelectorAll(".map-mode-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        setGisMapMode(btn.dataset.mapMode);
      });
    });

    const center = DATA.hierarchy.center;
    const mapEl = document.getElementById("gis-map");

    if (typeof window.L !== "undefined") {
      // 全面採用支援 file:// 本地直接開啟、無須 Referer、免 API 金鑰、零 403 封鎖之官方與國際圖磚
      const nlscEmap = L.tileLayer("https://wmts.nlsc.gov.tw/wmts/EMAP/default/GoogleMapsCompatible/{z}/{y}/{x}", {
        maxZoom: 18,
        attribution: '&copy; 內政部國土測繪中心 NLSC 臺灣通用電子地圖'
      });
      const nlscPhoto = L.tileLayer("https://wmts.nlsc.gov.tw/wmts/PHOTO2/default/GoogleMapsCompatible/{z}/{y}/{x}", {
        maxZoom: 18,
        attribution: '&copy; 內政部國土測繪中心 NLSC 正射影像圖'
      });
      const esriStreet = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}", {
        maxZoom: 18,
        attribution: '&copy; Esri World Street Map'
      });

      state.leafletBaseLayers = {
        nlsc_emap: nlscEmap,
        nlsc_photo: nlscPhoto,
        esri_street: esriStreet
      };

      // 若處於封閉無外網環境導致圖磚連續失敗，自動無縫切換至內建戰略同心圓雷達圖
      let tileErrorCount = 0;
      const handleTileError = () => {
        tileErrorCount += 1;
        if (tileErrorCount >= 6 && state.gisMapMode !== "radar_svg") {
          setGisMapMode("radar_svg");
        }
      };
      nlscEmap.on("tileerror", handleTileError);
      nlscPhoto.on("tileerror", handleTileError);
      esriStreet.on("tileerror", handleTileError);

      const map = L.map(mapEl, {
        center: [center.lat, center.lng],
        zoom: 10,
        layers: [nlscEmap]
      });

      // 繪製四重 Haversine 同心圓 (5km, 10km, 50km, 100km)
      [
        { r: 5000, label: "5km 在地生活圈", color: "#0d9488" },
        { r: 10000, label: "10km 鳳山小港林園圈", color: "#0284c7" },
        { r: 50000, label: "50km 南高屏核心圈", color: "#0f4c81" },
        { r: 100000, label: "100km 雲嘉澎跨區圈", color: "#64748b" },
      ].forEach(c => {
        L.circle([center.lat, center.lng], {
          radius: c.r,
          color: c.color,
          weight: 1.5,
          dashArray: "5, 5",
          fillOpacity: 0.02
        }).bindTooltip(c.label).addTo(map);
      });

      // 輔英圓心標記
      L.circleMarker([center.lat, center.lng], {
        radius: 9,
        color: "#ffffff",
        weight: 2.5,
        fillColor: "#0f4c81",
        fillOpacity: 1
      }).bindPopup(`<strong>輔英科技大學（圓心基準點）</strong><br/>${esc(center.address)}`).addTo(map);

      state.leafletMap = map;
      state.leafletLayerGroup = L.layerGroup().addTo(map);
    } else {
      state.gisMapMode = "radar_svg";
      document.getElementById("gis-map").style.display = "none";
      document.getElementById("gis-radar-view").style.display = "block";
    }

    refreshGisMarkersAndList();
  }

  function renderRadarSvgView(schools) {
    const radarEl = document.getElementById("gis-radar-view");
    if (!radarEl) return;
    radarEl.innerHTML = window.FooyinCharts.renderOfflineGisRadarSVG(
      schools,
      DATA.hierarchy.center,
      state.selectedSchoolId
    );
    radarEl.querySelectorAll("[data-school-id]").forEach(node => {
      node.addEventListener("click", () => {
        state.selectedSchoolId = node.getAttribute("data-school-id");
        renderRadarSvgView(schools);
        renderSelectedSchoolSidebar(schools);
      });
    });
  }

  function refreshGisMarkersAndList() {
    const schools = getFilteredGisSchools();

    if (state.leafletMap && state.leafletLayerGroup && state.gisMapMode !== "radar_svg") {
      state.leafletLayerGroup.clearLayers();
      schools.forEach(s => {
        if (s.id === "SCH-FY5") return;
        const isSel = s.id === state.selectedSchoolId;
        const radius = Math.max(6, Math.min(16, Math.sqrt(s.apps_5yr) * 0.65)) + (isSel ? 3 : 0);
        const marker = L.circleMarker([s.lat, s.lng], {
          radius,
          color: isSel ? "#0f172a" : "#ffffff",
          weight: isSel ? 3 : 1.8,
          fillColor: schoolMarkerColor(s),
          fillOpacity: 0.9
        });
        marker.bindTooltip(
          `<strong>${esc(s.name)}</strong><br/>距離：${s.distance_km} km (${s.distance_ring})<br/>報名：${s.apps_5yr}｜就讀：${esc(s.enrolled_display)}｜留存：${s.retention_pct}%`
        );
        marker.on("click", () => {
          state.selectedSchoolId = s.id;
          refreshGisMarkersAndList();
        });
        state.leafletLayerGroup.addLayer(marker);
      });
    } else {
      renderRadarSvgView(schools);
    }

    renderSelectedSchoolSidebar(schools);
  }

  function renderSelectedSchoolSidebar(schools) {
    const selected = schools.find(s => s.id === state.selectedSchoolId) || schools[0];
    const detailEl = document.getElementById("gis-school-detail");
    const listEl = document.getElementById("gis-school-tbody");

    if (selected) {
      detailEl.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">
          <div>
            <span class="badge badge-blue">${esc(selected.county)}・${esc(selected.distance_ring)} (${selected.distance_km} km)</span>
            <span class="badge ${selected.k_masked ? "badge-orange" : "badge-green"}">${selected.k_masked ? "K<3 去識別遮罩" : "象限：" + esc(selected.quadrant)}</span>
            <h4 style="margin:8px 0 4px;font-size:15px;">${esc(selected.name)}</h4>
          </div>
        </div>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:8px 0;padding:8px;background:var(--bg-surface);border-radius:6px;border:1px solid var(--border-color);">
          <div><div style="font-size:11px;color:var(--text-muted)">5年報名</div><div style="font-family:var(--font-mono);font-weight:800;font-size:15px;">${selected.apps_5yr}</div></div>
          <div><div style="font-size:11px;color:var(--text-muted)">5年就讀 (轉換)</div><div style="font-family:var(--font-mono);font-weight:800;font-size:15px;">${esc(selected.enrolled_display)} (${esc(selected.conversion_display)})</div></div>
          <div><div style="font-size:11px;color:var(--text-muted)">在校留存率</div><div style="font-family:var(--font-mono);font-weight:800;font-size:15px;color:var(--status-green)">${selected.retention_pct}%</div></div>
        </div>
        <div style="font-size:12.5px;"><strong>戰略分群：</strong>${esc(selected.segment)}（主力學制：${esc(selected.program_focus)}）</div>
        <div style="font-size:12.5px;margin-top:4px;color:var(--brand-primary);"><strong>建議行動方案：</strong>${esc(selected.action)}</div>
      `;
    } else {
      detailEl.innerHTML = `<div style="color:var(--text-muted)">目前篩選條件下無符合之學校。</div>`;
    }

    listEl.innerHTML = schools.map(s => `
      <tr style="cursor:pointer;${selected && s.id === selected.id ? "background:var(--brand-primary-light);" : ""}" data-row-school="${esc(s.id)}">
        <td><strong>${esc(s.name)}</strong><div style="font-size:11px;color:var(--text-muted)">${esc(s.segment)}</div></td>
        <td class="num">${s.distance_km} km</td>
        <td class="num">${s.apps_5yr} → <strong>${esc(s.enrolled_display)}</strong></td>
        <td class="num">${s.retention_pct}%</td>
      </tr>
    `).join("");

    listEl.querySelectorAll("[data-row-school]").forEach(tr => {
      tr.addEventListener("click", () => {
        state.selectedSchoolId = tr.getAttribute("data-row-school");
        const target = schools.find(x => x.id === state.selectedSchoolId);
        if (target && state.leafletMap && state.gisMapMode !== "radar_svg") {
          state.leafletMap.setView([target.lat, target.lng], Math.max(state.leafletMap.getZoom(), 11), { animate: true });
        }
        refreshGisMarkersAndList();
      });
    });
  }

  // ========================================================================
  // 模組二：四技三管道五階漏斗、競校流向與早鳥效益儀表板
  // ========================================================================
  function renderFunnelModule() {
    const f = DATA.funnel_5stage;
    const ctx = findSelectedContext();

    // 渲染三管道五階漏斗比較卡（支援單系鑽取動態切換！）
    const funnelContainer = document.getElementById("funnel-pipelines-grid");
    if (ctx.dept && (ctx.dept.app_s1 > 0 || ctx.dept.sel_s1 > 0 || ctx.dept.uni_admit > 0)) {
      const d = ctx.dept;
      const appRate = d.app_s1 ? ((d.app_s5 / d.app_s1) * 100).toFixed(1) : "0.0";
      const selRate = d.sel_s1 ? ((d.sel_s5 / d.sel_s1) * 100).toFixed(1) : "0.0";
      const uniRate = d.uni_admit ? ((d.uni_reg / d.uni_admit) * 100).toFixed(1) : "0.0";
      funnelContainer.innerHTML = `
        <div class="card" style="grid-column:1 / -1;border-left:4px solid var(--brand-accent);">
          <div class="card-header">
            <div>
              <h3 class="card-title">單系五階漏斗斷點預警卡｜${esc(d.dept_name)}（111–115 累計）</h3>
              <p class="card-subtitle">${d.missing_general_hs_quota ? "⚠️ 斷點四警示：本系 111–115 普高申請名額為 0，建議 116 學年度移撥新闢申請名額！" : "✅ 已配置普高申請、技高甄選與聯登完整三管道"}</p>
            </div>
            <span class="badge ${d.is_licensed_exam_dept ? "badge-purple" : "badge-green"}">${d.is_licensed_exam_dept ? "國考執照系（備取建議拉至2.0倍）" : "非執照系（建議改書審/視訊面試降棄考）"}</span>
          </div>
          <div class="grid-3" style="margin-bottom:0;">
            <div class="school-detail-box">
              <strong>① 四技申請入學（普高）</strong>
              <div style="margin-top:8px;font-size:13px;">
                S1 一階通過：<strong>${d.app_s1}</strong> → S2 二階合格：<strong>${d.app_s2}</strong> → S3 正備取：<strong>${d.app_s3}</strong> → S4 確認報到：<strong>${d.app_s4}</strong> → S5 實際註冊：<strong>${d.app_s5}</strong>（總轉換 <strong>${appRate}%</strong>）
              </div>
            </div>
            <div class="school-detail-box">
              <strong>② 四技甄選入學（技高）</strong>
              <div style="margin-top:8px;font-size:13px;">
                S1 一階通過：<strong>${d.sel_s1}</strong> → S2 二階報名：<strong>${d.sel_s2}</strong> → S5 實際註冊：<strong>${d.sel_s5}</strong>（總轉換 <strong>${selRate}%</strong>；全校平均 19.8%）
              </div>
            </div>
            <div class="school-detail-box">
              <strong>③ 聯合登記分發</strong>
              <div style="margin-top:8px;font-size:13px;">
                分發錄取：<strong>${d.uni_admit}</strong> → 實際註冊：<strong>${d.uni_reg}</strong>（註冊率 <strong>${uniRate}%</strong>｜早鳥推薦覆蓋率：<strong>${d.early_bird_cov_pct}%</strong>）
              </div>
            </div>
          </div>
        </div>
      `;
    } else {
      funnelContainer.innerHTML = f.pipelines.map(p => {
        const bars = p.stages.map(st => `
          <div style="margin-bottom:8px;">
            <div style="display:flex;justify-content:space-between;font-size:12.5px;font-weight:600;">
              <span>${esc(st.stage)}</span>
              <span style="font-family:var(--font-mono)">${st.count.toLocaleString()} 人 (${st.pct_of_s1}%)</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill" style="width:${st.pct_of_s1}%;background:var(--brand-primary);"></div>
            </div>
          </div>
        `).join("");
        const yrText = p.yearly.map(y => `${y.year}年:${y.s5}`).join(" → ");
        return `
          <div class="card">
            <h3 class="card-title" style="margin-bottom:10px;">${esc(p.name)}</h3>
            ${bars}
            <div style="font-size:11.5px;color:var(--text-muted);margin-top:8px;border-top:1px solid var(--border-color);padding-top:8px;">
              歷年實際註冊：${esc(yrText)}
            </div>
          </div>
        `;
      }).join("");
    }

    // 競校流向 Sankey 圖
    document.getElementById("chart-competitor-sankey").innerHTML = window.FooyinCharts.renderCompetitorSankeySVG(f.competitor_sankey);

    // 聯登志願序風險切點表
    document.getElementById("tbody-uni-pref").innerHTML = f.uni_preference_cutpoint.buckets.map(b => {
      const badgeCls = b.abandon_pct >= 35 ? "badge-red" : (b.abandon_pct >= 20 ? "badge-yellow" : "badge-green");
      return `
        <tr>
          <td><strong>${esc(b.order_group)}</strong></td>
          <td class="num">${b.admitted}</td>
          <td class="num">${b.unregistered}</td>
          <td class="num"><strong>${b.abandon_pct}%</strong></td>
          <td><span class="badge ${badgeCls}">${esc(b.risk_level)}</span></td>
        </tr>
      `;
    }).join("");

    // 5系普高申請缺位表
    document.getElementById("tbody-missing-app").innerHTML = f.missing_general_hs_depts.map(m => `
      <tr>
        <td><strong>${esc(m.dept_name)}</strong></td>
        <td class="num"><span class="badge badge-red">0 名</span></td>
        <td class="num"><strong>${m.sel_conv_pct}%</strong> (全校19.8%)</td>
        <td class="num"><span class="badge badge-green">+${m.suggested_116_quota} 名</span></td>
      </tr>
    `).join("");

    // 早鳥推薦勝算比動態檢定與 116 報到率回測校正滑桿
    const ebSlider = document.getElementById("slider-eb-cov");
    const deltaRSlider = document.getElementById("slider-delta-r");
    if (ebSlider && !ebSlider.dataset.bound) {
      ebSlider.dataset.bound = "1";
      const updateEarlyBirdSim = () => {
        const cov = parseFloat(ebSlider.value);
        const deltaR = parseFloat(deltaRSlider.value);
        document.getElementById("val-eb-cov").textContent = `${cov.toFixed(0)}%`;
        document.getElementById("val-delta-r").textContent = `${deltaR >= 0 ? "+" : ""}${deltaR.toFixed(1)} pp`;

        // 115申請正備取母體 N=372，有推薦報到率 61.42%、無推薦 31.43%，加上回測校正項 deltaR
        const baseN = 372;
        const pRec = Math.min(0.85, Math.max(0.2, 0.6142 + deltaR / 100));
        const pNoRec = Math.min(0.75, Math.max(0.1, 0.3143 + deltaR / 100));
        const expectedCheckin = Math.round(baseN * (cov / 100) * pRec + baseN * (1 - cov / 100) * pNoRec);
        const expectedReg = Math.round(expectedCheckin * (1 - 0.0821)); // 扣除暑期流失率基線
        const netGain = expectedReg - 141;

        document.getElementById("eb-sim-output").innerHTML = `
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:8px;">
            <div class="school-detail-box" style="margin:0;">
              <div style="font-size:11px;color:var(--text-muted)">實證勝算比 OR (95% CI)</div>
              <div style="font-family:var(--font-mono);font-size:18px;font-weight:800;color:var(--brand-primary);">3.47 <span style="font-size:11.5px;">[2.22, 5.43]</span></div>
            </div>
            <div class="school-detail-box" style="margin:0;">
              <div style="font-size:11px;color:var(--text-muted)">116 預估確認報到人數</div>
              <div style="font-family:var(--font-mono);font-size:18px;font-weight:800;">${expectedCheckin} 人</div>
            </div>
            <div class="school-detail-box" style="margin:0;">
              <div style="font-size:11px;color:var(--text-muted)">116 預估實際註冊 (較115年141人)</div>
              <div style="font-family:var(--font-mono);font-size:18px;font-weight:800;color:var(--status-green);">${expectedReg} 人 (${netGain >= 0 ? "+" + netGain : netGain})</div>
            </div>
          </div>
        `;
      };
      ebSlider.addEventListener("input", updateEarlyBirdSim);
      deltaRSlider.addEventListener("input", updateEarlyBirdSim);
      updateEarlyBirdSim();
    }
  }

  // ========================================================================
  // 模組三：S1-S8 雙軌就學穩定度與三階段智慧保學預警中樞
  // ========================================================================
  function renderRetentionModule() {
    const ret = DATA.retention_s1_s8;

    // S1-S8 縱貫曲線
    document.getElementById("chart-s1-s8-curve").innerHTML = window.FooyinCharts.renderRetentionCurveSVG(ret.longitudinal_111_curve);

    // 辛普森悖論強制學制分層對照表
    document.getElementById("tbody-simpson").innerHTML = ret.program_stratified_region_dropout.map(r => {
      const isParadox = r.region === "中彰投苗區" || r.region === "離島區";
      return `
        <tr ${isParadox ? 'style="background:var(--status-orange-bg);"' : ""}>
          <td><strong>${esc(r.region)}</strong> ${isParadox ? '<span class="badge badge-orange">辛普森悖論警示</span>' : ""}</td>
          <td class="num">${r.pooled_retention_pct}%</td>
          <td class="num"><strong style="color:${r.day_4yr_dropout_pct >= 23 ? "var(--status-red)" : "inherit"}">${r.day_4yr_dropout_pct}%</strong></td>
          <td class="num">${r.day_5yr_dropout_pct}%</td>
          <td class="num" style="color:var(--status-green)">${r.day_2yr_dropout_pct}%</td>
        </tr>
      `;
    }).join("");

    // 日四技生源學校「規模 × 留存率」四象限散佈圖
    const d4Schools = DATA.source_matrix_8counties.gis_schools.filter(
      s => s.program_focus.includes("日四技") && !s.k_masked
    );
    const quadPoints = d4Schools.map(s => ({
      x: Math.min(240, s.enrolled_5yr),
      y: s.retention_pct,
      size: s.enrolled_5yr,
      shortLabel: s.name.replace(/國立|高雄市立|高雄市私立|屏東縣私立|臺南市私立|雲林縣私立|高級中學|高級工業職業學校|高級家事商業職業學校|高級商工職業學校|高級海事水產職業學校|職業學校/g, ""),
      color: s.quadrant === "I" ? "#15803d" : (s.quadrant === "II" ? "#0284c7" : (s.quadrant === "III" ? "#dc2626" : "#d97706")),
      tooltip: `${s.name}｜5年就讀：${s.enrolled_5yr}人｜留存率：${s.retention_pct}%（第${s.quadrant}象限）`
    }));

    document.getElementById("chart-school-quadrant").innerHTML = window.FooyinCharts.renderFourQuadrantSVG(quadPoints, {
      xMin: 0,
      xMax: 250,
      yMin: 48,
      yMax: 103,
      xCut: 20,
      yCut: 80,
      invertX: false,
      xLabel: "5年累計入學規模（人）",
      yLabel: "在校留存率",
      qLabels: {
        topRight: "第 I 象限：高生源×高穩定（體驗營標竿）",
        topLeft: "第 II 象限：中生源×高穩定（擴展申請）",
        bottomRight: "第 III 象限：高生源×高流失（首週UCAN+家族輔導）",
        bottomLeft: "第 IV 象限：零星校風險區（導師前4週優先晤談）"
      }
    });

    // S1 不及格科數與單科紅燈效應表
    document.getElementById("tbody-early-warning").innerHTML = ret.early_warning_gap.fail_buckets.map(b => `
      <tr>
        <td><strong>${esc(b.bucket)}</strong></td>
        <td class="num">${b.students.toLocaleString()} 人</td>
        <td class="num"><span class="badge ${b.retention_pct >= 90 ? "badge-green" : (b.retention_pct < 60 ? "badge-red" : "badge-yellow")}">${b.retention_pct}%</span></td>
        <td class="num"><strong>${b.dropout_pct}%</strong></td>
      </tr>
    `).join("");
  }

  // ========================================================================
  // 模組四：管道品質四象限與招生名額流用動態模擬器
  // ========================================================================
  function renderChannelSimulatorModule() {
    const chData = DATA.channel_quadrant;
    const progSel = document.getElementById("sel-channel-prog");

    if (progSel && !progSel.dataset.bound) {
      progSel.dataset.bound = "1";
      progSel.addEventListener("change", () => {
        state.channelProgFilter = progSel.value;
        drawChannelQuadrantAndTable();
      });
    }

    drawChannelQuadrantAndTable();
    initQuotaWhatIfSliders();

    // 畢業135年國考證照與薪資實證串聯面板
    const alumniSchema = chData.alumni_135_extension_schema;
    const subEl = document.getElementById("alumni-source-subtitle");
    if (subEl && alumniSchema.school_summary_115) {
      const s = alumniSchema.school_summary_115;
      subEl.textContent = `來源：${alumniSchema.source_report}｜全校滿1→3→5年就業率 ${s.yr1_employment_pct}% → ${s.yr3_employment_pct}% → ${s.yr5_employment_pct}%（滿3年同公司留任 ${s.yr3_same_company_retention_pct}%）`;
    }
    document.getElementById("tbody-alumni-135").innerHTML = alumniSchema.metrics.map(m => `
      <tr>
        <td><strong>${esc(m.channel)}</strong></td>
        <td class="num"><span class="badge ${m.license_pass_pct >= 75 ? "badge-green" : "badge-yellow"}">${m.license_pass_pct}%</span></td>
        <td class="num">${m.yr1_fulltime_pct}%</td>
        <td class="num"><strong>NT$ ${m.yr3_median_salary_ntd.toLocaleString()}</strong></td>
      </tr>
    `).join("");
  }

  function drawChannelQuadrantAndTable() {
    const allCh = DATA.channel_quadrant.channels;
    const filtered = state.channelProgFilter === "ALL"
      ? allCh
      : allCh.filter(c => c.program === state.channelProgFilter);

    // X軸反轉：右側代表低退學率（<18.5%），上方代表高應屆準時畢業率（>=50%），讓右上角即為第I象限優勢管道！
    const pts = filtered.map(c => ({
      x: c.dropout_pct,
      y: c.ontime_grad_pct,
      size: Math.max(20, c.enrolled_n * 0.15),
      shortLabel: `${c.program}-${c.channel.slice(0, 4)}`,
      color: c.quota_alert_light === "green" ? "#15803d" : (c.quota_alert_light === "red" ? "#dc2626" : "#d97706"),
      tooltip: `${c.program}｜${c.channel}：累計退學率 ${c.dropout_pct}%、準時畢業率 ${c.ontime_grad_pct}%（第${c.quadrant}象限）`
    }));

    document.getElementById("chart-channel-quadrant").innerHTML = window.FooyinCharts.renderFourQuadrantSVG(pts, {
      xMin: 0,
      xMax: 56,
      yMin: 15,
      yMax: 96,
      xCut: 18.5,
      yCut: 50.0,
      invertX: true,
      xLabel: "累計退學率 %（越往右越低退學優異）",
      yLabel: "應屆準時畢業率",
      qLabels: {
        topRight: "第 I 象限：優勢選才區（退學<18.5% 且 準時畢≥50%）",
        topLeft: "第 II 象限：高畢業惟初階波動區",
        bottomRight: "第 III 象限：高留存延修彈性輔導區",
        bottomLeft: "第 IV 象限：警戒控管區（移撥名額或加強查核）"
      }
    });

    document.getElementById("tbody-channels").innerHTML = filtered.map(c => {
      const lightBadge = c.quota_alert_light === "green"
        ? `<span class="badge badge-green">綠燈優勢 (第I象限)</span>`
        : (c.quota_alert_light === "red"
          ? `<span class="badge badge-red">紅燈控管 (連兩年高退學)</span>`
          : `<span class="badge badge-yellow">黃燈輔導/移撥 (第${esc(c.quadrant)}象限)</span>`);
      return `
        <tr>
          <td><strong>${esc(c.program)}</strong>｜${esc(c.channel)}</td>
          <td class="num">${c.enrolled_n.toLocaleString()}</td>
          <td class="num"><strong style="color:${c.dropout_pct > 30 ? "var(--status-red)" : "inherit"}">${c.dropout_pct}%</strong></td>
          <td class="num">${c.ontime_grad_pct}%</td>
          <td>${lightBadge}</td>
          <td style="font-size:12px;color:var(--text-secondary)">${esc(c.note)}</td>
        </tr>
      `;
    }).join("");
  }

  function initQuotaWhatIfSliders() {
    const sGen = document.getElementById("sim-shift-gen");
    const sIntl = document.getElementById("sim-shift-intl");
    const sDemo = document.getElementById("sim-demo-rate");
    const sComp = document.getElementById("sim-comp-pull");

    if (!sGen || sGen.dataset.bound) return;
    sGen.dataset.bound = "1";

    const coef = DATA.quota_simulator.empirical_coefficients;
    const recalc = () => {
      const qGen = parseFloat(sGen.value);
      const qIntl = parseFloat(sIntl.value);
      const demo = parseFloat(sDemo.value);
      const comp = parseFloat(sComp.value);

      document.getElementById("lbl-shift-gen").textContent = `${qGen} 名`;
      document.getElementById("lbl-shift-intl").textContent = `${qIntl} 名`;
      document.getElementById("lbl-demo-rate").textContent = `${demo}%`;
      document.getElementById("lbl-comp-pull").textContent = `${comp.toFixed(2)}x`;

      const macroFactor = (1 + demo / 100) * (2 - comp);
      const estAppReg = Math.round((141 + qGen * 0.78) * macroFactor);
      const netFreshmanGain = Math.round((qGen * 0.88 + qIntl * 0.91) * macroFactor);
      const ontimeGradGain = Math.round((qGen / 100) * coef.ontime_grad_gain_per_100_shifted + (qIntl / 100) * 24.0);
      const dropoutSaved = Math.round((qGen / 100) * coef.dropout_reduction_per_100_shifted + (qIntl / 100) * coef.intl_1p4_retention_gain_per_100);
      const dynamicFundPoolWan = Math.round((estAppReg * 0.45 + netFreshmanGain * 0.6) * 1.2);

      document.getElementById("whatif-results").innerHTML = `
        <div class="kpi-grid" style="margin-top:10px;margin-bottom:10px;">
          <div class="kpi-card ${estAppReg >= 190 ? "light-green" : "light-yellow"}">
            <div class="kpi-label">預估普高申請註冊人數 <span>目標 ≥190</span></div>
            <div class="kpi-value">${estAppReg} 人</div>
            <div class="kpi-delta">115基線 141 人（含新闢保營/職安/高長等5系）</div>
          </div>
          <div class="kpi-card light-green">
            <div class="kpi-label">預估全校淨增穩定新生 <span>基準 +85~115</span></div>
            <div class="kpi-value">+${netFreshmanGain} 人</div>
            <div class="kpi-delta">流用普高申請 + 1+4國際專修部合計效益</div>
          </div>
          <div class="kpi-card light-green">
            <div class="kpi-label">應屆準時畢業淨增推估 <span>每百名額+30</span></div>
            <div class="kpi-value">+${ontimeGradGain} 人</div>
            <div class="kpi-delta">依 111 世代各管道準時畢業率差額推算</div>
          </div>
          <div class="kpi-card light-green">
            <div class="kpi-label">累計退學減少推估 / 30%動態基金</div>
            <div class="kpi-value">-${dropoutSaved} 人</div>
            <div class="kpi-delta">系招生基金 30% 績效加碼池約 <strong>${dynamicFundPoolWan} 萬元</strong></div>
          </div>
        </div>
      `;
    };

    [sGen, sIntl, sDemo, sComp].forEach(el => el.addEventListener("input", recalc));
    recalc();
  }

  // ========================================================================
  // 模組五：12+1 法規修訂進度與 115-117 校發 KPI 閉環管考看板
  // ========================================================================
  function renderRegulationKpiModule() {
    const issueSel = document.getElementById("sel-reg-issue");
    if (issueSel && !issueSel.dataset.bound) {
      issueSel.dataset.bound = "1";
      issueSel.addEventListener("change", () => {
        state.regIssueFilter = issueSel.value;
        drawRegulationAndKpiTables();
      });
    }
    drawRegulationAndKpiTables();
  }

  function drawRegulationAndKpiTables() {
    const regBundle = DATA.regulation_kpi_links;
    const regs = regBundle.regulations;
    const kpis = regBundle.kpis;
    const prov = regBundle.provenance_registry;

    // 渲染雙來源權威佐證與交叉校正摘要
    const provBox = document.getElementById("provenance-reconcile-box");
    const syncBadge = document.getElementById("badge-sync-date");
    if (syncBadge && prov && prov.last_synced_date) {
      syncBadge.textContent = `雙來源同步查驗：${prov.last_synced_date}`;
    }
    if (provBox && prov) {
      const kpiSourcesHtml = (prov.drive_kpi_authoritative_sources || []).map(s => `
        <li><strong>${esc(s.title)}</strong> <span class="badge badge-blue">${esc(s.updated_date)}</span></li>
      `).join("");
      const recHtml = (prov.key_reconciliations || []).slice(0, 6).map(item => `
        <li>${esc(item)}</li>
      `).join("");
      provBox.innerHTML = `
        <div class="provenance-col">
          <div class="provenance-col-title">☁️ Google 雲端硬碟最新 KPI 與 IR 報告權威引用源</div>
          <ul class="provenance-list">${kpiSourcesHtml}</ul>
        </div>
        <div class="provenance-col">
          <div class="provenance-col-title">🌐 輔英官網 (fy.edu.tw) × 雲端報告交叉查驗重大校正摘要</div>
          <ul class="provenance-list">${recHtml}</ul>
        </div>
      `;
    }

    let filteredRegs = regs;
    if (state.regIssueFilter === "OVERDUE_ORANGE") {
      filteredRegs = regs.filter(r => r.overdue_priority_orange);
    } else if (state.regIssueFilter === "RECENT_114_115") {
      filteredRegs = regs.filter(r => r.recently_amended_114_115);
    } else if (state.regIssueFilter !== "ALL") {
      filteredRegs = regs.filter(r => r.issues.includes(state.regIssueFilter));
    }

    // 計算近2年已修訂基準 + 使用者勾選模擬新通過數（排除已計入近2年已修者重複加計，但勾選任一未修法規即推進完成率！）
    const baseRecentIds = new Set(regs.filter(r => r.recently_amended_114_115).map(r => r.reg_id));
    const combinedCompletedIds = new Set([...baseRecentIds, ...state.regSimulatedDone]);
    const totalExisting = regs.filter(r => !r.is_new).length || 12;
    const existingDoneCount = Array.from(combinedCompletedIds).filter(id => {
      const found = regs.find(x => x.reg_id === id);
      return found && !found.is_new;
    }).length;
    const newLawBonus = state.regSimulatedDone.has("REG-13") ? 1 : 0;
    const simulatedCompletionPct = Math.min(
      100,
      Number((((existingDoneCount + newLawBonus * 0.5) / totalExisting) * 100).toFixed(2))
    );

    document.getElementById("tbody-regulations").innerHTML = filteredRegs.map(r => {
      const checked = state.regSimulatedDone.has(r.reg_id);
      const rowCls = r.overdue_priority_orange && !checked ? "row-orange-overdue" : "";
      const ageBadge = r.overdue_priority_orange
        ? `<span class="badge badge-orange">橘底優先：逾 ${r.years_unamended} 年未修</span>`
        : (r.is_new
          ? `<span class="badge badge-purple">配合115.10新組織規程新訂</span>`
          : (r.recently_amended_114_115
            ? `<span class="badge badge-green">官網確認 114–115 已修 (${r.years_unamended}年)</span>`
            : `<span class="badge badge-yellow">逾 ${r.years_unamended} 年待檢修</span>`));

      return `
        <tr class="${rowCls}">
          <td>
            <input type="checkbox" data-reg-check="${esc(r.reg_id)}" ${checked ? "checked" : ""} title="勾選模擬完成115-2修訂，即時連動上方校發 KPI 6-1！"/>
          </td>
          <td>
            <strong>${esc(r.name)}</strong>
            <div style="margin-top:4px;display:flex;gap:5px;flex-wrap:wrap;align-items:center;">
              ${ageBadge}
              ${r.issues.map(i => `<span class="badge badge-blue">${esc(i)}</span>`).join("")}
            </div>
            <div style="font-size:11.5px;color:var(--text-muted);margin-top:3px;">
              🌐 官網最新核定：<strong>${esc(r.last_amended)}</strong>
              ${r.ir_report_cited_date && r.ir_report_cited_date !== r.last_amended ? `｜📄 原報告載：${esc(r.ir_report_cited_date)}` : ""}
            </div>
          </td>
          <td style="font-size:11.8px;max-width:320px;line-height:1.5;">
            <div style="color:var(--brand-primary);font-weight:600;">${esc(r.web_verification || "")}</div>
            <div style="color:var(--text-muted);margin-top:2px;">📂 ${esc(r.drive_report_source || "")}</div>
          </td>
          <td style="font-size:12px;">
            ${esc(r.committees.join(" → "))}
            <div style="font-size:11px;color:var(--text-muted);margin-top:2px;">對應策略：${esc((r.plan_codes || []).join("、"))}</div>
          </td>
          <td style="font-size:12.5px;max-width:360px;">${esc(r.key_amendment)}</td>
          <td>
            <span class="badge ${checked ? "badge-green" : (r.overdue_priority_orange ? "badge-orange" : (r.recently_amended_114_115 ? "badge-green" : "badge-yellow"))}">
              ${checked ? "模擬已完成115-2修訂" : esc(r.status)}
            </span>
          </td>
        </tr>
      `;
    }).join("");

    document.querySelectorAll("[data-reg-check]").forEach(chk => {
      chk.addEventListener("change", () => {
        const id = chk.getAttribute("data-reg-check");
        if (chk.checked) state.regSimulatedDone.add(id);
        else state.regSimulatedDone.delete(id);
        drawRegulationAndKpiTables();
      });
    });

    // 校發 KPI 卡片（全面引用雲端硬碟最新 11/24–11/26 定稿數據，並動態反應法規修訂模擬進度）
    document.getElementById("kpi-cards-115-117").innerHTML = kpis.map(k => {
      let curVal = k.current_115;
      let light = k.light;
      if (k.kpi_id === "KPI-6-1") {
        curVal = Math.max(k.current_115, simulatedCompletionPct);
        if (curVal >= 95) light = "green";
      }
      const progressRatio = k.direction === "higher_better"
        ? Math.min(100, Math.max(14, ((curVal - k.baseline_114 * 0.85) / Math.max(0.5, k.target_117 - k.baseline_114 * 0.85)) * 100))
        : Math.min(100, Math.max(16, ((k.baseline_114 * 1.15 - curVal) / Math.max(0.5, k.baseline_114 * 1.15 - k.target_117)) * 100));

      const barColor = light === "green" ? "var(--status-green)" : (light === "red" ? "var(--status-red)" : "var(--status-yellow)");
      return `
        <div class="kpi-card light-${light}">
          <div class="kpi-label">
            <span>${esc(k.axis)}</span>
            <span class="badge badge-${light === "green" ? "green" : (light === "red" ? "red" : "yellow")}">${esc(k.code)}</span>
          </div>
          <div style="font-weight:700;font-size:14px;margin-top:6px;">${esc(k.title)}</div>
          <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:6px;gap:6px;flex-wrap:wrap;">
            <span style="font-size:11.5px;color:var(--text-muted)">114基準 ${k.baseline_114}${k.unit}</span>
            <span style="font-family:var(--font-mono);font-size:19px;font-weight:800;">115最新 ${curVal}${k.unit}</span>
            <span style="font-size:11.5px;font-weight:700;color:var(--brand-primary)">116目標 ${k.target_116 ?? "-"}${k.unit}｜117目標 ${k.target_117}${k.unit}</span>
          </div>
          <div class="progress-track"><div class="progress-fill" style="width:${progressRatio}%;background:${barColor};"></div></div>
          ${k.plan_floor_note ? `<div style="font-size:11px;font-weight:600;color:var(--brand-teal);margin-top:3px;">📌 ${esc(k.plan_floor_note)}</div>` : ""}
          <div style="font-size:11.5px;color:var(--text-secondary);margin-top:4px;">${esc(k.note)}</div>
          ${k.drive_source_doc ? `<div class="kpi-source-foot">☁️ 雲端引用：${esc(k.drive_source_doc)}（${esc(k.drive_updated_date || "")}）</div>` : ""}
        </div>
      `;
    }).join("");
  }

  // ========================================================================
  // 模組六：年度 IR 專責招生報告匯入口、診斷資料庫、全學年派工與單系診斷單中樞
  // ========================================================================
  const DEPT_LOOKUP_LIST = (function () {
    const arr = [];
    DATA.hierarchy.colleges.forEach(c => {
      c.departments.forEach(d => {
        arr.push({ kw: d.dept_name, dept: d.dept_name, dept_id: d.dept_id, college: c.college_name });
        if (d.short_name && d.short_name.length >= 2) {
          arr.push({ kw: d.short_name, dept: d.dept_name, dept_id: d.dept_id, college: c.college_name });
        }
      });
    });
    arr.sort((a, b) => b.kw.length - a.kw.length);
    return arr;
  })();

  function resolveDeptCode(deptName) {
    for (const item of DEPT_LOOKUP_LIST) {
      if (deptName.includes(item.kw)) return { code: item.dept_id, college: item.college, canon: item.dept };
    }
    return { code: "GEN", college: "全校跨院專班", canon: deptName || "全校跨院系共通" };
  }

  function inferMilestoneFromText(txt) {
    if (/一階|二階|棄考|早鳥|書審|視訊/.test(txt)) return "4月一階認養";
    if (/報到|放棄|長庚|弘光|嘉藥|備取|微學分|5\+2/.test(txt)) return "6月報到競合";
    if (/聯登|志願|72小時|72h|交接/.test(txt)) return "8月暑期交接";
    if (/休學|退學|預警|缺曠|不及格|復學|UCAN|留存|實習/.test(txt)) return "9月智慧預警";
    return "10月名額流用";
  }

  // 免外部套件直接於瀏覽器解壓解析 Word (.docx) 專責報告段落
  async function extractDocxTextInBrowser(arrayBuffer) {
    const bytes = new Uint8Array(arrayBuffer);
    const view = new DataView(arrayBuffer);
    const decoder = new TextDecoder("utf-8");
    let offset = 0;

    while (offset + 30 < bytes.length) {
      const sig = view.getUint32(offset, true);
      if (sig !== 0x04034b50) break; // Local file header signature
      const compMethod = view.getUint16(offset + 8, true);
      const compSize = view.getUint32(offset + 18, true);
      const nameLen = view.getUint16(offset + 26, true);
      const extraLen = view.getUint16(offset + 28, true);
      const fileName = decoder.decode(bytes.subarray(offset + 30, offset + 30 + nameLen));
      const dataStart = offset + 30 + nameLen + extraLen;
      const dataSlice = bytes.subarray(dataStart, dataStart + compSize);

      if (fileName === "word/document.xml") {
        let xmlText = "";
        if (compMethod === 0) {
          xmlText = decoder.decode(dataSlice);
        } else if (compMethod === 8 && typeof DecompressionStream !== "undefined") {
          const ds = new DecompressionStream("deflate-raw");
          const writer = ds.writable.getWriter();
          writer.write(dataSlice);
          writer.close();
          const outBuf = await new Response(ds.readable).arrayBuffer();
          xmlText = decoder.decode(outBuf);
        } else {
          throw new Error("此瀏覽器不支援內建離線解壓縮，請改存為 .txt / .csv 匯入");
        }
        const xmlDoc = new DOMParser().parseFromString(xmlText, "application/xml");
        const pNodes = Array.from(xmlDoc.getElementsByTagNameNS("*", "p"));
        return pNodes.map(p =>
          Array.from(p.getElementsByTagNameNS("*", "t")).map(t => t.textContent || "").join("").trim()
        ).filter(Boolean).join("\n");
      }
      offset = dataStart + compSize;
    }
    throw new Error("無法於 .docx 檔案內找到 word/document.xml 內容");
  }

  function parseReportTextToBundle(rawText, year, reportId, reportTitle, topic) {
    const lines = rawText.split(/\r?\n/).map(s => s.replace(/\s+/g, " ").trim()).filter(s => s.length >= 12);
    const findings = [];
    let seq = 1;

    lines.forEach(ln => {
      if (seq > 24) return;
      const metrics = ln.match(/\d+(?:\.\d+)?%|\d{1,3}(?:,\d{3})*\s*人(?:次)?|OR\s*[=＝]\s*\d+(?:\.\d+)?/g) || [];
      const hasActionKw = /(建議|應|新闢|新設|移撥|調升|強化|開放|啟動|鎖定|增訂|復辦|媒合)/.test(ln);
      const matched = [];
      const seen = new Set();
      DEPT_LOOKUP_LIST.forEach(item => {
        if (ln.includes(item.kw) && !seen.has(item.dept)) {
          seen.add(item.dept);
          matched.push(item);
        }
      });

      if (metrics.length === 0 && !(matched.length > 0 && hasActionKw)) return;

      const splitIdx = ln.search(/[；;。]|(?=建議|應優先|擬請)/);
      const issuePart = splitIdx > 6 ? ln.slice(0, splitIdx).trim() : ln.slice(0, 95);
      const actionPart = splitIdx > 6 && ln.slice(splitIdx + 1).trim().length >= 6
        ? ln.slice(splitIdx + 1).replace(/^[；;。]+/, "").trim()
        : `依 ${year} 學年度 IR 專責報告診斷結論，提請院系滾動修正招生與保學輔導配套`;

      const targets = matched.length > 0 ? matched.slice(0, 2) : [{ dept: "全校跨院系共通", college: "全校跨院專班" }];
      targets.forEach(t => {
        findings.push({
          finding_id: `${reportId}-F${String(seq).padStart(2, "0")}`,
          report_id: reportId,
          academic_year: String(year),
          report_title: reportTitle,
          category: topic,
          college: t.college,
          dept: t.dept,
          evidence_metric: metrics.slice(0, 3).join("｜") || "質性與制度檢核",
          issue_summary: issuePart.slice(0, 110),
          recommended_action: actionPart.slice(0, 110),
          suggested_milestone: inferMilestoneFromText(ln),
          severity: /(缺位|流失|棄考|退學|紅燈|未預警|減半)/.test(ln) ? "high" : "medium",
        });
        seq += 1;
      });
    });

    return {
      report_meta: {
        report_id: reportId,
        academic_year: String(year),
        title: reportTitle,
        topic,
        published_date: new Date().toISOString().slice(0, 10),
        cohort_scope: `${Number(year) - 4}–${year} 學年度世代滾動追蹤`,
        author_unit: "研發與永續發展處 校務研究與永續發展中心",
        findings_count: findings.length,
        summary: findings[0] ? findings[0].issue_summary : "年度專責招生 IR 診斷報告匯入建檔",
      },
      findings,
    };
  }

  function parseCsvToBundle(csvText, year, reportId, reportTitle, topic) {
    const clean = csvText.replace(/^\uFEFF/, "").trim();
    const lines = clean.split(/\r?\n/).filter(Boolean);
    if (lines.length < 2) return { report_meta: null, findings: [] };

    const splitCsvLine = line => {
      const out = [];
      let cur = "", inQ = false;
      for (let i = 0; i < line.length; i++) {
        const ch = line[i];
        if (ch === '"') {
          if (inQ && line[i + 1] === '"') { cur += '"'; i++; }
          else inQ = !inQ;
        } else if (ch === "," && !inQ) {
          out.push(cur.trim()); cur = "";
        } else cur += ch;
      }
      out.push(cur.trim());
      return out;
    };

    const headers = splitCsvLine(lines[0]);
    const idxOf = candidates => headers.findIndex(h => candidates.some(c => h.toLowerCase().includes(c)));
    const iDept = idxOf(["系科", "dept", "單位"]);
    const iCol = idxOf(["學院", "college"]);
    const iMetric = idxOf(["指標", "數據", "metric"]);
    const iIssue = idxOf(["問題", "診斷", "發現", "issue"]);
    const iAction = idxOf(["對策", "建議", "行動", "action"]);
    const iMile = idxOf(["節點", "月份", "milestone"]);

    const findings = lines.slice(1).map((ln, idx) => {
      const cols = splitCsvLine(ln);
      const deptRaw = (iDept >= 0 ? cols[iDept] : cols[0]) || "全校跨院系共通";
      const resolved = resolveDeptCode(deptRaw);
      const issueStr = (iIssue >= 0 ? cols[iIssue] : cols[1]) || "";
      return {
        finding_id: `${reportId}-F${String(idx + 1).padStart(2, "0")}`,
        report_id: reportId,
        academic_year: String(year),
        report_title: reportTitle,
        category: topic,
        college: (iCol >= 0 && cols[iCol]) ? cols[iCol] : resolved.college,
        dept: resolved.canon,
        evidence_metric: (iMetric >= 0 && cols[iMetric]) ? cols[iMetric] : "CSV批次指標",
        issue_summary: issueStr,
        recommended_action: (iAction >= 0 && cols[iAction]) ? cols[iAction] : "依報告建議辦理",
        suggested_milestone: (iMile >= 0 && cols[iMile]) ? cols[iMile] : inferMilestoneFromText(issueStr),
        severity: "high",
      };
    }).filter(f => f.issue_summary);

    return {
      report_meta: {
        report_id: reportId,
        academic_year: String(year),
        title: reportTitle,
        topic,
        published_date: new Date().toISOString().slice(0, 10),
        cohort_scope: `${year} 學年度 CSV 結構化匯入`,
        author_unit: "校務研究與永續發展中心",
        findings_count: findings.length,
        summary: `共匯入 ${findings.length} 筆院系診斷發現`,
      },
      findings,
    };
  }

  function createTicketFromFinding(finding) {
    // 檢查是否已轉立過診斷單
    const existing = state.tickets.find(t => t.finding_id === finding.finding_id);
    if (existing) return existing;

    const resolved = resolveDeptCode(finding.dept);
    const sameYrCount = state.tickets.filter(t => String(t.academic_year || "115") === String(finding.academic_year)).length + 1;
    const ticketNo = `IR-${finding.academic_year}-${resolved.code}-${String(sameYrCount).padStart(2, "0")}`;
    const newTicket = {
      ticket_no: ticketNo,
      academic_year: String(finding.academic_year),
      source_report_id: finding.report_id,
      finding_id: finding.finding_id,
      evidence_metric: finding.evidence_metric,
      college: finding.college || resolved.college,
      dept: finding.dept,
      milestone: finding.suggested_milestone || "10月名額流用",
      issue: finding.issue_summary,
      action: finding.recommended_action,
      owner: finding.dept.includes("國際") ? "國際長" : `${finding.dept}主任`,
      status: "待院系確認",
      priority: finding.severity || "high",
    };
    state.tickets.unshift(newTicket);
    return newTicket;
  }

  function showImportPreview(bundle) {
    const panel = document.getElementById("import-preview-panel");
    const titleEl = document.getElementById("preview-summary-title");
    const listEl = document.getElementById("preview-findings-list");
    const statusLbl = document.getElementById("lbl-import-status");

    if (!bundle || !bundle.report_meta || !bundle.findings || bundle.findings.length === 0) {
      panel.classList.remove("open");
      statusLbl.textContent = "⚠️ 未偵測到足夠的量化數據或院系建議段落，請確認內容或套用範例格式。";
      return;
    }

    state.pendingImportBundle = bundle;
    titleEl.textContent = `✅ 解析成功：${bundle.report_meta.academic_year}學年《${bundle.report_meta.title}》共擷取 ${bundle.findings.length} 筆診斷發現`;
    listEl.innerHTML = bundle.findings.map(f => `
      <div style="padding:5px 6px;border-bottom:1px dashed var(--border-strong);">
        <span class="badge badge-blue">${esc(f.dept)}</span>
        <span style="font-family:var(--font-mono);font-weight:700;color:var(--brand-primary);">${esc(f.evidence_metric)}</span>
        — ${esc(f.issue_summary)}
      </div>
    `).join("");
    statusLbl.textContent = `已準備入庫：報告編號 ${bundle.report_meta.report_id}`;
    panel.classList.add("open");
  }

  function commitPendingImport() {
    const bundle = state.pendingImportBundle;
    if (!bundle || !bundle.report_meta) return 0;

    // 若同 report_id 已存在則先覆蓋更新
    state.reports = [
      bundle.report_meta,
      ...state.reports.filter(r => r.report_id !== bundle.report_meta.report_id)
    ];
    state.findings = [
      ...bundle.findings,
      ...state.findings.filter(f => f.report_id !== bundle.report_meta.report_id)
    ];

    const autoTicket = document.getElementById("chk-auto-ticket-on-import").checked;
    let createdTickets = 0;
    if (autoTicket) {
      bundle.findings.slice().reverse().forEach(f => {
        createTicketFromFinding(f);
        createdTickets += 1;
      });
    }

    state.pendingImportBundle = null;
    document.getElementById("import-preview-panel").classList.remove("open");
    document.getElementById("txt-report-paste").value = "";
    document.getElementById("lbl-import-status").textContent =
      `🎉 已寫入報告資料庫（新增 ${bundle.findings.length} 筆診斷發現${autoTicket ? `、自動派發 ${createdTickets} 張單系診斷單` : ""}）！`;

    // 自動切至最新匯入學年度方便檢視
    state.dbYearFilter = "ALL";
    state.ticketYearFilter = "ALL";
    savePersistedDb();
    renderWorkflowModule();
    return createdTickets;
  }

  function renderWorkflowModule() {
    const wf = DATA.annual_workflow;
    const ctx = findSelectedContext();

    // 更新資料庫統計徽章與學年度下拉選單
    const allYears = Array.from(new Set([
      ...state.reports.map(r => String(r.academic_year)),
      ...state.tickets.map(t => String(t.academic_year || "115"))
    ])).sort((a, b) => Number(b) - Number(a));

    const dbBadge = document.getElementById("badge-db-summary");
    if (dbBadge) {
      dbBadge.textContent = `已歸檔 ${state.reports.length} 份年度報告 ｜ ${state.findings.length} 筆診斷發現 ｜ ${state.tickets.length} 張單系診斷單`;
    }

    const dbYearSel = document.getElementById("sel-db-year");
    if (dbYearSel) {
      dbYearSel.innerHTML = `<option value="ALL">全部學年度 (${state.reports.length}份)</option>` +
        allYears.map(y => `<option value="${esc(y)}">${esc(y)} 學年度</option>`).join("");
      dbYearSel.value = allYears.includes(state.dbYearFilter) ? state.dbYearFilter : "ALL";
    }

    const ticketYearSel = document.getElementById("sel-ticket-year-filter");
    if (ticketYearSel) {
      ticketYearSel.innerHTML = `<option value="ALL">全部學年度診斷單 (${state.tickets.length}張)</option>` +
        allYears.map(y => `<option value="${esc(y)}">${esc(y)} 學年度診斷單</option>`).join("");
      ticketYearSel.value = allYears.includes(state.ticketYearFilter) ? state.ticketYearFilter : "ALL";
    }

    const repFilterSel = document.getElementById("sel-finding-report-filter");
    if (repFilterSel) {
      repFilterSel.innerHTML = `<option value="ALL">全部來源專責報告 (${state.findings.length}筆發現)</option>` +
        state.reports.map(r => `<option value="${esc(r.report_id)}">[${esc(r.academic_year)}學年] ${esc(r.report_id)}｜${esc(r.title.slice(0, 22))}...</option>`).join("");
      repFilterSel.value = state.reports.some(r => r.report_id === state.findingReportFilter) ? state.findingReportFilter : "ALL";
    }

    // 1. 渲染歷年已建檔 IR 專責招生報告清冊
    const visibleReports = state.dbYearFilter === "ALL"
      ? state.reports
      : state.reports.filter(r => String(r.academic_year) === state.dbYearFilter);

    document.getElementById("tbody-annual-reports").innerHTML = visibleReports.map(r => {
      const fCount = state.findings.filter(f => f.report_id === r.report_id).length;
      const isSelected = state.findingReportFilter === r.report_id;
      return `
        <tr style="${isSelected ? "background:var(--brand-primary-light);" : ""}">
          <td>
            <span class="badge badge-blue">${esc(r.academic_year)}學年</span>
            <div style="font-family:var(--font-mono);font-size:12px;font-weight:700;margin-top:3px;">${esc(r.report_id)}</div>
          </td>
          <td>
            <strong>${esc(r.title)}</strong>
            <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px;">${esc(r.topic)} ｜ ${esc(r.cohort_scope || "")}</div>
          </td>
          <td class="num"><span class="badge badge-green">${fCount} 筆發現</span></td>
          <td>
            <button class="btn" style="padding:3px 8px;font-size:11.5px;" data-filter-rpt="${esc(r.report_id)}">
              ${isSelected ? "✓ 檢視中(點此顯示全部)" : "🔎 檢視發現"}
            </button>
          </td>
        </tr>
      `;
    }).join("");

    document.querySelectorAll("[data-filter-rpt]").forEach(btn => {
      btn.addEventListener("click", () => {
        const rid = btn.getAttribute("data-filter-rpt");
        state.findingReportFilter = state.findingReportFilter === rid ? "ALL" : rid;
        renderWorkflowModule();
        document.getElementById("findings-db-card").scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
    });

    // 2. 渲染「年度 IR 報告診斷發現資料庫」（關聯母庫，支援頂部院系鑽取！）
    const visibleFindings = state.findings.filter(f => {
      const matchYr = state.dbYearFilter === "ALL" || String(f.academic_year) === state.dbYearFilter;
      const matchRpt = state.findingReportFilter === "ALL" || f.report_id === state.findingReportFilter;
      const matchDept = state.deptId !== "ALL" && ctx.dept
        ? (f.dept === ctx.dept.dept_name || f.dept.includes(ctx.dept.short_name) || f.dept.includes("全校"))
        : state.collegeId !== "ALL" && ctx.college
          ? (f.college === ctx.college.college_name || f.college.includes("全校"))
          : true;
      return matchYr && matchRpt && matchDept;
    });

    document.getElementById("tbody-report-findings").innerHTML = visibleFindings.map(f => {
      const linkedTicket = state.tickets.find(t => t.finding_id === f.finding_id);
      const checked = state.selectedFindingIds.has(f.finding_id);
      return `
        <tr id="finding-row-${esc(f.finding_id)}">
          <td>
            <input type="checkbox" data-finding-chk="${esc(f.finding_id)}" ${checked ? "checked" : ""} ${linkedTicket ? "disabled" : ""} />
          </td>
          <td>
            <div style="font-family:var(--font-mono);font-size:12px;font-weight:700;">${esc(f.finding_id)}</div>
            <span class="badge badge-blue" style="margin-top:2px;">${esc(f.academic_year)}學年・${esc(f.report_id)}</span>
          </td>
          <td>
            <strong>${esc(f.dept)}</strong>
            <div style="font-size:11px;color:var(--text-muted)">${esc(f.college)}</div>
          </td>
          <td><span class="badge ${f.severity === "high" ? "badge-red" : "badge-orange"}" style="white-space:normal;text-align:left;">${esc(f.evidence_metric)}</span></td>
          <td style="font-size:12.5px;max-width:410px;">
            <div><strong>問題：</strong>${esc(f.issue_summary)}</div>
            <div style="color:var(--brand-primary);margin-top:2px;"><strong>對策：</strong>${esc(f.recommended_action)}</div>
          </td>
          <td>
            ${linkedTicket
              ? `<span class="badge badge-green">✓ 已轉單 ${esc(linkedTicket.ticket_no)}</span>`
              : `<button class="btn btn-primary" style="padding:3px 9px;font-size:11.5px;" data-single-spawn="${esc(f.finding_id)}">➕ 轉立診斷單</button>`
            }
          </td>
        </tr>
      `;
    }).join("");

    document.querySelectorAll("[data-finding-chk]").forEach(chk => {
      chk.addEventListener("change", () => {
        const fid = chk.getAttribute("data-finding-chk");
        if (chk.checked) state.selectedFindingIds.add(fid);
        else state.selectedFindingIds.delete(fid);
      });
    });

    document.querySelectorAll("[data-single-spawn]").forEach(btn => {
      btn.addEventListener("click", () => {
        const fid = btn.getAttribute("data-single-spawn");
        const targetF = state.findings.find(x => x.finding_id === fid);
        if (targetF) {
          createTicketFromFinding(targetF);
          savePersistedDb();
          renderWorkflowModule();
        }
      });
    });

    // 更新「從報告資料庫選取發現自動帶入」下拉選單
    const fromDbSel = document.getElementById("sel-ticket-from-db");
    if (fromDbSel) {
      fromDbSel.innerHTML = `<option value="">— 手動輸入，或點此從歷年 IR 專責報告資料庫（共 ${state.findings.length} 筆）選取自動帶入 —</option>` +
        state.findings.map(f =>
          `<option value="${esc(f.finding_id)}">[${esc(f.academic_year)}學年｜${esc(f.report_id)}] ${esc(f.dept)} — ${esc(f.issue_summary.slice(0, 38))}...</option>`
        ).join("");
    }

    // 3. 渲染單系 IR 診斷單號追蹤表（支援跨學年過濾 + 來源專責報告溯源 + 狀態即時切換）
    const STATUS_OPTIONS = ["待院系確認", "執行追蹤中", "提送招委會", "已核定排程", "學期中預警", "派工執行中", "紅燈列管", "已結案見效"];
    const filteredTickets = state.tickets.filter(t => {
      const matchYr = state.ticketYearFilter === "ALL" || String(t.academic_year || "115") === state.ticketYearFilter;
      const matchDept = state.deptId !== "ALL" && ctx.dept
        ? (t.dept.includes(ctx.dept.short_name) || t.dept === ctx.dept.dept_name)
        : state.collegeId !== "ALL" && ctx.college
          ? t.college === ctx.college.college_name
          : true;
      return matchYr && matchDept;
    });

    document.getElementById("tbody-tickets").innerHTML = filteredTickets.map(t => {
      const yr = t.academic_year || "115";
      const srcRpt = t.source_report_id || "院系提案";
      return `
        <tr>
          <td style="font-family:var(--font-mono);font-weight:700;">${esc(t.ticket_no)}</td>
          <td>
            <span class="source-trace-pill" data-trace-rpt="${esc(srcRpt)}" data-trace-fid="${esc(t.finding_id || "")}" title="點擊反查來源年度 IR 專責報告診斷條目">
              📄 ${esc(yr)}學年｜${esc(srcRpt)}
            </span>
          </td>
          <td><strong>${esc(t.dept)}</strong><div style="font-size:11px;color:var(--text-muted)">${esc(t.college)}</div></td>
          <td><span class="badge badge-blue">${esc(t.milestone)}</span></td>
          <td style="font-size:12.5px;">
            ${t.evidence_metric ? `<div style="font-family:var(--font-mono);font-size:11.5px;font-weight:700;color:var(--status-red);margin-bottom:2px;">📊 ${esc(t.evidence_metric)}</div>` : ""}
            ${esc(t.issue)}
          </td>
          <td style="font-size:12.5px;">${esc(t.action)}</td>
          <td>
            <select data-ticket-status="${esc(t.ticket_no)}" style="font-size:12px;padding:3px 6px;font-weight:700;">
              ${STATUS_OPTIONS.map(st => `<option value="${esc(st)}" ${t.status === st ? "selected" : ""}>${esc(st)}</option>`).join("")}
            </select>
          </td>
        </tr>
      `;
    }).join("");

    // 點擊診斷單之來源報告標籤 -> 自動反向篩選並捲動高亮上方報告發現資料庫！
    document.querySelectorAll("[data-trace-rpt]").forEach(pill => {
      pill.addEventListener("click", () => {
        const rid = pill.getAttribute("data-trace-rpt");
        const fid = pill.getAttribute("data-trace-fid");
        if (state.reports.some(r => r.report_id === rid)) {
          state.findingReportFilter = rid;
          renderWorkflowModule();
          const row = fid ? document.getElementById(`finding-row-${fid}`) : document.getElementById("findings-db-card");
          if (row) {
            row.scrollIntoView({ behavior: "smooth", block: "center" });
            row.classList.add("demo-row-highlight");
            setTimeout(() => row.classList.remove("demo-row-highlight"), 2200);
          }
        }
      });
    });

    // 變更單系診斷單追蹤狀態 -> 即時持久化儲存
    document.querySelectorAll("[data-ticket-status]").forEach(sel => {
      sel.addEventListener("change", () => {
        const tno = sel.getAttribute("data-ticket-status");
        const target = state.tickets.find(x => x.ticket_no === tno);
        if (target) {
          target.status = sel.value;
          savePersistedDb();
        }
      });
    });

    // 4. 5 大時間節點閉環時間軸
    document.getElementById("workflow-timeline").innerHTML = wf.milestones.map(m => `
      <div class="timeline-node">
        <div class="timeline-month">${esc(m.month)}｜${esc(m.owner)}</div>
        <h4 style="margin:6px 0;font-size:14.5px;">${esc(m.title)}</h4>
        <div class="badge badge-orange" style="margin-bottom:8px;white-space:normal;text-align:left;">${esc(m.target_gap)}</div>
        <ul style="margin:6px 0 0;padding-left:18px;font-size:12.5px;color:var(--text-secondary);">
          ${m.actions.map(a => `<li style="margin-bottom:4px;">${esc(a)}</li>`).join("")}
        </ul>
      </div>
    `).join("");

    // 5. 暑期認養教師 -> 大一導師數位交接單
    document.getElementById("tbody-handover").innerHTML = wf.handover_demo_cases.map(h => `
      <tr>
        <td style="font-family:var(--font-mono);font-size:12px;">${esc(h.hash_id)}</td>
        <td><strong>${esc(h.admitted_dept)}</strong></td>
        <td>${esc(h.channel)}</td>
        <td>${esc(h.origin_region)}<br/><span class="badge badge-orange">${esc(h.quadrant_tag)}</span></td>
        <td style="font-size:12px;">${esc(h.recruiter_note)}</td>
        <td style="font-size:12px;font-weight:700;color:var(--brand-primary);">${esc(h.mentor_priority)}</td>
      </tr>
    `).join("");

    bindReportImportAndTicketEvents(ctx);
    renderFormulaDictionary();
  }

  function bindReportImportAndTicketEvents(ctx) {
    const hub = document.getElementById("report-import-hub");
    if (!hub || hub.dataset.bound) return;
    hub.dataset.bound = "1";

    const yearInp = document.getElementById("inp-rpt-year");
    const idInp = document.getElementById("inp-rpt-id");
    const titleInp = document.getElementById("inp-rpt-title");
    const topicInp = document.getElementById("inp-rpt-topic");
    const pasteArea = document.getElementById("txt-report-paste");
    const dropzone = document.getElementById("dropzone-ir-report");
    const fileInp = document.getElementById("file-ir-report");

    yearInp.addEventListener("change", () => {
      const y = yearInp.value;
      const nextIdx = state.reports.filter(r => String(r.academic_year) === String(y)).length + 1;
      idInp.value = `RPT-${y}-${String(nextIdx).padStart(2, "0")}`;
    });

    // 載入 116 學年度專責報告範例
    document.getElementById("btn-load-116-sample").addEventListener("click", () => {
      const sample = initialReportDb.sample_116_import;
      if (!sample) return;
      yearInp.value = sample.report_meta.academic_year;
      idInp.value = sample.report_meta.report_id;
      titleInp.value = sample.report_meta.title;
      pasteArea.value = sample.findings.map(f =>
        `【${f.dept}】(${f.evidence_metric}) ${f.issue_summary}；建議${f.recommended_action}。`
      ).join("\n");
      showImportPreview(JSON.parse(JSON.stringify(sample)));
    });

    // 下載標準 CSV 報告匯入範本
    document.getElementById("btn-download-report-tpl").addEventListener("click", () => {
      exportCsvWithBom(
        "輔英科大_年度IR專責招生報告匯入範本.csv",
        ["學院", "系科", "實證數據指標", "IR數據診斷問題", "建議改善對策", "建議派工節點"],
        [
          ["醫學與健康學院", "保健營養系", "116申請報名64人次・註冊率93.3%", "首年新闢普高申請報名達4.2倍，惟二階撞期流失22%", "117擴編申請名額至22名並增設週六彈性面試", "10月名額流用"],
          ["護理學院", "護理系", "五專完免註冊142人・專四實習留存88.9%", "專四臨床實習跨區適應壓力需強化支持", "全面落實臨床實習雙導師制(600元)與OSCA先修微學分", "9月智慧預警"],
        ]
      );
    });

    // 拖放與選取檔案解析 (.docx / .csv / .json / .md / .txt)
    async function handleUploadedFile(file) {
      if (!file) return;
      const ext = file.name.split(".").pop().toLowerCase();
      if (!titleInp.value.trim()) {
        titleInp.value = file.name.replace(/\.[^.]+$/, "");
      }
      const rYear = yearInp.value;
      const rId = idInp.value.trim() || `RPT-${rYear}-01`;
      const rTitle = titleInp.value.trim() || `${rYear}學年度IR專責招生診斷報告`;
      const rTopic = topicInp.value;

      try {
        if (ext === "json") {
          const obj = JSON.parse(await file.text());
          if (Array.isArray(obj.reports) && Array.isArray(obj.findings) && Array.isArray(obj.tickets)) {
            state.reports = obj.reports;
            state.findings = obj.findings;
            state.tickets = obj.tickets;
            savePersistedDb();
            renderWorkflowModule();
            document.getElementById("lbl-import-status").textContent = "✅ 已完整還原報告暨診斷單 JSON 資料庫備份！";
            return;
          }
          if (obj.report_meta && Array.isArray(obj.findings)) {
            showImportPreview(obj);
            return;
          }
        } else if (ext === "csv") {
          const bundle = parseCsvToBundle(await file.text(), rYear, rId, rTitle, rTopic);
          showImportPreview(bundle);
          return;
        } else if (ext === "docx") {
          const text = await extractDocxTextInBrowser(await file.arrayBuffer());
          pasteArea.value = text.slice(0, 2500);
          showImportPreview(parseReportTextToBundle(text, rYear, rId, rTitle, rTopic));
          return;
        } else {
          const text = await file.text();
          pasteArea.value = text.slice(0, 2500);
          showImportPreview(parseReportTextToBundle(text, rYear, rId, rTitle, rTopic));
          return;
        }
      } catch (err) {
        document.getElementById("lbl-import-status").textContent = `⚠️ 檔案解析失敗：${err.message || err}`;
      }
    }

    dropzone.addEventListener("click", () => fileInp.click());
    fileInp.addEventListener("change", () => {
      if (fileInp.files && fileInp.files[0]) handleUploadedFile(fileInp.files[0]);
    });
    dropzone.addEventListener("dragover", e => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone.addEventListener("drop", e => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
      if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
        handleUploadedFile(e.dataTransfer.files[0]);
      }
    });

    // 解析貼上文字按鈕
    document.getElementById("btn-parse-report").addEventListener("click", () => {
      const raw = pasteArea.value.trim();
      if (!raw) {
        document.getElementById("lbl-import-status").textContent = "請先選取報告檔案、貼上報告段落，或點擊「🧪 載入 116 學年報告範例」！";
        return;
      }
      const rYear = yearInp.value;
      const rId = idInp.value.trim() || `RPT-${rYear}-01`;
      const rTitle = titleInp.value.trim() || `${rYear}學年度IR專責招生診斷報告`;
      showImportPreview(parseReportTextToBundle(raw, rYear, rId, rTitle, topicInp.value));
    });

    // 確認寫入報告資料庫
    document.getElementById("btn-commit-import").addEventListener("click", () => {
      commitPendingImport();
    });

    // 資料庫篩選與匯出／還原
    document.getElementById("sel-db-year").addEventListener("change", e => {
      state.dbYearFilter = e.target.value;
      renderWorkflowModule();
    });
    document.getElementById("sel-finding-report-filter").addEventListener("change", e => {
      state.findingReportFilter = e.target.value;
      renderWorkflowModule();
    });
    document.getElementById("sel-ticket-year-filter").addEventListener("change", e => {
      state.ticketYearFilter = e.target.value;
      renderWorkflowModule();
    });

    document.getElementById("chk-all-findings").addEventListener("change", e => {
      const checked = e.target.checked;
      document.querySelectorAll("[data-finding-chk]").forEach(chk => {
        if (!chk.disabled) {
          chk.checked = checked;
          const fid = chk.getAttribute("data-finding-chk");
          if (checked) state.selectedFindingIds.add(fid);
          else state.selectedFindingIds.delete(fid);
        }
      });
    });

    document.getElementById("btn-batch-create-tickets").addEventListener("click", () => {
      if (state.selectedFindingIds.size === 0) return;
      state.findings.forEach(f => {
        if (state.selectedFindingIds.has(f.finding_id)) {
          createTicketFromFinding(f);
        }
      });
      state.selectedFindingIds.clear();
      savePersistedDb();
      renderWorkflowModule();
      document.getElementById("ticket-card").scrollIntoView({ behavior: "smooth", block: "nearest" });
    });

    document.getElementById("btn-export-db-json").addEventListener("click", () => {
      const blob = new Blob([JSON.stringify({
        exported_at: new Date().toISOString(),
        reports: state.reports,
        findings: state.findings,
        tickets: state.tickets,
      }, null, 2)], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "輔英科大_歷年IR專責報告暨單系診斷單資料庫.json";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    });

    document.getElementById("btn-reset-db").addEventListener("click", () => {
      try { localStorage.removeItem(STORAGE_KEY_DB); } catch (_) {}
      state.reports = JSON.parse(JSON.stringify(initialReportDb.reports || []));
      state.findings = JSON.parse(JSON.stringify(initialReportDb.findings || []));
      state.tickets = JSON.parse(JSON.stringify(DATA.annual_workflow.diagnostic_tickets || []));
      state.dbYearFilter = "ALL";
      state.findingReportFilter = "ALL";
      state.ticketYearFilter = "ALL";
      state.selectedFindingIds.clear();
      renderWorkflowModule();
    });

    // 從「年度報告資料庫」下拉選單自動帶入單系診斷單表單
    document.getElementById("sel-ticket-from-db").addEventListener("change", e => {
      const fid = e.target.value;
      const found = state.findings.find(x => x.finding_id === fid);
      if (!found) {
        state.selectedDbFindingForForm = null;
        return;
      }
      state.selectedDbFindingForForm = found;
      document.getElementById("inp-ticket-dept").value = found.dept;
      document.getElementById("inp-ticket-metric").value = found.evidence_metric;
      document.getElementById("inp-ticket-issue").value = found.issue_summary;
      document.getElementById("inp-ticket-action").value = found.recommended_action;
    });

    // 新增單系 IR 診斷單（綁定來源報告溯源欄位）
    document.getElementById("btn-add-ticket").addEventListener("click", () => {
      const deptVal = document.getElementById("inp-ticket-dept").value.trim() || "護理系";
      const metricVal = document.getElementById("inp-ticket-metric").value.trim();
      const issueVal = document.getElementById("inp-ticket-issue").value.trim();
      const actionVal = document.getElementById("inp-ticket-action").value.trim();
      if (!issueVal || !actionVal) return;

      const linkedF = state.selectedDbFindingForForm;
      const resolved = resolveDeptCode(deptVal);
      const yr = linkedF ? linkedF.academic_year : "115";
      const seq = String(state.tickets.length + 1).padStart(2, "0");

      state.tickets.unshift({
        ticket_no: `IR-${yr}-${resolved.code}-${seq}`,
        academic_year: yr,
        source_report_id: linkedF ? linkedF.report_id : "MANUAL-115",
        finding_id: linkedF ? linkedF.finding_id : "",
        evidence_metric: metricVal || (linkedF ? linkedF.evidence_metric : "院系自提診斷"),
        college: linkedF ? linkedF.college : (findSelectedContext().college ? findSelectedContext().college.college_name : resolved.college),
        dept: deptVal,
        milestone: linkedF ? linkedF.suggested_milestone : inferMilestoneFromText(issueVal + actionVal),
        issue: issueVal,
        action: actionVal,
        owner: `${deptVal}主任`,
        status: "新立案追蹤",
        priority: "high"
      });

      state.selectedDbFindingForForm = null;
      document.getElementById("inp-ticket-metric").value = "";
      document.getElementById("inp-ticket-issue").value = "";
      document.getElementById("inp-ticket-action").value = "";
      savePersistedDb();
      renderWorkflowModule();
    });

    document.getElementById("btn-export-tickets-csv").addEventListener("click", () => {
      exportCsvWithBom(
        "輔英科大_單系IR診斷單號追蹤總表(含來源報告溯源).csv",
        ["診斷單號", "診斷學年度", "來源專責報告編號", "對應發現編號", "學院", "系科", "派工節點", "報告實證指標", "IR數據問題診斷", "改善派工對策", "權責主管", "狀態"],
        state.tickets.map(t => [
          t.ticket_no, t.academic_year || "115", t.source_report_id || "", t.finding_id || "",
          t.college, t.dept, t.milestone, t.evidence_metric || "", t.issue, t.action, t.owner, t.status
        ])
      );
    });
  }

  // 16 項核心公式與防呆演算法視覺字典（修復舊版未跳脫反斜線亂碼）
  function renderFormulaDictionary() {
    const formulas = [
      { code: "F01", name: "五階總轉換率 (5-Stage Funnel Yield)", expr: "Yield_total = N_S5(實際註冊) / N_S1(一階通過或分發) = 1,614 / 9,043 = 17.85%", desc: "貫穿申請、甄選、聯登三大管道之端到端選才實質轉換率。" },
      { code: "F02", name: "一階至二階棄考流失率", expr: "Drop_S1→S2 = 1 - (N_S2 / N_S1)  [申請: 60.09%, 甄選: 53.53%]", desc: "前端斷點一核心指標，觸發一階放榜 48 小時認養教師 LINE 聯繫。" },
      { code: "F03", name: "確認報到後競校放棄率", expr: "Withdraw_post = N_放棄 / (N_S4確認報到 + N_放棄)  [申請: 34.80%]", desc: "前端斷點二指標，搭配 Regex 解析流向長庚(424)、弘光(58)、嘉藥(45)。" },
      { code: "F04", name: "放榜／報到後暑期棄保流失率", expr: "Melt_summer = 1 - (N_S5註冊 / N_S4報到或分發)  [申請: 8.21%, 聯登: 27.22%]", desc: "前端斷點三指標，觸發準大一數位預註冊與暑期先修微學分。" },
      { code: "F05", name: "早鳥教師推薦勝算比 (Odds Ratio)", expr: "OR = (a × d) / (b × c) = (78 × 168) / (49 × 77) = 3.47", desc: "115實證：有推薦報到率 61.42% 對無推薦 31.43%，p < .001 高度顯著。" },
      { code: "F06", name: "勝算比 95% 信賴區間 (Woolf Logit CI)", expr: "95% CI = exp( ln(OR) ± 1.96 × √(1/a + 1/b + 1/c + 1/d) ) = [2.22, 5.43]", desc: "量化單一學年樣本抽樣變異，確保選才獎助資源配置具統計穩健性。" },
      { code: "F07", name: "聯登志願序棄保相對風險 (Relative Risk)", expr: "RR_pref = Risk(第4–10志願: 38.35%) / Risk(第1–3志願: 17.81%) = 2.15", desc: "聯登放榜 72 小時黃金電訪優先鎖定第 4 志願以後錄取生之實證依據。" },
      { code: "F08", name: "116 報到率回測校正模型 (δ_R)", expr: "R̂_116,d = R_115,d + δ_R,d × α_demo × (2 - β_comp)", desc: "相容移植 STUDENT-ENROLLED-2-ND 回測偏差校正項並納入少子化與競校磁吸。" },
      { code: "F09", name: "Haversine 校區直線距離運算", expr: "d = 2r · arcsin( √[sin²(Δφ/2) + cos(φ1)cos(φ2)sin²(Δλ/2)] ), r = 6371 km", desc: "以輔英大寮校區(22.6015°N, 120.3895°E)為圓心切分 0–5/5–10/10–50/50–100km+。" },
      { code: "F10", name: "雙地理返鄉回流分離指標", expr: "ReturnFlow_s = N(原校∉高屏 ∧ 戶籍∈高屏) / N(原校=s)  [臺南護專: 32.28%]", desc: "精準區辨「五專跨區就讀後返鄉升二技」與「仁德醫專(1.49%)真實跨區南下」。" },
      { code: "F11", name: "教育部學16表升大二就學穩定率", expr: "Stab_MOE = N(S1正式在學 ∧ S3仍在學) / N(S1正式在學)  [114世代: 93.14%]", desc: "對齊教育部校務資訊公開平臺「學16表」本國學士班以下標準口徑。" },
      { code: "F12", name: "S1–S8 正向留存縱貫率（防假性流失）", expr: "Ret_Long(t) = (N_在學(t) + N_已畢業(t)) / N_報部母體", desc: "將二技與碩士班於 S4 後準時畢業者歸入正向留存，消除二年制假性流失。" },
      { code: "F13", name: "辛普森悖論學制分層檢核式", expr: "|Ret_pooled(r) - Ret_pooled(高屏)| ≤ 2% ∧ (Drop_D4(r) - Drop_D4(高屏)) ≥ 4%", desc: "自動偵測二技高留存掩蓋日四技跨區高退學(中部24.24%、離島32.00%)之統計陷阱。" },
      { code: "F14", name: "S1 期中預警涵蓋缺口率", expr: "Gap_warn = N(S1期末不及格 ∧ 期中未獲預警) / N(S1期末不及格) = 64.00%", desc: "推動《學業預警要點》修訂為第4-6週缺曠10%紅燈＋第8-10週自動匯入，目標壓至 <15%。" },
      { code: "F15", name: "名額流用準時畢業邊際淨增模型", expr: "ΔGrad_ontime = (Q_shift / 100) × (Grad_申請69.27% - Grad_原管道38.99%) ≈ +30人/百名", desc: "每移撥 100 名高流失缺額至普高申請，可淨增約 30 名應屆準時畢業生、減少 10 名退學。" },
      { code: "F16", name: "系招生基金 30% 動態績效核配式", expr: "Fund_d = 0.7·Base_d + 0.3·Pool × [w1·Yield_d + w2·Ret_S3,d + w3·QuadI_d]", desc: "對應《系招生基金管理要點》修訂，將前端轉換率、中端續學率與優勢管道表現連動核配。" },
    ];

    const el = document.getElementById("formula-dictionary-grid");
    if (el) {
      el.innerHTML = formulas.map(f => `
        <div class="formula-card">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span class="badge badge-blue">${esc(f.code)}</span>
            <strong style="font-size:13px;">${esc(f.name)}</strong>
          </div>
          <div class="formula-expr">${esc(f.expr)}</div>
          <div style="font-size:12px;color:var(--text-secondary);">${esc(f.desc)}</div>
        </div>
      `).join("");
    }
  }

  // ========================================================================
  // 0ms 即時圖表浮動提示卡 ＋ 虛擬游標實境演練引擎 ＋ 7步聚光燈導覽系統
  // ========================================================================
  let activeDemoTimers = [];
  let activeDemoRunningKey = null;

  function showFloatingTipAtRect(rect, htmlText) {
    const tip = document.getElementById("ir-floating-tooltip");
    if (!tip || !rect) return;
    tip.innerHTML = htmlText;
    tip.classList.add("visible");
    const left = Math.min(window.innerWidth - 325, Math.max(12, rect.left + rect.width / 2 + 14));
    const top = Math.max(16, rect.top - 14);
    tip.style.left = `${left}px`;
    tip.style.top = `${top}px`;
  }

  function hideFloatingTip() {
    const tip = document.getElementById("ir-floating-tooltip");
    if (tip) tip.classList.remove("visible");
  }

  function initFloatingSvgTooltip() {
    const tip = document.getElementById("ir-floating-tooltip");
    if (!tip) return;

    document.addEventListener("mouseover", e => {
      const node = e.target && e.target.closest ? e.target.closest("[data-tip]") : null;
      if (!node) return;
      tip.textContent = node.getAttribute("data-tip") || "";
      tip.classList.add("visible");
    });

    document.addEventListener("mousemove", e => {
      if (!tip.classList.contains("visible") || activeDemoRunningKey) return;
      const node = e.target && e.target.closest ? e.target.closest("[data-tip]") : null;
      if (!node) {
        tip.classList.remove("visible");
        return;
      }
      const x = Math.min(window.innerWidth - 325, e.clientX + 16);
      const y = Math.max(14, e.clientY - 28);
      tip.style.left = `${x}px`;
      tip.style.top = `${y}px`;
    });

    document.addEventListener("mouseout", e => {
      if (activeDemoRunningKey) return;
      const node = e.target && e.target.closest ? e.target.closest("[data-tip]") : null;
      if (node) tip.classList.remove("visible");
    });
  }

  function animateSliderValue(sliderEl, fromVal, toVal, durationMs) {
    if (!sliderEl) return;
    const start = performance.now();
    function tick(now) {
      const t = Math.min(1, (now - start) / durationMs);
      const eased = 1 - Math.pow(1 - t, 3);
      const cur = fromVal + (toVal - fromVal) * eased;
      sliderEl.value = String(cur);
      sliderEl.dispatchEvent(new Event("input", { bubbles: true }));
      if (t < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  function moveVirtualCursorTo(targetEl, tipHtml) {
    const cursor = document.getElementById("virtual-demo-cursor");
    if (!cursor || !targetEl) return;
    targetEl.scrollIntoView({ behavior: "smooth", block: "center" });

    // 等平滑捲動穩定後取得視窗座標並滑動虛擬游標
    const tId = setTimeout(() => {
      const rect = targetEl.getBoundingClientRect();
      const cx = Math.max(20, Math.min(window.innerWidth - 40, rect.left + Math.min(rect.width * 0.45, 160)));
      const cy = Math.max(20, Math.min(window.innerHeight - 40, rect.top + Math.min(rect.height * 0.45, 90)));
      cursor.classList.add("active");
      cursor.style.left = `${cx}px`;
      cursor.style.top = `${cy}px`;

      const clickTimer = setTimeout(() => {
        cursor.classList.remove("clicking");
        void cursor.offsetWidth;
        cursor.classList.add("clicking");
        if (tipHtml) {
          showFloatingTipAtRect(rect, tipHtml);
        }
      }, 480);
      activeDemoTimers.push(clickTimer);
    }, 260);
    activeDemoTimers.push(tId);
  }

  function clearDemoVisualEffects() {
    document.querySelectorAll(".demo-focus-pulse").forEach(el => el.classList.remove("demo-focus-pulse"));
    document.querySelectorAll(".demo-row-highlight").forEach(el => el.classList.remove("demo-row-highlight"));
    document.querySelectorAll(".step-pill.active-step").forEach(el => el.classList.remove("active-step"));
    hideFloatingTip();
  }

  function stopLiveDemo() {
    activeDemoTimers.forEach(t => clearTimeout(t));
    activeDemoTimers = [];
    activeDemoRunningKey = null;
    clearDemoVisualEffects();

    const cursor = document.getElementById("virtual-demo-cursor");
    if (cursor) cursor.classList.remove("active", "clicking");

    const toast = document.getElementById("live-demo-toast");
    if (toast) toast.classList.remove("visible");

    document.querySelectorAll("[data-demo-action]").forEach(btn => {
      btn.classList.remove("btn-demo-playing");
      const key = btn.getAttribute("data-demo-action");
      const labels = {
        m1: "▶ 動態示範本頁操作",
        m2: "▶ 動態示範本頁操作",
        m3: "▶ 動態示範本頁操作",
        m4: "▶ 動態示範滑桿試算",
        m5: "▶ 動態示範勾選連動",
        m6: "▶ 動態示範報告匯入與派單"
      };
      btn.textContent = labels[key] || "▶ 動態示範本頁操作";
    });
  }

  function highlightCardAndPill(cardId, pillKey) {
    clearDemoVisualEffects();
    if (pillKey) {
      const pill = document.querySelector(`[data-step-demo="${pillKey}"]`);
      if (pill) pill.classList.add("active-step");
    }
    const card = typeof cardId === "string" ? document.getElementById(cardId) : cardId;
    if (card) card.classList.add("demo-focus-pulse");
    return card;
  }

  // 建立各頁完整 3 步實境動畫腳本
  const MODULE_DEMO_SCRIPTS = {
    m1: {
      tab: "tab-source",
      steps: [
        {
          pill: "m1-1",
          badge: "M1 動態示範｜步驟 1 / 3",
          text: "① 自動切換戰略分群選單至「高報名低轉換潛力校」，鎖定道明、溪湖、屏女、屏中...",
          run: () => {
            const segSel = document.getElementById("sel-gis-segment");
            segSel.value = "高報名低轉換潛力校";
            segSel.dispatchEvent(new Event("change"));
            highlightCardAndPill("gis-card", "m1-1");
            moveVirtualCursorTo(segSel, "<strong>步驟 1：篩選戰略分群</strong><br/>自動篩出全校高報名低轉換潛力高中職");
          }
        },
        {
          pill: "m1-2",
          badge: "M1 動態示範｜步驟 2 / 3",
          text: "② 自動點選定位「高雄市私立道明高級中學」（5年報名 190 人次全校第 2 高，轉換率僅 13.2%）...",
          run: () => {
            state.selectedSchoolId = "SCH-DM";
            refreshGisMarkersAndList();
            const dm = DATA.source_matrix_8counties.gis_schools.find(s => s.id === "SCH-DM");
            if (dm && state.leafletMap && state.gisMapMode !== "radar_svg") {
              state.leafletMap.setView([dm.lat, dm.lng], 12, { animate: true });
            }
            highlightCardAndPill("gis-card", "m1-2");
            const dmRow = document.querySelector('[data-row-school="SCH-DM"]') || document.getElementById("gis-map");
            if (dmRow && dmRow.tagName === "TR") dmRow.classList.add("demo-row-highlight");
            moveVirtualCursorTo(dmRow, "<strong>步驟 2：定位重點學校</strong><br/>道明中學距本校 7.7 km，5年報名 190 人次 → 就讀 25 人");
          }
        },
        {
          pill: "m1-3",
          badge: "M1 動態示範｜步驟 3 / 3",
          text: "③ 右上側邊欄即時彈出單系精準投放行動：一階放榜 48h 認養教師 LINE 鎖定＋單系實驗室參訪！",
          run: () => {
            const box = highlightCardAndPill("gis-school-detail", "m1-3");
            moveVirtualCursorTo(box, "<strong>步驟 3：檢視單系行動方案</strong><br/>連動《招生宣傳經費注意事項》150元/人體驗營與交通補助");
          }
        }
      ]
    },
    m2: {
      tab: "tab-funnel",
      steps: [
        {
          pill: "m2-1",
          badge: "M2 動態示範｜步驟 1 / 3",
          text: "① 自動由頂部選單鑽取至「職業安全衛生系」，展開該系專屬五階漏斗斷點預警卡（普高申請缺位警示）...",
          run: () => {
            const colSel = document.getElementById("sel-college");
            const deptSel = document.getElementById("sel-dept");
            colSel.value = "COL_ELS";
            colSel.dispatchEvent(new Event("change"));
            deptSel.value = "OSH";
            deptSel.dispatchEvent(new Event("change"));
            const grid = highlightCardAndPill("funnel-pipelines-grid", "m2-1");
            moveVirtualCursorTo(grid, "<strong>步驟 1：單系五階漏斗鑽取</strong><br/>職安系甄選轉換率達 34.5%（全校19.8%），惟普高申請名額為 0！");
          }
        },
        {
          pill: "m2-2",
          badge: "M2 動態示範｜步驟 2 / 3",
          text: "② 虛擬游標移至競校流向桑基圖色帶，即時解析正備取放棄生流向長庚科大（合占 424 人次）...",
          run: () => {
            highlightCardAndPill("sankey-card", "m2-2");
            const sankeyPath = document.querySelector('[data-sankey-idx="0"]') || document.getElementById("chart-competitor-sankey");
            moveVirtualCursorTo(sankeyPath, "<strong>步驟 2：競校流向解析</strong><br/>護理與助產流失 → 長庚科大 298 人次（全校流向長庚共 424 人次居首）");
          }
        },
        {
          pill: "m2-3",
          badge: "M2 動態示範｜步驟 3 / 3",
          text: "③ 自動拖曳「早鳥推薦覆蓋率」滑桿（34% → 68%）與回測校正項 δ_R，即時重算 116 預估註冊增量！",
          run: () => {
            const card = highlightCardAndPill("eb-card", "m2-3");
            const slider = document.getElementById("slider-eb-cov");
            moveVirtualCursorTo(slider || card, "<strong>步驟 3：早鳥勝算比動態試算</strong><br/>OR = 3.47 (p &lt; .001)，拉升第二波覆蓋率帶動實際註冊顯著成長！");
            animateSliderValue(slider, 34, 68, 1300);
            animateSliderValue(document.getElementById("slider-delta-r"), -2, 4.0, 1300);
          }
        }
      ]
    },
    m3: {
      tab: "tab-retention",
      steps: [
        {
          pill: "m3-1",
          badge: "M3 動態示範｜步驟 1 / 3",
          text: "① 虛擬游標移至左圖 S1–S8 折線關鍵節點，檢視大一 S1(94.32%) → S3(84.31%) 黃金攔截區 (-10.01pp)...",
          run: () => {
            highlightCardAndPill("s1s8-card", "m3-1");
            const s1Node = document.querySelector('[data-ret-node="all_school_pct-0"]');
            const s3Node = document.querySelector('[data-ret-node="all_school_pct-2"]');
            const fallback = document.getElementById("chart-s1-s8-curve");
            moveVirtualCursorTo(s1Node || fallback, "<strong>S1 大一上留存率：94.32%</strong><br/>首次休學高峰 45.44% 集中於此學期，須於第 4–6 週前移預警！");
            const subTimer = setTimeout(() => {
              if (s3Node) {
                moveVirtualCursorTo(s3Node, "<strong>S3 大二上留存率：84.31% (-10.01pp)</strong><br/>首次退學高峰 34.22% 爆發於 S3 註冊關卡，須啟動休學期滿前30日個管！");
              }
            }, 1150);
            activeDemoTimers.push(subTimer);
          }
        },
        {
          pill: "m3-2",
          badge: "M3 動態示範｜步驟 2 / 3",
          text: "② 虛擬游標移至右圖「日四技生源學校四象限散佈圖」，對比右上標竿校（岡山90%）與右下高流失警戒校（中山工商70.3%）...",
          run: () => {
            highlightCardAndPill("school-quad-card", "m3-2");
            const quadCircles = document.querySelectorAll("#chart-school-quadrant circle[data-quad-idx]");
            const firstPt = quadCircles[0] || document.getElementById("chart-school-quadrant");
            moveVirtualCursorTo(firstPt, "<strong>第 I 象限標竿種子校（右上綠區）</strong><br/>岡山高中 90.0%、屏榮 89.3%、小港 88.9% → 優先核配 150元/人體驗營！");
            const subTimer = setTimeout(() => {
              const warnPt = quadCircles[Math.min(16, quadCircles.length - 1)];
              if (warnPt) {
                moveVirtualCursorTo(warnPt, "<strong>第 III 象限高生源高流失校（右下紅區）</strong><br/>中山工商 70.3%、樹德家商 53.5% → 不縮減招生，首週 UCAN＋家族共讀！");
              }
            }, 1150);
            activeDemoTimers.push(subTimer);
          }
        },
        {
          pill: "m3-3",
          badge: "M3 動態示範｜步驟 3 / 3",
          text: "③ 自動捲動對照橘底「辛普森悖論分層表（揭露中彰投苗日四技 24.24% 退學真相）」與「S1 單科紅燈退學翻倍效應」！",
          run: () => {
            highlightCardAndPill("simpson-card", "m3-3");
            const earlyCard = document.getElementById("early-warn-card");
            if (earlyCard) earlyCard.classList.add("demo-focus-pulse");
            const simpsonRows = document.querySelectorAll("#tbody-simpson tr");
            if (simpsonRows[1]) simpsonRows[1].classList.add("demo-row-highlight");
            const ewRows = document.querySelectorAll("#tbody-early-warning tr");
            if (ewRows[1]) ewRows[1].classList.add("demo-row-highlight");
            moveVirtualCursorTo(simpsonRows[1] || document.getElementById("simpson-card"), "<strong>破解辛普森悖論＋單科紅燈效應</strong><br/>中彰投苗日四技退學達 24.24%（離島 32%）；大一 1 科不及格退學率即翻 2.1 倍！");
          }
        }
      ]
    },
    m4: {
      tab: "tab-simulator",
      steps: [
        {
          pill: "m4-1",
          badge: "M4 動態示範｜步驟 1 / 3",
          text: "① 自動拖曳 What-If 滑桿：移撥 85 名高流失缺額至普高申請、45 名重啟 1+4 國際專修部...",
          run: () => {
            highlightCardAndPill("whatif-card", "m4-1");
            const sGen = document.getElementById("sim-shift-gen");
            const sIntl = document.getElementById("sim-shift-intl");
            moveVirtualCursorTo(sGen, "<strong>步驟 1：拖曳名額流用滑桿</strong><br/>模擬新闢保營(15)、職安(12)、高長(10)等普高申請與重啟國專部");
            animateSliderValue(sGen, 15, 85, 1300);
            animateSliderValue(sIntl, 10, 45, 1300);
          }
        },
        {
          pill: "m4-2",
          badge: "M4 動態示範｜步驟 2 / 3",
          text: "② 檢視下方即時跳升之 4 張試算指標卡：普高申請突破 190 人目標、準時畢業淨增、退學減少與 30% 動態招生基金！",
          run: () => {
            const res = highlightCardAndPill("whatif-results", "m4-2");
            moveVirtualCursorTo(res, "<strong>步驟 2：邊際效益即時試算結果</strong><br/>每百名額移入普高申請可淨增約 30 名準時畢業生、減少 10 名退學！");
          }
        },
        {
          pill: "m4-3",
          badge: "M4 動態示範｜步驟 3 / 3",
          text: "③ 切換管道品質四象限學制篩選至「日四技」，清楚盤點右上綠區優勢管道（普高申請 69.27% 準時畢）與左下警戒區！",
          run: () => {
            highlightCardAndPill("channel-quad-card", "m4-3");
            const sel = document.getElementById("sel-channel-prog");
            sel.value = "日四技";
            sel.dispatchEvent(new Event("change"));
            moveVirtualCursorTo(sel, "<strong>步驟 3：管道品質四象限篩選</strong><br/>日四技普高申請（退學13.41%、準時畢69.27%）穩居第 I 象限優勢區！");
          }
        }
      ]
    },
    m5: {
      tab: "tab-regulation",
      steps: [
        {
          pill: "m5-1",
          badge: "M5 動態示範｜步驟 1 / 3",
          text: "① 自動定位下方橘底標示「逾 9–11 年未修」之 4 項 115-2 最優先修訂法規...",
          run: () => {
            highlightCardAndPill("reg-table-card", "m5-1");
            state.regSimulatedDone.clear();
            drawRegulationAndKpiTables();
            const firstRow = document.querySelector("#tbody-regulations tr");
            if (firstRow) firstRow.classList.add("demo-row-highlight");
            moveVirtualCursorTo(firstRow || document.getElementById("reg-table-card"), "<strong>步驟 1：鎖定橘底逾期法規</strong><br/>《學生學業成績預警實施要點》自 104.09.30 起已逾 11.2 年未修！");
          }
        },
        {
          pill: "m5-2",
          badge: "M5 動態示範｜步驟 2 / 3",
          text: "② 自動逐一勾選左側「模擬通過」核取方塊，將 4 項橘底優先法規與新訂辦法納入修訂完成...",
          run: () => {
            highlightCardAndPill("reg-table-card", "m5-2");
            const ids = ["REG-01", "REG-02", "REG-03", "REG-04", "REG-13"];
            ids.forEach((id, idx) => {
              const t = setTimeout(() => {
                state.regSimulatedDone.add(id);
                drawRegulationAndKpiTables();
                const chk = document.querySelector(`[data-reg-check="${id}"]`);
                if (idx === 0 && chk) {
                  moveVirtualCursorTo(chk, "<strong>步驟 2：模擬審議通過勾選</strong><br/>逐項勾選完成修訂，即時觸發校發指標重算！");
                }
              }, idx * 320);
              activeDemoTimers.push(t);
            });
          }
        },
        {
          pill: "m5-3",
          badge: "M5 動態示範｜步驟 3 / 3",
          text: "③ 捲動回上方校發 KPI 燈號區：「KPI 6-1 逾2年未修法規完成修訂率」已即時跳升並轉為綠燈達標！",
          run: () => {
            const kpiGrid = highlightCardAndPill("kpi-cards-115-117", "m5-3");
            const kpiCards = kpiGrid ? kpiGrid.querySelectorAll(".kpi-card") : [];
            const targetKpi = kpiCards[4] || kpiGrid;
            if (targetKpi) targetKpi.classList.add("demo-focus-pulse");
            moveVirtualCursorTo(targetKpi, "<strong>步驟 3：校發 KPI 即時轉綠燈！</strong><br/>法規修訂狀態與 115–117 校務發展計畫 KPI 達成率形成動態閉環");
          }
        }
      ]
    },
    m6: {
      tab: "tab-workflow",
      steps: [
        {
          pill: "m6-1",
          badge: "M6 動態示範｜步驟 1 / 3",
          text: "① 點擊「🧪 載入 116 學年報告範例」，示範將新年度 IR 專責招生報告匯入並解析出結構化診斷條目...",
          run: () => {
            highlightCardAndPill("report-import-hub", "m6-1");
            const sampleBtn = document.getElementById("btn-load-116-sample");
            moveVirtualCursorTo(sampleBtn, "<strong>步驟 1：匯入年度 IR 專責報告</strong><br/>支援 .docx / .csv / .json / .md 智慧擷取院系與數據指標！");
            const t = setTimeout(() => sampleBtn.click(), 650);
            activeDemoTimers.push(t);
          }
        },
        {
          pill: "m6-2",
          badge: "M6 動態示範｜步驟 2 / 3",
          text: "② 點擊「💾 確認寫入年度 IR 專責報告資料庫」，自動歸檔報告並同步生成 116 學年度各系 IR 診斷單！",
          run: () => {
            highlightCardAndPill("findings-db-card", "m6-2");
            const commitBtn = document.getElementById("btn-commit-import");
            moveVirtualCursorTo(commitBtn || document.getElementById("findings-db-card"), "<strong>步驟 2：入庫並自動轉立診斷單</strong><br/>報告發現直接成為單系 IR 診斷單之關聯母庫！");
            const t = setTimeout(() => {
              if (state.pendingImportBundle) commitPendingImport();
            }, 750);
            activeDemoTimers.push(t);
          }
        },
        {
          pill: "m6-3",
          badge: "M6 動態示範｜步驟 3 / 3",
          text: "③ 捲動至「單系 IR 診斷單號追蹤制」，檢視附帶「116學年｜RPT-116-PREVIEW」來源溯源標籤之新派工單！",
          run: () => {
            highlightCardAndPill("ticket-card", "m6-3");
            const firstTr = document.querySelector("#tbody-tickets tr");
            if (firstTr) firstTr.classList.add("demo-row-highlight");
            moveVirtualCursorTo(firstTr || document.getElementById("ticket-card"), "<strong>步驟 3：雙向溯源與跨年管考</strong><br/>點擊來源報告編號即可反查原始報告發現，並可匯出 JSON/CSV 備份！");
          }
        }
      ]
    }
  };

  function runModuleLiveDemo(demoKey, singleStepIdx) {
    // 若點擊正在播放的同一模組按鈕，則立即停止演練
    if (activeDemoRunningKey === demoKey && singleStepIdx === undefined) {
      stopLiveDemo();
      return;
    }

    stopLiveDemo();

    if (demoKey === "drilldown") {
      activeDemoRunningKey = "drilldown";
      const colSel = document.getElementById("sel-college");
      const deptSel = document.getElementById("sel-dept");
      colSel.value = "COL_MHS";
      colSel.dispatchEvent(new Event("change"));
      moveVirtualCursorTo(deptSel, "<strong>全域四層鑽取示範</strong><br/>切換至「醫學與健康學院 ＞ 保健營養系」");
      const t1 = setTimeout(() => {
        deptSel.value = "HN";
        deptSel.dispatchEvent(new Event("change"));
        highlightCardAndPill("context-banner", null);
      }, 650);
      const t2 = setTimeout(() => stopLiveDemo(), 3200);
      activeDemoTimers.push(t1, t2);
      return;
    }

    const scenario = MODULE_DEMO_SCRIPTS[demoKey];
    if (!scenario) return;

    activeDemoRunningKey = demoKey;
    switchTab(scenario.tab);

    const activeBtn = document.querySelector(`[data-demo-action="${demoKey}"]`);
    if (activeBtn) {
      activeBtn.classList.add("btn-demo-playing");
      activeBtn.textContent = "⏹ 停止示範 (自動演練中...)";
    }

    const toast = document.getElementById("live-demo-toast");
    const toastBadge = document.getElementById("live-demo-step-badge");
    const toastText = document.getElementById("live-demo-text");
    const toastProg = document.getElementById("live-demo-progress");
    toast.classList.add("visible");

    const stepsToPlay = singleStepIdx !== undefined ? [scenario.steps[singleStepIdx]] : scenario.steps;
    const stepDuration = 2700;

    stepsToPlay.forEach((st, idx) => {
      const timer = setTimeout(() => {
        toastBadge.textContent = st.badge;
        toastText.textContent = st.text;
        toastProg.style.width = `${Math.round(((idx + 1) / stepsToPlay.length) * 100)}%`;
        st.run();
      }, idx * stepDuration);
      activeDemoTimers.push(timer);
    });

    const endTimer = setTimeout(() => {
      stopLiveDemo();
    }, stepsToPlay.length * stepDuration + 600);
    activeDemoTimers.push(endTimer);
  }

  // 7步實境聚光燈導覽設定
  const TOUR_STEPS = [
    {
      tab: "tab-source",
      targetId: "drilldown-bar",
      demoKey: "drilldown",
      title: "Step 1｜全域「學院 → 系科 → 學制分層」連動控制列",
      desc: "由左至右依序選擇「Tier 2 學院」與「Tier 3 系科」，全系統指標橫幅、M2 五階漏斗預警卡與 M6 單系診斷單會自動切換至該系；右側「強制學制分層」則鎖定學制比較，防止辛普森悖論誤導決策。"
    },
    {
      tab: "tab-source",
      targetId: "gis-card",
      demoKey: "m1",
      title: "Step 2｜M1 八縣市 GIS 圖台與「四種底圖模式」一鍵切換",
      desc: "右上角可自由切換「國土測繪電子地圖、正射衛星影像、Esri 街道圖、戰略同心圓雷達（免網路）」；選取距離圈或分群後，點擊地圖圓點或右側校名，右上側邊欄即顯示該校轉換率與單系投放行動。"
    },
    {
      tab: "tab-funnel",
      targetId: "eb-card",
      demoKey: "m2",
      title: "Step 3｜M2 五階漏斗、競校桑基圖與早鳥動態檢定滑桿",
      desc: "上方可檢視單系五階漏斗斷點（如普高申請缺位 5 系），左下方桑基圖追蹤放棄生流向長庚/弘光/嘉藥，右下方拖曳滑桿即可即時試算早鳥推薦覆蓋率提升至 65% 後之 116 預估註冊人數。"
    },
    {
      tab: "tab-retention",
      targetId: "simpson-card",
      demoKey: "m3",
      title: "Step 4｜M3 雙軌穩定度、生源四象限與辛普森悖論破解",
      desc: "上方呈現 S1→S3 大一黃金攔截區與生源學校四象限散佈圖；下方橘底標示「辛普森悖論」實證（揭露日四技跨區高退學真相）及壓低 S1 64% 未預警缺口之三階段智慧預警機制。"
    },
    {
      tab: "tab-simulator",
      targetId: "whatif-card",
      demoKey: "m4",
      title: "Step 5｜M4 管道品質四象限與名額流用 What-If 動態模擬器",
      desc: "左右拖曳 4 組滑桿模擬「甄選/聯登高流失名額移撥至普高申請（含新闢保營・職安・高長）」與「重啟 1+4 國專部」，下方 4 張燈號卡即時跳動顯示準時畢業淨增人數、退學減少數與 30% 招生基金加碼額！"
    },
    {
      tab: "tab-regulation",
      targetId: "reg-table-card",
      demoKey: "m5",
      title: "Step 6｜M5 12+1 法規修訂勾選模擬 × 115–117 校發 KPI 連動",
      desc: "表格橘底醒目標示逾 8–11 年未修之 4 項優先法規；直接勾選最左欄「模擬通過」核取方塊，上方「KPI 6-1 逾2年未修法規完成修訂率」進度條將即時躍升並轉為綠燈！"
    },
    {
      tab: "tab-workflow",
      targetId: "report-import-hub",
      demoKey: "m6",
      title: "Step 7｜M6 年度 IR 專責報告匯入口 × 診斷資料庫與單系派單閉環",
      desc: "每年完成之 IR 專責招生報告（支援 .docx / .csv / .json / .md）可由此匯入歸檔，自動擷取院系與實證數據寫入「診斷發現資料庫」，並一鍵轉立具報告溯源編號之「單系 IR 診斷單」跨年追蹤！"
    }
  ];

  function clearTourHighlight() {
    document.querySelectorAll(".tour-highlight-target").forEach(el => {
      el.classList.remove("tour-highlight-target");
    });
  }

  function renderTourStep(index) {
    const pop = document.getElementById("tour-popover");
    if (index < 0 || index >= TOUR_STEPS.length) {
      clearTourHighlight();
      pop.classList.remove("open");
      state.tourIndex = -1;
      return;
    }

    stopLiveDemo();
    state.tourIndex = index;
    const step = TOUR_STEPS[index];
    switchTab(step.tab);
    clearTourHighlight();

    const target = document.getElementById(step.targetId);
    if (target) {
      target.classList.add("tour-highlight-target");
      target.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    document.getElementById("tour-step-tag").textContent = `🧭 實境動態導覽 Step ${index + 1} / ${TOUR_STEPS.length}`;
    document.getElementById("tour-title").textContent = step.title;
    document.getElementById("tour-desc").textContent = step.desc;
    document.getElementById("tour-dots").innerHTML = TOUR_STEPS.map((_, i) =>
      `<span class="tour-dot ${i <= index ? "active" : ""}"></span>`
    ).join("");

    document.getElementById("btn-tour-prev").disabled = index === 0;
    document.getElementById("btn-tour-next").textContent = index === TOUR_STEPS.length - 1 ? "完成導覽 ✓" : "下一步 ▶";

    pop.classList.add("open");
    pop.style.right = "24px";
    pop.style.bottom = "24px";
    pop.style.left = "auto";
    pop.style.top = "auto";
  }

  function initTourAndGuideSystem() {
    const modal = document.getElementById("guide-modal");
    const openGuideBtn = document.getElementById("btn-open-guide");
    const closeGuideBtn = document.getElementById("btn-close-guide");
    const videoModal = document.getElementById("video-modal");
    const openVideoBtn = document.getElementById("btn-open-video");
    const closeVideoBtn = document.getElementById("btn-close-video");
    const videoPlayer = document.getElementById("tutorial-video-player");
    const startTourBtn = document.getElementById("btn-start-tour");
    const guideLaunchTourBtn = document.getElementById("btn-guide-launch-tour");
    const stopDemoBtn = document.getElementById("btn-stop-live-demo");

    function closeVideoModal() {
      if (!videoModal) return;
      videoModal.classList.remove("open");
      if (videoPlayer && !videoPlayer.paused) videoPlayer.pause();
    }

    if (openVideoBtn && videoModal) {
      openVideoBtn.addEventListener("click", () => {
        stopLiveDemo();
        renderTourStep(-1);
        modal.classList.remove("open");
        videoModal.classList.add("open");
        if (videoPlayer) {
          videoPlayer.play().catch(() => {});
        }
      });
    }

    if (closeVideoBtn) {
      closeVideoBtn.addEventListener("click", closeVideoModal);
    }

    if (videoModal) {
      videoModal.addEventListener("click", e => {
        if (e.target === videoModal) closeVideoModal();
      });
    }

    document.querySelectorAll("[data-video-seek]").forEach(btn => {
      btn.addEventListener("click", () => {
        const sec = parseFloat(btn.getAttribute("data-video-seek") || "0");
        if (videoPlayer && !isNaN(sec)) {
          videoPlayer.currentTime = sec;
          videoPlayer.play().catch(() => {});
        }
      });
    });

    if (stopDemoBtn) {
      stopDemoBtn.addEventListener("click", () => stopLiveDemo());
    }

    openGuideBtn.addEventListener("click", () => {
      stopLiveDemo();
      closeVideoModal();
      renderTourStep(-1);
      modal.classList.add("open");
    });

    closeGuideBtn.addEventListener("click", () => {
      modal.classList.remove("open");
    });

    modal.addEventListener("click", e => {
      if (e.target === modal) modal.classList.remove("open");
    });

    document.addEventListener("keydown", e => {
      if (e.key === "Escape") {
        modal.classList.remove("open");
        closeVideoModal();
        renderTourStep(-1);
        stopLiveDemo();
      }
    });

    startTourBtn.addEventListener("click", () => {
      modal.classList.remove("open");
      renderTourStep(0);
    });

    guideLaunchTourBtn.addEventListener("click", () => {
      modal.classList.remove("open");
      renderTourStep(0);
    });

    document.getElementById("btn-tour-prev").addEventListener("click", () => {
      if (state.tourIndex > 0) renderTourStep(state.tourIndex - 1);
    });

    document.getElementById("btn-tour-next").addEventListener("click", () => {
      if (state.tourIndex < TOUR_STEPS.length - 1) renderTourStep(state.tourIndex + 1);
      else renderTourStep(-1);
    });

    document.getElementById("btn-tour-close").addEventListener("click", () => {
      renderTourStep(-1);
    });

    document.getElementById("btn-tour-demo").addEventListener("click", () => {
      if (state.tourIndex >= 0 && state.tourIndex < TOUR_STEPS.length) {
        clearTourHighlight();
        runModuleLiveDemo(TOUR_STEPS[state.tourIndex].demoKey);
      }
    });

    // 綁定各模組頂部「▶ 動態示範本頁操作」按鈕
    document.querySelectorAll("[data-demo-action]").forEach(btn => {
      btn.addEventListener("click", () => {
        runModuleLiveDemo(btn.getAttribute("data-demo-action"));
      });
    });

    // 綁定各模組頂部「① ② ③ 步驟膠囊」可單獨點擊直接演練該步驟！
    document.querySelectorAll("[data-step-demo]").forEach(pill => {
      pill.addEventListener("click", () => {
        const raw = pill.getAttribute("data-step-demo") || "";
        const parts = raw.split("-");
        if (parts.length === 2) {
          const modKey = parts[0];
          const stepIdx = parseInt(parts[1], 10) - 1;
          if (!isNaN(stepIdx)) {
            runModuleLiveDemo(modKey, stepIdx);
          }
        }
      });
    });

    // 綁定操作說明視窗內「🚀 帶我前往體驗...」按鈕
    document.querySelectorAll("[data-jump-tab]").forEach(btn => {
      btn.addEventListener("click", () => {
        modal.classList.remove("open");
        const targetTab = btn.getAttribute("data-jump-tab");
        const demo = btn.getAttribute("data-run-demo");
        switchTab(targetTab);
        if (demo) {
          setTimeout(() => runModuleLiveDemo(demo), 180);
        }
      });
    });
  }

  function safeRun(fn) {
    try {
      fn();
    } catch (err) {
      console.error("[Fooyin IR Navigator Init Warning]", err);
    }
  }

  // 啟動系統（具錯誤隔離保護，確保動態導覽與互動事件 100% 綁定成功）
  function bootApp() {
    safeRun(initGlobalControls);
    safeRun(initFloatingSvgTooltip);
    safeRun(initTourAndGuideSystem);
    safeRun(renderContextBanner);
    safeRun(renderSourceModule);
    safeRun(renderFunnelModule);
    safeRun(renderRetentionModule);
    safeRun(renderChannelSimulatorModule);
    safeRun(renderRegulationKpiModule);
    safeRun(renderWorkflowModule);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootApp);
  } else {
    bootApp();
  }
})();

