/* =========================================================
   Meteo Intelligence — Realistic Web Audio Sound Engine
   Procedural UI & Atmospheric Weather Soundscapes
   ========================================================= */

(function (global) {
  "use strict";

  class MeteoSoundEngine {
    constructor() {
      this.ctx = null;
      this.masterGain = null;
      this.weatherGain = null;
      this.activeWeatherNodes = [];
      this.weatherTimer = null;
      this.noiseBuffer = null;
      this.enabled = localStorage.getItem("meteo_sound_enabled") !== "false";
      this.lastHoverAt = 0;
      this._bindUnlock();
    }

    _bindUnlock() {
      const unlock = () => {
        if (!this.ctx) {
          this._initContext();
        } else if (this.ctx.state === "suspended") {
          this.ctx.resume().catch(() => {});
        }
      };
      ["pointerdown", "keydown"].forEach((evt) => {
        window.addEventListener(evt, unlock, { once: false, passive: true });
      });
    }

    _initContext() {
      const AudioCtx = global.AudioContext || global.webkitAudioContext;
      if (!AudioCtx) return null;
      if (!this.ctx) {
        this.ctx = new AudioCtx();
        this.masterGain = this.ctx.createGain();
        this.masterGain.gain.value = this.enabled ? 0.38 : 0;
        this.masterGain.connect(this.ctx.destination);

        this.weatherGain = this.ctx.createGain();
        this.weatherGain.gain.value = 1.0;
        this.weatherGain.connect(this.masterGain);

        this._buildNoiseBuffer();
      }
      if (this.ctx.state === "suspended") {
        this.ctx.resume().catch(() => {});
      }
      return this.ctx;
    }

    _buildNoiseBuffer() {
      if (!this.ctx || this.noiseBuffer) return;
      const sampleRate = this.ctx.sampleRate;
      const length = sampleRate * 3; // 3-second reusable pink-ish noise buffer
      const buffer = this.ctx.createBuffer(1, length, sampleRate);
      const data = buffer.getChannelData(0);
      let b0 = 0, b1 = 0, b2 = 0, b3 = 0, b4 = 0, b5 = 0, b6 = 0;
      for (let i = 0; i < length; i++) {
        const white = Math.random() * 2 - 1;
        b0 = 0.99886 * b0 + white * 0.0555179;
        b1 = 0.99332 * b1 + white * 0.0750759;
        b2 = 0.96900 * b2 + white * 0.1538520;
        b3 = 0.86650 * b3 + white * 0.3104856;
        b4 = 0.55000 * b4 + white * 0.5329522;
        b5 = -0.7616 * b5 - white * 0.0168980;
        data[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + white * 0.5362) * 0.08;
        b6 = white * 0.115926;
      }
      this.noiseBuffer = buffer;
    }

    isEnabled() {
      return this.enabled;
    }

    setEnabled(val) {
      this.enabled = Boolean(val);
      localStorage.setItem("meteo_sound_enabled", String(this.enabled));
      if (this.masterGain && this.ctx) {
        this.masterGain.gain.setTargetAtTime(
          this.enabled ? 0.38 : 0,
          this.ctx.currentTime,
          0.03
        );
      }
      if (!this.enabled) {
        this.stopWeather();
      } else {
        this._initContext();
        this.playTab();
      }
      return this.enabled;
    }

    toggle() {
      return this.setEnabled(!this.enabled);
    }

    _ready() {
      if (!this.enabled) return false;
      const ctx = this._initContext();
      return Boolean(ctx && this.masterGain);
    }

    _tone(freq, duration, type = "sine", volume = 0.2, delay = 0, endFreq = null, dest = null) {
      if (!this._ready()) return null;
      const now = this.ctx.currentTime + delay;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();

      osc.type = type;
      osc.frequency.setValueAtTime(freq, now);
      if (endFreq !== null) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(20, endFreq), now + duration);
      }

      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.linearRampToValueAtTime(volume, now + Math.min(0.02, duration * 0.25));
      gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);

      osc.connect(gain);
      gain.connect(dest || this.masterGain);

      osc.start(now);
      osc.stop(now + duration + 0.03);
      return osc;
    }

    _filteredNoise({
      duration = 2.6,
      filterType = "bandpass",
      freq = 1200,
      endFreq = null,
      q = 1.0,
      volume = 0.45,
      attack = 0.25,
      delay = 0,
    }) {
      if (!this._ready() || !this.noiseBuffer) return null;
      const now = this.ctx.currentTime + delay;
      const src = this.ctx.createBufferSource();
      src.buffer = this.noiseBuffer;
      src.loop = true;

      const filter = this.ctx.createBiquadFilter();
      filter.type = filterType;
      filter.frequency.setValueAtTime(freq, now);
      if (endFreq !== null) {
        filter.frequency.exponentialRampToValueAtTime(Math.max(40, endFreq), now + duration);
      }
      filter.Q.setValueAtTime(q, now);

      const gain = this.ctx.createGain();
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.linearRampToValueAtTime(volume, now + attack);
      gain.gain.setValueAtTime(volume * 0.9, Math.max(now + attack, now + duration - 0.6));
      gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);

      src.connect(filter);
      filter.connect(gain);
      gain.connect(this.weatherGain);

      src.start(now);
      src.stop(now + duration + 0.05);
      this.activeWeatherNodes.push(src);
      return { src, filter, gain };
    }

    stopWeather() {
      if (this.weatherTimer) {
        clearInterval(this.weatherTimer);
        this.weatherTimer = null;
      }
      this.activeWeatherNodes.forEach((node) => {
        try {
          node.stop();
        } catch (_e) {}
      });
      this.activeWeatherNodes = [];
    }

    playHover() {
      const now = performance.now();
      if (now - this.lastHoverAt < 75) return;
      this.lastHoverAt = now;
      this._tone(1180, 0.045, "sine", 0.04, 0, 1480);
    }

    playClick() {
      this._tone(680, 0.065, "triangle", 0.14, 0, 420);
      this._tone(1320, 0.04, "sine", 0.07, 0.01, 980);
    }

    playTab() {
      this._tone(523.25, 0.09, "sine", 0.11, 0, 659.25);
      this._tone(783.99, 0.12, "triangle", 0.08, 0.035, 1046.5);
    }

    playTheme(isLight) {
      if (isLight) {
        this._tone(440, 0.14, "sine", 0.12, 0, 880);
        this._tone(659.25, 0.16, "triangle", 0.09, 0.05, 1318.5);
      } else {
        this._tone(880, 0.15, "sine", 0.12, 0, 440);
        this._tone(659.25, 0.18, "triangle", 0.09, 0.05, 329.63);
      }
    }

    playStart() {
      const notes = [440, 554.37, 659.25, 880];
      notes.forEach((n, idx) => {
        this._tone(n, 0.12, "sine", 0.1, idx * 0.055);
      });
    }

    playSuccess() {
      const chord = [523.25, 659.25, 783.99, 987.77, 1174.66];
      chord.forEach((n, idx) => {
        this._tone(n, 0.34, idx % 2 === 0 ? "sine" : "triangle", 0.09, idx * 0.045);
      });
    }

    playError() {
      this._tone(310, 0.14, "sawtooth", 0.09, 0, 240);
      this._tone(220, 0.22, "sawtooth", 0.09, 0.12, 175);
    }

    playRadarPing() {
      this._tone(1046.5, 0.22, "sine", 0.09, 0, 1040);
      this._tone(1567.98, 0.28, "sine", 0.045, 0.06, 1560);
    }

    /* =========================================================
       Realistic Weather Soundscapes (Rain, Snow, Thunder, Cyclone, Heat)
       ========================================================= */

    playRainSound(duration = 2.8, heavy = false) {
      if (!this._ready()) return;
      // Steady rain wash (high-bandpass noise)
      this._filteredNoise({
        duration,
        filterType: "bandpass",
        freq: heavy ? 1900 : 2400,
        q: 0.7,
        volume: heavy ? 0.65 : 0.48,
        attack: 0.25,
      });
      // Soft low rain body
      this._filteredNoise({
        duration,
        filterType: "lowpass",
        freq: 650,
        q: 0.6,
        volume: heavy ? 0.38 : 0.24,
        attack: 0.3,
      });
      // Individual water droplet plinks
      for (let i = 0; i < 10; i++) {
        const d = 0.12 + Math.random() * (duration - 0.45);
        const f = 900 + Math.random() * 1400;
        this._tone(f, 0.06, "sine", 0.045, d, f * 1.45, this.weatherGain);
      }
    }

    playSnowSound(duration = 2.8) {
      if (!this._ready()) return;
      // Crisp wintry wind sweep
      this._filteredNoise({
        duration,
        filterType: "bandpass",
        freq: 520,
        endFreq: 920,
        q: 3.2,
        volume: 0.42,
        attack: 0.45,
      });
      // Soft powdery snow-flurry hiss
      this._filteredNoise({
        duration,
        filterType: "highpass",
        freq: 3800,
        q: 0.8,
        volume: 0.16,
        attack: 0.35,
      });
      // Subtle crystalline frost chimes
      const chimes = [1567.98, 2093.0, 2637.02];
      chimes.forEach((f, idx) => {
        this._tone(f, 0.45, "sine", 0.035, 0.18 + idx * 0.32, f * 0.99, this.weatherGain);
      });
    }

    playThunderSound(duration = 3.0) {
      if (!this._ready()) return;
      // Heavy storm rain
      this.playRainSound(duration, true);
      // Initial lightning crackle
      this._filteredNoise({
        duration: 0.22,
        filterType: "highpass",
        freq: 2200,
        q: 1.1,
        volume: 0.55,
        attack: 0.01,
        delay: 0.05,
      });
      // Deep rolling thunder rumble
      this._filteredNoise({
        duration: 2.2,
        filterType: "lowpass",
        freq: 170,
        endFreq: 65,
        q: 1.5,
        volume: 0.85,
        attack: 0.08,
        delay: 0.14,
      });
      this._tone(68, 1.3, "triangle", 0.18, 0.14, 36, this.weatherGain);
    }

    playCycloneSound(duration = 3.0) {
      if (!this._ready()) return;
      // Swirling gale-force wind howl
      this._filteredNoise({
        duration,
        filterType: "bandpass",
        freq: 280,
        endFreq: 760,
        q: 2.6,
        volume: 0.62,
        attack: 0.3,
      });
      // Driving rain bands
      this.playRainSound(duration, true);
      // Subtle radar warning ping
      this._tone(880, 0.18, "sine", 0.07, 0.05, 660, this.weatherGain);
    }

    playHeatwaveSound(duration = 2.6) {
      if (!this._ready()) return;
      // Warm dry desert breeze
      this._filteredNoise({
        duration,
        filterType: "bandpass",
        freq: 420,
        endFreq: 310,
        q: 1.4,
        volume: 0.32,
        attack: 0.4,
      });
      // Warm shimmering thermal chord
      this._tone(392, 0.9, "sine", 0.06, 0.05, 415, this.weatherGain);
      this._tone(587.33, 1.1, "sine", 0.045, 0.15, 600, this.weatherGain);
    }

    playWeatherAlert(eventType) {
      if (!this._ready()) return;
      this.stopWeather();
      const ev = String(eventType || "").toLowerCase();
      if (ev.includes("thunder")) {
        this.playThunderSound();
      } else if (ev.includes("cyclone") || ev.includes("hurricane") || ev.includes("typhoon")) {
        this.playCycloneSound();
      } else if (ev.includes("rain") || ev.includes("flood") || ev.includes("monsoon")) {
        this.playRainSound(2.8, ev.includes("flood"));
      } else if (ev.includes("snow") || ev.includes("cold") || ev.includes("blizzard") || ev.includes("arctic")) {
        this.playSnowSound();
      } else if (ev.includes("heat")) {
        this.playHeatwaveSound();
      } else {
        this.playRadarPing();
      }
    }
  }

  global.MeteoSound = new MeteoSoundEngine();
})(window);
