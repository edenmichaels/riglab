/* RigLab 3.13 visual refresh. Everything here is calm and cheap:
   - nothing animates while the window is minimised or hidden (document.hidden), or when the element isn't on screen
   - "Reduce animations" (html.reduce-motion) turns every moving thing into a still picture
   - all colours come from theme variables, so every theme and text size works
   Parts: emptyState drawings, sparklines, the live rig preview, "match app colour to my lighting", glass style,
   the Apply tick / "Undone" animation, the splash screen and the optional custom title bar.
   All drawings are original artwork made for RigLab. */
"use strict";

const reduceMotion = () => document.documentElement.classList.contains("reduce-motion") || matchMedia("(prefers-reduced-motion: reduce)").matches;
const SVGNS = "http://www.w3.org/2000/svg";
function svgEl(tag, attrs = {}, ...kids) {
  const e = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== null && v !== undefined) e.setAttribute(k, v);
  kids.forEach(k => k && e.append(k));
  return e;
}

/* ------------------------------------------------------------------ friendly empty states (original line drawings) */
const EMPTY_ART = {
  search: '<circle cx="52" cy="46" r="22"/><path d="M68 62l18 18"/><path d="M42 44h20M42 52h12" opacity=".5"/>',
  box: '<path d="M24 40l36-16 36 16-36 16z"/><path d="M24 40v34l36 16 36-16V40"/><path d="M60 56v34" opacity=".5"/>',
  chart: '<path d="M22 84h76"/><path d="M28 74l16-18 14 10 18-26 16 12" /><circle cx="76" cy="40" r="3"/><path d="M30 30h14M30 38h8" opacity=".5"/>',
  calm: '<circle cx="60" cy="54" r="28"/><path d="M48 50h.01M72 50h.01"/><path d="M50 64q10 8 20 0"/><path d="M26 24l6 6M94 24l-6 6M60 14v8" opacity=".5"/>',
  light: '<path d="M60 22a20 20 0 0 1 12 36v10H48V58a20 20 0 0 1 12-36z"/><path d="M50 76h20M53 84h14"/><path d="M28 40h-8M100 40h-8M34 18l6 6M86 18l-6 6" opacity=".5"/>',
  fan: '<circle cx="60" cy="54" r="30"/><circle cx="60" cy="54" r="5"/><path d="M60 49c-4-12 4-20 12-16M65 56c12 2 14 13 6 16M56 58c-8 9-19 5-17-4" opacity=".7"/>',
};
function emptyState(kind, title, hint, action) {
  const art = h("div.empty-art", { "aria-hidden": "true" });
  art.innerHTML = `<svg viewBox="0 0 120 100" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">${EMPTY_ART[kind] || EMPTY_ART.box}</svg>`;
  return h("div.empty-state", art, h("div.empty-title", title), hint ? h("div.small.muted", hint) : null, action || null);
}

/* ------------------------------------------------------------------ sparklines
   points: [[t, value], ...] where t is seconds (negative = seconds ago, or a unix time). Hover shows value + time.
   Simple view (or {plain:true}) shows only the line and the latest value. */
function agoWords(t) {
  const s = t < 1e9 ? -t : Date.now() / 1000 - t;
  if (s < 90) return "just now";
  if (s < 5400) return Math.round(s / 60) + " min ago";
  if (s < 172800) return Math.round(s / 3600) + " h ago";
  return Math.round(s / 86400) + " days ago";
}
function sparkline(points, { fmt = (v) => safe(v), color = "var(--accent)", plain = isSimple(), label = "", w = 160, hgt = 34 } = {}) {
  const pts = (points || []).filter(p => p && Number.isFinite(p[1]));
  const box = h("div.spark" + (plain ? ".plain" : ""), { role: "img", "aria-label": label ? `${label}: ${pts.length ? fmt(pts[pts.length - 1][1]) : "no data yet"}` : "trend" });
  const val = h("span.spark-v", pts.length ? fmt(pts[pts.length - 1][1]) : "—");
  if (pts.length < 2) { box.append(h("span.spark-none.small.muted", "collecting…"), val); return box; }
  const vs = pts.map(p => p[1]), lo = Math.min(...vs), hi = Math.max(...vs), span = hi - lo || 1;
  const t0 = pts[0][0], t1 = pts[pts.length - 1][0], ts = t1 - t0 || 1;
  const X = (t) => ((t - t0) / ts) * (w - 4) + 2, Y = (v) => hgt - 3 - ((v - lo) / span) * (hgt - 6);
  const d = pts.map((p, i) => (i ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1)).join("");
  const dot = svgEl("circle", { r: 3, fill: color, cx: X(t1), cy: Y(pts[pts.length - 1][1]) });
  const svg = svgEl("svg", { viewBox: `0 0 ${w} ${hgt}`, width: w, height: hgt, class: "spark-svg" },
    svgEl("path", { d: d + `L${X(t1)} ${hgt}L${X(t0)} ${hgt}Z`, fill: color, opacity: ".10", stroke: "none" }),
    svgEl("path", { d, fill: "none", stroke: color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }), dot);
  const tip = h("div.spark-tip");
  svg.addEventListener("mousemove", (e) => {
    const r = svg.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * w;
    let best = pts[0];
    for (const p of pts) if (Math.abs(X(p[0]) - x) < Math.abs(X(best[0]) - x)) best = p;
    dot.setAttribute("cx", X(best[0])); dot.setAttribute("cy", Y(best[1]));
    tip.textContent = `${fmt(best[1])} · ${agoWords(best[0])}`;
    tip.style.left = Math.min(r.width - 10, Math.max(10, (X(best[0]) / w) * r.width)) + "px";
    box.classList.add("tip-on");
  });
  svg.addEventListener("mouseleave", () => { box.classList.remove("tip-on"); dot.setAttribute("cx", X(t1)); dot.setAttribute("cy", Y(pts[pts.length - 1][1])); });
  box.append(h("div.spark-wrap", svg, tip), val);
  if (!plain) box.append(h("span.spark-range.small.muted", `${fmt(lo)}–${fmt(hi)}`));
  return box;
}

/* ------------------------------------------------------------------ live rig preview (Home)
   An original drawing of a PC with its lit parts. Each part glows with the effect running now, but only if that
   kind of device was found (others stay grey). ~30 fps, paused when hidden or off screen; still with Reduce
   animations. Click opens Lighting. */
const RIG_PARTS = [
  // [part, device types that light it, LED count used for the effect]
  ["fans", ["Fan", "Cooler", "Ledstrip"], 24],
  ["gpu", ["Gpu"], 10],
  ["ram", ["Dram"], 10],
  ["board", ["Motherboard"], 8],
  ["strip", ["Ledstrip"], 16],
  ["keyboard", ["Keyboard"], 12],
  ["mouse", ["Mouse"], 3],
];
const RigPreview = {
  el: null, light: null, timer: 0, lastFetch: 0, colours: [],
  build() {
    const s = (part, el) => { el.setAttribute("data-part", part); return el; };
    const fan = (cx, cy, i) => s("fans", svgEl("g", { "data-i": i },
      svgEl("circle", { cx, cy, r: 19, class: "rig-ring" }), svgEl("circle", { cx, cy, r: 6, class: "rig-hub" })));
    const svg = svgEl("svg", { viewBox: "0 0 300 210", class: "rig-svg", role: "img", "aria-label": "Your PC's lighting, live" },
      svgEl("rect", { x: 70, y: 8, width: 160, height: 160, rx: 10, class: "rig-case" }),
      svgEl("rect", { x: 84, y: 20, width: 96, height: 136, rx: 6, class: "rig-glass" }),
      fan(205, 42, 0), fan(205, 88, 1), fan(205, 134, 2),
      s("board", svgEl("rect", { x: 92, y: 30, width: 80, height: 6, rx: 3, class: "rig-led" })),
      s("ram", svgEl("rect", { x: 140, y: 44, width: 5, height: 30, rx: 2, class: "rig-led" })),
      s("ram", svgEl("rect", { x: 149, y: 44, width: 5, height: 30, rx: 2, class: "rig-led" })),
      svgEl("circle", { cx: 116, cy: 60, r: 13, class: "rig-cooler" }),
      s("gpu", svgEl("rect", { x: 92, y: 98, width: 80, height: 16, rx: 4, class: "rig-led" })),
      s("strip", svgEl("rect", { x: 86, y: 150, width: 92, height: 4, rx: 2, class: "rig-led" })),
      s("keyboard", svgEl("rect", { x: 40, y: 182, width: 150, height: 18, rx: 5, class: "rig-led" })),
      s("mouse", svgEl("rect", { x: 206, y: 180, width: 16, height: 24, rx: 8, class: "rig-led" })));
    return svg;
  },
  /* 3.15: the 2D picture inside Home's lighting panel (the 3D model's fallback) */
  build2d() { return this.build(); },
  attach(svg) {
    this.svg = svg;
    this.el = svg.closest(".rig2d-stage") || svg;
    this.cap = null;
    this.start();
  },
  render(extra) {
    const svg = this.build();
    this.el = h("div.card.rig-card", { role: "button", tabIndex: 0, title: "Open Lighting", "aria-label": "Live lighting preview - open Lighting",
      onclick: () => go("lighting"), onkeydown: (e) => { if (e.key === "Enter") go("lighting"); } },
      cardHead("Lighting", "light", h("span.small.muted", "live")), h("div.rig-stage", svg), this.cap = h("div.small.muted", "Checking your lights…"), extra || null);
    this.svg = svg;
    this.start();
    return this.el;
  },
  async fetch() {
    try { this.light = await App.api.light_state(); } catch { this.light = null; }
    this.lastFetch = performance.now();
    const L = this.light, types = new Set(((L && L.devices) || []).filter(d => d.settings ? d.settings.enabled : true).map(d => d.type));
    this.have = types;
    for (const [part, ts] of RIG_PARTS) this.svg.querySelectorAll(`[data-part="${part}"]`).forEach(e => e.classList.toggle("dim", !ts.some(t => types.has(t))));
    if (this.cap) {
      const st = (L && L.state) || {};
      if (L && L.status === "starting") this.lastFetch -= 3000;                       // still looking: ask again in 2 s
      this.cap.textContent = L && L.status === "starting" ? "Looking for your lights…"
        : !L || !(L.devices || []).length ? "No RGB devices found yet - click to set up lighting."
        : `${st.effect || "Lighting"} on ${L.devices.length} device${L.devices.length === 1 ? "" : "s"}. Click to change it.`;
    }
  },
  /* 3.19: the colours RigLab really sent (api.light_live), a few times a second - never a separate guess */
  async pollLive() {
    if (this.livePending) return;
    this.livePending = true;
    try { const r = await App.api.light_live(); this.live = r && r.ok ? r.devices || [] : []; } catch { this.live = []; }
    this.livePending = false;
  },
  frame(t) {
    const L = this.light;
    if (!L || typeof FxLib === "undefined") return;
    const now = performance.now();
    if (!this.liveAt || now - this.liveAt > 250) { this.liveAt = now; this.pollLive(); }
    const PART = { hub: "fans", cooler: "fans", gpu: "gpu", ram: "ram", board: "board", strip: "strip", keyboard: "keyboard", mouse: "mouse" };
    const all = {};
    for (const d of this.live || []) {
      const info = ((L.devices || []).find(x => x.key === d.key)) || { name: d.name };
      const part = PART[FxLib.role(info)];
      if (part) for (const z of d.zones || []) (all[part] ||= []).push(...z.cols);
    }
    const avg = [0, 0, 0]; let n = 0;
    for (const [part] of RIG_PARTS) {
      const cols = all[part] || [[0, 0, 0]];
      const els = this.svg.querySelectorAll(`[data-part="${part}"]`);
      els.forEach((e, i) => {
        const c = cols[Math.floor((i / Math.max(1, els.length)) * cols.length)] || [0, 0, 0];
        if (e.classList.contains("dim")) { e.style.removeProperty("--led"); return; }     // not found on this PC: grey
        e.style.setProperty("--led", `rgb(${c.map(v => Math.round(v)).join(",")})`);
        avg[0] += c[0]; avg[1] += c[1]; avg[2] += c[2]; n++;
      });
    }
    this.colours = n ? avg.map(v => v / n) : [];
  },
  start() {
    cancelAnimationFrame(this.timer);
    let last = 0;
    const t0 = performance.now();
    const loop = (now) => {
      if (!this.el || !document.body.contains(this.el)) { this.el = null; return; }      // page left: stop for good
      this.timer = requestAnimationFrame(loop);
      if (document.hidden) return;                                                         // minimised: nothing runs
      if (now - this.lastFetch > 5000) this.fetch();
      const still = reduceMotion();
      if (now - last < (still ? 3000 : 33)) return;                                       // ~30 fps, or a still frame
      last = now;
      this.frame(still ? 0 : (now - t0) / 1000);
    };
    this.fetch().then(() => this.frame(0));
    this.timer = requestAnimationFrame(loop);
  },
};

/* ------------------------------------------------------------------ "Match app colour to my lighting"
   Slowly blends the highlight colour toward the average lighting colour. Green/yellow/red never change. The colour
   is lightened or darkened until it is readable on the theme's background (contrast at least 3:1 for buttons). */
function luminance([r, g, b]) {
  const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}
const contrast = (a, b) => { const x = luminance(a), y = luminance(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
function readableOn(c, bg, min = 3) {
  let out = c.slice();
  const darkBg = luminance(bg) < 0.4;
  for (let i = 0; i < 20 && contrast(out, bg) < min; i++) out = out.map(v => darkBg ? v + (255 - v) * 0.15 : v * 0.85);
  return out.map(v => Math.round(Math.max(0, Math.min(255, v))));
}
function cssRgb(name) {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  if (v.startsWith("#")) return hexToRgb(v);
  const m = v.match(/(\d+)\D+(\d+)\D+(\d+)/);
  return m ? [+m[1], +m[2], +m[3]] : [10, 12, 17];
}
const AccentFollow = {
  cur: null, timer: 0,
  on() { return !!(App.info.ui || {}).accent_follow; },
  start() {
    clearInterval(this.timer);
    if (!this.on()) { this.stop(); return; }
    this.timer = setInterval(() => this.tick(), 1500);
    this.tick();
  },
  stop() {
    clearInterval(this.timer); this.cur = null;
    ["--accent", "--accent-rgb", "--on-accent", "--accent-2"].forEach(k => document.documentElement.style.removeProperty(k));
  },
  async tick() {
    if (document.hidden || !this.on()) return;
    const lp = typeof LightPreview !== "undefined" ? LightPreview.colours() : RigPreview.colours;
    let target = lp && lp.length ? lp : null;
    if (!target) {
      try { const L = await App.api.light_state(); if (L && L.state && L.state.color && (L.devices || []).length) target = hexToRgb(L.state.color); } catch { /* none */ }
    }
    if (!target || Math.max(...target) < 20) return;                    // lights off: keep the theme's colour
    const bg = cssRgb("--bg");
    target = readableOn(target, bg);
    this.cur = this.cur ? this.cur.map((v, i) => v + (target[i] - v) * (reduceMotion() ? 1 : 0.12)) : target;
    const c = this.cur.map(Math.round), st = document.documentElement.style;
    const hex = "#" + c.map(v => v.toString(16).padStart(2, "0")).join("");     // hex: charts add alpha like hex + "55"
    st.setProperty("--accent", hex); st.setProperty("--accent-2", hex); st.setProperty("--accent-rgb", c.join(", "));
    st.setProperty("--on-accent", luminance(c) > 0.35 ? "#061018" : "#ffffff");
  },
};

/* ------------------------------------------------------------------ glass style */
const Glass = {
  weak() {   // fall back to solid cards on low-power PCs (few cores / little memory) - blur costs GPU time
    return (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4;
  },
  apply() {
    const want = (App.info.ui || {}).style === "glass";
    const on = want && !this.weak();
    document.documentElement.classList.toggle("glass", on);
    return { want, on, weak: want && !on };
  },
};

/* ------------------------------------------------------------------ Apply tick and "Undone" */
function celebrate(kind = "tick", text) {
  if (document.hidden) return;
  const el = h("div.celebrate." + kind, { role: "status", "aria-live": "polite" },
    h("span.celebrate-ic", icon(kind === "undone" ? "undo" : "check")), h("span", text || (kind === "undone" ? "Undone" : "Applied")));
  document.body.append(el);
  setTimeout(() => el.classList.add("out"), reduceMotion() ? 900 : 1100);
  setTimeout(() => el.remove(), 1500);
}
const APPLY_CALLS = new Set(["preset_apply", "gpu_tune_apply", "fans_set_curve", "fans_preset", "save_settings", "tweaks_recommended",
  "set_power_plan", "autostart_set", "weekly_set"]);   // not live sliders (light_set, overlay_set): those apply as you drag

/* ------------------------------------------------------------------ splash (skippable) */
const Splash = {
  shown: 0,
  show() {
    let skip = false;
    try { skip = localStorage.getItem("riglab.splash") === "off"; } catch { /* preview */ }
    if (skip || document.getElementById("splash")) return;
    const el = h("div#splash", { role: "presentation", onclick: () => Splash.hide(true) },
      h("div.splash-logo", { "aria-hidden": "true" }), h("div.splash-name", "RigLab"), h("div.splash-skip.small", "Click or press Esc to skip"));
    el.querySelector(".splash-logo").innerHTML = typeof LOGO_SVG === "string"
      ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round">${LOGO_SVG}</svg>` : "";
    document.body.append(el);
    this.shown = performance.now();
    this.key = (e) => { if (e.key === "Escape" || e.key === "Enter" || e.key === " ") Splash.hide(true); };
    document.addEventListener("keydown", this.key);
  },
  hide(now = false) {
    const el = document.getElementById("splash");
    if (!el) return;
    const wait = now ? 0 : Math.max(0, 700 - (performance.now() - this.shown));     // at least 0.7 s so it doesn't flash
    setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 300); }, wait);
    document.removeEventListener("keydown", this.key);
  },
};

/* ------------------------------------------------------------------ custom title bar (optional, off by default)
   Logo, search, Undo, Simple|Advanced and Aa already live in the top bar; with the custom title bar on, the top bar
   also becomes the window's title bar: drag to move, double-click to maximise, and min / max / close buttons.
   Windows only offers Snap (drag to a screen edge, Win+arrows) with its own title bar, so that stays the default. */
const TitleBar = {
  on() { return !App.demo && !!(App.info.ui || {}).titlebar && !!App.info.frameless; },
  decorate(bar) {
    if (!this.on() || !bar) return;
    bar.classList.add("pywebview-drag-region", "titlebar");
    bar.ondblclick = (e) => { if (!e.target.closest("button,input,a,select")) App.api.win_maximize(); };
    const b = (ic, label, fn, cls = "") => h("button.win-btn" + cls, { title: label, "aria-label": label, onclick: fn }, icon(ic));
    bar.append(h("div.win-btns", b("window_min", "Minimise", () => App.api.win_minimize()),
      b("window_max", "Maximise or restore", () => App.api.win_maximize()), b("close", "Close", () => App.api.win_close(), ".close")));
  },
};

document.addEventListener("keydown", (e) => {   // Esc always closes the splash; Tab shows focus outlines
  if (e.key === "Tab") document.documentElement.classList.add("kbd");
});
document.addEventListener("mousedown", () => document.documentElement.classList.remove("kbd"));

/* ------------------------------------------------------------------ live sparklines for temperature / usage cards
   LiveSparks.slot(key, fmt) returns a box that shows the last few minutes of summary[key]. One shared timer
   (every 5 s, skipped while hidden) fetches all of them at once. */
const LiveSparks = {
  slots: [], timer: 0,
  slot(key, fmt, label) {
    const box = h("div.live-spark");
    this.slots.push({ key, fmt, label, box });
    if (!this.timer) this.timer = setInterval(() => this.tick(), 5000);
    setTimeout(() => this.tick(), 50);
    return box;
  },
  async tick() {
    this.slots = this.slots.filter(s => document.body.contains(s.box) || !s.drawn);
    if (!this.slots.length) { clearInterval(this.timer); this.timer = 0; return; }
    if (document.hidden) return;
    const ids = ((App.snap || {}).summary || {}).ids || {};
    const want = [...new Set(this.slots.map(s => ids[s.key]).filter(Boolean))];
    if (!want.length) return;
    let ser = {};
    try { ser = await App.api.series(want); } catch { return; }
    for (const s of this.slots) {
      const pts = (ser[ids[s.key]] || []).filter(p => p[0] > -600);          // last 10 minutes
      s.box.replaceChildren(sparkline(pts, { fmt: s.fmt, label: s.label, w: 120, hgt: 28 }));
      s.drawn = true;
    }
  },
};

/* health score over days and weeks (from health history) */
function healthSpark() {
  const box = h("div.health-spark", h("div.small.muted", "Health score, last few weeks"));
  (async () => {
    let hist = [];
    try { hist = (await App.api.health_history()) || []; } catch { /* none */ }
    const pts = hist.filter(x => x.time > Date.now() / 1000 - 60 * 86400).map(x => [x.time, x.score]);
    box.append(pts.length >= 2 ? sparkline(pts, { fmt: (v) => Math.round(v) + "/100", label: "Health score", w: 220, hgt: 34, color: "var(--good)" })
      : h("div.small.muted", "Check back after a few days - each health check adds a point here."));
  })();
  return box;
}

/* One place for Save / Apply: a bar that sticks to the bottom-right of the page, so it's always in the same spot. */
function applyBar(fn, label = "Save", ic = "check") {
  const btn = h("button.btn.primary", { onclick: async () => {
    btn.disabled = true; btn.classList.add("busy");
    try { await fn(); celebrate("tick", label === "Save" ? "Saved" : "Applied"); } finally { btn.disabled = false; btn.classList.remove("busy"); }
  } }, icon(ic), label);
  return h("div.apply-bar", btn);
}

/* RigLab-styled replacements for the browser's confirm() and prompt() boxes */
function askYes(question) {
  return modal({ title: question, body: h("div"), buttons: [{ label: "Cancel", value: false }, { label: "Yes", value: true, cls: "primary" }] });
}
async function askText(question, start = "") {
  const inp = h("input.inp", { value: start, "aria-label": question, style: { width: "100%" } });
  setTimeout(() => inp.focus(), 50);
  const ok = await modal({ title: question, body: inp, buttons: [{ label: "Cancel", value: false }, { label: "OK", value: true, cls: "primary" }] });
  return ok ? inp.value : null;
}

/* ------------------------------------------------------------------ "Needs the sensor driver"
   Shown on cards that can't work without PawnIO (CPU temperatures, motherboard sensors, fan control). One click
   installs it; RigLab keeps working without it. */
function needsDriver(what = "CPU temperatures, motherboard sensors and fan control") {
  if (App.info.sensor_driver !== false) return null;
  const msg = h("div.small.muted", `${what} need the sensor driver (PawnIO). Everything else works without it.`);
  const btn = h("button.btn.sm.primary", { onclick: async () => {
    btn.disabled = true;
    let st = await App.api.pawnio_install();
    while (st && st.busy) {
      msg.textContent = st.msg;
      await new Promise(r => setTimeout(r, 800));
      st = ((await App.api.pawnio_status()) || {}).progress;
    }
    msg.textContent = (st && st.msg) || "";
    if (st && st.ok) { App.info.sensor_driver = true; btn.remove(); toast(st.msg); } else { btn.disabled = false; toast((st && st.msg) || "Couldn't install it", true); }
  } }, icon("download"), "Install the sensor driver");
  return h("div.card.needs-driver", { role: "status" },
    h("div.row", { style: { gap: "12px", alignItems: "center", flexWrap: "wrap" } },
      h("span.pill.warn", "Needs the sensor driver"), h("div", { style: { flex: 1, minWidth: "220px" } }, msg),
      btn, infoBtn("pawnio")));
}
