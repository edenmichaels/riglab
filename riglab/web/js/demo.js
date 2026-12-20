/* Preview mode: a fake backend with realistic numbers, used when the page is opened in a normal
   browser (no Python). Lets you click through and tweak the design without running RigLab. */
"use strict";

/* Overlay settings in preview mode (kept in browser storage). */
const DemoOverlay = {
  KEY: "riglab.demo.overlay",
  def: { enabled: true, stats: ["fps"], preset: "minimal", layout: "horizontal", size: "m", opacity: 0.85, text_color: "theme", fps_color: "auto",
    locked: true, minimised: false, snap: false, corner: "top-left", x: null, y: null, hotkey: "", move_hold: "Ctrl+Alt",
    editing: false, holding: false, hidden: false, game: "borderless" },
  load() { try { return Object.assign({}, this.def, JSON.parse(localStorage.getItem(this.KEY) || "{}")); } catch { return Object.assign({}, this.def); } },
  save(o) { try { localStorage.setItem(this.KEY, JSON.stringify(o)); } catch { /* ignore */ } return o; },
  PRESETS: { minimal: ["fps"], standard: ["fps", "cpu_temp", "gpu_temp"], full: ["fps", "low1", "frametime", "cpu_temp", "gpu_temp", "cpu_load", "gpu_load", "ram", "cpu_clock", "gpu_clock"] },
  presetOf(st) { for (const [k, v] of Object.entries(this.PRESETS)) if (JSON.stringify(v) === JSON.stringify(st)) return k; return "custom"; },
  set(values) {
    const o = this.load();
    for (const k of ["enabled", "stats", "layout", "size", "opacity", "text_color", "snap", "hotkey", "fps_color", "move_hold"]) if (k in values) o[k] = values[k];
    if (this.PRESETS[values.preset]) { o.stats = this.PRESETS[values.preset].slice(); o.layout = values.preset === "full" ? "vertical" : "horizontal"; }
    if (!o.stats || !o.stats.length) o.stats = ["fps"];
    o.preset = this.presetOf(o.stats);
    return this.save(o);
  },
  config() {
    const o = this.load();
    let theme = "dark"; try { theme = JSON.parse(localStorage.getItem("riglab.theme") || "{}").theme || "dark"; } catch { /* default */ }
    const editing = !!(o.editing || (o.holding && o.move_hold));
    return { stats: o.stats, layout: o.layout, size: o.size, opacity: o.opacity, text_color: o.text_color, fps_color: o.fps_color, locked: !editing,
      minimised: o.minimised && !editing, theme, edit: editing, editing, hotkey: o.hotkey, move_hold: o.move_hold,
      visible: !!o.enabled && !o.hidden && o.game !== "exclusive" };
  },
  status() {
    const o = this.load(), ex = o.game === "exclusive";
    return { enabled: !!o.enabled, visible: !!o.enabled && !o.hidden && !ex, hidden_by_key: !!o.hidden, editing: !!(o.editing || o.holding), fullscreen: o.game,
      minimised: !!o.minimised, running: !!o.enabled,
      app: "Game.exe", hotkey_ok: true, repairs: 0, last_error: null,
      notice: ex ? "Game.exe is running in exclusive fullscreen, so Windows doesn't let anything draw on top of it - including RigLab's overlay. In the game's display settings, choose Borderless or Windowed fullscreen and the overlay will show." : null };
  },
};


class DemoApi {
  constructor() {
    this.t0 = Date.now();
    this.hist = {};
    this.curves = {};
    this.fanOn = true;
    this.bench = { running: false, msg: "", progress: 0, results: [], error: null };
    this.stress = null;
    this.gpuRes = null;
    this.cfg = { alerts: { enabled: true, cpu_temp_max: 90, gpu_temp_max: 85, drive_temp_max: 65, cooldown_seconds: 120 },
      overlay: { enabled: false, corner: "top-left", opacity: 0.85, show_fps: false, mode: "full", size: "m", fps_color: "auto", x: null, y: null }, logging: { enabled: false, interval_s: 5 },
      openrgb: { host: "127.0.0.1", port: 6742 }, minimize_to_tray: true, start_minimized: false, poll_interval_ms: 1000 };
    this.defs = this.makeDefs();
    for (let i = 0; i < 120; i++) this.sample(-120 + i);
  }
  makeDefs() {
    const C = "AMD Ryzen 7 7800X3D", G = "NVIDIA GeForce RTX 4070 SUPER", M = "ASUS TUF GAMING B650-PLUS WIFI › Nuvoton NCT6799D",
      X = "Corsair Commander Core XT", S = "Samsung SSD 990 PRO 2TB", R = "Generic Memory";
    const d = [];
    const add = (id, hw, type, kind, name, base, amp, unit, extra = {}) => d.push({ id, hw, type, kind, name, base, amp, unit, ...extra });
    add("/amdcpu/0/temperature/2", C, "Cpu", "Temperature", "Core (Tctl/Tdie)", 58, 9, "°C");
    add("/amdcpu/0/temperature/3", C, "Cpu", "Temperature", "CCD1 (Tdie)", 55, 8, "°C");
    add("/amdcpu/0/load/0", C, "Cpu", "Load", "CPU Total", 24, 18, "%");
    for (let i = 1; i <= 8; i++) add(`/amdcpu/0/load/${i}`, C, "Cpu", "Load", `CPU Core #${i}`, 22, 22, "%");
    for (let i = 1; i <= 8; i++) add(`/amdcpu/0/clock/${i}`, C, "Cpu", "Clock", `Core #${i}`, 4700, 250, "MHz");
    add("/amdcpu/0/power/0", C, "Cpu", "Power", "Package", 48, 22, "W");
    add("/amdcpu/0/voltage/0", C, "Cpu", "Voltage", "Core (SVI2 TFN)", 1.12, 0.06, "V");
    add("/gpu-nvidia/0/temperature/0", G, "GpuNvidia", "Temperature", "GPU Core", 52, 10, "°C");
    add("/gpu-nvidia/0/temperature/2", G, "GpuNvidia", "Temperature", "GPU Hot Spot", 63, 11, "°C");
    add("/gpu-nvidia/0/load/0", G, "GpuNvidia", "Load", "GPU Core", 35, 30, "%");
    add("/gpu-nvidia/0/clock/0", G, "GpuNvidia", "Clock", "GPU Core", 2450, 300, "MHz");
    add("/gpu-nvidia/0/power/0", G, "GpuNvidia", "Power", "GPU Package", 95, 70, "W");
    add("/gpu-nvidia/0/fan/0", G, "GpuNvidia", "Fan", "GPU Fan 1", 1200, 300, "RPM");
    add("/ram/load/0", R, "Memory", "Load", "Memory", 46, 4, "%");
    add("/ram/data/0", R, "Memory", "Data", "Memory Used", 14.6, 1.2, "GB");
    add("/lpc/nct6799d/temperature/0", M, "SuperIO", "Temperature", "Motherboard", 38, 2, "°C");
    add("/lpc/nct6799d/temperature/1", M, "SuperIO", "Temperature", "CPU Socket", 44, 3, "°C");
    add("/lpc/nct6799d/fan/0", M, "SuperIO", "Fan", "CPU Fan", 1150, 120, "RPM");
    add("/lpc/nct6799d/fan/1", M, "SuperIO", "Fan", "Chassis Fan #1", 860, 60, "RPM");
    add("/lpc/nct6799d/control/0", M, "SuperIO", "Control", "CPU Fan", 45, 6, "%", { ctrl: true });
    add("/lpc/nct6799d/control/1", M, "SuperIO", "Control", "Chassis Fan #1", 38, 4, "%", { ctrl: true });
    for (let i = 1; i <= 3; i++) {
      add(`/liquidctl/0/rpm/fan${i}`, X, "Controller", "Fan", `Fan speed ${i}`, 1020 + i * 15, 70, "RPM");
      add(`/liquidctl/0/control/fan${i}`, X, "Controller", "Control", `Fan ${i}`, 50, 0, "%", { ctrl: true });
    }
    add("/liquidctl/0/temp/temperature_1", X, "Controller", "Temperature", "Temperature 1", 31, 1, "°C");
    add("/nvme/0/temperature/0", S, "Storage", "Temperature", "Composite Temperature", 41, 3, "°C");
    add("/nvme/0/load/0", S, "Storage", "Load", "Used Space", 61, 0, "%");
    add("/ps/ram/used", "Memory", "Memory", "Data", "Memory Used", 14.6, 1, "GB");
    add("/ps/ram/avail", "Memory", "Memory", "Data", "Memory Available", 17.1, 1, "GB");
    add("/ps/disk/read", "Disks (all)", "Storage", "Throughput", "Read", 2.5e6, 2.4e6, "B/s");
    add("/ps/disk/write", "Disks (all)", "Storage", "Throughput", "Write", 1.1e6, 1.0e6, "B/s");
    add("/ps/net/down", "Network", "Network", "Throughput", "Download", 3.2e6, 3e6, "B/s");
    add("/ps/net/up", "Network", "Network", "Throughput", "Upload", 2.4e5, 2e5, "B/s");
    return d;
  }
  load() { // fake "game" load cycle
    const t = (Date.now() - this.t0) / 1000;
    let x = 0.5 + 0.5 * Math.sin(t / 23) * Math.sin(t / 7.3);
    if (this.stress && this.stress.running) x = 1;
    return x;
  }
  val(d, t) {
    const L = this.load(), n = Math.sin(t * 1.7 + d.id.length) * 0.3 + Math.sin(t * 0.37 + d.base) * 0.4 + (Math.random() - .5) * .3;
    if (d.ctrl && d.id.startsWith("/liquidctl") && this.curves[d.id]) return this.curves[d.id].applied;
    let v = d.base + d.amp * ((L - 0.5) * 1.6 + n * 0.6);
    if (d.kind === "Load" || d.kind === "Control") v = Math.max(0, Math.min(100, v));
    if (d.kind === "Throughput") v = Math.max(0, d.base * (0.2 + Math.random() * 1.6));
    return d.kind === "Voltage" ? +v.toFixed(3) : +v.toFixed(2);
  }
  sample(rel) {
    const t = (Date.now() - this.t0) / 1000 + rel;
    for (const d of this.defs) {
      const v = this.val(d, t);
      d.value = v; d.min = Math.min(d.min ?? v, v); d.max = Math.max(d.max ?? v, v);
      (this.hist[d.id] ||= []).push([Date.now() / 1000 + rel, v]);
      if (this.hist[d.id].length > 300) this.hist[d.id].shift();
    }
  }
  f(d, v) {
    if (v == null) return "—";
    if (d.kind === "Throughput") return fmt.rate(v);
    if (d.kind === "Fan" || d.kind === "Clock") return fmt.n(v, 0) + " " + d.unit;
    if (d.kind === "Voltage") return v.toFixed(3) + " V";
    return v.toFixed(1) + " " + d.unit;
  }
  // ------------------------------------------------------------ api
  async info() { const ui = this.uiCfg ||= this._uiLoad(); return { ui, view: ui.view || "simple", lights: window.EXPLAIN_DATA ? window.EXPLAIN_DATA.lights : {}, version: "3.19.0", admin: true, sensor_driver: true, windows_name: "Alex Preview", platform: "win32", demo: true, status: this.status() }; }
  status() { return { "LibreHardwareMonitor": "active", "liquidctl (fan hubs / AIOs)": "active", "NVIDIA NVML": "active", psutil: "active" }; }
  async snapshot() {
    this.sample(0);
    const by = (id) => this.defs.find(d => d.id === id);
    const v = (id) => by(id)?.value ?? null;
    const sensors = this.defs.map(d => ({ id: d.id, hw: d.hw, type: d.type, kind: d.kind, name: d.name, value: d.value, min: d.min, max: d.max,
      unit: d.unit, fmt: this.f(d, d.value), fmin: this.f(d, d.min), fmax: this.f(d, d.max), ctrl: !!d.ctrl }));
    const clocks = this.defs.filter(d => d.type === "Cpu" && d.kind === "Clock").map(d => d.value);
    return { t: Date.now() / 1000, sensors, status: this.status(), summary: {
      cpu_temp: v("/amdcpu/0/temperature/2"), cpu_load: v("/amdcpu/0/load/0"), cpu_power: v("/amdcpu/0/power/0"),
      gpu_temp: v("/gpu-nvidia/0/temperature/0"), gpu_load: v("/gpu-nvidia/0/load/0"), gpu_power: v("/gpu-nvidia/0/power/0"),
      ram_load: v("/ram/load/0"), cpu_clock: clocks.reduce((a, b) => a + b, 0) / clocks.length,
      ram_used: v("/ps/ram/used"), ram_avail: v("/ps/ram/avail"), disk_r: v("/ps/disk/read"), disk_w: v("/ps/disk/write"),
      net_d: v("/ps/net/down"), net_u: v("/ps/net/up"),
      ids: { cpu_temp: "/amdcpu/0/temperature/2", cpu_load: "/amdcpu/0/load/0", cpu_power: "/amdcpu/0/power/0", gpu_temp: "/gpu-nvidia/0/temperature/0",
        gpu_load: "/gpu-nvidia/0/load/0", gpu_power: "/gpu-nvidia/0/power/0", ram_load: "/ram/load/0" } } };
  }
  async series(ids) { const now = Date.now() / 1000, o = {}; for (const i of ids) if (i) o[i] = (this.hist[i] || []).map(([t, v]) => [t - now, v]); return o; }
  async inventory() {
    await new Promise(r => setTimeout(r, 500));
    return { sections: {
      Processor: [{ Model: "AMD Ryzen 7 7800X3D 8-Core Processor", "Cores / Threads": "8 / 16", "Max clock": "4201 MHz", "L2 / L3 cache": "8 MB / 96 MB", Socket: "AM5", Virtualization: "Enabled" }],
      Graphics: [{ Model: "NVIDIA GeForce RTX 4070 SUPER", Driver: "32.0.15.6614 (2026-10-21)", Display: "2560x1440 @ 165 Hz" }],
      Motherboard: [{ Manufacturer: "ASUSTeK COMPUTER INC.", Model: "TUF GAMING B650-PLUS WIFI", Revision: "Rev 1.xx" }, { BIOS: "American Megatrends 3222", "BIOS date": "2026-03-14" }],
      Memory: [{ Total: "32.0 GB", Sticks: "2", Type: "DDR5", "Rated speed": "6000 MT/s", "Running speed": "6000 MT/s" },
        { Slot: "DIMM_A2", Size: "16.0 GB", "Maker / Part": "G.Skill F5-6000J3038F16G", Speed: "6000 / 6000 MT/s" },
        { Slot: "DIMM_B2", Size: "16.0 GB", "Maker / Part": "G.Skill F5-6000J3038F16G", Speed: "6000 / 6000 MT/s" }],
      Storage: [{ Drive: "Samsung SSD 990 PRO 2TB", Type: "SSD (NVMe)", Size: "1.8 TB", Health: "Healthy", Firmware: "4B2QJXD7" },
        { Volume: "C:\\", "File system": "NTFS", Used: "1.1 TB of 1.8 TB (61%)" }],
      Displays: [{ Monitor: "LG ULTRAGEAR", "Maker code": "GSM" }],
      Network: [{ Adapter: "Realtek Gaming 2.5GbE Family Controller", MAC: "A1:B2:C3:D4:E5:F6", Link: "1000 Mbps" }],
      Audio: [{ Device: "Realtek USB Audio", Status: "OK" }, { Device: "NVIDIA High Definition Audio", Status: "OK" }],
      System: [{ OS: "Microsoft Windows 11 Home", Build: "10.0.26100 (64-bit)", Uptime: "0d 3h 12m" }] },
      drives: [{ Name: "Samsung SSD 990 PRO 2TB", Verdict: "Good", Temp: 41, Wear: 2, PowerOnHours: 1840, ReadErrors: 0, WriteErrors: 0, Notes: "No problems found" }] };
  }
  async export_report() { return "C:\\Users\\you\\AppData\\Roaming\\RigLab\\reports\\RigLab_report.html"; }
  async diagnostics() {
    return [
      { id: "admin", title: "Running as administrator", ok: true, detail: "Good." },
      { id: "lhm", title: "Detailed sensor library (LibreHardwareMonitor)", ok: true, detail: "Loaded (v0.9.6 LibreHardwareMonitor.zip (netfx 4)) via netfx.", fix: "redownload_lhm", fix_label: "Re-download" },
      { id: "pawnio", title: "PawnIO driver", ok: true, detail: "Installed." },
      { id: "cpu_temp", title: "CPU temperature & power", ok: true, detail: "Reading." },
      { id: "gpu", title: "Graphics card sensors", ok: true, detail: "Reading." },
      { id: "fans_mobo", title: "Motherboard fan headers", ok: true, detail: "2 controllable." },
      { id: "fans_hub", title: "USB fan hubs / AIOs (Corsair Commander Core/XT/ST/Pro, NZXT…)", ok: true, detail: "3 channels controllable via liquidctl.", fix: "rescan_hubs", fix_label: "Rescan" },
      { id: "openrgb", title: "OpenRGB (lighting)", ok: true, detail: "Connected." }];
  }
  async fix(a) { this._log("fix", "Fix it: " + a.replace(/_/g, " "), null, null, false, "fix"); if (a === "redownload_lhm") { this.lhm_install(false); return "started"; } await new Promise(r => setTimeout(r, 800)); return "Done (preview mode)"; }
  async lhm_install() {
    const t0 = Date.now(), lines = ["Downloading latest release…"];
    this.lhm = { t0, lines };
    return true;
  }
  async lhm_status() {
    const L = this.lhm; if (!L) return { running: false, progress: 0, log: [], lhm: "active", ok: null };
    const el = (Date.now() - L.t0) / 1000, p = Math.min(1, el / 4);
    if (el > 1.5 && L.lines.length === 1) L.lines.push("  got 6.3 MB", "  build type: netfx 4.7.2", "Unpacked 55 files (netfx 4.7.2)");
    if (el > 3 && L.lines.length === 4) L.lines.push("Installed latest release (netfx 4.7.2).", "Starting sensors…");
    const running = el < 4;
    return { running, progress: p, step: running ? `Downloading latest release… ${(p * 6.3).toFixed(1)} / 6.3 MB` : "", log: L.lines, ok: running ? null : true, error: null, lhm: el < 5 ? "starting" : "active", installed: "latest release (netfx 4.7.2)" };
  }
  async drives() { return ["C:\\", "D:\\"]; }
  async bench_start(o) {
    Object.assign(this.bench, { running: true, progress: 0, results: [], error: null });
    const steps = [o.cpu && "CPU single-core", o.cpu && "CPU multi-core", o.memory && "Memory", o.disk && "Disk"].filter(Boolean);
    let i = 0;
    const tick = () => {
      this.bench.progress = Math.min(1, this.bench.progress + 0.04);
      this.bench.msg = steps[Math.min(steps.length - 1, Math.floor(this.bench.progress * steps.length))] + "…";
      if (this.bench.progress >= 1) {
        this.bench.running = false; this.bench.msg = "Done";
        const R = [];
        if (o.cpu) R.push({ name: "CPU single-core", score: 9480, unit: "pts", details: { "Integer ops/s": 1288, "FP GFLOPS": 69.8 } },
          { name: "CPU multi-core", score: 71230, unit: "pts", details: { "Integer ops/s": 9930, "FP GFLOPS": 512.3, Threads: 16, Scaling: "7.5x" } });
        if (o.memory) R.push({ name: "Memory bandwidth", score: 38.4, unit: "GB/s", details: { Buffer: "512 MB" } }, { name: "Memory random access", score: 168.2, unit: "M/s", details: {} });
        if (o.disk) R.push({ name: "Disk sequential write", score: 5940, unit: "MB/s", details: {} }, { name: "Disk sequential read", score: 6870, unit: "MB/s", details: {} }, { name: "Disk random 4K read", score: 18300, unit: "IOPS", details: { "Avg latency": "55 µs" } });
        this.bench.results = R;
      } else setTimeout(tick, 120);
      i++;
    };
    tick();
    return true;
  }
  async bench_status() { return this.bench; }
  async bench_finish(gpu) {
    const rows = this.bench.results.map(r => ({ ...r, best: r.score * 0.97, change: 3.1 }));
    if (gpu && gpu.score) rows.push({ name: "GPU 3D render", score: Math.round(gpu.score), unit: "pts", details: { "Avg FPS": gpu.avg_fps.toFixed(1) }, best: null, change: null });
    return rows;
  }
  async bench_history() { return [{ time: "2026-11-10 19:42", results: [{ name: "CPU single-core", score: 9220, unit: "pts" }, { name: "CPU multi-core", score: 69800, unit: "pts" }, { name: "GPU 3D render", score: 15400, unit: "pts" }] }]; }
  async gpu_window() { setTimeout(() => { this.gpuRes = { avg_fps: 214.2, low_fps: 188.4, score: 15620, resolution: "1280x720" }; }, 2500); return true; }
  async gpu_poll() { const r = this.gpuRes; this.gpuRes = null; return r; }
  async gpu_params() { return { mode: "bench", seconds: 20 }; }
  async gpu_result() { return true; }
  async stress_start(o) { this.stress = { running: true, start: Date.now(), o, samples: [], max: 0, errors: 0 }; return true; }
  async stress_stop() { if (this.stress) { this.stress.running = false; this.stress.reason = "stopped by user"; } return true; }
  async stress_status(since) {
    const s = this.stress;
    if (!s) return { running: false, elapsed: 0, errors: 0, iterations: 0, samples: [], total: 0 };
    const el = (Date.now() - s.start) / 1000;
    if (s.running) {
      const tt = 60 + 26 * (1 - Math.exp(-el / 25)) + Math.random() * 1.5;
      s.samples.push([el, +tt.toFixed(1), 48 + Math.random() * 3, 5050 - (tt > 84 ? 120 : 0) + Math.random() * 40, 88 + Math.random() * 6]);
      s.max = Math.max(s.max, tt);
      if (el >= Math.min(s.o.duration, 60)) { s.running = false; s.reason = "completed"; }
    }
    const out = { running: s.running, elapsed: el, errors: 0, iterations: Math.round(el * 410), max_temp: s.max, avg_temp: s.max - 4, peak_clock: 5080,
      end_clock: s.samples.length ? s.samples[s.samples.length - 1][3] : null, max_power: 94, throttling: false, reason: s.reason || "", samples: s.samples.slice(since), total: s.samples.length };
    if (!s.running) out.verdict = s.max >= 90 ? ["PASS (hot)", "No errors, but temps are high."] : ["PASS", "No errors and no throttling detected."];
    return out;
  }
  /* the demo rig is Eden's own setup: a Corsair Lighting Node Pro with fans on two channels, a SteelSeries
     Apex 3, Logitech G560 speakers, plus the motherboard's addressable header nobody has set up yet */
  lightDevs() {
    const L = this.L ||= { set: {}, zones: { "Gigabyte A520I AC|D_LED": { size: 48, unconfirmed: true },
      "Corsair Lighting Node Pro|Channel 1": { size: 48, per: 16, mount: "front" }, "Corsair Lighting Node Pro|Channel 2": { size: 16, per: 16, mount: "rear" } } };
    const Z = (dev, name, n, min, max) => { const zs = L.zones[dev + "|" + name]; const res = min != null && min !== max;
      return { name, leds: zs ? (zs.empty ? 0 : zs.size) : n, min: min ?? n, max: max ?? n, resizable: res, per: zs?.per || 0, empty: !!zs?.empty,
        unconfirmed: !!zs?.unconfirmed, mount: zs?.mount || "auto", problem: null }; };
    const D = (name, type, zones, wireless) => { const s = L.set[name] ||= { enabled: true, brightness: 1, order: "RGB", reverse: false, method: "stream", gamma: "auto" };
      zones.forEach((z, i) => z.index = i);
      const d = { key: name, name, type, vendor: "", zones, leds: zones.reduce((a, z) => a + z.leds, 0), modes: ["Direct", "Static"], active_mode: "Direct", direct: true,
        settings: s, wireless: !!wireless, native: false, testing: !!(this.devTests || {})[name], needs_setup: zones.some(z => z.unconfirmed) };
      const [cap, zc] = FxLib.capability(d); d.cap = cap; zones.forEach(z => { z.cap = zc[z.name] || "whole"; });
      return d; };
    return [
      D("Gigabyte A520I AC", "Motherboard", [Z("Gigabyte A520I AC", "D_LED", 0, 0, 1024), Z("Gigabyte A520I AC", "LED_C", 1)]),
      D("Gigabyte Radeon RX 7900 GRE GAMING OC", "Gpu", [0, 1, 2, 3, 4].map(i => Z("x", "Zone " + (i + 1), 1))),
      D("Corsair Lighting Node Pro", "Ledstrip", [Z("Corsair Lighting Node Pro", "Channel 1", 0, 0, 204), Z("Corsair Lighting Node Pro", "Channel 2", 0, 0, 204)]),
      D("Logitech G560 Gaming Speaker", "Speaker", ["Left Front", "Right Front", "Left Rear", "Right Rear"].map(n => Z("x", n, 1))),
      D("SteelSeries Apex 3", "Keyboard", [Z("x", "Keyboard", 10)]),
      D("Logitech G305 Lightspeed", "Mouse", [Z("x", "Logo", 1)], true)];
  }
  /* The demo "engine": works out one frame for every device the way fxengine/lighting.py do (effect -> one colour
     for devices that can only show one -> brightness -> device order), keeps it, and both the Lighting diagram and
     the 3D PC show exactly this frame - just like the real app shows what it really sent. */
  _demoFrame() {
    const now = performance.now();
    if (this._df && now - this._df.at < 30) return this._df.out;
    const starting = !this.lightT || Date.now() - this.lightT < 2500;
    let out;
    if (starting || this.lightPaused || typeof FxLib === "undefined") out = { ok: true, running: false, seq: this._seq || 0, devices: [] };
    else {
      const all = this.lightDevs(), devs = all.filter(d => d.settings.enabled);
      const s = this.lightPreview || this.lightState || Object.assign({ effect: "Rainbow Wave", brightness: 1 }, FxLib.defaults("Rainbow Wave"));
      const sig = JSON.stringify([devs.map(d => [d.key, d.cap, d.zones.map(z => [z.name, z.leds, z.per, z.mount, z.unconfirmed])]), this.lightSpace || {}]);
      if (sig !== this._dsig) { this._dsig = sig; this._dS = FxLib.space(FxLib.pieces(devs, this.lightSpace || {})); }
      const S = this._dS;
      this._dClock ||= FxLib.clock();
      const name = FxLib.resolve(s.effect || "Off")[0], t = this._dClock(s);
      let cols = name === "Off" || !S.n ? S.x.map(() => [0, 0, 0]) : FxLib.renderAvg(name, S, t, Object.assign(FxLib.defaults(name), s),
        { hour: FxLib.nowHour(), inputs: FxLib.previewInputs(t), c1: s.color, c2: s.color2, custom: this.customPal });
      cols = FxLib.honest(S, cols, devs);
      const lay = {};
      S.where.forEach(([k, zn, i], j) => { ((lay[k] ||= {})[zn] ||= [])[i] = cols[j]; });
      const wall = Date.now() / 1000;
      this._seq = (this._seq || 0) + 1;
      out = { ok: true, running: true, seq: this._seq, devices: all.map(d => {
        const ds = d.settings, zones = d.zones.filter(z => z.leds > 0).map(z => [z.name, z.leds]);
        if (!ds.enabled) return { key: d.key, name: d.name, status: "off", say: "Switched off in RigLab", rate: 0, age: null, seq: 0, zones: [], reverse: false, method: ds.method, cols: [], testing: false };
        const test = (this.devTests || {})[d.key], dot = test ? FxLib.dotPattern(d, (Date.now() - test) / 1000) : null;
        if (test && (Date.now() - test) / 1000 > 20) delete this.devTests[d.key];
        const k = (s.brightness ?? 1) * (ds.brightness ?? 1) * 255;
        let arr = [];
        for (const [zn, n] of zones) {
          const wiz = (this.wizTests || {})[d.key + "|" + zn];
          let zc;
          if (dot) zc = dot[zn];
          else if (wiz) zc = FxLib.testPattern(wiz, n);
          else zc = Array.from({ length: n }, (_, i) => { const c = (lay[d.key] || {})[zn]?.[i] || [0, 0, 0]; return c.map(v => Math.round(Math.max(0, Math.min(255, v * k)))); });
          if (ds.reverse) zc = zc.slice().reverse();
          arr = arr.concat(zc);
        }
        if (ds.method === "static" && arr.length) arr = arr.map(() => arr[0].slice());
        return { key: d.key, name: d.name, status: "live", say: "Live", rate: FxLib.rateFor(d), age: 0.01, seq: this._seq, zones, reverse: !!ds.reverse,
          method: ds.method, cols: arr, testing: !!test };
      }) };
    }
    this._df = { at: now, out };
    return out;
  }
  async light_frame() { return this._demoFrame(); }
  /* the colours each device shows right now (the 3D PC): the same frame, zone by zone in layout order */
  async light_live() {
    const fr = this._demoFrame();
    if (!fr.running) return { ok: true, running: false, devices: [] };
    const devs = this.lightDevs();
    return { ok: true, running: true, devices: fr.devices.filter(f => f.cols.length).map(f => {
      const d = devs.find(x => x.key === f.key) || { zones: [] };
      let i = 0;
      return { key: f.key, name: f.name, leds: f.cols.length, zones: f.zones.map(([zn, n]) => {
        const part = f.cols.slice(i, i + n); i += n;
        return { name: zn, cols: f.reverse ? part.reverse() : part, per: (d.zones.find(z => z.name === zn) || {}).per || 0 }; }) };
    }) };
  }
  async light_device_test(key, on = true) { this.devTests ||= {}; if (on) this.devTests[key] = Date.now(); else delete this.devTests[key]; return { ok: true }; }
  async light_check() { return { ok: true, checks: this.lightDevs().filter(d => d.settings.enabled).map(d => ({ key: d.key, ok: true, say: "matches what RigLab sent", differ: 0, leds: d.leds })) }; }
  /* demo copy of fxengine.build_state: an effect's saved settings, then the change, then cleaned */
  _fxState(patch, cur) {
    const name = FxLib.resolve(patch.effect || cur.effect)[0], saved = name !== cur.effect ? (this.fxSaved[name] || {}) : cur;
    const st = Object.assign({ effect: name, brightness: cur.brightness ?? 1, color: cur.color || "#00c8ff", color2: cur.color2 || "#ff00a0" }, FxLib.defaults(name));
    const keep = new Set([...Object.keys(FxLib.defaults(name)), "color", "color2", "brightness"]);
    for (const [k, v] of Object.entries(Object.assign({}, saved, patch))) if (keep.has(k) && v != null) st[k] = v;
    return st;
  }
  async light_state() {
    if (!this.lightT) this.lightT = Date.now();
    const starting = Date.now() - this.lightT < 2500;
    const devs = starting ? [] : this.lightDevs();
    const leds = devs.filter(d => d.settings.enabled).reduce((a, d) => a + d.leds, 0);
    return { status: this.lightPaused ? "paused" : starting ? "starting" : "running", msg: starting ? "Detecting your RGB devices…" : "", error: null,
      stats: { fps: 60, leds, frames: 0, errors: 0 }, devices: devs, state: this.lightState ||= Object.assign({ effect: "Rainbow Wave", color: "#00c8ff", color2: "#ff00a0", brightness: 1 }, FxLib.defaults("Rainbow Wave")),
      effects: FxLib.EFFECTS.map(e => e.name).concat(["Custom Paint", "Off"]), palettes: FxLib.PAL_NAMES,
      preview: this.lightPreview || null, fx_settings: this.fxSaved ||= {}, custom_palette: this.customPal || null,
      upgrade_note: this.upgradeNote === undefined ? (this.upgradeNote = { old: "Rainbow sweep", new: "Rainbow Wave" }) : this.upgradeNote,
      hub: this.fxHub ||= { favourites: ["Aurora", "Fire"], recent: [] }, notes: [], fan_types: { "LL120 / LL140": 16, "QL120 / QL140": 34, "HD120 RGB": 12, "ML120 / ML140 Pro RGB": 4, "SP120 RGB Elite": 8, "Lighting Node LED strip": 10, "LS100 strip (250 mm)": 15 },
      orders: ["RGB", "RBG", "GRB", "GBR", "BRG", "BGR"], exe: "C:\\Program Files\\RigLab\\vendor\\openrgb\\OpenRGB.exe", port: 6743,
      own_drivers: !!this._own, user_openrgb: false, checks: [], mounts: FxLib.LY.MOUNT_NAMES, native_supported: [{ name: "Logitech G560", state: "experimental" }, { name: "SteelSeries Apex 3", state: "needs a USB recording" }, { name: "Corsair Lighting Node Pro", state: "needs a USB recording" }],
      setup: devs.flatMap(d => d.zones.filter(z => z.unconfirmed).map(z => ({ key: d.key, zone: z.name }))),
      boot: starting ? { state: "none", say: "Windows just started, so RigLab is checking for your lights (this can take up to a minute)." }
        : { state: "good", say: `When RigLab started, it checked for your lights, found ${devs.length} devices and reapplied your last effect.` },
      last_effect: this.lastEffect || "Rainbow Wave" };
  }
  gtCaps() {
    return this.gt ||= { core_offset: { min: -500, max: 500, step: 5, value: 0, default: 0, label: "Core clock offset", unit: "MHz", help: "Shifts the whole boost curve. Raise in +15-30 MHz steps and test each step." },
      core_cap: { min: 1035, max: 3105, step: 15, value: 3105, default: 3105, label: "Max core clock (cap)", unit: "MHz", help: "Undervolt the easy way: cap the clock a little below your stock boost and add a core offset." },
      mem_offset: { min: -1000, max: 3000, step: 10, value: 0, default: 0, label: "Memory clock offset", unit: "MHz", help: "VRAM overclock. Go up +100-200 at a time; if the score drops, back off." },
      power: { min: 100, max: 182, step: 1, value: 170, default: 170, label: "Power limit", unit: "W", help: "Maximum board power." },
      fan_manual: { value: false, label: "Manual fan speed", help: "Off = the card's automatic fan curve." },
      fan_speed: { min: 30, max: 100, step: 1, value: 60, default: null, label: "Fan speed (manual)", unit: "%", help: "Used while Manual fan speed is on." } };
  }
  async gpu_tune_state() { const c = this.gtCaps(); const fac = Object.values(c).every(x => x.default == null || x.value === x.default);
    return { backend: "nvml", backend_label: "Live control via NVIDIA driver (NVML)", error: null, note: null, selected: 0,
      gpus: [{ name: "NVIDIA GeForce RTX 3060", vendor: "nvidia", integrated: false }],
      gpu: { name: "NVIDIA GeForce RTX 3060", vram_mb: 12288, driver: "576.88", bios: "94.06.2F.00.9A" }, caps: c, at_factory: fac, pending: this.gtPend || {} }; }
  async gpu_setup_check() { await new Promise(r => setTimeout(r, 900));
    return { ready: true, gpu: { name: "NVIDIA GeForce RTX 3060", vendor: "nvidia" }, steps: [
      { id: "detect", title: "Graphics card", state: "ok", text: "NVIDIA GeForce RTX 3060 (NVIDIA)" },
      { id: "driver", title: "Driver", state: "warn", text: "Installed 576.88. NVIDIA's newest for your card is 581.57. Newer drivers fix tuning bugs and add support.", action: "install_nvidia", label: "Download & install 581.57" },
      { id: "admin", title: "Administrator rights", state: "ok", text: "RigLab runs as administrator." },
      { id: "interface", title: "Tuning interface", state: "ok", text: "Live control via NVIDIA driver (NVML) - 6 controls found." },
      { id: "controls", title: "Controls", state: "ok", text: "Every slider was tested and the driver accepts changes: Core clock offset, Memory clock offset, Power limit." },
      { id: "fps", title: "FPS capture (PresentMon)", state: "ok", text: "Ready for third-party benchmarks and games." }] }; }
  async gpu_setup_fix(a) { this._log("gpu_setup", "Graphics card setup: " + String(a).replace(/_/g, " "), null, null, false, "fix", "Medium"); this.fixT = Date.now(); return { ok: true }; }
  async gpu_setup_job() { const p = Math.min(100, Math.round((Date.now() - this.fixT) / 40)); return p < 100 ? { running: true, msg: `Downloading… ${Math.round(p * 6.5)} / 650 MB`, pct: p } : { running: false, ok: true, msg: "NVIDIA installer 581.57 started. Choose Express installation." }; }
  async gpu_select() { return this.gpu_tune_state(); }
  async gpu_tune_apply(v) { this._log("gpu_tune", "Applied graphics card tuning (" + Object.keys(v).join(", ") + ")", "stock", v, true, "you", "High"); for (const [k, x] of Object.entries(v)) this.gtCaps()[k].value = x; this.gtPend = { state: "unverified" }; return { result: Object.fromEntries(Object.keys(v).map(k => [k, "ok"])), state: await this.gpu_tune_state() }; }
  async gpu_tune_reset() { this._log("gpu_reset", "Put the graphics card back to normal settings", null, null, false, "you", "None"); for (const c of Object.values(this.gtCaps())) if (c.default != null) c.value = c.default; this.gtCaps().fan_manual.value = false; this.gtPend = {}; return { ok: true, state: await this.gpu_tune_state() }; }
  async gpu_tune_confirm() { this.gtPend = { state: "verified" }; return true; }
  async gpu_metrics() { const c = this.gtCaps(), t = Date.now() / 1000, load = this.gtRun?.running ? 99 : 4;
    const clk = Math.min(c.core_cap.value, 2640 + c.core_offset.value);
    return { clock: load > 50 ? Math.round(clk + Math.sin(t) * 15) : 210, vram_clock: load > 50 ? 10501 + c.mem_offset.value : 405, board_power: load > 50 ? Math.round(Math.min(c.power.value, 196 * clk / 2640)) : 14,
      temp: load > 50 ? 66 : 36, hotspot: load > 50 ? 78 : 40, voltage: load > 50 ? Math.round(1000 * clk / 2700) : 880, fan_pct: c.fan_manual.value ? c.fan_speed.value : load > 50 ? 52 : 0, usage: load, ...(this.gtRun?.running ? { fps: 142 + Math.round(Math.sin(t) * 6) } : {}) }; }
  async gpu_benchmarks() { return [{ name: "Unigine Heaven", exe: "C:\\Program Files (x86)\\Unigine\\Heaven Benchmark 4.0\\heaven.bat" }, { name: "3DMark", exe: "C:\\...\\3DMark.exe" }]; }
  async gpu_bench_add() { return this.gpu_benchmarks(); }
  async gpu_run_start(source, exe, seconds, label) { this.gtRun = { running: true, label, source: source === "builtin" ? "builtin" : (exe ? "Heaven" : "external"), t0: Date.now(), seconds: seconds || 0, n: 0 }; return { ok: true }; }
  async gpu_run_status() { const r = this.gtRun; if (!r) return { running: false };
    const el = Math.round((Date.now() - r.t0) / 1000); const m = await this.gpu_metrics(); r.n++;
    if (r.running && (r.stopNow || (r.seconds && el >= Math.min(r.seconds, 6)))) { r.running = false; const c = this.gtCaps(); const k = (Math.min(c.core_cap.value, 2640 + c.core_offset.value) / 2640) * (1 + c.mem_offset.value / 30000);
      const run = { id: Date.now(), label: r.label, source: r.source, time: new Date().toLocaleString(), settings: Object.fromEntries(Object.entries(c).map(([a, b]) => [a, b.value])), at_factory: false,
        stats: { score: r.score || Math.round(14800 * k), fps_avg: +(142 * k).toFixed(1), fps_low: +(118 * k).toFixed(1), clock_avg: m.clock, clock_max: m.clock + 30, vram_clock_avg: m.vram_clock,
          power_avg: m.board_power, power_max: m.board_power + 22, voltage_avg: m.voltage, temp_avg: 63, fps_low01: +(96 * k).toFixed(1), temp_max: 66, hotspot_max: 84, fan_avg: 1460, usage_avg: 98.6, fps_per_watt: +((142 * k) / m.board_power).toFixed(3) },
        trace: [...Array(60)].map((_, i) => [i, Math.round(m.clock - 20 + Math.sin(i / 4) * 25), m.board_power, 60, 140]) };
      (this.gtRuns ||= []).push(run); r.saved = run.id; }
    return { label: r.label, source: r.source, running: r.running, msg: r.source === "builtin" ? "Running RigLab's 3D benchmark…" : "Recording while the benchmark runs - stop here when it finishes.", live: m, elapsed: el, seconds: r.seconds, n: r.n, saved: r.saved }; }
  async gpu_run_stop(score) { if (this.gtRun) { this.gtRun.stopNow = true; this.gtRun.score = score ? +score : null; } return true; }
  demoRun(id, label, k, ago) {
    const tr = [...Array(120)].map((_, i) => { const t = i / 2, warm = Math.min(1, t / 20);
      return [t, Math.round(1890 * k - (i % 9) * 12 - (k > 1 && i > 70 ? 45 : 0)), Math.round(150 + 20 * k * warm), Math.round(58 + 18 * warm * k), +(118 * k + Math.sin(i / 3) * 5).toFixed(1), Math.round(72 + 22 * warm * k), 98, 7501 + (k > 1 ? 600 : 0), Math.round(40 + 20 * warm), k > 1 && i > 70 ? 0x24 : 0x4]; });
    const col = (j) => tr.map(p => p[j]); const avg = (a) => +(a.reduce((x, y) => x + y, 0) / a.length).toFixed(1);
    const fps = avg(col(4)), pw = avg(col(2));
    return { id, label, source: "Unigine Heaven", gpu: "NVIDIA GeForce RTX 3060", time: new Date(Date.now() - ago).toISOString().slice(0, 16).replace("T", " "), duration: 60,
      settings: k > 1 ? { core_offset: 120, mem_offset: 800, power: 182, core_cap: 3105 } : { core_offset: 0, mem_offset: 0, power: 170, core_cap: 3105 },
      stats: { fps_avg: fps, fps_max: Math.max(...col(4)), fps_low: +(fps * (k > 1 ? 0.71 : 0.78)).toFixed(1), fps_low01: +(fps * 0.55).toFixed(1), score: Math.round(fps * 40), fps_per_watt: +(fps / pw).toFixed(3),
        clock_avg: avg(col(1)), clock_max: Math.max(...col(1)), clock_p5: Math.min(...col(1)), clock_drop_pct: k > 1 ? 9.4 : 4.1, vram_clock_avg: avg(col(7)), power_avg: pw, power_max: Math.max(...col(2)), power_limit: k > 1 ? 182 : 170,
        temp_avg: avg(col(3)), temp_max: Math.max(...col(3)), hotspot_max: Math.max(...col(5)), hotspot_delta_max: 16, usage_avg: 98, pct_power_limited: k > 1 ? 62 : 85, pct_thermal_limited: k > 1 ? 18 : 0,
        fan_pct_max: 68, vram_used_max: 6900, vram_total: 12288, spikes: k > 1 ? 9 : 4, driver_resets: 0, app: "Heaven.exe" }, trace: tr };
  }
  async overlay_fps() {
    const t = Date.now() / 1000, fps = 141 + Math.round(Math.sin(t) * 6);
    return { state: "ok", app: "Cyberpunk2077.exe", fps, low1: 104 + Math.round(Math.sin(t / 3) * 4), frametime: +(1000 / fps).toFixed(2) };
  }
  async gpu_results(runId, baseId) {
    const rs = (this.gtRuns && this.gtRuns.length >= 1) ? this.gtRuns : (this.gtRuns = [this.demoRun(1, "Before", 1, 864e5), this.demoRun(2, "After", 1.07, 36e5)]);
    const run = rs.find(r => r.id === runId) || rs[rs.length - 1], base = baseId === -1 ? null : rs.find(r => r.id === baseId) || rs.find(r => r.label === "Before" && r.id !== run.id) || null;
    const issues = base && run.stats.pct_thermal_limited ? [
      { level: "warn", title: `Thermal throttling ${run.stats.pct_thermal_limited}% of the time`, detail: "The driver reported it was slowing the card down because of heat.", fix: "Cooling first: fan curve, airflow, then undervolt." },
      { level: "good", title: `${((run.stats.fps_avg - base.stats.fps_avg) / base.stats.fps_avg * 100).toFixed(1)}% average FPS vs Before`, detail: "The tune is working." },
      { level: "good", title: "Smooth frame pacing", detail: "1% lows are 71% of the average." },
      { level: "info", title: `Power-limited ${run.stats.pct_power_limited}% of the time`, detail: "Normal under full load: the card is using its whole power budget.", fix: "Raise the power limit if your card allows it, or undervolt." }]
      : [{ level: "good", title: `Temperatures are fine (peak ${run.stats.temp_max} °C)`, detail: "Comfortably below the throttle point." }, { level: "good", title: "Smooth frame pacing", detail: "1% lows are 78% of the average." }];
    const lvl = issues.some(i => i.level === "bad") ? "bad" : issues.some(i => i.level === "warn") ? "warn" : "good";
    return { runs: rs.map(r => ({ id: r.id, label: r.label, source: r.source, time: r.time })), run, base, issues,
      verdict: { level: lvl, title: lvl === "warn" ? "Worth a look" : "Healthy", text: lvl === "warn" ? "It works, but some things are holding the card back." : "No problems found." } };
  }
  async gpu_runs() { return this.gtRuns ||= []; }
  async gpu_run_edit(id, label, score, del) { const r = this.gtRuns || []; const x = r.find(q => q.id === id); if (x && del) r.splice(r.indexOf(x), 1); else if (x && score) x.stats.score = +score; return r; }
  async ui_set(v) {
    const ui = (this.uiCfg ||= this._uiLoad()), names = { theme: "theme", accent: "highlight colour", text_scale: "text size", reduce_motion: "animations", pins: "tools pinned to Home", rig_look: "3D PC look", rig_floor: "3D floor", rig_build: "3D PC parts" };
    const changed = Object.keys(v).filter(k => k in names && ui[k] !== v[k]);
    if (changed.length && !v._undo) this._log("appearance", "Look changed: " + changed.map(k => names[k]).join(", "),
      Object.fromEntries(changed.map(k => [k, ui[k] ?? null])), Object.fromEntries(changed.map(k => [k, v[k]])), true, "you", "Low", "appearance");
    Object.assign(ui, v); try { localStorage.setItem("riglab.demo.ui", JSON.stringify(this.uiCfg)); } catch { /* ignore */ } return this.uiCfg; }
  _uiLoad() { try { return JSON.parse(localStorage.getItem("riglab.demo.ui") || "{}"); } catch { return {}; } }
  async light_reset() { return true; }
  async light_connect() { this.lightPaused = false; this.lightT = Date.now(); return true; }
  async light_pause(on) { this.lightPaused = on; return on; }
  async light_own_drivers(on) { this._own = !!on; return this.light_state(); }
  async light_set(s) {
    const cur = this.lightState || {};
    s = Object.assign({}, s);
    if (s.effect) s.effect = FxLib.resolve(s.effect)[0];
    if (FxLib.cleanCustom(s.custom)) this.customPal = FxLib.cleanCustom(s.custom);
    if (s.effect === "Off" && cur.effect && cur.effect !== "Off") this.lastEffect = cur.effect;
    const before = Object.assign({}, this.lightState);
    this.fxSaved ||= {};
    this.lightState = this._fxState(s, cur);
    this.fxSaved[this.lightState.effect] = Object.assign({}, this.lightState);
    this.lightPreview = null;
    const hub = this.fxHub ||= { favourites: [], recent: [] };
    if (FxLib.EFFECTS.some(e => e.name === this.lightState.effect)) hub.recent = [this.lightState.effect, ...hub.recent.filter(n => n !== this.lightState.effect)].slice(0, 12);
    if (JSON.stringify(before) !== JSON.stringify(this.lightState)) this._log("lighting", "Lights: " + (this.lightState.effect || "changed"), { state: before }, { state: Object.assign({}, this.lightState) }, true, "you", "Low", "lighting");
    return true;
  }
  async light_preview(s) {
    if (s == null) { this.lightPreview = null; return { ok: true, preview: null }; }
    if (s.effect) s = Object.assign({}, s, { effect: FxLib.resolve(s.effect)[0] });
    if (FxLib.cleanCustom(s.custom)) this.customPal = FxLib.cleanCustom(s.custom);
    this.fxSaved ||= {};
    this.lightPreview = this._fxState(s, this.lightPreview || this.lightState);
    return { ok: true, preview: this.lightPreview };
  }
  async light_favourite(name, on = true) {
    const hub = this.fxHub ||= { favourites: [], recent: [] };
    hub.favourites = on ? [name, ...hub.favourites.filter(n => n !== name)] : hub.favourites.filter(n => n !== name);
    return { ok: true, favourites: hub.favourites };
  }
  async light_note_seen() { this.upgradeNote = null; return true; }
  async light_space() {
    const devs = this.lightDevs().filter(d => d.settings.enabled);
    return { pieces: FxLib.pieces(devs, this.lightSpace || {}).map(p => { const c = FxLib.centre(p);
      return { id: p.id, key: p.key, name: (devs.find(d => d.key === p.key) || {}).name || p.key, zone: p.zone, role: p.role, shape: p.shape, count: p.count, x: c[0], y: c[1], z: c[2], moved: !!p.moved }; }) };
  }
  async light_space_save(moved) {
    const before = Object.assign({}, this.lightSpace || {});
    this.lightSpace = moved || {};
    this._log("lighting", moved && Object.keys(moved).length ? "Moved lights in the layout" : "Put the light layout back to normal", { space: before }, { space: this.lightSpace }, true, "you", "Low", "light_space");
    return this.light_space();
  }
  async light_device(k, s) {
    const before = Object.fromEntries(Object.keys(s).map(x => [x, this.L.set[k][x]]));
    Object.assign(this.L.set[k], s);
    this._log("light_device", `Lights: ${k} settings`, { key: k, settings: before }, { key: k, settings: s }, true, "you", "Low", "light_device:" + k);
    return this.light_state();
  }
  async light_zone(k, z, size, per, empty, mount) {
    this.lightDevs();
    const id = k + "|" + z, before = this.L.zones[id] ? Object.assign({}, this.L.zones[id]) : null;
    const zs = Object.assign({}, before || {});
    if (size != null) zs.size = size;
    if (per != null) zs.per = per;
    if (empty != null) zs.empty = !!empty;
    if (mount != null) zs.mount = mount;
    if (size != null || per != null || empty != null) delete zs.unconfirmed;
    this.L.zones[id] = zs;
    (this.wizTests ||= {}); delete this.wizTests[id];
    if (JSON.stringify(before) !== JSON.stringify(zs)) {
      const what = empty ? "nothing plugged in" : per ? `${Math.floor((size || 0) / per)} fans × ${per} LEDs` : size != null ? `${size} LEDs` : "fans at the " + (FxLib.LY.MOUNT_NAMES[mount] || "Automatic").toLowerCase();
      this._log("light_zone", `Lights: ${k} › ${z} set up (${what})`, { key: k, zone: z, saved: before }, { key: k, zone: z, saved: zs });
    }
    return this.light_state();
  }
  async light_test(k, z, spec) { this.wizTests ||= {}; if (spec) this.wizTests[k + "|" + z] = spec; else delete this.wizTests[k + "|" + z]; return true; }
  async light_identify() { return true; }
  async light_rescan() { return this.light_state(); }
  async light_report() {
    const fr = this._demoFrame();
    return ["RigLab lighting report (preview mode)", ...this.lightDevs().map(d => `[${d.key}] can show=${({ perled: "Per-LED", zones: "Zones", whole: "Whole device", notsetup: "Not set up" })[d.cap]} direct=yes ` +
      `stream: ${(fr.devices.find(f => f.key === d.key) || {}).say || "?"}`)].join("\n");
  }
  async light_map() {
    const devs = this.lightDevs().filter(d => d.settings.enabled), fx = [];
    devs.forEach(d => d.zones.forEach(z => {
      if (!z.leds) return; const key = d.key + "|" + z.name;
      if (z.per && z.leds >= z.per) for (let i = 0; i < Math.floor(z.leds / z.per); i++) fx.push({ id: `${key}#${i}`, device: d.key, zone: z.name, start: i * z.per, count: z.per, kind: "fan", label: `${z.name} · fan ${i + 1}` });
      else fx.push({ id: key + "#0", device: d.key, zone: z.name, start: 0, count: z.leds, kind: "strip", label: z.name });
    }));
    fx.forEach((f, i) => { f.x = i % 5; f.y = Math.floor(i / 5); });
    for (const f of fx) { const sv = (this.mapSaved || []).find(q => q.id === f.id); if (sv && sv.count === f.count) Object.assign(f, { x: sv.x, y: sv.y, kind: sv.kind, label: sv.label }); }
    return { fixtures: fx, paint: this.paint || {} };
  }
  async light_map_save(f) { this.mapSaved = f; return true; }
  async light_paint_save(p) { this.paint = p; return true; }
  async rgb_off() { this.lightState.effect = "Off"; return "ok"; }
  async fans_state() {
    const snap = this.defs;
    const ctrls = snap.filter(d => d.ctrl).map(d => {
      const n = (d.name.match(/\d+/) || [""])[0];
      const rpm = snap.find(o => o.kind === "Fan" && o.hw === d.hw && ((o.name.match(/\d+/) || [""])[0] === n));
      return { id: d.id, name: d.name, hw: d.hw, value: Math.round(d.value), rpm: rpm ? Math.round(rpm.value) : null, hub: d.id.startsWith("/liquidctl"), pump: false,
        curve: this.curves[d.id] || null, applied: null };
    });
    const temps = snap.filter(d => d.kind === "Temperature").map(d => ({ id: d.id, name: `${d.hw} › ${d.name}`, value: +d.value.toFixed(1) }));
    return { controls: ctrls, temps, enabled: this.fanOn, presets: {
      Silent: [[30, 20], [50, 30], [65, 50], [75, 75], [85, 100]], Balanced: [[30, 25], [45, 35], [60, 55], [72, 80], [82, 100]],
      Performance: [[30, 40], [45, 55], [60, 75], [70, 90], [78, 100]], "Full speed": [[0, 100], [100, 100]] } };
  }
  async fans_set_curve(id, source, points, pump) { const b = this.curves[id] || null; this.curves[id] = { source, points, pump, applied: 55 }; this._log("fan_curve", "New fan curve", { cid: id, curve: b }, { cid: id }); return true; }
  async fans_remove(id) { delete this.curves[id]; return true; }
  async fans_enable(on) { if (this.fanOn !== on) this._log("fans_enabled", "RigLab fan control " + (on ? "on" : "off"), { on: this.fanOn }, { on }); this.fanOn = on; return on; }
  async fans_manual() { return true; }
  async tweaks_state() {
    return { admin: true, tweaks: [
      { id: "game_mode", name: "Windows Game Mode", desc: "Prioritises the game you're playing and pauses Windows Update restarts while gaming. Recommended ON.", on: true, admin: false, reboot: false, cat: "Gaming" },
      { id: "hags", name: "Hardware-accelerated GPU scheduling", desc: "Lets the GPU manage its own memory scheduling. Needed for DLSS Frame Generation. Recommended ON.", on: true, admin: true, reboot: true, cat: "Gaming" },
      { id: "game_dvr", name: "Xbox Game Bar background recording", desc: "Constantly records gameplay so you can save clips. Costs a few FPS.", on: false, admin: false, reboot: false, cat: "Gaming" },
      { id: "mouse_accel", name: "Mouse acceleration", desc: "Cursor moves further when you move the mouse fast. Most FPS players turn this OFF.", on: false, admin: false, reboot: false, cat: "Input" },
      { id: "notifications", name: "Notification banners", desc: "Windows and app pop-up notifications. OFF stops banners appearing over games, streams and work.", on: true, admin: false, reboot: false, cat: "Visual" },
      { id: "transparency", name: "Transparency effects", desc: "Windows blur/glass effects.", on: true, admin: false, reboot: false, cat: "Visual" },
      { id: "net_throttle", name: "Multimedia network throttling", desc: "Windows limits network traffic while media plays. OFF can help online games.", on: true, admin: true, reboot: true, cat: "Network" }],
      plans: [{ guid: "a", name: "Balanced", active: true }, { guid: "b", name: "High performance", active: false }, { guid: "c", name: "Power saver", active: false }],
      gpu: { name: "NVIDIA GeForce RTX 4070 SUPER", min: 100, max: 242, cur: 220 },
      startup: [{ i: 0, name: "Discord", cmd: "C:\\Users\\you\\AppData\\Local\\Discord\\Update.exe --processStart Discord.exe", where: "Current user", on: true, impact: "High", why: "A big app that also connects to the internet when it starts. It can slow Windows down for a while." },
        { i: 1, name: "Steam", cmd: "\"C:\\Program Files (x86)\\Steam\\steam.exe\" -silent", where: "Current user", on: true, impact: "High", why: "A big app that also connects to the internet when it starts. It can slow Windows down for a while." },
        { i: 2, name: "OpenRGB", cmd: "C:\\Program Files\\OpenRGB\\OpenRGB.exe --startminimized --server", where: "Current user", on: true, impact: "Low", why: "A small helper. It barely affects how fast Windows starts." },
        { i: 3, name: "EpicGamesLauncher", cmd: "\"C:\\Program Files (x86)\\Epic Games\\Launcher\\EpicGamesLauncher.exe\" -silent", where: "Current user", on: false, impact: "High", why: "A big app that also connects to the internet when it starts. It can slow Windows down for a while." }] };
  }
  async tweak_set(id, on) { const t = (this.tw ||= {}); const before = t[id] ?? null; t[id] = on; this._log("tweak", `${(window.EXPLAIN_DATA.actions["tweak." + id] || {}).label || id}: ${on ? "on" : "off"}`, { id, on: before }, { id, on }); return "ok"; }
  async tweaks_recommended() { await this.tweak_set("game_mode", true); return { ok: true, changed: ["game_mode"], msg: "Done - games should run a little smoother" }; }
  async restore_point() { await new Promise(r => setTimeout(r, 900)); this._log("restore_point", "Made a safety restore point", null, null, false, "you", "None"); return { ok: true, msg: "Restore point created" }; }
  /* Preview: the first risky change makes a restore point; after that the recent one is reused (like the 24-hour rule). */
  async restore_prepare(risk) {
    await new Promise(r => setTimeout(r, 900));
    const when = (t) => "today at " + new Date(t).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }).toLowerCase();
    if (this.rpOff) return risk === "High" ? { go: "block", fix: "restore.enable", msg: "Restore points are switched off on this PC, so RigLab can't make a safety backup. This change is high risk, so RigLab won't make it without a safety backup." }
      : { go: "ask", fix: "restore.enable", msg: "Restore points are switched off on this PC, so RigLab can't make a safety backup. You can carry on without one, but you won't have an easy way back." };
    if (this.rpTime) return { go: "proceed", msg: `Windows already has a restore point from ${when(this.rpTime)} ("RigLab safety backup"). RigLab will use that one as your safety backup.` };
    this.rpTime = Date.now(); this._log("restore_point", "Made a safety restore point", null, null, false, "auto", "None");
    return { go: "proceed", msg: `Safety backup made ${when(this.rpTime)}.` };
  }
  async restore_enable() { this.rpOff = false; this._log("restore_enable", "Turned on restore points", null, null, false, "fix"); return { ok: true, msg: "Restore points are now switched on" }; }
  async set_power_plan(guid) { this._log("power_plan", "Power plan: " + ({ a: "Balanced", b: "High performance", c: "Power saver" }[guid] || guid), { guid: "a" }, { guid }); return true; }
  async add_ultimate() { this._log("power_ultimate", "Added the Ultimate Performance power plan", null, null, false, "you", "None"); return true; }
  async set_gpu_power(w) { this._log("gpu_power", `Graphics card power limit: ${w} W`, { watts: 220 }, { watts: w }, true, "you", "Medium"); return "ok"; }
  async startup_set(i, on) { const n = ["Discord", "Steam", "OpenRGB", "EpicGamesLauncher"][i] || "App"; this._log("startup", `${n}: ${on ? "opens" : "no longer opens"} when Windows starts`, { name: n, on: !on }, { name: n, on }); return "ok"; }
  async junk(clean) { await new Promise(r => setTimeout(r, 600)); if (clean) this._log("junk", "Freed 2.1 GB of temporary files", null, null, false); return { bytes: 2.3e9, files: 4821 }; }
  async fans_preset(name) { for (const d of this.defs.filter(x => x.ctrl)) this._log("fan_curve", `${d.name}: ${name} fan setting`, { cid: d.id, curve: this.curves[d.id] || null }, { cid: d.id }); this.fanOn = true; return { ok: true, msg: `All fans set to ${name}`, count: 3 }; }
  _log(kind, title, before = null, after = null, undo = true, source = "you", risk = "Low", merge = null) {
    const c = (this.changes ||= []);
    const last = c[c.length - 1];
    if (merge && last && last.merge === merge && last.can_undo && !last.undone_by && Date.now() / 1000 - last.time < 90) {
      Object.assign(last, { title, after, time: Date.now() / 1000 }); return last;
    }
    const e = { id: c.length + 1, time: Date.now() / 1000, kind, title, before, after, risk, source, can_undo: undo && source !== "undo", undone_by: null, ok: true, detail: "", merge };
    c.push(e); return e;
  }
  // ---------------------------------------------------------------- PC health dial (preview)
  async health_last() {
    if (!this.hhist) { const d = 86400, n = Date.now() / 1000; this.hhist = [[-21, 76], [-14, 81], [-7, 88]].map(([x, v]) => ({ time: n + x * d, score: v, kind: "quick" })); }
    return { last: this.hlast || null, history: this.hhist };
  }
  /* Preview: a fake check that runs in a few seconds. Set App.api.demoOffline / demoNorton in the console to see
     the "no internet" and third-party antivirus messages. */
  _hItems(kind) {
    const L = window.EXPLAIN_DATA.lights, say = (k, st) => L[k].say[st];
    const it = (id, st, extra = {}) => ({ id, title: L[id] ? L[id].name : id, state: st, say: L[id] ? say(id, st) : "", page: null, fix: null, ...extra });
    const steps = [
      ["Checking temperatures, memory, space, fans, drives and crashes", 1.2, () => [it("cpu_temp", "good"), it("gpu_temp", "good"), it("ram_load", "good"),
        it("disk_free", "warn", { say: say("disk_free", "warn") + " (48 GB free)", page: "storage", fix: "Free up space" }), it("fans", "good"),
        it("crashes", "warn", { page: "crashes", fix: "Find out why" }), it("drives", "good"),
        { id: "rule.ram_xmp_off", title: "Your memory is running slower than it can", state: "warn", severity: "warning",
          say: "It's running at 4800 but it's made for 6000. Turning on XMP (or EXPO) in the BIOS fixes it and makes games smoother.",
          details: "Configured memory speed is under 80% of the rated speed: the XMP/EXPO profile is off in BIOS.",
          ask: "About my Health Check: Your memory is running slower than it can. How do I turn on XMP?" },
        { id: "rule.no_recent_restore_point", title: "No safety backup in the last month", state: "good", severity: "info",
          say: "A restore point is a safety backup of Windows' settings. It's good to have a fresh one.", tool: "create_restore_point", tool_args: {},
          tool_label: "Make a safety backup", ask: "About my Health Check: No safety backup in the last month." }]],
      ["Checking virus protection", 0.6, () => [this.demoNorton ? { id: "virus_protection", title: "Virus protection", state: "good", say: "Your PC is protected by Norton 360." }
        : { id: "virus_protection", title: "Virus protection", state: "good", say: "Windows Defender is on and up to date.", details: '{"AMRunningMode":"Normal","AntivirusSignatureAge":0}' }]],
      ["Looking for problems in Device Manager", 0.6, () => [{ id: "devices", title: "Devices", state: "warn", say: "SM Bus Controller has no driver installed.",
        action: { id: "open_devices", label: "Open Device Manager" }, details: "[28] SM Bus Controller - System PCI\\VEN_1022&DEV_790B" }]],
      ["Checking keyboard, mouse, screens, sound, network and USB", 0.6, () => [{ id: "io", title: "Inputs and outputs", state: "good",
        say: "Keyboard, mouse, screens, sound, network and USB are all working.", lines: ["Keyboard: 2 working", "Mouse or touchpad: 1 working", "Screen: 2 working",
          "Speakers, headphones and microphones: 4 working", "Network: 2 working", "USB ports: 9 working"] }]],
      ["Looking for memory test results", 0.4, () => [{ id: "memory", title: "Memory test", state: "none", action: { id: "memtest", label: "Test my memory on the next restart" },
        say: "Your memory hasn't been tested yet. Windows can test it the next time your PC restarts (it takes about 15 minutes)." }]]];
    if (kind === "full") steps.push(
      ["Checking for Windows updates", 1.5, () => [this.demoOffline ? { id: "updates", title: "Windows updates", state: "none", skipped: true, say: "Skipped - no internet connection. RigLab will check this next time you're online." }
        : { id: "updates", title: "Windows updates", state: "warn", say: "2 Windows updates are waiting to be installed.", action: { id: "open_updates", label: "Open Windows Update" },
          details: "2026-11 Cumulative Update for Windows 11 (KB5050000)\nWindows Malicious Software Removal Tool" }]],
      ["Checking how old your drivers are", 1, () => [{ id: "drivers", title: "Driver age", state: "warn", say: "3 drivers are over 2 years old. This is often fine, but newer ones can fix bugs.",
        action: { id: "open_driver_updates", label: "Look for driver updates" }, details: "Realtek High Definition Audio - Realtek 6.0.9239 (2021-08-11, 5 years old)" }]],
      ["Checking Windows' repair store (DISM)", 2.5, () => [{ id: "windows_image", title: "Windows repair store", state: "good", say: "The copy of Windows that repairs your PC is healthy.", details: "No component store corruption detected." }]],
      ["Checking Windows system files (sfc)", 3, () => [{ id: "system_files", title: "Windows system files", state: "bad", say: "Some Windows files are damaged. Windows can usually repair them itself.",
        action: { id: "sfc_repair", label: "Repair Windows files" }, details: "Windows Resource Protection found integrity violations." }]],
      ["Scanning every file for viruses", 5, () => [this.demoNorton ? { id: "virus_scan", title: "Full virus scan", state: "none", say: "Your PC uses Norton 360 for virus protection, so RigLab can't run a Windows Defender scan. Run a full scan in Norton 360 instead." }
        : { id: "virus_scan", title: "Full virus scan", state: "good", say: "No viruses or harmful files were found." }]]);
    return steps;
  }
  async health_start(kind) {
    if (this.hjob && this.hjob.running) return { busy: true, ...(await this.health_status()) };
    const steps = this._hItems(kind);
    this.hjob = { kind, steps, items: [], i: 0, t0: Date.now(), stepT0: Date.now(), running: true, cancelled: false, result: null };
    return this.health_status();
  }
  async health_status() {
    const j = this.hjob;
    if (!j) return { running: false, items: [], result: null };
    const now = Date.now();
    while (j.running && !j.cancelled && j.i < j.steps.length && now - j.stepT0 >= j.steps[j.i][1] * 1000) {
      j.items.push(...j.steps[j.i][2]()); j.stepT0 += j.steps[j.i][1] * 1000; j.i++;
    }
    if (j.running && j.i >= j.steps.length) {
      j.running = false;
      if (j.kind === "repair") { /* nothing to score */ } else {
        const lost = j.items.reduce((a, x) => a + (x.state === "warn" ? 8 : x.state === "bad" ? 25 : 0), 0);
        const score = Math.max(0, 100 - lost), n = j.items.filter(x => x.state === "warn" || x.state === "bad").length;
        const state = score >= 80 ? "good" : score >= 50 ? "warn" : "bad";
        const lead = { good: "Your PC is in good health.", warn: "Your PC needs some attention.", bad: "Your PC has problems that need fixing soon." }[state];
        const more = !n ? "" : n === 1 ? " One thing needs checking." : state === "good" ? " A few things need checking." : ` ${n} things need checking.`;
        j.result = { time: now / 1000, kind: j.kind, score, state, summary: `${score}% \u2014 ${lead}${more}`, items: j.items };
        this.hlast = j.result; (this.hhist ||= []).push({ time: j.result.time, score, kind: j.kind });
      }
    }
    const tot = j.steps.reduce((a, x) => a + x[1], 0), done = j.steps.slice(0, j.i).reduce((a, x) => a + x[1], 0);
    const cur = j.steps[j.i], el = cur ? Math.min((now - j.stepT0) / 1000, cur[1] * 0.95) : 0;
    const left = Math.max(0, tot - done - el);
    return { kind: j.kind, running: j.running, cancelled: j.cancelled, step: cur && j.running ? cur[0] : "", index: Math.min(j.i + 1, j.steps.length), count: j.steps.length,
      progress: j.running ? Math.min(0.99, (done + el) / tot) : 1, eta: left, eta_text: j.running ? (left < 45 ? "less than a minute left" : `about ${Math.round(left / 60)} minutes left`) : "",
      items: j.items.slice(), result: j.result, error: null };
  }
  async health_cancel() { if (this.hjob && this.hjob.running) { this.hjob.cancelled = true; this.hjob.running = false; } return true; }
  async health_quick() { await this.health_start("quick"); this.hjob.steps.forEach(x => { x[1] = 0; }); return (await this.health_status()).result; }
  async health_fix(id) {
    const labels = { sfc_repair: "Repair Windows files", dism_repair: "Repair Windows' repair store", memtest: "Test my memory on the next restart" };
    if (id === "sfc_repair" || id === "dism_repair") {
      this.hjob = { kind: "repair", steps: [[labels[id], 4, () => [{ id: "system_files", title: "Windows system files", state: "good", say: "Windows repaired its files. Restart your PC to finish." }]]],
        items: [], i: 0, t0: Date.now(), stepT0: Date.now(), running: true, cancelled: false, result: null };
      this._log("fix", "Fix it: " + labels[id], null, null, false, "fix", "Medium");
      return { ok: true, msg: "Started", ...(await this.health_status()) };
    }
    if (id === "memtest") this._log("fix", "Fix it: scheduled Windows' memory test", null, null, false, "fix", "Low");
    return { ok: true, msg: "Opened (preview mode)" };
  }
  async health_history() { return this.hhist || []; }
  async health_save_text() { return this.hlast ? { ok: true, msg: "Report saved: Documents\\RigLab reports\\RigLab health report (preview).txt" } : { ok: false, msg: "Run a check first" }; }
  // ---------------------------------------------------------------- presets (preview): same rules as core/presets.py
  _pcur() { return (this.pcur ||= { plan: "balanced", fans: "Balanced", tweaks: { game_mode: true, game_dvr: true, notifications: true, transparency: true } }); }
  async preset_state() {
    const P = window.EXPLAIN_DATA.presets, order = ["gaming", "balanced", "quiet", "power_saver", "streaming", "work"];
    const cards = order.map(id => ({ id, name: P[id].name, desc: P[id].desc, icon: P[id].icon, default: !!P[id].default }));
    const match = (id) => !this._pplan(id).changes.length;
    const pref = [this.plast, "balanced", ...order].filter(Boolean);
    return { cards, active: pref.find(id => P[id] && match(id)) || null, last: this.plast || null };
  }
  _pplan(id) {
    const D = window.EXPLAIN_DATA, d = D.presets[id], c = this._pcur(), w = d.set, A = D.actions;
    const changes = [], already = [];
    const plainPlan = (k) => D.plans[k].name;
    if (w.plan) (c.plan === w.plan ? already.push(`Power plan is already ${plainPlan(w.plan)}.`)
      : changes.push({ kind: "plan", key: w.plan, risk: "Low", text: `Switches to the ${plainPlan(w.plan)} power plan.`, tech: `powercfg /setactive <${D.plans[w.plan].tech} GUID>  (now: ${D.plans[c.plan].tech})` }));
    if (w.fans) (c.fans === w.fans ? already.push(`Fans are already set to ${D.fan_presets[w.fans]}.`)
      : changes.push({ kind: "fans", key: w.fans, risk: "Low", text: `Sets all 5 fans to ${D.fan_presets[w.fans]}.`, tech: `Fan curve preset '${w.fans}' on: CPU Fan, Chassis Fan #1, Fan 1, Fan 2, Fan 3. Safety floors stay on.` }));
    for (const [k, on] of Object.entries(w.tweaks || {})) {
      const lab = A["tweak." + k].label;
      if (c.tweaks[k] === on) already.push(`\u201c${lab}\u201d is already ${on ? "on" : "off"}.`);
      else changes.push({ kind: "tweak", key: k, to: on, risk: A["tweak." + k].risk, text: `Turns ${on ? "on" : "off"} \u201c${lab}\u201d.`, tech: `Tweak '${k}' -> ${on ? "on" : "off"} (now: ${c.tweaks[k] ? "on" : "off"})` });
    }
    const rank = ["None", "Low", "Medium", "High"];
    const risk = changes.reduce((a, x) => rank.indexOf(x.risk) > rank.indexOf(a) ? x.risk : a, "None");
    return { id, name: d.name, desc: d.desc, icon: d.icon, changes, already, skipped: [], notice: d.notice, risk,
      undo: "Yes - one click in Change history puts every setting back the way it was.", nothing: !changes.length };
  }
  async preset_preview(id) { await new Promise(r => setTimeout(r, 300)); return this._pplan(id); }
  async preset_apply(id) {
    const p = this._pplan(id), c = this._pcur();
    this.plast = id;
    if (p.nothing) return { ok: true, changed: 0, msg: `Your PC is already set up for ${p.name}` };
    const before = JSON.parse(JSON.stringify(c));
    for (const x of p.changes) { if (x.kind === "plan") c.plan = x.key; else if (x.kind === "fans") c.fans = x.key; else c.tweaks[x.key] = x.to; }
    this._log("preset", `Applied the ${p.name} preset`, before, { preset: id }, true, "you", p.risk).detail = p.changes.map(x => x.text).join(" ");
    return { ok: true, changed: p.changes.length, msg: `${p.name} preset applied. You can undo it in Change history.` };
  }
  // ---------------------------------------------------------------- internet speed test (preview): set App.api.demoNetOffline = true to see offline
  async netspeed_start() {
    this.net = { t0: Date.now(), cancelled: false, offline: !!this.demoNetOffline };
    return this.netspeed_status();
  }
  async netspeed_status() {
    const n = this.net;
    if (!n) return { running: false, result: null };
    const steps = [["Checking your connection", 0.8], ["Finding the nearest test server", 0.6], ["Measuring ping, jitter and packet loss", 1.6], ["Testing download speed", 3.5], ["Testing upload speed", 3]];
    const el = (Date.now() - n.t0) / 1000, tot = steps.reduce((a, s) => a + s[1], 0);
    let acc = 0, i = 0; for (; i < steps.length && el >= acc + steps[i][1]; i++) acc += steps[i][1];
    const done = n.cancelled || i >= steps.length || (n.offline && i >= 1);
    const partial = {};
    if (!n.offline) { if (i > 2) Object.assign(partial, { ping: 14, jitter: 2.3, loss: 0 }); if (i > 3) partial.download = 286.4; if (i > 4) partial.upload = 41.2; }
    let phase = i === 2 ? "ping" : i === 3 ? "download" : i === 4 ? "upload" : null;
    if (!done && (i === 3 || i === 4)) {                 // live speed: ramps up, then wobbles around the final value
      const k = (el - acc) / steps[i][1], top = i === 3 ? 286.4 : 41.2;
      partial.live = { phase, mbps: Math.round(top * (1 - Math.exp(-4 * k)) * (0.94 + 0.08 * Math.sin(el * 9)) * 10) / 10 };
    }
    if (!done) return { running: true, step: steps[i][0], index: i + 1, count: steps.length, progress: Math.min(.99, el / tot), eta_text: "less than a minute left", partial, phase };
    if (n.cancelled) return { running: false, cancelled: true, result: null };
    if (!n.result) {
      n.result = n.offline ? { time: Date.now() / 1000, offline: true, summary: { state: "bad", say: "No internet connection. Connect to the internet and try again." } }
        : { time: Date.now() / 1000, offline: false, download: 286.4, upload: 41.2, ping: 14, jitter: 2.3, loss: 0, server: "Cloudflare BNE (Brisbane, AU)", isp: "Example Broadband",
          ip: "203.0.113.42", data_mb: 214.6, conn: { type: "Wi-Fi", adapter: "Intel Wi-Fi 6E AX210", link: "1.2 Gbps", signal: 82, band: "5 GHz", radio: "802.11ax", signal_words: "excellent" },
          summary: { state: "good", say: "Fast enough for 4K streaming and online gaming." } };
      if (!n.offline) (this.netHist ||= this._netSeed()).unshift(n.result);
    }
    return { running: false, result: n.result, partial };
  }
  async netspeed_cancel() { if (this.net) this.net.cancelled = true; return true; }
  _netSeed() { const d = 86400, t = Date.now() / 1000; return [[-2, 271, 39, 16], [-6, 248, 40, 15], [-13, 95, 38, 22]].map(([x, dn, up, p]) => ({ time: t + x * d, download: dn, upload: up, ping: p, jitter: 3, loss: 0, conn: { type: "Wi-Fi" } })); }
  async netspeed_history() { return { items: (this.netHist ||= this._netSeed()), note: "A test uses some internet data: up to about 300 MB on a fast connection, much less on a slow one." }; }
  async autostart_state() { return { on: this.autostart !== false, task: this.autostart !== false }; }
  async autostart_set(on) { this._log("autostart", "RigLab starts with Windows: " + (on ? "on" : "off"), { on: this.autostart !== false }, { on }); this.autostart = on; return { ok: true, msg: on ? "RigLab will start when you sign in to Windows." : "RigLab won't start with Windows." }; }

  // ---------------------------------------------------------------- extras (preview)
  async explain_pc() {
    await new Promise(r => setTimeout(r, 500));
    return { items: [
      { id: "cpu", icon: "cpu", title: "Processor (the brain)", state: "none", say: "Your processor is an AMD Ryzen 7 7800X3D 8-Core Processor. It has 8 cores, so it can work on 8 jobs at once (16 with its extra threads). That's plenty for gaming, streaming and heavy apps.", details: "Model: AMD Ryzen 7 7800X3D 8-Core Processor\nCores / Threads: 8 / 16\nMax clock: 4201 MHz" },
      { id: "gpu", icon: "gpu", title: "Graphics", state: "none", say: "Your graphics card is an NVIDIA GeForce RTX 4070 SUPER. It draws everything you see, and it's what matters most for games.", details: "Model: NVIDIA GeForce RTX 4070 SUPER\nDriver: 32.0.15.6614 (2026-10-21)" },
      { id: "memory", icon: "ram", title: "Memory", state: "good", say: "Your PC has 32 GB of memory (RAM). Memory holds what you're working on right now. That's lots - great for gaming, streaming and video editing.", details: "Total: 32.0 GB\nType: DDR5\nRunning speed: 6000 MT/s" },
      { id: "storage", icon: "disk", title: "Storage", state: "good", say: "Your drive is an SSD. It's fast, so Windows starts quickly and games load fast. Your main drive is 61% full.", details: "Drive: Samsung SSD 990 PRO 2TB\nType: SSD (NVMe)" },
      { id: "display", icon: "monitor", title: "Screens", state: "none", say: "You have 1 screen. Your main screen shows 2560 × 1440 pixels and updates 165 times a second (165 Hz). That's smooth - great for games.", details: "Monitor: LG ULTRAGEAR" },
      { id: "windows", icon: "sys", title: "Windows", state: "none", say: "You're running Windows 11 Home.", details: "OS: Microsoft Windows 11 Home\nBuild: 10.0.26100 (64-bit)" },
      { id: "board", icon: "board", title: "Motherboard", state: "none", say: "Everything plugs into your motherboard, a ASUS TUF GAMING B650-PLUS WIFI.", details: "Manufacturer: ASUSTeK COMPUTER INC.\nBIOS: American Megatrends 3222 (2026-03-14)" },
      { id: "network", icon: "net", title: "Network", state: "none", say: "You're connected through Realtek Gaming 2.5GbE Family Controller at 1,000 megabits a second.", details: "Adapter: Realtek Gaming 2.5GbE Family Controller\nLink: 1000 Mbps" }] };
  }
  async storage_state() {
    await new Promise(r => setTimeout(r, 300));
    return { drives: [{ name: "C:\\", total: 2e12, free: 0.21e12, pct_free: 10.5 }, { name: "D:\\", total: 4e12, free: 2.9e12, pct_free: 72.5 }],
      updates: this.updClean ? { bytes: 0, files: 0 } : { bytes: 3.4e9, files: 212 }, big: await this.storage_big_status() };
  }
  async storage_big_start() { this.big = { t0: Date.now(), removed: this.big?.removed || [] }; return this.storage_big_status(); }
  async storage_big_status() {
    if (!this.big) return { running: false, files: null };
    const el = (Date.now() - this.big.t0) / 1000;
    if (el < 2.5) return { running: true, files: null, elapsed: el };
    const all = [["Call of Duty install backup.zip", "C:\\Users\\you\\Downloads", 48.2e9, "Archive"], ["Windows 11.iso", "C:\\Users\\you\\Downloads", 6.1e9, "Disk image"],
      ["Holiday 2025.mp4", "C:\\Users\\you\\Videos", 4.4e9, "Video"], ["Stream recording 2026-10-02.mkv", "C:\\Users\\you\\Videos", 3.9e9, "Video"],
      ["GameSetup.exe", "C:\\Users\\you\\Downloads", 1.2e9, "Installer"]].map(([n, f, s, k]) => ({ name: n, folder: f, path: f + "\\" + n, size: s, kind: k }));
    return { running: false, finished: true, elapsed: el, files: all.filter(x => !this.big.removed.includes(x.path)) };
  }
  async storage_recycle(p) { (this.big ||= { t0: 0, removed: [] }).removed.push(p); this._log("recycle", "Moved " + p.split("\\").pop() + " to the Recycle Bin", null, null, false); return { ok: true, msg: "Moved to the Recycle Bin. You can put it back from there." }; }
  async storage_show() { return true; }
  async storage_clean_updates() { this.updClean = true; this._log("update_cache", "Removed 3.4 GB of old Windows update downloads", null, null, false); return { ok: true, bytes: 3.4e9, files: 212, msg: "Freed 3.4 GB" }; }
  async weekly_state() { return { on: !!this.weekly, scheduled: !!this.weekly }; }
  async weekly_set(on) { this._log("weekly", "Weekly quick check " + (on ? "on (Sundays at 7 pm)" : "off"), { on: !!this.weekly }, { on }); this.weekly = on; return { ok: true, msg: on ? "Weekly check is on. It runs on Sundays at 7 pm." : "Weekly check is off." }; }
  async pc_status() { return { disk_free_pct: 23.4, disk_free: 220e9, crashes: this.crashScanned ? 1 : null }; }
  async changes_list() {
    if (!this.changes) {   // a little history so the page isn't empty in preview
      this._log("restore_point", "Made a safety restore point", null, null, false, "auto", "None");
      this._log("tweak", "Put games first: on", { id: "game_mode", on: false }, { id: "game_mode", on: true });
      this._log("startup", "Steam: no longer opens when Windows starts", { name: "Steam", on: true }, { name: "Steam", on: false });
      this._log("fix", "Fix it: started the lighting service", null, null, false, "fix");
      this.changes.forEach((e, i) => { e.time -= (4 - i) * 3600; });
    }
    return this.changes.slice().reverse().map(e => ({ ...e, undoable: e.can_undo && !e.undone_by }));
  }
  async changes_summary() {
    await this.changes_list();
    const c = this.changes || [];
    const ok = (e) => e.can_undo && !e.undone_by;
    const last = [...c].reverse().find(ok) || null;
    const slim = (e) => ({ id: e.id, time: e.time, kind: e.kind, title: e.title, risk: e.risk, source: e.source, undoable: ok(e), undone_by: e.undone_by, ok: e.ok });
    return { last: last && slim(last), recent: [...c].reverse().slice(0, 8).map(slim), count: c.filter(ok).length };
  }
  async change_undo(id) {
    const e = (this.changes || []).find(x => x.id === +id);
    if (!e || !e.can_undo || e.undone_by) return { ok: false, msg: "This change can't be undone (or was already undone)" };
    if (e.kind === "preset") this.pcur = JSON.parse(JSON.stringify(e.before));
    if (e.kind === "appearance") { Object.assign(this.uiCfg ||= this._uiLoad(), e.before); try { localStorage.setItem("riglab.demo.ui", JSON.stringify(this.uiCfg)); } catch { /* ignore */ } }
    if (e.kind === "lighting") Object.assign(this.lightState, e.before.state);
    if (e.kind === "light_zone") { if (e.before.saved) this.L.zones[e.before.key + "|" + e.before.zone] = Object.assign({}, e.before.saved); else delete this.L.zones[e.before.key + "|" + e.before.zone]; }
    if (e.kind === "light_device") Object.assign(this.L.set[e.before.key], e.before.settings);
    if (e.kind === "light_space") this.lightSpace = Object.assign({}, e.before.space || {});
    if (e.kind === "autostart") this.autostart = e.before.on;
    if (e.kind === "overlay") DemoOverlay.save(Object.assign(DemoOverlay.load(), e.before));
    const n = this._log(e.kind, "Undid: " + e.title, e.after, e.before, false, "undo", e.risk); e.undone_by = n.id;
    return { ok: true, msg: "Put back the way it was" };
  }
  async settings() { this.cfg.overlay = DemoOverlay.load(); return this.cfg; }
  async overlay_preview() { return { png: null }; }     // the page draws its own look-alike in preview mode
  async overlay_set(v) {
    const before = DemoOverlay.load(), o = DemoOverlay.set(v || {});
    if (!v._undo && ["stats", "layout", "size", "opacity", "text_color", "snap", "hotkey", "move_hold", "enabled", "fps_color"].some(k => JSON.stringify(before[k]) !== JSON.stringify(o[k])))
      this._log("overlay", "Overlay settings changed", before, o, true, "you", "Low", "overlay");
    return { overlay: o, hotkey_ok: true };
  }
  async overlay_edit(on) { const o = DemoOverlay.load(); o.editing = !!on; if (on) { o.enabled = true; o.minimised = false; } DemoOverlay.save(o); return { edit: !!on, x: o.x, y: o.y }; }
  async overlay_lock(on) { const r = await this.overlay_edit(!on); return { locked: !r.edit, x: r.x, y: r.y }; }
  async overlay_status() { return DemoOverlay.status(); }
  async overlay_minimise(on) { const o = DemoOverlay.load(); o.minimised = !!on; if (on) o.editing = false; DemoOverlay.save(o); return { minimised: o.minimised }; }
  async overlay_corner(c) { const o = DemoOverlay.load(); o.corner = c; o.x = o.y = null; DemoOverlay.save(o); return true; }
  async save_settings(c) { this.cfg = c; return true; }
  async log_toggle() { this.logging = !this.logging; return { active: this.logging, path: "sensors_20261114.csv" }; }
  async open_folder() { return true; }
  async startup_notes() { return [{ kind: "info", text: "Detected: RAM speed changed: 4800 MT/s → 6000 MT/s" }]; }
  async startup_log() {
    const t = Date.now() / 1000;
    return { items: [
      { time: t - 40, kind: "reapply", level: "info", text: "Reapplied your last lighting effect to Logitech G560 Lightsync Speakers, SteelSeries Apex 3, Corsair Lighting Node Pro." },
      { time: t - 41, kind: "found", level: "info", text: "Try 3 (fresh scan): found 3 - Logitech G560 Lightsync Speakers, SteelSeries Apex 3, Corsair Lighting Node Pro." },
      { time: t - 52, kind: "found", level: "warn", text: "Try 2 (check): found 1 - Corsair Lighting Node Pro. Still missing: Logitech G560 Lightsync Speakers, SteelSeries Apex 3." },
      { time: t - 56, kind: "found", level: "warn", text: "Try 1 (check): found 1 - Corsair Lighting Node Pro. Still missing: Logitech G560 Lightsync Speakers, SteelSeries Apex 3." },
      { time: t - 57, kind: "scan", level: "info", text: "Looking for your lights because RigLab started. Expecting: Logitech G560 Lightsync Speakers, SteelSeries Apex 3, Corsair Lighting Node Pro." },
      { time: t - 60, kind: "start", level: "info", text: "RigLab started by Start with Windows. Windows started 1 min ago (first start since then). Start with Windows: on." }],
      text: "(preview) start-up log" };
  }
  async oc_state() {
    const inv = await this.inventory();
    const profile = { cpu: { name: "AMD Ryzen 7 7800X3D 8-Core Processor", vendor: "amd", series: 7000, x3d: true, platform: "AM5", zen: 4, boost_override: false, pbo: true },
      gpu: { name: "NVIDIA GeForce RTX 3060", vendor: "nvidia" }, ram: { type: "DDR5", rated: 6000, running: 6000, total: "32.0 GB", profile_on: true },
      board: { name: "ASUSTeK COMPUTER INC. TUF GAMING B650-PLUS WIFI", vendor: "asus", bios: "American Megatrends 3222", bios_date: "2026-03-14" } };
    const pbo = "Ai Tweaker → Precision Boost Overdrive";
    const co = v => ({ id: "cpu_co" + Math.abs(v), title: `Curve Optimizer: all cores ${v}`, where: pbo + " → Curve Optimizer", set: `Curve Optimizer = All Cores, Sign = Negative, Magnitude = ${Math.abs(v)}`, risk: "medium",
      why: "An undervolt: same clocks with less voltage, so lower temps and higher sustained boost. Every chip is different - the per-core test finds the limit of each core.", test: { kind: "core_cycle", minutes: 0 }, rollback: `If a core fails, go to Per Core mode and give only that core ${v + 5} (or less negative).` });
    const plans = {
      cpu: { title: "Processor", steps: [{ id: "cpu_baseline", title: "Record a baseline", where: "RigLab", set: "Run the Benchmark page (CPU) and a 10-minute CPU stress test with nothing changed.", why: "So every later step can be measured against stock.", risk: "none", test: { kind: "cpu", minutes: 10 } },
        { id: "cpu_pbo", title: "Turn on Precision Boost Overdrive", where: pbo, set: "Precision Boost Overdrive = Advanced (limits stay locked on X3D chips)", why: "Lets the CPU boost harder for longer when cooling allows. Fully automatic and safe.", risk: "low", test: { kind: "cpu", minutes: 15 }, rollback: "Set Precision Boost Overdrive back to Auto." },
        co(-10), co(-20), co(-25), co(-30),
        { id: "cpu_temp", title: "Temperature limit (optional, for quieter/cooler)", where: pbo, set: "Platform Thermal Throttle Limit = Manual, 85 °C", why: "Trades a few % of all-core performance for a lot less heat and fan noise.", risk: "none", test: { kind: "cpu", minutes: 10 } }],
        limits: ["Never set a fixed high Vcore for daily use - Curve Optimizer is the safe way on Ryzen.", "Ryzen 7000/9000 SoC voltage must stay at or below 1.30 V.", "X3D chips: no manual multiplier overclocking - PBO/Curve Optimizer only."] },
      ram: { title: "Memory", steps: [{ id: "ram_expo", title: "Turn on EXPO/XMP (6000 MT/s)", where: "Ai Tweaker → Ai Overclock Tuner → EXPO I (or EXPO II)", set: "Select EXPO (AMD) / XMP Profile 1. Save & exit.", why: "Already on - nothing to do.", risk: "low", done: true, test: { kind: "ram", minutes: 30 } },
        { id: "ram_fclk", title: "Infinity Fabric 2000 MHz", where: "Ai Tweaker → FCLK Frequency", set: "FCLK Frequency = 2000 MHz; UCLK DIV1 MODE = UCLK=MEMCLK", why: "Speeds up the link between the CPU chiplets and memory.", risk: "medium", test: { kind: "ram", minutes: 30 }, rollback: "Set FCLK back to Auto." }],
        limits: ["DDR5 VDD/VDDQ: stay at or below 1.40 V for daily use."] },
      gpu: { title: "Graphics", limits: ["After a driver crash (black screen) the last change was unstable - back it off.", "Keep the GPU below about 83 °C."], steps: [
        { id: "gpu_baseline", bench: true, title: "Record a baseline", where: "GPU tuning tab → Performance: before & after", set: "Run a benchmark at stock and save it as Before.", why: "Every later change is measured against it.", risk: "none", test: { kind: "gpu", minutes: 5 } },
        { id: "gpu_nv_power", controls: ["power"], title: "Max out the power limit", where: "Right here - sliders below", set: "Slide the power limit to its maximum.", why: "Lets the card hold higher boost clocks.", risk: "low", test: { kind: "gpu", minutes: 10 } },
        { id: "gpu_nv_core", controls: ["core_offset"], title: "Core clock offset", where: "Right here - sliders below", set: "+30 MHz at a time; run a benchmark after each step.", why: "Shifts the whole boost curve up.", risk: "medium", test: { kind: "gpu", minutes: 15 }, rollback: "Lower by 30 MHz, or Reset to stock." },
        { id: "gpu_nv_mem", controls: ["mem_offset"], title: "Memory clock offset", where: "Right here - sliders below", set: "+200 MHz at a time. Stop when the score stops rising.", why: "More memory bandwidth.", risk: "medium", test: { kind: "gpu", minutes: 15 } },
        { id: "gpu_nv_uv", controls: ["core_cap", "core_offset"], title: "Optional: undervolt", where: "Right here - sliders below", set: "Cap the clock at your average benchmark clock and add +100-150 MHz core offset.", why: "Same performance at lower voltage.", risk: "medium", test: { kind: "gpu", minutes: 15 } }] },
      board: { title: "Motherboard", steps: [{ id: "mb_bios", title: "Update the BIOS first", where: "Board support page", set: "Current: American Megatrends 3222 (2026-03-14).", why: "New BIOSes fix memory compatibility and add features.", risk: "low", test: null }], limits: [] } };
    return { profile, plans, progress: { cpu_baseline: { state: "passed" }, cpu_pbo: { state: "passed" }, cpu_co10: { state: "passed" }, cpu_co20: { state: "applied" } },
      journal: [{ time: Date.now() / 1000 - 600, kind: "applied", text: "Applied: Curve Optimizer: all cores -20" }, { time: Date.now() / 1000 - 4000, kind: "passed", text: "Curve Optimizer: all cores -10: PASSED - No errors" },
        { time: Date.now() / 1000 - 90000, kind: "detected", text: "RAM speed changed: 4800 MT/s → 6000 MT/s" }],
      windows: { available: true, boost_mode: 2, max_state: 100, modes: { 0: "Disabled (no boost - coolest)", 1: "Enabled", 2: "Aggressive (default)", 3: "Efficient Enabled", 4: "Efficient Aggressive" } }, validation: this.ocv || null };
  }
  async oc_step() { return {}; }
  async oc_note() { return {}; }
  async oc_windows_set(b, m) { this._log("oc_windows", "Changed how hard the processor boosts", { boost_mode: 2, max_state: 100 }, { boost_mode: b, max_state: m }, true, "you", "Medium"); return { ok: true }; }
  async oc_validate(step, kind, minutes, title) { this.ocv = { step, kind, title, start: Date.now() / 1000, duration: 30, state: "running" }; return true; }
  async oc_validation() {
    const v = this.ocv; if (!v) return null;
    const el = Date.now() / 1000 - v.start;
    if (el > v.duration && v.state === "running") Object.assign(v, { state: "passed", verdict: ["PASS", "No errors and no throttling detected."], per_core: Object.fromEntries([...Array(8)].map((_, i) => [i, { errors: 0 }])) });
    return { ...v, elapsed: Math.min(el, v.duration), core: Math.floor(el / 4) % 8, errors: 0, max_temp: 71 };
  }
  async oc_validation_stop() { if (this.ocv) this.ocv.duration = 0; return true; }
  async crashes_scan(days) {
    this.crashScanned = true;
    await new Promise(r => setTimeout(r, 600));
    const now = Date.now() / 1000;
    const stability = [...Array(days)].map((_, i) => ({ time: now - (days - i) * 86400, v: Math.min(10, 6 + i * 0.12 - (i === days - 3 ? 2.5 : 0)) }));
    return { days, debugger: false, dumps: [], stability, incidents: [
      { time: now - 3 * 3600, type: "bsod", severity: 3, title: "Blue screen - WHEA_UNCORRECTABLE_ERROR", summary: "The CPU reported a hardware error it couldn't correct.",
        cause: "Unstable CPU overclock/undervolt, RAM/Infinity Fabric (FCLK) instability, SoC voltage, overheating. WHEA errors point at APIC ID 6 - on Ryzen with SMT that's physical core ≈ 3. If you use Curve Optimizer, raise (less negative) that core's value. Your last tuning change ('Applied: Curve Optimizer: all cores -20') was 14 min before this - try undoing it.",
        bugcheck: { code: "0x124", name: "WHEA_UNCORRECTABLE_ERROR" }, dumps: ["C:\\Windows\\Minidump\\111426-7031-01.dmp"], recent_change: { text: "Applied: Curve Optimizer: all cores -20", ago_min: 14 },
        events: [{ time: now - 3 * 3600, title: "Hardware error (WHEA) - fatal", detail: "Processor Core · Machine Check Exception · APIC ID 6", src: "Microsoft-Windows-WHEA-Logger", id: 18 },
          { time: now - 3 * 3600 + 40, title: "Unexpected shutdown / restart", detail: "Bug check 0x124 recorded with it.", src: "Microsoft-Windows-Kernel-Power", id: 41 },
          { time: now - 3 * 3600 + 90, title: "Blue screen: WHEA_UNCORRECTABLE_ERROR (0x124)", detail: "The CPU reported a hardware error it couldn't correct.", src: "Microsoft-Windows-WER-SystemErrorReporting", id: 1001 }] },
      { time: now - 2 * 86400, type: "gpu", severity: 2, title: "Graphics driver crash / reset", summary: "The graphics card stopped responding; Windows reset the driver.",
        cause: "Usually an unstable GPU tuning (undervolt or VRAM overclock in Adrenalin), GPU temperatures, or a driver bug. Back off the last Adrenalin change first.", dumps: [],
        events: [{ time: now - 2 * 86400, title: "Graphics driver stopped responding and recovered", detail: "Display driver amdkmdag stopped responding and has successfully recovered.", src: "Display", id: 4101 }] },
      { time: now - 6 * 86400, type: "app", severity: 1, title: "App crash: FortniteClient-Win64-Shipping.exe", summary: "Faulting module: d3d12core.dll",
        cause: "A single app crashing is usually that app's bug. If many different apps crash at random, suspect unstable RAM/CPU tuning.", dumps: [],
        events: [{ time: now - 6 * 86400, title: "FortniteClient-Win64-Shipping.exe crashed", detail: "Faulting module: d3d12core.dll", src: "Application Error", id: 1000 }] }] };
  }
  async crash_analyze() { this.an = Date.now(); return { state: "running" }; }
  async crash_analyze_status() {
    const el = (Date.now() - this.an) / 1000;
    if (el < 3) return { state: "running", elapsed: el };
    return { state: "done", elapsed: el, raw: "...\n!analyze -v output...", result: { PROBABLY_CAUSED_BY: "AuthenticAMD.sys", IMAGE_NAME: "AuthenticAMD.sys", PROCESS_NAME: "System",
      FAILURE_BUCKET_ID: "0x124_0_AuthenticAMD_PROCESSOR_CACHE_IMAGE_AuthenticAMD.sys" } };
  }
  async install_windbg() { this._log("windbg", "Installed Microsoft's crash reader (WinDbg)", null, null, false); return "WinDbg installer opened in a new window."; }
  async open_url(u) { window.open(u, "_blank"); return true; }

  async monthly_summary() {
    const now = Date.now() / 1000, pts = [[now - 26 * 86400, 71], [now - 19 * 86400, 76], [now - 12 * 86400, 78], [now - 5 * 86400, 84], [now - 3600, 86]];
    return { days: 30, checks: 5, changes: 7, undone: 1, freed: "3.4 GB", freed_bytes: 3.4e9, enough: true, score: 86, score_change: 15, points: pts, state: "good",
      lines: ["Health score 86/100 (up 15)", "7 changes made, 1 undone", "3.4 GB cleaned up"] };
  }
  async pawnio_status() { return { installed: !!this._pawn, by_riglab: !!this._pawn, progress: this._pawnP || null }; }
  async pawnio_install() { this._pawnP = { busy: true, msg: "Installing the sensor driver (PawnIO)…", ok: null }; setTimeout(() => { this._pawn = true; this._pawnP = { busy: false, ok: true, msg: "Sensor driver installed. Restart RigLab to see every sensor." }; }, 2500); return this._pawnP; }
  async pawnio_remove() { this._pawnP = { busy: false, ok: true, msg: "Sensor driver removed." }; this._pawn = false; return this._pawnP; }
  // ---- Home: a few made-up PCs so the 3D model can be seen changing (preview mode only)
  get demoPcList() { return ["Like yours", "High-end + liquid cooler", "Budget + air cooler", "Laptop"]; }
  async rig_hardware() {
    const L = (name, type, zones) => ({ name, type, zones: zones.map(([n, leds]) => ({ name: n, leds })) });
    const pcs = [
      { board: "A520I AC", gpus: ["AMD Radeon RX 7900 GRE"], ram_sticks: 2, pump: false,
        fans: [{ name: "Fan #1", rpm: 980 }, { name: "Fan #2", rpm: 960 }, { name: "CPU Fan", rpm: 1200 }],
        lights: this.lightDevs().map(d => L(d.name, d.type, d.zones.map(z => [z.name, z.leds]))) },
      { board: "ROG STRIX X870E-E GAMING WIFI", gpus: ["NVIDIA GeForce RTX 4090"], ram_sticks: 4, pump: true,
        fans: [1, 2, 3, 4, 5, 6].map(i => ({ name: "Fan #" + i, rpm: 900 })).concat([{ name: "Pump", rpm: 2400 }]),
        lights: [L("Corsair iCUE H150i ELITE", "Cooler", [["Pump", 16]]), L("Corsair Lighting Node Pro", "Ledstrip", [["Channel 1", 96], ["Channel 2", 40]]),
          L("ASUS ROG STRIX RTX 4090", "Gpu", [["Logo", 12]]), L("G.Skill Trident Z5 RGB", "Dram", [["Stick", 8]]),
          L("ASUS ROG STRIX X870E-E", "Motherboard", [["Aura", 4], ["ARGB Header", 30]]), L("Gaming keyboard", "Keyboard", [["Keys", 104]]),
          L("Gaming speakers", "Speaker", [["Left", 1], ["Right", 1]]), L("Gaming mouse", "Mouse", [["Logo", 1]])] },
      { board: "PRIME B450M-A II", gpus: ["NVIDIA GeForce GTX 1650"], ram_sticks: 2, pump: false,
        fans: [{ name: "Fan #1", rpm: 800 }, { name: "CPU Fan", rpm: 1100 }],
        lights: [L("ASUS PRIME B450M-A", "Motherboard", [["Aura", 1]])] },
      { laptop: true, gpus: ["NVIDIA GeForce RTX 4060 Laptop GPU", "Intel(R) UHD Graphics"], ram_sticks: 2,
        lights: [L("Laptop keyboard", "Keyboard", [["Keys", 4]])] }];
    return pcs[this.demoPc || 0];
  }
  async storage_free() { return { drive: "C:", free_gb: 684.2, total_gb: 1863.0, pct_free: 37 }; }
  async game_fullscreen() { return !!this.demoGame; }
  async capabilities() { return { gputune: { ok: true, why: "" }, fans: { ok: true, why: "" }, overlay: { ok: true, why: "" } }; }
  async update_check() { return { available: true, version: "3.14.0", notes: "Quieter fan curves and a faster health check. (Preview - nothing is downloaded.)", msg: "RigLab 3.14.0 is ready to download." }; }
  async update_later() { return { ok: true, msg: "OK - RigLab will remind you in a week. You can update any time in Settings → About." }; }
  async update_download() { this._upd = Date.now(); return this.update_status(); }
  async update_status() { const k = this._upd ? Math.min(1, (Date.now() - this._upd) / 3000) : 0; return { busy: !!this._upd && k < 1, progress: k, msg: k < 1 ? "Downloading…" : "Ready to install. RigLab will close, update, and open again.", ready: k >= 1, version: "3.14.0", notes: "" }; }
  async update_install() { return { ok: false, msg: "Preview mode - nothing to install." }; }
  async diagnostics_copy() { return { ok: true, text: "RigLab 3.19.0 (preview)\nWindows: Windows-11-10.0.26100\nAdmin: True\nCPU: AMD Ryzen 7 7800X3D\nGPU: NVIDIA GeForce RTX 4070 SUPER" }; }
  async feedback_send(text) { return (text || "").trim().length < 3 ? { ok: false, error: "Type a few words first." } : { ok: true, msg: "Thanks! (Preview - nothing was sent.)" }; }
  // ---------------------------------------------------------------- RigLab Assistant (3.17): a scripted pretend chat
  _asst() { return (this.asst ||= { settings: { enabled: true, consent: false, proactive: false, keep_history: true }, convs: {}, history: [], used: 1 }); }
  async assistant_status() { const a = this._asst(); return { ...a.settings, set_up: true, plan: "free", view: (this.uiCfg || {}).view || "simple", suggestion: null }; }
  async assistant_settings(v) { const a = this._asst(); for (const k of ["enabled", "consent", "proactive", "keep_history"]) if (typeof v[k] === "boolean") a.settings[k] = v[k]; return this.assistant_status(); }
  async assistant_start(screen, topic) {
    const a = this._asst();
    if (!a.settings.enabled) return { ok: false, code: "off", msg: "RigLab Assistant is switched off." };
    if (!a.settings.consent) return { ok: false, code: "consent", msg: "Please read what RigLab Assistant sends first." };
    const id = "demo" + Date.now();
    a.convs[id] = { id, events: [], queue: [], busy: false, screen, title: "", cards: {} };
    return { ok: true, id };
  }
  _q(c, ms, ev) { c.queue.push([Date.now() + ms, ev]); }
  _say(c, at, text) { const words = text.split(" "); words.forEach((w, i) => this._q(c, at + i * 35, { kind: "text", text: (i ? " " : "") + w })); return at + words.length * 35; }
  async assistant_send(id, text) {
    const c = this._asst().convs[id];
    if (!c) return { ok: false, msg: "That chat has ended." };
    if (c.busy) return { ok: false, msg: "Still answering" };
    c.busy = true; c.title = c.title || text.slice(0, 60); this._asst().used++;
    c.events.push({ seq: c.events.length + 1, kind: "user", text });
    const q = text.toLowerCase();
    let t = 300;
    const status = (line, tool) => { this._q(c, t, { kind: "status", text: line, tool, args: {} }); t += 700; };
    if (/hot|loud|fan|noise|temp/.test(q)) {
      status("Reading your Health Check…", "get_health_check_results"); status("Checking your temperatures…", "get_live_sensors"); status("Looking at the last few minutes…", "get_sensor_history");
      t = this._say(c, t, "Your processor reached **91°C** in the last 30 minutes while you were gaming. It's best under about 85°C. Your fans are only at 35%, so they're not keeping up.");
      t = this._say(c, t + 200, " The easiest fix is to let your fans spin faster when your PC gets warm.");
      this._q(c, t + 300, { kind: "card", card: { id: "c1", tool: "apply_fan_preset", args: { preset: "Performance" }, title: "Change how fast your fans spin", risk: "low",
        what: "Set every fan to Performance.", why: "Your processor reached 91°C. It's best under about 85°C.", state: "waiting",
        preview: { ok: true, name: "apply_fan_preset", title: "Change how fast your fans spin", risk: "low", reversible: true, undo: "Change history → Undo, or pick another preset.", needs_restore_point: false } } });
      c.after = { c1: ["Done! Your fans now speed up sooner. I'll check your temperatures again: your processor is **63°C** now. If it still gets loud, cleaning the dust out of the fans is the next step (turn the PC off and unplug it first).", "OK, no change. If it gets too hot again, cleaning the dust out of the fans is a good free fix."] };
    } else if (/light|sunset|colour|color|rgb|blue/.test(q)) {
      status("Looking at your lights…", "get_lighting_devices");
      t = this._say(c, t, "You have 4 lighting devices. For a sunset I'd use a warm orange fading into pink.");
      this._q(c, t + 300, { kind: "card", card: { id: "c2", tool: "set_lighting", args: { effect: "Static", color: "#ff7a2f" }, title: "Change your lights", risk: "low",
        what: "Change your lights: Static, #ff7a2f.", why: "A warm sunset orange on every device.", state: "waiting",
        preview: { ok: true, title: "Change your lights", risk: "low", reversible: true, undo: "Change history → Undo puts the last lighting back." } } });
      c.after = { c2: ["Done - your lights are sunset orange now. Animated sunsets (orange fading into pink) are part of RigLab Pro.", "OK, I'll leave your lights as they are."] };
    } else if (/crash|blue screen/.test(q)) {
      status("Looking for recent crashes…", "get_recent_crashes");
      t = this._say(c, t, "Your PC had **2 blue screens** this week, both called **WHEA_UNCORRECTABLE_ERROR**. That means the processor found a hardware error it couldn't fix.\n\nMost likely cause: the memory setting you changed on Monday (XMP at 6000). It's right at the edge for your memory.\n\n1. Go back to the memory's normal speed in the BIOS, or\n2. Run RigLab's memory stress test to check it.\n\nWant me to explain how to change it in the BIOS?");
    } else {
      status("Reading your Health Check…", "get_health_check_results"); status("Checking your temperatures…", "get_live_sensors");
      t = this._say(c, t, "Your PC looks **healthy**. Your processor is 52°C and your graphics card is 45°C, which is cool. Your drive has plenty of space and there were no crashes this month.\n\nOne thing worth fixing: your memory runs at 4800 but it's made for 6000. Turning on XMP in the BIOS makes games a bit smoother. Want to know how?");
    }
    this._q(c, t + 100, { kind: "done" });
    return { ok: true };
  }
  async assistant_poll(id, since) {
    const c = this._asst().convs[id];
    if (!c) return { events: [], busy: false, gone: true };
    const now = Date.now();
    while (c.queue.length && c.queue[0][0] <= now && !c.waiting) {
      const [, ev] = c.queue.shift();
      if (ev.kind === "text" && c.events.length && c.events[c.events.length - 1].kind === "text") { c.events[c.events.length - 1].text += ev.text; continue; }
      c.events.push({ ...ev, seq: c.events.length + 1 });
      if (ev.kind === "card") c.waiting = ev.card.id;
      if (ev.kind === "done") c.busy = false;
    }
    const out = c.events.filter(e => e.seq > since);
    const lt = [...c.events].reverse().find(e => e.kind === "text");
    if (lt && lt.seq <= since) out.unshift({ ...lt });
    return { events: out, busy: c.busy };
  }
  async assistant_decide(id, card, decision) {
    const c = this._asst().convs[id];
    if (!c || c.waiting !== card) return { ok: false };
    c.waiting = null;
    const done = decision === "do";
    c.events.push({ seq: c.events.length + 1, kind: "card_update", id: card, state: done ? "done" : "declined", text: done ? "Done" : "" });
    const msg = ((c.after || {})[card] || [])[done ? 0 : 1] || "OK.";
    const base = Date.now() + 400;
    c.queue = c.queue.filter(([, e]) => e.kind !== "done").map(([t, e]) => [Math.max(t, base), e]);
    msg.split(" ").forEach((w, i) => c.queue.push([base + 300 + i * 35, { kind: "text", text: (i ? " " : "") + w }]));
    c.queue.push([base + 400 + msg.split(" ").length * 35, { kind: "done" }]);
    if (done) this._log("assistant", "RigLab Assistant: " + (card === "c1" ? "fans set to Performance" : "lights changed"), null, null, true, "assistant", "Low", "lighting");
    return { ok: true };
  }
  async assistant_keep() { return { ok: true }; }
  async assistant_stop(id) { const c = this._asst().convs[id]; if (c) { c.queue = [[Date.now(), { kind: "notice", text: "Stopped." }], [Date.now(), { kind: "done" }]]; c.waiting = null; } return { ok: true }; }
  async assistant_last_sent() {
    return { text: JSON.stringify({ conversation_id: "demo…", view: "simple", plan: "free", token: null, machine_id: "(a one-way code for this PC - not its name or serial number)",
      snapshot: { pc: { type: "desktop", cpu: "AMD Ryzen 7 7800X3D 8-Core Processor", gpus: ["NVIDIA GeForce RTX 4070 SUPER"], ram: { total_gb: 32, sticks: 2, rated_mts: 6000, running_mts: 4800, xmp_off: true } },
        now: { cpu_temp: 52, gpu_temp: 45, cpu_load: 12, gpu_load: 4, ram_load: 38 }, health_findings: [{ id: "ram_xmp_off", severity: "warning", title: "Your memory is running slower than it can" }] },
      messages: [{ role: "user", content: "Is my PC healthy?" }], tools: ["get_system_overview", "get_live_sensors", "…"] }, null, 2) };
  }
  async assistant_history() { return Object.values(this._asst().convs).filter(c => c.events.length).map(c => ({ id: c.id, title: c.title, time: Date.now() / 1000,
    items: c.events.filter(e => ["user", "text"].includes(e.kind)).map(e => ({ kind: e.kind, text: e.text })) })).reverse(); }
  async assistant_history_clear() { const a = this._asst(); for (const k of Object.keys(a.convs)) if (!a.convs[k].busy) delete a.convs[k]; return { ok: true }; }
  async assistant_quota() { const a = this._asst(); return { set_up: true, plan: "free", used: a.used, total: 5, left: Math.max(0, 5 - a.used) }; }
  async tool_preview(name, args) {
    const T = { create_restore_point: ["Make a safety backup", "none", false, ""], apply_fan_preset: ["Change how fast your fans spin", "low", true, "Change history → Undo."],
      set_power_plan: ["Change the power plan", "low", true, "Change history → Undo."], clean_temp_files: ["Clear temporary files", "low", false, ""],
      open_windows_setting: ["Open a Windows settings page", "none", false, ""], reset_to_stock: ["Put everything back to normal", "none", false, ""] }[name] || [name, "low", false, ""];
    return { ok: true, name, title: T[0], kind: "action", risk: T[1], reversible: T[2], undo: T[3], needs_restore_point: false, restore: null, blocked: null };
  }
  async tool_run(name, args, confirmed) {
    if (!confirmed) return { ok: false, error: "Changes only happen after you click Do it." };
    const p = await this.tool_preview(name, args);
    this._log("fix", "Fix it: " + p.title, null, null, false, "fix", p.risk === "none" ? "None" : "Low");
    return { ok: true, msg: name === "create_restore_point" ? "Safety backup made." : "Done" };
  }
  async privacy_list() {
    return [["Internet speed test", "When you click Start on Speed Test", "Test data only", "speed.cloudflare.com"],
      ["Licence activation, trial, restore, re-check", "When you click a Plan & licence button, and a weekly re-check if you have a subscription", "Your key or email, a one-way PC code, the PC's name", "RigLab licence server"],
      ["Update check", "Only if you turn it on, or click Check now", "Nothing about you", "github.com"],
      ["Crash reports", "Only if you turn them on", "Version, Windows version and the error - no names", "RigLab licence server"]].map(([what, when, sent, where]) => ({ what, when, sent, where }));
  }
  async win_minimize() { return true; }
  async win_fullscreen() { try { if (document.fullscreenElement) await document.exitFullscreen(); else await document.documentElement.requestFullscreen(); } catch { /* not allowed here */ } return !!document.fullscreenElement; }
  async win_maximize() { return true; }
  async win_close() { return true; }

  // ---- plan & licence (demo: pretend server; nothing leaves the browser)
  _licState() {
    return this._lic ||= { plan: "free", status: "free", key: "", expires_at: null, days_left: null, devices: [{ machine_id: "me", name: "DEMO-PC", last_seen: Date.now() / 1000 }] };
  }
  _licDict() {
    const L = this._licState(), T = window.DEMO_TIERS;
    const pro = L.plan !== "free";
    return { plan: L.plan, status: L.status, pro, features: pro ? [...Object.keys(T.always_free), ...Object.keys(T.free), ...Object.keys(T.pro)] : [...Object.keys(T.always_free), ...Object.keys(T.free)],
      locked: pro ? [] : Object.keys(T.pro), limits: pro ? {} : T.free_limits, days_left: L.days_left, expires_at: L.expires_at, grace_until: null,
      message: "", key_hint: L.key ? "…" + L.key.slice(-4) : "", machine: "DEMO-PC", online: true, tiers: T, grace_days: T.grace_days, last_check: Date.now() / 1000, edition: "public" };
  }
  async license_status() { return this._licDict(); }
  async license_activate(key) {
    if (!key || key.trim().length < 8) return { ok: false, error: "That doesn't look like a licence key - it's in your purchase email." };
    Object.assign(this._licState(), { plan: key.toUpperCase().startsWith("LIFE") ? "lifetime" : "subscription", status: "active", key: key.trim().toUpperCase(), days_left: key.toUpperCase().startsWith("LIFE") ? null : 30 });
    return { ok: true, msg: "Activated a RigLab licence on this PC", status: this._licDict() };
  }
  async license_trial(email) {
    if (!(email || "").includes("@")) return { ok: false, error: "Type your email so your trial can be found again later." };
    Object.assign(this._licState(), { plan: "trial", status: "active", key: "TRIAL-DEMO-0001", days_left: 14 });
    return { ok: true, msg: "Started the 14-day Pro trial", status: this._licDict() };
  }
  async license_restore(email) {
    if (!(email || "").includes("@")) return { ok: false, error: "Type the email you bought RigLab with." };
    return { ok: true, msg: "If that email has a RigLab licence, we've sent the key to it. Check your inbox (and spam).", status: this._licDict() };
  }
  async license_refresh() { return { ok: true, msg: "", status: this._licDict() }; }
  async license_deactivate() { Object.assign(this._licState(), { plan: "free", status: "free", key: "", days_left: null }); return { ok: true, msg: "Removed the licence from a PC", status: this._licDict() }; }
  async license_devices() { return { ok: true, devices: this._licState().devices, limit: window.DEMO_TIERS.device_limit, this: "me" }; }
  async license_buy() { return { ok: true, msg: "Demo: checkout would open in your browser. Try the key LIFE-DEMO-1234 to see Lifetime." }; }
  async license_manage() { return { ok: true, msg: "Demo: your billing page would open in your browser." }; }
  async license_recheck_if_due() { return this._licDict(); }
}
