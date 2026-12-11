/* =========================================================
   Meteo Intelligence — Interactive Area Maps (India, USA, Global)
   & Real-Time Colorful Climate Animation Engine
   ========================================================= */

(function (global) {
  "use strict";

  const EVENT_THEMES = {
    Cyclone: {
      primary: "#fb7185",
      secondary: "#38bdf8",
      glow: "rgba(251, 113, 133, 0.55)",
      bgTop: "#1a0b24",
      bgBottom: "#071326",
      badge: "badge-extreme",
      label: "Cyclonic Vortex",
    },
    Heatwave: {
      primary: "#f59e0b",
      secondary: "#ef4444",
      glow: "rgba(245, 158, 11, 0.55)",
      bgTop: "#2b1206",
      bgBottom: "#12080a",
      badge: "badge-severe",
      label: "Thermal Heatwave",
    },
    Rain: {
      primary: "#38bdf8",
      secondary: "#2563eb",
      glow: "rgba(56, 189, 248, 0.55)",
      bgTop: "#062134",
      bgBottom: "#040d1d",
      badge: "badge-moderate",
      label: "Heavy Rainfall",
    },
    Flood: {
      primary: "#22d3ee",
      secondary: "#3b82f6",
      glow: "rgba(34, 211, 238, 0.55)",
      bgTop: "#062134",
      bgBottom: "#040d1d",
      badge: "badge-severe",
      label: "Monsoon & Flood Surge",
    },
    Thunderstorm: {
      primary: "#a78bfa",
      secondary: "#38bdf8",
      glow: "rgba(167, 139, 250, 0.55)",
      bgTop: "#150e30",
      bgBottom: "#070b1a",
      badge: "badge-moderate",
      label: "Severe Thunderstorm",
    },
    Snow: {
      primary: "#bae6fd",
      secondary: "#e0f2fe",
      glow: "rgba(186, 230, 253, 0.55)",
      bgTop: "#0b1f38",
      bgBottom: "#050d1c",
      badge: "badge-moderate",
      label: "Snowfall & Blizzard",
    },
    "Cold Wave": {
      primary: "#7dd3fc",
      secondary: "#c4b5fd",
      glow: "rgba(125, 211, 252, 0.55)",
      bgTop: "#0b1f38",
      bgBottom: "#050d1c",
      badge: "badge-moderate",
      label: "Arctic Cold Wave",
    },
    Default: {
      primary: "#34d399",
      secondary: "#38bdf8",
      glow: "rgba(52, 211, 153, 0.45)",
      bgTop: "#091c34",
      bgBottom: "#040914",
      badge: "badge-neutral",
      label: "Atmospheric Telemetry",
    },
  };

  function getTheme(eventType) {
    if (!eventType) return EVENT_THEMES.Default;
    const key = Object.keys(EVENT_THEMES).find(
      (k) => k.toLowerCase() === String(eventType).trim().toLowerCase()
    );
    return EVENT_THEMES[key] || EVENT_THEMES.Default;
  }

  // Geographic polygon outlines in [lon, lat]
  const INDIA_OUTLINE = [
    [74.0, 37.0], [76.5, 36.2], [78.8, 35.4], [79.6, 33.8], [78.2, 32.0],
    [79.1, 30.8], [81.0, 29.8], [80.2, 28.5], [82.5, 27.5], [85.0, 26.8],
    [87.8, 26.5], [88.9, 27.1], [89.8, 26.7], [91.5, 26.9], [92.8, 27.6],
    [94.8, 28.4], [96.8, 28.1], [97.3, 27.2], [95.5, 26.3], [94.6, 25.0],
    [93.8, 23.6], [92.8, 22.8], [92.2, 23.8], [91.4, 24.8], [90.2, 25.2],
    [89.1, 24.4], [88.9, 22.1], [88.1, 21.6], [87.0, 21.4], [86.8, 20.4],
    [85.8, 19.8], [84.4, 18.6], [83.3, 17.7], [82.2, 16.5], [80.9, 15.8],
    [80.2, 14.2], [80.3, 13.0], [79.8, 11.6], [79.8, 10.3], [79.1, 9.2],
    [77.8, 8.2], [77.5, 8.1], [76.8, 8.6], [76.2, 10.0], [75.4, 11.8],
    [74.8, 13.0], [74.0, 14.8], [73.4, 16.5], [72.8, 18.8], [72.7, 20.5],
    [72.6, 21.6], [71.8, 21.2], [70.4, 20.8], [69.0, 22.2], [68.4, 23.6],
    [69.8, 24.4], [71.0, 24.6], [70.5, 26.5], [69.6, 27.3], [71.2, 28.8],
    [73.2, 30.2], [74.5, 31.8], [74.0, 33.2], [73.6, 34.8], [74.0, 37.0],
  ];

  const USA_OUTLINE = [
    [-124.7, 48.4], [-122.8, 49.0], [-117.0, 49.0], [-110.0, 49.0], [-104.0, 49.0],
    [-97.2, 49.0], [-95.1, 49.3], [-90.5, 48.1], [-88.2, 47.4], [-84.6, 46.5],
    [-82.4, 45.8], [-82.5, 43.0], [-79.0, 43.2], [-76.3, 44.0], [-73.3, 45.0],
    [-71.0, 45.2], [-69.2, 47.2], [-67.8, 47.0], [-67.0, 44.8], [-69.8, 43.8],
    [-70.6, 42.3], [-70.0, 41.7], [-72.0, 41.3], [-74.0, 40.6], [-74.9, 39.0],
    [-75.8, 37.0], [-75.5, 35.2], [-78.0, 33.9], [-80.8, 32.0], [-81.4, 30.6],
    [-80.1, 26.8], [-80.2, 25.2], [-81.8, 26.0], [-82.7, 28.0], [-84.3, 30.0],
    [-87.5, 30.3], [-89.2, 29.1], [-91.5, 29.5], [-94.0, 29.7], [-96.8, 28.3],
    [-97.2, 26.0], [-99.2, 26.4], [-101.4, 29.8], [-103.5, 29.0], [-106.5, 31.8],
    [-111.0, 31.3], [-114.7, 32.7], [-117.1, 32.5], [-118.4, 34.0], [-120.6, 34.6],
    [-122.4, 37.8], [-124.2, 40.5], [-124.5, 43.0], [-124.0, 46.2], [-124.7, 48.4],
  ];

  const GLOBAL_CONTINENTS = [
    // North America
    [[-165, 65], [-140, 70], [-105, 72], [-80, 62], [-60, 47], [-75, 35], [-81, 25], [-97, 26], [-105, 20], [-85, 10], [-92, 15], [-110, 24], [-124, 40], [-135, 57], [-165, 65]],
    // South America
    [[-79, 10], [-62, 10], [-35, -6], [-40, -22], [-54, -34], [-67, -54], [-74, -48], [-71, -30], [-77, -12], [-81, -4], [-79, 10]],
    // Europe
    [[-10, 36], [-9, 43], [-2, 49], [5, 53], [10, 58], [24, 70], [42, 68], [55, 55], [40, 45], [28, 41], [18, 40], [12, 44], [3, 43], [-5, 36], [-10, 36]],
    // Africa
    [[-17, 15], [-6, 35], [10, 37], [32, 31], [43, 12], [51, 11], [40, -10], [34, -26], [20, -35], [15, -24], [12, -6], [4, 5], [-8, 5], [-17, 15]],
    // Asia + India
    [[35, 42], [58, 56], [85, 72], [135, 70], [170, 66], [160, 54], [140, 45], [128, 35], [120, 24], [108, 16], [103, 2], [98, 16], [90, 22], [80, 10], [77, 8], [72, 20], [67, 24], [56, 26], [48, 30], [36, 36], [35, 42]],
    // Australia
    [[114, -22], [130, -12], [142, -11], [153, -26], [148, -38], [136, -35], [122, -34], [115, -30], [114, -22]],
  ];

  const MAP_PRESETS = {
    india: {
      title: "India Meteorological Radar",
      bounds: { minLon: 66.0, maxLon: 99.0, minLat: 6.0, maxLat: 38.5 },
      polygons: [INDIA_OUTLINE],
      stations: [
        { name: "Odisha Coast, India", lat: 20.3, lon: 85.8, event: "Cyclone", severity: "Extreme", pressure: "982 hPa", wind: "138 km/h" },
        { name: "Delhi NCR, India", lat: 28.6, lon: 77.2, event: "Heatwave", severity: "Extreme", pressure: "1002 hPa", wind: "18 km/h" },
        { name: "Mumbai, India", lat: 19.1, lon: 72.9, event: "Flood", severity: "Severe", pressure: "996 hPa", wind: "64 km/h" },
        { name: "Chennai, India", lat: 13.1, lon: 80.3, event: "Cyclone", severity: "Severe", pressure: "991 hPa", wind: "96 km/h" },
        { name: "Kolkata, India", lat: 22.6, lon: 88.4, event: "Thunderstorm", severity: "Severe", pressure: "999 hPa", wind: "74 km/h" },
        { name: "Hyderabad, India", lat: 17.4, lon: 78.5, event: "Thunderstorm", severity: "Moderate", pressure: "1004 hPa", wind: "52 km/h" },
        { name: "Srinagar, India", lat: 34.1, lon: 74.8, event: "Cold Wave", severity: "Severe", pressure: "1022 hPa", wind: "34 km/h" },
        { name: "Ahmedabad, India", lat: 23.0, lon: 72.6, event: "Heatwave", severity: "Severe", pressure: "1005 hPa", wind: "21 km/h" },
        { name: "Guwahati, India", lat: 26.1, lon: 91.7, event: "Flood", severity: "Severe", pressure: "998 hPa", wind: "46 km/h" },
        { name: "Kochi, India", lat: 9.9, lon: 76.3, event: "Flood", severity: "Moderate", pressure: "1003 hPa", wind: "48 km/h" },
      ],
    },
    usa: {
      title: "USA NOAA Severe Weather Map",
      bounds: { minLon: -127.0, maxLon: -65.0, minLat: 23.0, maxLat: 51.0 },
      polygons: [USA_OUTLINE],
      stations: [
        { name: "Miami, FL, USA", lat: 25.8, lon: -80.2, event: "Cyclone", severity: "Extreme", pressure: "978 hPa", wind: "148 km/h" },
        { name: "Houston, TX, USA", lat: 29.8, lon: -95.4, event: "Flood", severity: "Severe", pressure: "997 hPa", wind: "68 km/h" },
        { name: "New York, NY, USA", lat: 40.7, lon: -74.0, event: "Thunderstorm", severity: "Severe", pressure: "1001 hPa", wind: "72 km/h" },
        { name: "Chicago, IL, USA", lat: 41.9, lon: -87.6, event: "Cold Wave", severity: "Extreme", pressure: "1026 hPa", wind: "45 km/h" },
        { name: "Phoenix, AZ, USA", lat: 33.4, lon: -112.1, event: "Heatwave", severity: "Extreme", pressure: "1006 hPa", wind: "16 km/h" },
        { name: "Los Angeles, CA, USA", lat: 34.1, lon: -118.2, event: "Heatwave", severity: "Moderate", pressure: "1011 hPa", wind: "24 km/h" },
        { name: "Denver, CO, USA", lat: 39.7, lon: -105.0, event: "Cold Wave", severity: "Moderate", pressure: "1020 hPa", wind: "41 km/h" },
        { name: "Seattle, WA, USA", lat: 47.6, lon: -122.3, event: "Flood", severity: "Moderate", pressure: "1004 hPa", wind: "50 km/h" },
        { name: "New Orleans, LA, USA", lat: 30.0, lon: -90.1, event: "Cyclone", severity: "Severe", pressure: "989 hPa", wind: "112 km/h" },
      ],
    },
    global: {
      title: "Global Climatological Radar (All World Regions)",
      bounds: { minLon: -175.0, maxLon: 180.0, minLat: -58.0, maxLat: 76.0 },
      polygons: GLOBAL_CONTINENTS,
      stations: [
        // South Asia & India
        { name: "Odisha Coast, India", lat: 20.3, lon: 85.8, event: "Cyclone", severity: "Extreme", pressure: "982 hPa", wind: "138 km/h" },
        { name: "Delhi NCR, India", lat: 28.6, lon: 77.2, event: "Heatwave", severity: "Extreme", pressure: "1002 hPa", wind: "18 km/h" },
        { name: "Mumbai, India", lat: 19.1, lon: 72.9, event: "Rain", severity: "Severe", pressure: "996 hPa", wind: "64 km/h" },
        { name: "Srinagar / Himalayas, India", lat: 34.1, lon: 74.8, event: "Snow", severity: "Severe", pressure: "1022 hPa", wind: "34 km/h" },
        // North & Central America
        { name: "Miami, FL, USA", lat: 25.8, lon: -80.2, event: "Cyclone", severity: "Extreme", pressure: "978 hPa", wind: "148 km/h" },
        { name: "Chicago, IL, USA", lat: 41.9, lon: -87.6, event: "Snow", severity: "Extreme", pressure: "1026 hPa", wind: "45 km/h" },
        { name: "Houston, TX, USA", lat: 29.8, lon: -95.4, event: "Flood", severity: "Severe", pressure: "997 hPa", wind: "68 km/h" },
        { name: "Seattle, WA, USA", lat: 47.6, lon: -122.3, event: "Rain", severity: "Moderate", pressure: "1004 hPa", wind: "42 km/h" },
        { name: "Mexico City, Mexico", lat: 19.4, lon: -99.1, event: "Thunderstorm", severity: "Moderate", pressure: "1009 hPa", wind: "52 km/h" },
        { name: "Anchorage, Alaska", lat: 61.2, lon: -149.9, event: "Snow", severity: "Severe", pressure: "1024 hPa", wind: "38 km/h" },
        // South America
        { name: "Manaus / Amazon, Brazil", lat: -3.1, lon: -60.0, event: "Rain", severity: "Severe", pressure: "1001 hPa", wind: "44 km/h" },
        { name: "Buenos Aires, Argentina", lat: -34.6, lon: -58.4, event: "Thunderstorm", severity: "Moderate", pressure: "1005 hPa", wind: "58 km/h" },
        { name: "Santiago / Andes, Chile", lat: -33.4, lon: -70.6, event: "Snow", severity: "Moderate", pressure: "1018 hPa", wind: "36 km/h" },
        // Europe & Arctic
        { name: "London, UK", lat: 51.5, lon: -0.1, event: "Rain", severity: "Moderate", pressure: "1003 hPa", wind: "54 km/h" },
        { name: "Paris, France", lat: 48.9, lon: 2.3, event: "Thunderstorm", severity: "Moderate", pressure: "1006 hPa", wind: "48 km/h" },
        { name: "Reykjavik, Iceland", lat: 64.1, lon: -21.9, event: "Snow", severity: "Severe", pressure: "1019 hPa", wind: "62 km/h" },
        { name: "Moscow, Russia", lat: 55.8, lon: 37.6, event: "Cold Wave", severity: "Extreme", pressure: "1028 hPa", wind: "40 km/h" },
        { name: "Madrid, Spain", lat: 40.4, lon: -3.7, event: "Heatwave", severity: "Severe", pressure: "1008 hPa", wind: "20 km/h" },
        // Africa & Middle East
        { name: "Cairo, Egypt", lat: 30.0, lon: 31.2, event: "Heatwave", severity: "Severe", pressure: "1008 hPa", wind: "22 km/h" },
        { name: "Dubai, UAE", lat: 25.2, lon: 55.3, event: "Heatwave", severity: "Extreme", pressure: "1004 hPa", wind: "26 km/h" },
        { name: "Nairobi, Kenya", lat: -1.3, lon: 36.8, event: "Rain", severity: "Moderate", pressure: "1010 hPa", wind: "35 km/h" },
        { name: "Cape Town, South Africa", lat: -33.9, lon: 18.4, event: "Thunderstorm", severity: "Severe", pressure: "1002 hPa", wind: "66 km/h" },
        // East Asia, SE Asia & Oceania
        { name: "Tokyo, Japan", lat: 35.7, lon: 139.7, event: "Cyclone", severity: "Severe", pressure: "986 hPa", wind: "115 km/h" },
        { name: "Beijing, China", lat: 39.9, lon: 116.4, event: "Snow", severity: "Moderate", pressure: "1021 hPa", wind: "39 km/h" },
        { name: "Jakarta, Indonesia", lat: -6.2, lon: 106.8, event: "Flood", severity: "Severe", pressure: "1000 hPa", wind: "50 km/h" },
        { name: "Sydney, Australia", lat: -33.9, lon: 151.2, event: "Thunderstorm", severity: "Moderate", pressure: "1007 hPa", wind: "60 km/h" },
      ],
    },
  };

  function projectPoint(lon, lat, bounds, w, h, pad = 26) {
    const pw = w - pad * 2;
    const ph = h - pad * 2;
    const x = pad + ((lon - bounds.minLon) / (bounds.maxLon - bounds.minLon)) * pw;
    const y = pad + ((bounds.maxLat - lat) / (bounds.maxLat - bounds.minLat)) * ph;
    return [x, y];
  }

  function unprojectPoint(px, py, bounds, w, h, pad = 26) {
    const pw = w - pad * 2;
    const ph = h - pad * 2;
    const lon = bounds.minLon + ((px - pad) / pw) * (bounds.maxLon - bounds.minLon);
    const lat = bounds.maxLat - ((py - pad) / ph) * (bounds.maxLat - bounds.minLat);
    return [lon, lat];
  }

  /* =========================================================
     Dedicated Climate Effect Renderer (Reusable for Maps & Cards)
     ========================================================= */
  function createClimateParticles(count = 70) {
    return Array.from({ length: count }, () => ({
      x: Math.random(),
      y: Math.random(),
      speed: 0.4 + Math.random() * 0.9,
      size: 1.5 + Math.random() * 3.5,
      phase: Math.random() * Math.PI * 2,
    }));
  }

  function drawClimateEffect(ctx, w, h, cx, cy, eventType, tick, particles, fullScene = false) {
    const ev = String(eventType || "Default").toLowerCase();
    const theme = getTheme(eventType);

    if (ev.includes("cyclone")) {
      // Rotating spiral vortex arms
      const maxR = fullScene ? Math.min(w, h) * 0.44 : 115;
      ctx.save();
      ctx.translate(cx, cy);
      for (let arm = 0; arm < 4; arm++) {
        ctx.beginPath();
        const baseA = tick * 1.9 + (arm * Math.PI) / 2;
        for (let r = 6; r < maxR; r += 4) {
          const a = baseA + r * 0.048;
          const px = Math.cos(a) * r;
          const py = Math.sin(a) * r;
          if (r === 6) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = arm % 2 === 0 ? "rgba(251, 113, 133, 0.58)" : "rgba(56, 189, 248, 0.52)";
        ctx.lineWidth = fullScene ? 3 : 2;
        ctx.stroke();
      }
      // Eye of cyclone
      const eyeGrad = ctx.createRadialGradient(0, 0, 2, 0, 0, maxR * 0.65);
      eyeGrad.addColorStop(0, "rgba(251, 113, 133, 0.36)");
      eyeGrad.addColorStop(0.5, "rgba(56, 189, 248, 0.14)");
      eyeGrad.addColorStop(1, "transparent");
      ctx.fillStyle = eyeGrad;
      ctx.beginPath();
      ctx.arc(0, 0, maxR * 0.65, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    } else if (ev.includes("heat")) {
      // Pulsing solar corona + rising thermal shimmer particles
      const maxR = fullScene ? Math.min(w, h) * 0.45 : 95;
      const pulse = 1 + Math.sin(tick * 2.5) * 0.12;
      const sunGrad = ctx.createRadialGradient(cx, cy, 4, cx, cy, maxR * pulse);
      sunGrad.addColorStop(0, "rgba(253, 224, 71, 0.65)");
      sunGrad.addColorStop(0.38, "rgba(245, 158, 11, 0.35)");
      sunGrad.addColorStop(0.75, "rgba(239, 68, 68, 0.14)");
      sunGrad.addColorStop(1, "transparent");
      ctx.fillStyle = sunGrad;
      ctx.beginPath();
      ctx.arc(cx, cy, maxR * pulse, 0, Math.PI * 2);
      ctx.fill();

      // Rising heat embers / shimmer waves
      particles.slice(0, 38).forEach((p) => {
        p.y -= 0.005 * p.speed;
        if (p.y < 0) p.y = 1;
        const px = fullScene ? p.x * w : cx + (p.x - 0.5) * 140;
        const py = fullScene ? p.y * h : cy + (p.y - 0.5) * 110;
        const wobble = Math.sin(tick * 4 + p.phase) * 5;
        ctx.fillStyle = "rgba(251, 191, 36, 0.55)";
        ctx.beginPath();
        ctx.arc(px + wobble, py, p.size * 0.75, 0, Math.PI * 2);
        ctx.fill();
      });
    } else if (ev.includes("flood") || ev.includes("rain")) {
      // Heavy rain streaks + expanding water ripple rings
      ctx.strokeStyle = "rgba(56, 189, 248, 0.62)";
      ctx.lineWidth = 1.5;
      particles.forEach((p) => {
        p.y += 0.016 * p.speed;
        p.x -= 0.004 * p.speed;
        if (p.y > 1) p.y = 0;
        if (p.x < 0) p.x = 1;
        const px = fullScene ? p.x * w : cx + (p.x - 0.5) * 160;
        const py = fullScene ? p.y * h : cy + (p.y - 0.5) * 120;
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(px - 4, py + 12);
        ctx.stroke();
      });
      for (let i = 0; i < 3; i++) {
        const rr = ((tick * 24 + i * 28) % 85) + 8;
        const alpha = Math.max(0, 1 - rr / 95) * 0.55;
        ctx.strokeStyle = `rgba(34, 211, 238, ${alpha.toFixed(2)})`;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.ellipse(cx, cy + (fullScene ? h * 0.16 : 10), rr, rr * 0.48, 0, 0, Math.PI * 2);
        ctx.stroke();
      }
    } else if (ev.includes("thunder")) {
      // Storm cloud glow + animated lightning bolt
      const cloudGrad = ctx.createRadialGradient(cx, cy - 12, 8, cx, cy, fullScene ? 120 : 85);
      cloudGrad.addColorStop(0, "rgba(167, 139, 250, 0.45)");
      cloudGrad.addColorStop(0.6, "rgba(56, 189, 248, 0.16)");
      cloudGrad.addColorStop(1, "transparent");
      ctx.fillStyle = cloudGrad;
      ctx.beginPath();
      ctx.arc(cx, cy, fullScene ? 120 : 85, 0, Math.PI * 2);
      ctx.fill();

      // Rain
      ctx.strokeStyle = "rgba(147, 197, 253, 0.45)";
      ctx.lineWidth = 1.2;
      particles.slice(0, 40).forEach((p) => {
        p.y += 0.018 * p.speed;
        p.x -= 0.006 * p.speed;
        if (p.y > 1) p.y = 0;
        if (p.x < 0) p.x = 1;
        const px = fullScene ? p.x * w : cx + (p.x - 0.5) * 140;
        const py = fullScene ? p.y * h : cy + (p.y - 0.5) * 110;
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(px - 5, py + 11);
        ctx.stroke();
      });

      // Periodic lightning flash
      const flashPhase = Math.sin(tick * 3.1);
      if (flashPhase > 0.72) {
        ctx.strokeStyle = "#f0abfc";
        ctx.shadowColor = "#c084fc";
        ctx.shadowBlur = 14;
        ctx.lineWidth = 2.6;
        ctx.beginPath();
        const topY = cy - (fullScene ? h * 0.25 : 42);
        ctx.moveTo(cx - 6, topY);
        ctx.lineTo(cx + 8, topY + 22);
        ctx.lineTo(cx - 4, topY + 26);
        ctx.lineTo(cx + 10, topY + 56);
        ctx.stroke();
        ctx.shadowBlur = 0;
      }
    } else if (ev.includes("cold") || ev.includes("snow")) {
      // Icy frost ring + drifting snowflakes
      const iceGrad = ctx.createRadialGradient(cx, cy, 4, cx, cy, fullScene ? 115 : 85);
      iceGrad.addColorStop(0, "rgba(186, 230, 253, 0.45)");
      iceGrad.addColorStop(0.6, "rgba(125, 211, 252, 0.16)");
      iceGrad.addColorStop(1, "transparent");
      ctx.fillStyle = iceGrad;
      ctx.beginPath();
      ctx.arc(cx, cy, fullScene ? 115 : 85, 0, Math.PI * 2);
      ctx.fill();

      particles.slice(0, 48).forEach((p) => {
        p.y += 0.004 * p.speed;
        if (p.y > 1) p.y = 0;
        const px = (fullScene ? p.x * w : cx + (p.x - 0.5) * 150) + Math.sin(tick * 1.5 + p.phase) * 8;
        const py = fullScene ? p.y * h : cy + (p.y - 0.5) * 115;
        ctx.fillStyle = "rgba(224, 242, 254, 0.85)";
        ctx.beginPath();
        ctx.arc(px, py, p.size * 0.65, 0, Math.PI * 2);
        ctx.fill();
      });
    } else {
      // Gentle pulsing telemetry ring
      const r = 20 + Math.sin(tick * 2) * 8;
      ctx.strokeStyle = theme.glow;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  /* =========================================================
     Interactive Area Map Canvas Controller
     ========================================================= */
  class AreaMapRenderer {
    constructor(canvas, options = {}) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.scope = options.scope || "india";
      this.layers = options.layers || { radar: true, wind: true, storms: true };
      this.onSelectStation = options.onSelectStation || null;
      this.activeTarget = null; // { name, lat, lon, event, severity }
      this.selectedStationIdx = 0;
      this.particles = createClimateParticles(75);
      this.windParticles = Array.from({ length: 55 }, () => ({
        x: Math.random() * canvas.width,
        y: Math.random() * canvas.height,
        vx: 0.6 + Math.random() * 1.1,
        vy: (Math.random() - 0.5) * 0.4,
        len: 8 + Math.random() * 14,
      }));
      this.tick = 0;
      this.angle = 0;
      this.animId = null;
      this.isVisibleFn = options.isVisibleFn || (() => true);
      this.hoverInfo = null; // { x, y, lon, lat, station, exact }

      this.canvas.addEventListener("click", (e) => this._handleClick(e));
      this.canvas.addEventListener("mousemove", (e) => this._handleMove(e));
      this.canvas.addEventListener("mouseleave", () => {
        this.hoverInfo = null;
        this.canvas.style.cursor = "default";
      });
    }

    _findNearestStation(cx, cy) {
      const preset = MAP_PRESETS[this.scope];
      let bestIdx = -1;
      let bestDist = Infinity;
      preset.stations.forEach((st, idx) => {
        const [sx, sy] = projectPoint(st.lon, st.lat, preset.bounds, this.canvas.width, this.canvas.height);
        const d = Math.hypot(sx - cx, sy - cy);
        if (d < bestDist) {
          bestDist = d;
          bestIdx = idx;
        }
      });
      return { bestIdx, bestDist, station: bestIdx >= 0 ? preset.stations[bestIdx] : null };
    }

    _handleMove(e) {
      const rect = this.canvas.getBoundingClientRect();
      const cx = ((e.clientX - rect.left) * this.canvas.width) / rect.width;
      const cy = ((e.clientY - rect.top) * this.canvas.height) / rect.height;
      const preset = MAP_PRESETS[this.scope];
      const [lon, lat] = unprojectPoint(cx, cy, preset.bounds, this.canvas.width, this.canvas.height);
      const { bestDist, station } = this._findNearestStation(cx, cy);
      if (station) {
        this.hoverInfo = {
          x: cx,
          y: cy,
          lon: lon.toFixed(1),
          lat: lat.toFixed(1),
          station,
          exact: bestDist < 28,
        };
        this.canvas.style.cursor = "pointer";
      } else {
        this.hoverInfo = null;
        this.canvas.style.cursor = "default";
      }
    }

    setScope(scope) {
      if (MAP_PRESETS[scope]) {
        this.scope = scope;
        this.selectedStationIdx = 0;
        if (!this.activeTarget && this.onSelectStation) {
          this.onSelectStation(MAP_PRESETS[this.scope].stations[0]);
        }
      }
    }

    setTarget(target) {
      if (!target) return;
      if (target.scope && MAP_PRESETS[target.scope]) {
        this.scope = target.scope;
      }
      this.activeTarget = target;
    }

    _handleClick(e) {
      const rect = this.canvas.getBoundingClientRect();
      const cx = ((e.clientX - rect.left) * this.canvas.width) / rect.width;
      const cy = ((e.clientY - rect.top) * this.canvas.height) / rect.height;
      const preset = MAP_PRESETS[this.scope];
      const { bestIdx, bestDist, station } = this._findNearestStation(cx, cy);

      if (bestIdx >= 0 && station) {
        this.selectedStationIdx = bestIdx;
        const [lon, lat] = unprojectPoint(cx, cy, preset.bounds, this.canvas.width, this.canvas.height);
        const usePin = bestDist < 36;
        const target = {
          scope: this.scope,
          name: station.name,
          lat: usePin ? station.lat : Number(lat.toFixed(2)),
          lon: usePin ? station.lon : Number(lon.toFixed(2)),
          event: station.event,
          severity: station.severity,
          pressure: station.pressure,
          wind: station.wind,
        };
        this.activeTarget = target;
        if (this.onSelectStation) this.onSelectStation(target);
      }
    }

    start() {
      if (this.animId) return;
      const loop = () => {
        if (!document.hidden && this.isVisibleFn()) {
          this.drawFrame();
        }
        this.animId = requestAnimationFrame(loop);
      };
      this.animId = requestAnimationFrame(loop);
    }

    drawFrame() {
      this.tick += 0.032;
      this.angle = (this.angle + 0.022) % (Math.PI * 2);

      const ctx = this.ctx;
      const w = this.canvas.width;
      const h = this.canvas.height;
      const preset = MAP_PRESETS[this.scope] || MAP_PRESETS.india;
      const activeEv = (this.activeTarget && this.activeTarget.event) || preset.stations[this.selectedStationIdx]?.event || "Default";
      const activeTheme = getTheme(activeEv);

      // Rich atmospheric background
      const bg = ctx.createRadialGradient(w * 0.5, h * 0.45, 25, w * 0.5, h * 0.5, w * 0.72);
      bg.addColorStop(0, activeTheme.bgTop);
      bg.addColorStop(0.6, "#08142b");
      bg.addColorStop(1, "#030712");
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, w, h);

      // Lat/Lon grid lines
      ctx.strokeStyle = "rgba(56, 189, 248, 0.09)";
      ctx.lineWidth = 1;
      for (let x = 32; x < w; x += 64) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h);
        ctx.stroke();
      }
      for (let y = 32; y < h; y += 56) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }

      // Draw geographic polygons (India, USA, or Global)
      const landGrad = ctx.createLinearGradient(0, 0, w, h);
      landGrad.addColorStop(0, "rgba(16, 185, 129, 0.22)");
      landGrad.addColorStop(0.5, "rgba(56, 189, 248, 0.24)");
      landGrad.addColorStop(1, "rgba(139, 92, 246, 0.22)");

      ctx.fillStyle = landGrad;
      ctx.strokeStyle = "rgba(56, 189, 248, 0.65)";
      ctx.lineWidth = 1.8;

      preset.polygons.forEach((poly) => {
        ctx.beginPath();
        poly.forEach(([lon, lat], idx) => {
          const [px, py] = projectPoint(lon, lat, preset.bounds, w, h);
          if (idx === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        });
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      });

      // Wind flow particles
      if (this.layers.wind) {
        ctx.strokeStyle = "rgba(52, 211, 153, 0.45)";
        ctx.lineWidth = 1.3;
        this.windParticles.forEach((p) => {
          p.x += p.vx;
          p.y += p.vy + Math.sin(this.tick + p.x * 0.01) * 0.2;
          if (p.x > w) p.x = 0;
          if (p.y < 0) p.y = h;
          if (p.y > h) p.y = 0;
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(p.x - p.len, p.y - p.vy * 4);
          ctx.stroke();
        });
      }

      // Focus point (active input target or selected station)
      const focusStation = this.activeTarget || preset.stations[this.selectedStationIdx] || preset.stations[0];
      const [fx, fy] = projectPoint(focusStation.lon, focusStation.lat, preset.bounds, w, h);

      // Radar sweep centered on focus point
      if (this.layers.radar) {
        [52, 100, 155].forEach((r) => {
          ctx.strokeStyle = "rgba(56, 189, 248, 0.16)";
          ctx.beginPath();
          ctx.arc(fx, fy, r, 0, Math.PI * 2);
          ctx.stroke();
        });
        const sweepGrad = ctx.createRadialGradient(fx, fy, 4, fx, fy, 160);
        sweepGrad.addColorStop(0, "rgba(56, 189, 248, 0.3)");
        sweepGrad.addColorStop(1, "rgba(56, 189, 248, 0.0)");
        ctx.fillStyle = sweepGrad;
        ctx.beginPath();
        ctx.moveTo(fx, fy);
        ctx.arc(fx, fy, 160, this.angle, this.angle + 0.58);
        ctx.closePath();
        ctx.fill();
      }

      // Climate animation at focus location
      if (this.layers.storms) {
        drawClimateEffect(ctx, w, h, fx, fy, activeEv, this.tick, this.particles, false);
      }

      // Station pins
      preset.stations.forEach((st, idx) => {
        const [sx, sy] = projectPoint(st.lon, st.lat, preset.bounds, w, h);
        const stTheme = getTheme(st.event);
        const isSel = !this.activeTarget && idx === this.selectedStationIdx;

        ctx.fillStyle = stTheme.primary;
        ctx.beginPath();
        ctx.arc(sx, sy, isSel ? 6 : 4, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = isSel ? 2 : 1;
        ctx.stroke();

        ctx.fillStyle = "rgba(241, 245, 249, 0.88)";
        ctx.font = "600 10.5px Segoe UI, sans-serif";
        ctx.fillText(st.name.split(",")[0], sx + 8, sy + 3);
      });

      // Highlighted active target beacon (when driven by user input)
      if (this.activeTarget) {
        const pulse = 9 + Math.sin(this.tick * 4) * 3.5;
        ctx.strokeStyle = activeTheme.primary;
        ctx.lineWidth = 2.2;
        ctx.beginPath();
        ctx.arc(fx, fy, pulse, 0, Math.PI * 2);
        ctx.stroke();

        ctx.fillStyle = "#ffffff";
        ctx.beginPath();
        ctx.arc(fx, fy, 5, 0, Math.PI * 2);
        ctx.fill();

        // Target pill label
        const lbl = `${this.activeTarget.name} • ${activeEv}`;
        ctx.font = "700 11.5px Segoe UI, sans-serif";
        const tw = ctx.measureText(lbl).width + 16;
        const bx = Math.min(w - tw - 10, Math.max(10, fx + 12));
        const by = Math.max(24, fy - 18);
        ctx.fillStyle = "rgba(9, 17, 34, 0.88)";
        ctx.strokeStyle = activeTheme.primary;
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.roundRect(bx, by - 14, tw, 22, 6);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#f8fafc";
        ctx.fillText(lbl, bx + 8, by + 1);
      }

      // Map title badge
      ctx.fillStyle = "rgba(15, 23, 42, 0.78)";
      ctx.beginPath();
      ctx.roundRect(12, 10, 310, 24, 7);
      ctx.fill();
      ctx.fillStyle = "#38bdf8";
      ctx.font = "700 11px Segoe UI, sans-serif";
      ctx.fillText(preset.title.toUpperCase(), 20, 26);

      // Interactive pointer hover tooltip showing region & weather
      if (this.hoverInfo && this.hoverInfo.station) {
        const hst = this.hoverInfo.station;
        const hTheme = getTheme(hst.event);
        const [hx, hy] = projectPoint(hst.lon, hst.lat, preset.bounds, w, h);

        // Highlight ring on hovered region pin
        ctx.strokeStyle = hTheme.primary;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(hx, hy, 11, 0, Math.PI * 2);
        ctx.stroke();

        const line1 = `${hst.name} • ${hst.event} (${hst.severity})`;
        const line2 = `Lat ${this.hoverInfo.lat}° Lon ${this.hoverInfo.lon}° • Wind ${hst.wind} • Click for sound`;
        ctx.font = "700 11px Segoe UI, sans-serif";
        const w1 = ctx.measureText(line1).width;
        ctx.font = "500 10px Segoe UI, sans-serif";
        const w2 = ctx.measureText(line2).width;
        const boxW = Math.max(w1, w2) + 20;
        const boxH = 40;
        const tx = Math.min(w - boxW - 10, Math.max(10, this.hoverInfo.x + 14));
        const ty = Math.max(40, Math.min(h - boxH - 10, this.hoverInfo.y - 46));

        ctx.fillStyle = "rgba(15, 23, 42, 0.94)";
        ctx.strokeStyle = hTheme.primary;
        ctx.lineWidth = 1.3;
        ctx.beginPath();
        ctx.roundRect(tx, ty, boxW, boxH, 8);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = "#f8fafc";
        ctx.font = "700 11px Segoe UI, sans-serif";
        ctx.fillText(line1, tx + 10, ty + 16);
        ctx.fillStyle = "#94a3b8";
        ctx.font = "500 10px Segoe UI, sans-serif";
        ctx.fillText(line2, tx + 10, ty + 31);
      }
    }
  }

  /* =========================================================
     Dedicated Climate Scene Card Animator (Predict Tab)
     ========================================================= */
  class ClimateSceneAnimator {
    constructor(canvas, isVisibleFn = () => true) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.eventType = "Cyclone";
      this.severity = "Extreme";
      this.locationName = "Odisha Coast, India";
      this.particles = createClimateParticles(65);
      this.tick = 0;
      this.animId = null;
      this.isVisibleFn = isVisibleFn;
    }

    setClimate(eventType, severity, locationName) {
      this.eventType = eventType || "Default";
      this.severity = severity || "Moderate";
      this.locationName = locationName || "Global Hub";
    }

    start() {
      if (this.animId) return;
      const loop = () => {
        if (!document.hidden && this.isVisibleFn()) {
          this.drawFrame();
        }
        this.animId = requestAnimationFrame(loop);
      };
      this.animId = requestAnimationFrame(loop);
    }

    drawFrame() {
      this.tick += 0.035;
      const ctx = this.ctx;
      const w = this.canvas.width;
      const h = this.canvas.height;
      const theme = getTheme(this.eventType);

      const bg = ctx.createLinearGradient(0, 0, 0, h);
      bg.addColorStop(0, theme.bgTop);
      bg.addColorStop(1, theme.bgBottom);
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, w, h);

      drawClimateEffect(ctx, w, h, w * 0.5, h * 0.5, this.eventType, this.tick, this.particles, true);

      // HUD overlay
      ctx.fillStyle = "rgba(8, 15, 30, 0.72)";
      ctx.beginPath();
      ctx.roundRect(10, h - 42, w - 20, 32, 8);
      ctx.fill();
      ctx.strokeStyle = theme.primary;
      ctx.lineWidth = 1;
      ctx.stroke();

      ctx.fillStyle = theme.primary;
      ctx.font = "700 12px Segoe UI, sans-serif";
      ctx.fillText(`${this.eventType.toUpperCase()} • ${this.severity.toUpperCase()}`, 20, h - 22);

      ctx.fillStyle = "#e2e8f0";
      ctx.textAlign = "right";
      ctx.font = "600 11.5px Segoe UI, sans-serif";
      ctx.fillText(this.locationName, w - 20, h - 22);
      ctx.textAlign = "left";
    }
  }

  global.ClimateMaps = {
    AreaMapRenderer,
    ClimateSceneAnimator,
    MAP_PRESETS,
    getTheme,
  };
})(window);
