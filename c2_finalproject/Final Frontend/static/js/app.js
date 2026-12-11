/* =========================================================
   Meteo Intelligence — Modern AI Interactive Frontend Engine
   ========================================================= */

const state = {
  config: null,
  user: null,
  authMode: "login",
  wasBusy: false,
  lastCompletedTask: null,
  predictionRows: [],
  pollTimer: null,
  telemetry: null,
  bestAccuracy: null,
  radarLayers: { radar: true, wind: true, storms: true },
  radarMap: null,
  predictMap: null,
  predictClimate: null,
  lastChartSpecs: {},
  landingAnimId: null,
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const CHART_PALETTE = ["#38bdf8", "#34d399", "#f59e0b", "#fb7185", "#a78bfa", "#2dd4bf"];

const sfx = {
  hover: () => window.MeteoSound && window.MeteoSound.playHover(),
  click: () => window.MeteoSound && window.MeteoSound.playClick(),
  tab: () => window.MeteoSound && window.MeteoSound.playTab(),
  theme: (isLight) => window.MeteoSound && window.MeteoSound.playTheme(isLight),
  start: () => window.MeteoSound && window.MeteoSound.playStart(),
  success: () => window.MeteoSound && window.MeteoSound.playSuccess(),
  error: () => window.MeteoSound && window.MeteoSound.playError(),
  weather: (ev) => window.MeteoSound && window.MeteoSound.playWeatherAlert(ev),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function showToast(message, type = "success") {
  const container = $("#toast-container");
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.textContent = message;
  container.appendChild(toast);
  if (type === "error") sfx.error();
  setTimeout(() => {
    toast.style.opacity = "0";
    setTimeout(() => toast.remove(), 200);
  }, 3400);
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, options);
  const ct = res.headers.get("content-type") || "";
  const data = ct.includes("application/json") ? await res.json() : null;
  if (!res.ok) {
    throw new Error((data && data.error) || `Request failed (${res.status})`);
  }
  return data;
}

/* =========================================================
   Theme & Sound Controls
   ========================================================= */

function applyTheme(theme, playSound = false) {
  const t = theme === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", t);
  localStorage.setItem("meteo_theme", t);
  if (playSound) sfx.theme(t === "light");

  // Re-render any active canvas charts & gauges with updated theme colors
  if (state.telemetry) renderGauges(state.telemetry, state.bestAccuracy);
  Object.entries(state.lastChartSpecs).forEach(([canvasId, spec]) => {
    const el = document.getElementById(canvasId);
    if (el && spec) drawCanvasChart(el, spec, false);
  });
}

function syncSoundButton() {
  const btn = $("#btn-sound-toggle");
  const lbl = $("#sound-label");
  if (!btn || !window.MeteoSound) return;
  const on = window.MeteoSound.isEnabled();
  btn.classList.toggle("active", on);
  if (lbl) lbl.textContent = on ? "SFX On" : "SFX Off";
}

/* =========================================================
   Landing Page Atmospheric Particle Canvas
   ========================================================= */

function initLandingParticles() {
  const canvas = $("#landing-bg-canvas");
  if (!canvas || state.landingAnimId) return;
  const ctx = canvas.getContext("2d");

  const resize = () => {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  };
  resize();
  window.addEventListener("resize", resize);

  const count = 42;
  const nodes = Array.from({ length: count }, () => ({
    x: Math.random() * canvas.width,
    y: Math.random() * canvas.height,
    vx: (Math.random() - 0.5) * 0.45,
    vy: (Math.random() - 0.5) * 0.45,
    r: 1.5 + Math.random() * 2,
  }));

  const frame = () => {
    const authHidden = $("#auth-view")?.classList.contains("hidden");
    if (!authHidden) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const dotColor = isLight ? "rgba(2, 132, 199, 0.35)" : "rgba(56, 189, 248, 0.45)";
      const lineBase = isLight ? "2, 132, 199" : "56, 189, 248";

      for (let i = 0; i < nodes.length; i++) {
        const n = nodes[i];
        n.x += n.vx;
        n.y += n.vy;
        if (n.x < 0 || n.x > canvas.width) n.vx *= -1;
        if (n.y < 0 || n.y > canvas.height) n.vy *= -1;

        ctx.fillStyle = dotColor;
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
        ctx.fill();

        for (let j = i + 1; j < nodes.length; j++) {
          const m = nodes[j];
          const dx = n.x - m.x;
          const dy = n.y - m.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 145) {
            const alpha = (1 - dist / 145) * 0.16;
            ctx.strokeStyle = `rgba(${lineBase}, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(n.x, n.y);
            ctx.lineTo(m.x, m.y);
            ctx.stroke();
          }
        }
      }
    }
    state.landingAnimId = requestAnimationFrame(frame);
  };
  state.landingAnimId = requestAnimationFrame(frame);
}

function animateNumber(el, target, suffix = "", decimals = 0) {
  if (!el || target == null || Number.isNaN(Number(target))) return;
  const end = Number(target);
  const start = 0;
  const dur = 650;
  const t0 = performance.now();
  const step = (now) => {
    const p = Math.min(1, (now - t0) / dur);
    const eased = 1 - Math.pow(1 - p, 3);
    const val = start + (end - start) * eased;
    el.textContent = `${decimals > 0 ? val.toFixed(decimals) : Math.round(val).toLocaleString()}${suffix}`;
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/* =========================================================
   Animated Area Maps (India, USA, Global) & Climate Engine
   ========================================================= */

function initRadarAnimation() {
  if (!window.ClimateMaps) return;
  const radarCanvas = $("#radar-canvas");
  if (radarCanvas && !state.radarMap) {
    state.radarMap = new window.ClimateMaps.AreaMapRenderer(radarCanvas, {
      scope: "india",
      layers: state.radarLayers,
      isVisibleFn: () => $("#tab-radar")?.classList.contains("active"),
      onSelectStation: (st) => {
        updateStationPopup(st);
        syncClimatePills(st.event);
        sfx.weather(st.event);
      },
    });
    state.radarMap.start();
    const initial = window.ClimateMaps.MAP_PRESETS.india.stations[0];
    updateStationPopup(initial);
  }

  const predMapCanvas = $("#predict-map-canvas");
  if (predMapCanvas && !state.predictMap) {
    state.predictMap = new window.ClimateMaps.AreaMapRenderer(predMapCanvas, {
      scope: "india",
      layers: { radar: true, wind: true, storms: true },
      isVisibleFn: () => $("#tab-predict")?.classList.contains("active"),
      onSelectStation: (st) => {
        if (state.predictClimate) {
          state.predictClimate.setClimate(st.event, st.severity, st.name);
        }
        $("#predict-map-subtitle").textContent = `Station: ${st.name}`;
        $("#predict-climate-subtitle").textContent = `${st.event} simulation • Wind ${st.wind} • ${st.pressure}`;
        const badge = $("#predict-climate-badge");
        badge.className = `badge ${severityBadgeClass(st.severity)}`;
        badge.textContent = `${st.event} • ${st.severity}`;
        sfx.weather(st.event);
      },
    });
    state.predictMap.start();
  }

  const predClimateCanvas = $("#predict-climate-canvas");
  if (predClimateCanvas && !state.predictClimate) {
    state.predictClimate = new window.ClimateMaps.ClimateSceneAnimator(
      predClimateCanvas,
      () => $("#tab-predict")?.classList.contains("active")
    );
    state.predictClimate.start();
  }
}

function syncScopeButtons(groupSelector, scope) {
  $$(groupSelector + " .scope-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.scope === scope);
  });
}

function syncClimatePills(eventType) {
  $$(".climate-pill").forEach((p) => {
    p.classList.toggle("active", p.dataset.climate.toLowerCase() === String(eventType || "").toLowerCase());
  });
}

function updateStationPopup(st) {
  if (!st) return;
  $("#popup-station-name").textContent = st.name;
  $("#popup-station-meta").textContent =
    `${st.event} (${st.severity}) • Pressure: ${st.pressure || "1002 hPa"} • Wind: ${st.wind || "45 km/h"}`;
}

function renderGauges(telemetry, bestAcc) {
  const t = telemetry || {};
  const isLight = document.documentElement.getAttribute("data-theme") === "light";
  const textColor = isLight ? "#0f172a" : "#f1f5f9";
  const trackColor = isLight ? "rgba(15, 23, 42, 0.1)" : "rgba(148, 163, 184, 0.16)";

  const gauges = [
    { label: "Temperature", val: t.temperature_c ?? 0, max: 50, unit: "°C", color: "#f59e0b", sub: "Mean Surface" },
    { label: "Wind Speed", val: t.wind_kmh ?? 0, max: 160, unit: "km/h", color: "#38bdf8", sub: "Gust Telemetry" },
    { label: "Rainfall", val: t.rainfall_mm ?? 0, max: 200, unit: "mm", color: "#2dd4bf", sub: "24h Accumulation" },
    { label: "Pressure", val: t.pressure_hpa ?? 0, max: 1050, unit: "hPa", color: "#a78bfa", sub: "Synoptic MSLP" },
    { label: "Humidity", val: t.humidity_pct ?? 0, max: 100, unit: "%", color: "#34d399", sub: "Relative" },
    { label: "Best Accuracy", val: bestAcc ?? 0, max: 100, unit: "%", color: "#fb7185", sub: "DTCCP / Models" },
  ];

  const r = 34;
  const circ = 2 * Math.PI * r;
  $("#gauges-grid").innerHTML = gauges
    .map((g) => {
      const pct = Math.max(0, Math.min(1, Number(g.val) / g.max));
      const dash = (pct * circ).toFixed(1);
      const displayVal = Number(g.val) === 0 ? "—" : `${g.val}${g.unit}`;
      return `
        <div class="gauge-card glass">
          <span class="gauge-label">${escapeHtml(g.label)}</span>
          <svg width="88" height="88" viewBox="0 0 88 88">
            <circle cx="44" cy="44" r="${r}" fill="none" stroke="${trackColor}" stroke-width="7" />
            <circle class="gauge-arc" cx="44" cy="44" r="${r}" fill="none" stroke="${g.color}" stroke-width="7"
              stroke-linecap="round" stroke-dasharray="${dash} ${circ}"
              transform="rotate(-90 44 44)" />
            <text x="44" y="48" text-anchor="middle" fill="${textColor}" font-size="13" font-weight="700">${escapeHtml(displayVal)}</text>
          </svg>
          <span class="gauge-sub">${escapeHtml(g.sub)}</span>
        </div>`;
    })
    .join("");
}

/* =========================================================
   Interactive Theme-Aware Animated HTML5 Canvas Charts
   ========================================================= */

function getChartTheme() {
  const cs = getComputedStyle(document.documentElement);
  return {
    bg: cs.getPropertyValue("--chart-bg").trim() || "#081020",
    text: cs.getPropertyValue("--chart-text").trim() || "#f1f5f9",
    muted: cs.getPropertyValue("--chart-muted").trim() || "#94a3b8",
    grid: cs.getPropertyValue("--chart-grid").trim() || "rgba(148,163,184,0.12)",
  };
}

function attachChartTooltip(canvas) {
  if (!canvas || canvas._tooltipBound) return;
  canvas._tooltipBound = true;
  const tip = $("#chart-tooltip");
  if (!tip) return;

  canvas.addEventListener("mousemove", (e) => {
    const hits = canvas._chartHits || [];
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    const mx = (e.clientX - rect.left) * scaleX;
    const my = (e.clientY - rect.top) * scaleY;

    const hit = hits.find((h) => mx >= h.x && mx <= h.x + h.w && my >= h.y && my <= h.y + h.h);
    if (hit) {
      tip.textContent = hit.label;
      tip.style.left = `${e.clientX + 14}px`;
      tip.style.top = `${e.clientY - 12}px`;
      tip.classList.remove("hidden");
      canvas.style.cursor = "pointer";
    } else {
      tip.classList.add("hidden");
      canvas.style.cursor = "default";
    }
  });

  canvas.addEventListener("mouseleave", () => {
    tip.classList.add("hidden");
    canvas.style.cursor = "default";
  });
}

function drawCanvasChart(canvas, spec, animate = true) {
  if (!canvas || !spec) return;
  if (canvas.id) state.lastChartSpecs[canvas.id] = spec;
  attachChartTooltip(canvas);

  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  const duration = animate ? 460 : 0;
  const t0 = performance.now();

  if (canvas._animFrame) cancelAnimationFrame(canvas._animFrame);

  const renderFrame = (now) => {
    const progress = duration === 0 ? 1 : Math.min(1, (now - t0) / duration);
    const ease = 1 - Math.pow(1 - progress, 3);
    const theme = getChartTheme();
    const hits = [];

    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = theme.bg;
    ctx.fillRect(0, 0, w, h);

    ctx.fillStyle = theme.text;
    ctx.font = "700 14px 'Space Grotesk', 'Plus Jakarta Sans', sans-serif";
    ctx.textAlign = "left";
    ctx.fillText(spec.title || "", 18, 28);

    const pad = { top: 48, right: 24, bottom: 56, left: spec.type === "hbar" ? 138 : 54 };
    const pw = w - pad.left - pad.right;
    const ph = h - pad.top - pad.bottom;

    // Subtle horizontal grid lines
    if (spec.type === "bar" || spec.type === "grouped_metrics") {
      ctx.strokeStyle = theme.grid;
      ctx.lineWidth = 1;
      for (let g = 0; g <= 4; g++) {
        const gy = pad.top + (ph / 4) * g;
        ctx.beginPath();
        ctx.moveTo(pad.left, gy);
        ctx.lineTo(pad.left + pw, gy);
        ctx.stroke();
      }
    }

    if (spec.type === "bar" && spec.labels && spec.values) {
      const maxV = Math.max(1, ...spec.values) * 1.15;
      const bw = pw / spec.labels.length;
      spec.labels.forEach((lbl, i) => {
        const val = spec.values[i];
        const fullBh = (val / maxV) * ph;
        const bh = fullBh * ease;
        const x = pad.left + i * bw + bw * 0.16;
        const y = pad.top + ph - bh;
        const barW = Math.max(8, bw * 0.68);
        const color = CHART_PALETTE[i % CHART_PALETTE.length];

        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.roundRect ? ctx.roundRect(x, y, barW, bh, [6, 6, 0, 0]) : ctx.rect(x, y, barW, bh);
        ctx.fill();

        if (progress > 0.7) {
          ctx.fillStyle = theme.text;
          ctx.font = "700 11px 'JetBrains Mono', sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(String(val), x + barW / 2, y - 6);
        }

        ctx.fillStyle = theme.muted;
        ctx.font = "11px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = "center";
        const shortLbl = String(lbl).length > 12 ? String(lbl).slice(0, 11) + "…" : String(lbl);
        ctx.fillText(shortLbl, x + barW / 2, h - 22);

        hits.push({ x, y: pad.top, w: barW, h: ph, label: `${lbl}: ${val}` });
      });
      ctx.textAlign = "left";
    } else if (spec.type === "hbar" && spec.labels && spec.values) {
      const maxV = Math.max(1, ...spec.values) * 1.12;
      const items = spec.labels.slice(0, 15);
      const vals = spec.values.slice(0, 15);
      const rh = ph / items.length;
      items.forEach((lbl, i) => {
        const val = vals[i];
        const barW = (val / maxV) * pw * ease;
        const y = pad.top + i * rh + 3;
        const barH = Math.max(6, rh - 6);
        ctx.fillStyle = CHART_PALETTE[i % CHART_PALETTE.length];
        ctx.beginPath();
        ctx.roundRect ? ctx.roundRect(pad.left, y, barW, barH, [0, 5, 5, 0]) : ctx.rect(pad.left, y, barW, barH);
        ctx.fill();

        ctx.fillStyle = theme.muted;
        ctx.font = "11px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = "right";
        ctx.fillText(String(lbl).slice(0, 18), pad.left - 8, y + barH * 0.72);

        if (progress > 0.7) {
          ctx.textAlign = "left";
          ctx.fillStyle = theme.text;
          ctx.font = "700 11px 'JetBrains Mono', sans-serif";
          ctx.fillText(String(val), pad.left + barW + 6, y + barH * 0.72);
        }

        hits.push({ x: pad.left, y, w: pw, h: barH, label: `${lbl}: ${val}` });
      });
    } else if (spec.type === "heatmap") {
      const rows = spec.rows || [];
      const cols = spec.cols || [];
      const mat = spec.matrix || [];
      const maxV = Math.max(1, ...mat.flat());
      const cw = pw / Math.max(1, cols.length);
      const ch = ph / Math.max(1, rows.length);
      rows.forEach((rLbl, r) => {
        ctx.fillStyle = theme.muted;
        ctx.font = "11px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = "right";
        ctx.fillText(String(rLbl).slice(0, 14), pad.left + 36, pad.top + r * ch + ch / 2 + 4);
        cols.forEach((cLbl, c) => {
          const val = mat[r][c];
          const alpha = (0.15 + (val / maxV) * 0.8) * ease;
          const x = pad.left + 44 + c * (cw - 14);
          const y = pad.top + r * ch + 2;
          ctx.fillStyle = `rgba(56, 189, 248, ${alpha.toFixed(2)})`;
          ctx.fillRect(x, y, cw - 18, ch - 6);
          ctx.fillStyle = "#ffffff";
          ctx.textAlign = "center";
          ctx.font = "700 12px 'JetBrains Mono', sans-serif";
          ctx.fillText(String(val), x + (cw - 18) / 2, y + ch / 2 + 2);
          if (r === rows.length - 1) {
            ctx.fillStyle = theme.muted;
            ctx.font = "11px 'Plus Jakarta Sans', sans-serif";
            ctx.fillText(String(cLbl), x + (cw - 18) / 2, h - 22);
          }
          hits.push({ x, y, w: cw - 18, h: ch - 6, label: `${rLbl} × ${cLbl}: ${val}` });
        });
      });
      ctx.textAlign = "left";
    } else if (spec.type === "scatter") {
      const pts = spec.points || [];
      const xs = pts.map((p) => p.x);
      const ys = pts.map((p) => p.y);
      const minX = Math.min(...xs), maxX = Math.max(...xs) || 1;
      const minY = Math.min(...ys), maxY = Math.max(...ys) || 1;
      const groups = [...new Set(pts.map((p) => p.group))];
      pts.forEach((p) => {
        const gx = pad.left + ((p.x - minX) / Math.max(1, maxX - minX)) * pw;
        const gy = pad.top + ph - ((p.y - minY) / Math.max(1, maxY - minY)) * ph;
        ctx.fillStyle = CHART_PALETTE[groups.indexOf(p.group) % CHART_PALETTE.length];
        ctx.beginPath();
        ctx.arc(gx, gy, 3.8 * ease, 0, Math.PI * 2);
        ctx.fill();
        hits.push({
          x: gx - 5,
          y: gy - 5,
          w: 10,
          h: 10,
          label: `${p.group} | ${spec.xLabel || "X"}: ${p.x}, ${spec.yLabel || "Y"}: ${p.y}`,
        });
      });
      groups.forEach((g, idx) => {
        ctx.fillStyle = CHART_PALETTE[idx % CHART_PALETTE.length];
        ctx.fillRect(pad.left + idx * 110, h - 24, 10, 10);
        ctx.fillStyle = theme.muted;
        ctx.font = "11px 'Plus Jakarta Sans', sans-serif";
        ctx.fillText(g, pad.left + idx * 110 + 14, h - 15);
      });
    } else if (spec.type === "grouped_metrics") {
      const rows = spec.rows || [];
      const metrics = ["Accuracy", "Precision", "Recall", "F1Score"];
      const gw = pw / Math.max(1, rows.length);
      const bw = (gw * 0.72) / metrics.length;
      rows.forEach((r, i) => {
        metrics.forEach((m, mi) => {
          const val = Number(r[m] || 0);
          const bh = (val / 105) * ph * ease;
          const x = pad.left + i * gw + gw * 0.14 + mi * bw;
          const y = pad.top + ph - bh;
          const barW = Math.max(6, bw - 2);
          ctx.fillStyle = CHART_PALETTE[mi];
          ctx.beginPath();
          ctx.roundRect ? ctx.roundRect(x, y, barW, bh, [4, 4, 0, 0]) : ctx.rect(x, y, barW, bh);
          ctx.fill();
          hits.push({ x, y: pad.top, w: barW, h: ph, label: `${r.Algorithm} • ${m}: ${val.toFixed(2)}%` });
        });
        ctx.fillStyle = theme.text;
        ctx.font = "700 11px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(r.Algorithm, pad.left + i * gw + gw / 2, h - 26);
      });
      metrics.forEach((m, mi) => {
        ctx.fillStyle = CHART_PALETTE[mi];
        ctx.fillRect(pad.left + mi * 115, h - 14, 9, 9);
        ctx.fillStyle = theme.muted;
        ctx.font = "11px 'Plus Jakarta Sans', sans-serif";
        ctx.textAlign = "left";
        ctx.fillText(m, pad.left + mi * 115 + 13, h - 6);
      });
    }

    canvas._chartHits = hits;
    if (progress < 1) {
      canvas._animFrame = requestAnimationFrame(renderFrame);
    }
  };

  canvas._animFrame = requestAnimationFrame(renderFrame);
}

/* =========================================================
   UI State, Navigation & Polling
   ========================================================= */

function setAuthMode(mode, roleOverride = null) {
  state.authMode = mode;
  $("#tab-auth-login").classList.toggle("active", mode === "login");
  $("#tab-auth-signup").classList.toggle("active", mode === "signup");
  $("#signup-only-fields").classList.toggle("hidden", mode === "login");
  $("#auth-submit-btn").textContent =
    mode === "login" ? "Sign In to Command Center" : "Create Account in MongoDB";
  if (roleOverride) $("#auth-role").value = roleOverride;
}

function closeMobileSidebar() {
  $("#app-sidebar")?.classList.remove("open");
  $("#sidebar-backdrop")?.classList.add("hidden");
}

function switchTab(tabId, playSound = false) {
  $$(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
  $$(".sidebar-nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
  $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === tabId));
  closeMobileSidebar();
  if (playSound) sfx.tab();
}

function updateUserUI() {
  const user = state.user;
  const mobileBtn = $("#btn-mobile-menu");
  if (!user) {
    $("#auth-view").classList.remove("hidden");
    $("#workspace-view").classList.add("hidden");
    $("#user-pill").classList.add("hidden");
    if (mobileBtn) mobileBtn.classList.add("hidden");
    initLandingParticles();
    return;
  }
  $("#auth-view").classList.add("hidden");
  $("#workspace-view").classList.remove("hidden");
  $("#user-pill").classList.remove("hidden");
  if (mobileBtn) mobileBtn.classList.remove("hidden");
  $("#user-badge-text").textContent = `${user.full_name} • ${user.role}`;

  const isAdmin = state.config && user.role === state.config.admin_role;
  $("#admin-controls").classList.toggle("hidden", !isAdmin);

  initRadarAnimation();
  loadTelemetry();
  if (!isAdmin) switchTab("tab-predict");
}

function updateDbStats(stats) {
  if (!stats) return;
  $("#db-text").textContent = `MongoDB (${stats.mode}): ${stats.personnel_count} users`;
  $("#kpi-logs").textContent = `${stats.prediction_logs_count} logs`;
}

function setButtonsDisabled(disabled) {
  $$("#workspace-view .sidebar button:not(.sidebar-nav-btn), #btn-submit-live, #btn-radar-quick-run").forEach((b) => {
    b.disabled = disabled;
  });
  $$("#workspace-view .sidebar .file-btn").forEach((lbl) => {
    lbl.classList.toggle("disabled", disabled);
    const inp = lbl.querySelector("input[type='file']");
    if (inp) inp.disabled = disabled;
  });
}

async function loadTelemetry() {
  try {
    const res = await apiFetch("/api/telemetry");
    state.telemetry = res.telemetry;
    renderGauges(res.telemetry, state.bestAccuracy);
    if (res.dataset_name) {
      const dsEl = $("#kpi-dataset-name");
      if (dsEl) dsEl.textContent = res.dataset_name;
    }
    // Update landing page real telemetry strip
    if (res.telemetry) {
      animateNumber($("#hero-stat-rows"), res.telemetry.total_rows || 0);
      animateNumber($("#hero-stat-temp"), res.telemetry.temperature_c || 0, "°C", 1);
      animateNumber($("#hero-stat-wind"), res.telemetry.wind_kmh || 0, " km/h", 1);
      if (state.config && state.config.languages) {
        $("#hero-stat-langs").textContent = `${state.config.languages.length}+`;
      }
    }
  } catch (_e) {
    renderGauges(null, null);
  }
}

function renderDatasetPreview(columns, rows, name, totalRows) {
  $("#dataset-meta").textContent = `Loaded '${name}' (${totalRows.toLocaleString()} rows × ${columns.length} columns)`;
  const wrap = $("#dataset-preview-wrap");
  if (!rows || !rows.length) {
    wrap.innerHTML = '<div class="empty-state">Dataset is empty.</div>';
    return;
  }
  const headerHtml = columns.map((c) => `<th>${escapeHtml(c)}</th>`).join("");
  const bodyHtml = rows
    .map((r) => `<tr>${columns.map((c) => `<td>${escapeHtml(String(r[c] ?? "").slice(0, 75))}</td>`).join("")}</tr>`)
    .join("");
  wrap.innerHTML = `<table class="data-table"><thead><tr>${headerHtml}</tr></thead><tbody>${bodyHtml}</tbody></table>`;
}

async function renderDatasetChart() {
  const view = $("#select-dataset-view").value;
  try {
    const spec = await apiFetch(`/api/data/dataset-chart?view=${encodeURIComponent(view)}`);
    drawCanvasChart($("#dataset-chart-canvas"), spec, true);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function renderEdaChart() {
  const view = $("#select-eda-view").value;
  const wrap = $("#eda-chart-wrap");
  try {
    if (view === "Advisory WordCloud") {
      wrap.innerHTML = `<img src="/api/charts/eda?view=${encodeURIComponent(view)}&t=${Date.now()}" alt="WordCloud" />`;
      return;
    }
    wrap.innerHTML = '<canvas id="eda-chart-canvas" width="900" height="420"></canvas>';
    const spec = await apiFetch(`/api/data/eda-chart?view=${encodeURIComponent(view)}`);
    drawCanvasChart($("#eda-chart-canvas"), spec, true);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function refreshMetricsDashboard() {
  const target = $("#select-metric-target").value;
  const plot = $("#select-metric-plot").value;
  const tbody = $("#metrics-tbody");
  const wrap = $("#metrics-chart-wrap");

  try {
    const data = await apiFetch(`/api/metrics?target=${encodeURIComponent(target)}`);
    if (!data.rows || !data.rows.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="muted-center">Run classifiers or "1-Click Full Pipeline" to view metrics.</td></tr>';
      return;
    }

    tbody.innerHTML = data.rows
      .map(
        (r) => `
        <tr>
          <td><strong>${escapeHtml(r.Algorithm)}</strong></td>
          <td class="text-cyan"><strong>${r.Accuracy.toFixed(2)}%</strong></td>
          <td>${r.Precision.toFixed(2)}%</td>
          <td>${r.Recall.toFixed(2)}%</td>
          <td>${r.F1Score.toFixed(2)}%</td>
        </tr>`
      )
      .join("");

    if (plot === "Overall Classifier Comparison") {
      wrap.innerHTML = '<canvas id="metrics-chart-canvas" width="640" height="360"></canvas>';
      drawCanvasChart(
        $("#metrics-chart-canvas"),
        {
          type: "grouped_metrics",
          title: `Classifier Comparison (${target})`,
          rows: data.rows,
        },
        true
      );
    } else {
      const url = `/api/charts/metrics?target=${encodeURIComponent(target)}&plot=${encodeURIComponent(plot)}&t=${Date.now()}`;
      wrap.innerHTML = `<img src="${url}" alt="${escapeHtml(plot)}" />`;
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

function severityBadgeClass(sev) {
  const s = String(sev || "").toLowerCase();
  if (s.includes("extreme")) return "badge-extreme";
  if (s.includes("severe")) return "badge-severe";
  if (s.includes("moderate")) return "badge-moderate";
  return "badge-neutral";
}

function renderPredictionRows(rows, summaryText) {
  state.predictionRows = rows || [];
  if (summaryText) $("#pred-summary-banner").textContent = summaryText;
  filterAndPaintPredictions();
}

function filterAndPaintPredictions() {
  const q = ($("#pred-search").value || "").trim().toLowerCase();
  const tbody = $("#pred-tbody");
  const filtered = state.predictionRows.filter((r) => {
    if (!q) return true;
    return [r.ID, r.Language, r["Weather Event Type"], r.Severity, r["Input Summary"]].join(" ").toLowerCase().includes(q);
  });

  if (!filtered.length) {
    tbody.innerHTML = '<tr><td colspan="5" class="muted-center">No matching prediction records.</td></tr>';
    return;
  }

  tbody.innerHTML = filtered
    .map(
      (r, idx) => `
      <tr data-idx="${idx}">
        <td><strong>${escapeHtml(r.ID)}</strong></td>
        <td>${escapeHtml(r.Language)}</td>
        <td>${escapeHtml(r["Weather Event Type"])}</td>
        <td><span class="badge ${severityBadgeClass(r.Severity)}">${escapeHtml(r.Severity)}</span></td>
        <td>${escapeHtml(String(r["Input Summary"] || "").slice(0, 75))}</td>
      </tr>`
    )
    .join("");

  $$("#pred-tbody tr[data-idx]").forEach((tr) => {
    tr.addEventListener("click", () => {
      $$("#pred-tbody tr").forEach((el) => el.classList.remove("selected-row"));
      tr.classList.add("selected-row");
      const item = filtered[Number(tr.dataset.idx)];
      showPredictionDetail(item);
      if (item) sfx.weather(item["Weather Event Type"]);
    });
  });

  if (filtered.length > 0) {
    showPredictionDetail(filtered[0]);
    const first = $("#pred-tbody tr[data-idx='0']");
    if (first) first.classList.add("selected-row");
  }
}

function showPredictionDetail(item) {
  const box = $("#pred-detail-box");
  if (!item) return;
  const geoName = item.Geo && item.Geo.name ? item.Geo.name : null;
  box.innerHTML = `
    <div class="detail-meta">
      <span class="badge badge-neutral">${escapeHtml(item.ID)}</span>
      <span class="badge badge-neutral">${escapeHtml(item.Language)}</span>
      <span class="badge ${severityBadgeClass(item.Severity)}">${escapeHtml(item["Weather Event Type"])} • ${escapeHtml(item.Severity)}</span>
      ${geoName ? `<span class="badge badge-moderate">📍 ${escapeHtml(geoName)}</span>` : ""}
    </div>
    <div class="detail-section">
      <strong>Full Advisory Input</strong>
      <div>${escapeHtml(item["Full Input"] || item["Input Summary"])}</div>
    </div>
    <div class="detail-section">
      <strong>XAI Notes &amp; Ground Truth</strong>
      <div>${escapeHtml(item["Advisory Notes"] || "—")}</div>
    </div>`;

  updatePredictVisuals(item);
}

function updatePredictVisuals(item) {
  if (!item) return;
  const ev = item["Weather Event Type"] || "Default";
  const sev = item.Severity || "Moderate";
  const geo = item.Geo || { scope: "global", name: "Global Climate Hub", lat: 20.0, lon: 20.0 };

  if (state.predictMap) {
    state.predictMap.setTarget({
      scope: geo.scope || "global",
      name: geo.name || "Detected Region",
      lat: geo.lat ?? 20.0,
      lon: geo.lon ?? 20.0,
      event: ev,
      severity: sev,
    });
    syncScopeButtons("#predict-scope-group", geo.scope || "global");
  }
  if (state.predictClimate) {
    state.predictClimate.setClimate(ev, sev, geo.name || "Detected Region");
  }
  if (state.radarMap) {
    state.radarMap.setTarget({
      scope: geo.scope || "global",
      name: geo.name || "Detected Region",
      lat: geo.lat ?? 20.0,
      lon: geo.lon ?? 20.0,
      event: ev,
      severity: sev,
    });
    syncScopeButtons("#radar-scope-group", geo.scope || "global");
    syncClimatePills(ev);
    updateStationPopup({ name: geo.name, event: ev, severity: sev, pressure: "Live Input", wind: "Active" });
  }

  const mapSub = $("#predict-map-subtitle");
  if (mapSub) mapSub.textContent = `Pinned: ${geo.name} (${String(geo.scope || "global").toUpperCase()})`;
  const climSub = $("#predict-climate-subtitle");
  if (climSub) climSub.textContent = `${ev} hazard animation active for ${geo.name}`;
  const badge = $("#predict-climate-badge");
  if (badge) {
    badge.className = `badge ${severityBadgeClass(sev)}`;
    badge.textContent = `${ev} • ${sev}`;
  }
}

async function fetchPredictionResults() {
  const data = await apiFetch("/api/predict/results");
  renderPredictionRows(data.rows, data.summary);
  $("#btn-download-csv").classList.toggle("hidden", !data.has_csv_download);
}

async function loadAuditLogs() {
  try {
    const data = await apiFetch("/api/logs");
    const tbody = $("#audit-tbody");
    if (!data.logs || !data.logs.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="muted-center">No prediction logs yet.</td></tr>';
      return;
    }
    tbody.innerHTML = data.logs
      .map(
        (l) => `
        <tr>
          <td>${escapeHtml(l.username)}</td>
          <td>${escapeHtml(l.prediction_mode)}</td>
          <td>${escapeHtml(l.weather_event_type)}</td>
          <td><span class="badge ${severityBadgeClass(l.severity)}">${escapeHtml(l.severity)}</span></td>
          <td>${escapeHtml(l.language)}</td>
        </tr>`
      )
      .join("");
  } catch (_e) {}
}

function startActivePolling() {
  if (state.pollTimer) return;
  state.pollTimer = setInterval(pollStatus, 900);
}

function stopActivePolling() {
  if (state.pollTimer) {
    clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

async function pollStatus() {
  try {
    const st = await apiFetch("/api/status");
    const pill = $("#status-pill");
    pill.classList.toggle("busy", st.is_busy);
    $("#status-text").textContent = st.status_message || "System Ready";
    setButtonsDisabled(st.is_busy);

    $("#kpi-records").textContent = `${(st.dataset_rows || 0).toLocaleString()} rows`;
    if (st.dataset_name && $("#kpi-dataset-name")) {
      $("#kpi-dataset-name").textContent = st.dataset_name;
    }
    $("#kpi-stage").textContent = st.features_extracted
      ? "MPNet Ready"
      : st.preprocessed
      ? "Preprocessed"
      : st.dataset_loaded
      ? "Loaded"
      : "Ready";

    state.bestAccuracy = st.best_accuracy;
    $("#kpi-accuracy").textContent = st.best_accuracy != null ? `${st.best_accuracy}%` : "—";
    if (state.telemetry) renderGauges(state.telemetry, st.best_accuracy);
    updateDbStats(st.db_stats);

    const consoleEl = $("#console-output");
    if (consoleEl && Array.isArray(st.logs)) {
      consoleEl.textContent = st.logs.join("\n");
      consoleEl.scrollTop = consoleEl.scrollHeight;
    }

    if (!st.is_busy) {
      stopActivePolling();
      if (state.wasBusy) {
        if (st.last_error) {
          showToast(st.last_error, "error");
        } else if (st.last_completed_task && st.last_completed_task !== state.lastCompletedTask) {
          state.lastCompletedTask = st.last_completed_task;
          sfx.success();
          showToast(st.status_message || "Completed!");

          if (st.last_completed_task === "quick_demo") {
            await loadTelemetry();
            await refreshMetricsDashboard();
            await renderDatasetChart();
            switchTab("tab-metrics");
          } else if (st.last_completed_task === "preprocess") {
            await loadTelemetry();
            await renderDatasetChart();
            switchTab("tab-dataset");
          } else if (st.last_completed_task.startsWith("train:")) {
            await refreshMetricsDashboard();
            switchTab("tab-metrics");
          } else if (
            st.last_completed_task === "predict_test_cases" ||
            st.last_completed_task === "predict_csv"
          ) {
            await fetchPredictionResults();
            await loadAuditLogs();
            switchTab("tab-predict");
          }
        }
      }
    }
    state.wasBusy = st.is_busy;
  } catch (_err) {
    stopActivePolling();
  }
}

async function initApp() {
  applyTheme(localStorage.getItem("meteo_theme") || "dark", false);
  syncSoundButton();
  initLandingParticles();

  try {
    const cfg = await apiFetch("/api/config");
    state.config = cfg;
    state.user = cfg.user || null;

    const fillSelect = (el, items) => {
      el.innerHTML = items.map((v) => `<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`).join("");
    };
    fillSelect($("#auth-role"), [cfg.admin_role, cfg.user_role]);
    fillSelect($("#auth-station"), cfg.stations);
    fillSelect($("#auth-language"), cfg.languages);
    fillSelect($("#auth-agency"), cfg.agencies);

    updateDbStats(cfg.db_stats);
    updateUserUI();
    await loadTelemetry();
    if (state.user) {
      loadAuditLogs();
      pollStatus();
    }
  } catch (err) {
    showToast("Initialization error: " + err.message, "error");
  }
}

/* =========================================================
   Event Listeners & Sound Feedback Wiring
   ========================================================= */

document.addEventListener("DOMContentLoaded", () => {
  initApp();

  // Subtle hover sound on interactive buttons
  document.addEventListener("mouseover", (e) => {
    const target = e.target.closest(".btn, .sidebar-nav-btn, .tab-btn, .climate-pill, .chip, .scope-btn");
    if (target && !target.disabled) sfx.hover();
  });

  // Theme & Sound toggles
  $("#btn-theme-toggle").addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    applyTheme(current === "dark" ? "light" : "dark", true);
  });

  $("#btn-sound-toggle").addEventListener("click", () => {
    if (window.MeteoSound) {
      window.MeteoSound.toggle();
      syncSoundButton();
    }
  });

  // Mobile sidebar drawer
  $("#btn-mobile-menu").addEventListener("click", () => {
    sfx.click();
    $("#app-sidebar").classList.toggle("open");
    $("#sidebar-backdrop").classList.toggle("hidden");
  });
  $("#sidebar-backdrop").addEventListener("click", closeMobileSidebar);

  // Auth tabs & role cards
  $("#tab-auth-login").addEventListener("click", () => {
    sfx.click();
    setAuthMode("login");
  });
  $("#tab-auth-signup").addEventListener("click", () => {
    sfx.click();
    setAuthMode("signup");
  });
  $$(".open-auth-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      sfx.click();
      setAuthMode(btn.dataset.mode, btn.dataset.role);
      $("#auth-username").focus();
    });
  });

  $("#toggle-password").addEventListener("click", () => {
    sfx.click();
    const inp = $("#auth-password");
    inp.type = inp.type === "password" ? "text" : "password";
  });

  // 1-Click Demo Logins
  async function demoLogin(role) {
    sfx.start();
    try {
      const res = await apiFetch("/api/auth/demo-login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role }),
      });
      state.user = res.user;
      updateUserUI();
      loadAuditLogs();
      pollStatus();
      sfx.success();
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  $("#btn-demo-admin").addEventListener("click", () =>
    demoLogin((state.config && state.config.admin_role) || "Climatology Administrator")
  );
  $("#btn-demo-analyst").addEventListener("click", () =>
    demoLogin((state.config && state.config.user_role) || "Weather Advisory Analyst")
  );

  $("#auth-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    sfx.click();
    const role = $("#auth-role").value;
    const username = $("#auth-username").value.trim();
    const station_region = $("#auth-station").value;
    const preferred_language = $("#auth-language").value;
    const password = $("#auth-password").value;

    try {
      if (state.authMode === "signup") {
        const full_name = $("#auth-fullname").value.trim();
        const email = $("#auth-email").value.trim();
        if (!full_name || !email) {
          showToast("Please enter your full name and email address.", "error");
          return;
        }
        const res = await apiFetch("/api/auth/signup", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            full_name,
            email,
            agency: $("#auth-agency").value,
            role,
            username,
            station_region,
            preferred_language,
            password,
          }),
        });
        updateDbStats(res.db_stats);
        sfx.success();
        showToast(res.message);
        setAuthMode("login", role);
      } else {
        const res = await apiFetch("/api/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username, station_region, preferred_language, password, role }),
        });
        state.user = res.user;
        updateUserUI();
        loadAuditLogs();
        pollStatus();
        sfx.success();
        showToast(`Welcome, ${res.user.full_name}!`);
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("#btn-logout").addEventListener("click", async () => {
    sfx.click();
    await apiFetch("/api/auth/logout", { method: "POST" });
    state.user = null;
    stopActivePolling();
    closeMobileSidebar();
    updateUserUI();
    showToast("Signed out.", "info");
  });

  // Tab & Sidebar Navigation
  $$(".tab-btn, .sidebar-nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab, true));
  });

  // Radar layer toggles
  $$(".layer-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      sfx.click();
      const layer = btn.dataset.layer;
      state.radarLayers[layer] = !state.radarLayers[layer];
      btn.classList.toggle("active", state.radarLayers[layer]);
    });
  });

  // Radar & Predict Area Map Scope Switchers (India / USA / Global)
  $$("#radar-scope-group .scope-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      sfx.click();
      const scope = btn.dataset.scope;
      syncScopeButtons("#radar-scope-group", scope);
      if (state.radarMap) {
        state.radarMap.activeTarget = null;
        state.radarMap.setScope(scope);
        const st = window.ClimateMaps?.MAP_PRESETS?.[scope]?.stations?.[0];
        if (st) {
          updateStationPopup(st);
          syncClimatePills(st.event);
        }
      }
    });
  });

  $$("#predict-scope-group .scope-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      sfx.click();
      const scope = btn.dataset.scope;
      syncScopeButtons("#predict-scope-group", scope);
      if (state.predictMap) {
        state.predictMap.activeTarget = null;
        state.predictMap.setScope(scope);
      }
    });
  });

  // Climate preview pills on Radar tab
  $$(".climate-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      const climate = pill.dataset.climate;
      sfx.weather(climate);
      syncClimatePills(climate);
      if (state.radarMap) {
        const preset = window.ClimateMaps.MAP_PRESETS[state.radarMap.scope];
        const match = preset.stations.find((s) => s.event.toLowerCase() === climate.toLowerCase()) || preset.stations[0];
        state.radarMap.setTarget({
          scope: state.radarMap.scope,
          name: match.name,
          lat: match.lat,
          lon: match.lon,
          event: climate,
          severity: match.severity,
        });
        updateStationPopup({ ...match, event: climate });
      }
    });
  });

  // 1-Click Full Examiner Pipeline
  async function runQuickPipeline() {
    sfx.start();
    try {
      state.wasBusy = true;
      const res = await apiFetch("/api/pipeline/quick-demo", { method: "POST" });
      showToast(res.message, "info");
      startActivePolling();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  $("#btn-quick-demo").addEventListener("click", runQuickPipeline);
  $("#btn-radar-quick-run").addEventListener("click", runQuickPipeline);

  $("#btn-load-default").addEventListener("click", async () => {
    sfx.start();
    try {
      const res = await apiFetch("/api/dataset/upload", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ use_default: true }),
      });
      state.telemetry = res.telemetry;
      renderGauges(res.telemetry, state.bestAccuracy);
      renderDatasetPreview(res.columns, res.preview, res.name, res.rows);
      await renderDatasetChart();
      switchTab("tab-dataset");
      pollStatus();
      sfx.success();
      showToast(`Loaded ${res.name} (${res.rows} rows)`);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("#input-admin-csv").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    sfx.start();
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await apiFetch("/api/dataset/upload", { method: "POST", body: fd });
      state.telemetry = res.telemetry;
      renderGauges(res.telemetry, state.bestAccuracy);
      renderDatasetPreview(res.columns, res.preview, res.name, res.rows);
      await renderDatasetChart();
      switchTab("tab-dataset");
      pollStatus();
      sfx.success();
      showToast(`Uploaded ${res.name} (${res.rows} rows)`);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      e.target.value = "";
    }
  });

  $("#btn-refresh-dataset-chart").addEventListener("click", () => {
    sfx.click();
    renderDatasetChart();
  });
  $("#select-dataset-view").addEventListener("change", () => {
    sfx.click();
    renderDatasetChart();
  });

  $("#btn-preprocess").addEventListener("click", async () => {
    sfx.start();
    try {
      state.wasBusy = true;
      const res = await apiFetch("/api/dataset/preprocess", { method: "POST" });
      showToast(res.message, "info");
      startActivePolling();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("#btn-eda").addEventListener("click", () => {
    sfx.tab();
    renderEdaChart();
    switchTab("tab-eda");
  });
  $("#btn-refresh-eda-chart").addEventListener("click", () => {
    sfx.click();
    renderEdaChart();
  });
  $("#select-eda-view").addEventListener("change", () => {
    sfx.click();
    renderEdaChart();
  });

  $("#btn-features").addEventListener("click", async () => {
    sfx.start();
    try {
      state.wasBusy = true;
      const res = await apiFetch("/api/features/extract", { method: "POST" });
      showToast(res.message, "info");
      startActivePolling();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $$(".train-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      sfx.start();
      try {
        state.wasBusy = true;
        const res = await apiFetch("/api/models/train", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ algorithm: btn.dataset.alg }),
        });
        showToast(res.message, "info");
        startActivePolling();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });

  $("#btn-compare").addEventListener("click", async () => {
    sfx.start();
    try {
      await apiFetch("/api/models/compare", { method: "POST" });
      await refreshMetricsDashboard();
      switchTab("tab-metrics");
      sfx.success();
      showToast("Comparison charts exported to results/!");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("#btn-refresh-metrics").addEventListener("click", () => {
    sfx.click();
    refreshMetricsDashboard();
  });
  $("#select-metric-target").addEventListener("change", () => {
    sfx.click();
    refreshMetricsDashboard();
  });
  $("#select-metric-plot").addEventListener("change", () => {
    sfx.click();
    refreshMetricsDashboard();
  });

  // Analyst Predictions
  $("#btn-go-live").addEventListener("click", () => {
    switchTab("tab-predict", true);
    $("#live-input-text").focus();
  });

  $$(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      sfx.click();
      $("#live-input-text").value = chip.dataset.text;
      $("#live-input-text").focus();
    });
  });

  $("#btn-clear-live").addEventListener("click", () => {
    sfx.click();
    $("#live-input-text").value = "";
    $("#live-input-text").focus();
  });

  async function submitLivePrediction() {
    const text = $("#live-input-text").value.trim();
    if (!text) {
      showToast("Please enter a weather advisory or message.", "error");
      return;
    }
    sfx.start();
    try {
      $("#btn-submit-live").disabled = true;
      showToast("Analyzing advisory with MPNet + DTCCP...", "info");
      const res = await apiFetch("/api/predict/live", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      renderPredictionRows([res.row], res.summary);
      updateDbStats(res.db_stats);
      loadAuditLogs();
      if (res.row && res.row["Weather Event Type"]) {
        sfx.weather(res.row["Weather Event Type"]);
      } else {
        sfx.success();
      }
      showToast(res.xai_warning ? "Classified with local DTCCP." : "Live advisory analysis complete!");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      $("#btn-submit-live").disabled = false;
    }
  }

  $("#btn-submit-live").addEventListener("click", submitLivePrediction);
  $("#live-input-text").addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      submitLivePrediction();
    }
  });

  $("#btn-run-test-cases").addEventListener("click", async () => {
    sfx.start();
    try {
      state.wasBusy = true;
      const res = await apiFetch("/api/predict/test-cases", { method: "POST" });
      showToast(res.message, "info");
      startActivePolling();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("#input-predict-csv").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    sfx.start();
    const fd = new FormData();
    fd.append("file", file);
    try {
      state.wasBusy = true;
      const res = await apiFetch("/api/predict/csv", { method: "POST", body: fd });
      showToast(res.message, "info");
      startActivePolling();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      e.target.value = "";
    }
  });

  $("#pred-search").addEventListener("input", filterAndPaintPredictions);
  $("#btn-refresh-logs").addEventListener("click", () => {
    loadAuditLogs();
    pollStatus();
    switchTab("tab-console", true);
  });
  $("#btn-load-audit").addEventListener("click", () => {
    sfx.click();
    loadAuditLogs();
  });
  $("#btn-refresh-console").addEventListener("click", () => {
    sfx.click();
    pollStatus();
  });
});
