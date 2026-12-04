/* Lighting: device list | your rig, live, with the Effects Hub button | the effect's settings.
   3.18: effects come from the Effects Hub (effects_hub.js) and are drawn by FxLib (fxlib.js). */
"use strict";

const DEV_ICONS = { Motherboard: "board", Dram: "ram", Gpu: "gpu", Cooler: "fan", Ledstrip: "strip", Keyboard: "keyboard", Mouse: "mouse",
  Mousemat: "mouse", Headset: "sound", Speaker: "sound", Light: "light", Virtual: "light" };
const SWATCHES = ["#ff0000", "#ff5a00", "#ffb000", "#fff200", "#7dff00", "#00ff6a", "#00ffd5", "#00c8ff",
  "#0066ff", "#3a00ff", "#8f00ff", "#d400ff", "#ff00b4", "#ff3c78", "#ffffff", "#ffd7a0"];

// ------------------------------------------------------------------ colour maths (mirrors core/rgb.py)
const hexToRgb = (x) => { x = x.replace("#", ""); if (x.length === 3) x = [...x].map(c => c + c).join(""); return [0, 2, 4].map(i => parseInt(x.substr(i, 2), 16) || 0); };
const rgbToHex = (c) => "#" + c.map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");
function hsvToRgb(hh, s, v) {
  hh = ((hh % 1) + 1) % 1; const i = Math.floor(hh * 6), f = hh * 6 - i, p = v * (1 - s), q = v * (1 - f * s), t = v * (1 - (1 - f) * s);
  const [r, g, b] = [[v, t, p], [q, v, p], [p, v, t], [p, q, v], [t, p, v], [v, p, q]][i % 6];
  return [r * 255, g * 255, b * 255];
}
function rgbToHsv([r, g, b]) {
  r /= 255; g /= 255; b /= 255; const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  let hh = 0;
  if (d) hh = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [((hh / 6) + 1) % 1, mx ? d / mx : 0, mx];
}
const lerpC = (a, b, t) => a.map((x, i) => x + (b[i] - x) * Math.max(0, Math.min(1, t)));
const scaleC = (c, k) => c.map(v => v * k);
function drawLeds(canvas, cols, { glow = true, gap = 0.35, round = true } = {}) {
  const [ctx, w, hh] = fitCanvas(canvas);
  ctx.fillStyle = "#05060a"; ctx.fillRect(0, 0, w, hh);
  const n = cols.length, cw = w / n, r = Math.min(cw * (1 - gap) / 2, hh * 0.32);
  for (let i = 0; i < n; i++) {
    const [R, G, B] = cols[i].map(Math.round), x = cw * (i + 0.5), y = hh / 2;
    if (glow) { const g = ctx.createRadialGradient(x, y, 0, x, y, r * 3.2); g.addColorStop(0, `rgba(${R},${G},${B},.55)`); g.addColorStop(1, `rgba(${R},${G},${B},0)`); ctx.fillStyle = g; ctx.fillRect(x - r * 3.2, 0, r * 6.4, hh); }
    ctx.fillStyle = `rgb(${R},${G},${B})`;
    ctx.beginPath(); round ? ctx.arc(x, y, r, 0, Math.PI * 2) : ctx.rect(x - cw / 2 + 1, 0, cw - 2, hh); ctx.fill();
  }
}

// ------------------------------------------------------------------ colour wheel widget
function colorWheel(initial, onchange) {
  const size = 236, wrap = h("div.wheel"), cv = h("canvas", { width: size * 2, height: size * 2 }), knob = h("div.knob");
  wrap.append(cv, knob);
  const ctx = cv.getContext("2d"), img = ctx.createImageData(size * 2, size * 2), R = size;
  for (let y = 0; y < size * 2; y++) for (let x = 0; x < size * 2; x++) {
    const dx = x - R, dy = y - R, d = Math.hypot(dx, dy) / R, i = (y * size * 2 + x) * 4;
    if (d > 1) { img.data[i + 3] = 0; continue; }
    const [r, g, b] = hsvToRgb(Math.atan2(dy, dx) / (Math.PI * 2), Math.min(1, d), 1);
    img.data[i] = r; img.data[i + 1] = g; img.data[i + 2] = b; img.data[i + 3] = d > 0.985 ? 255 * (1 - d) / 0.015 : 255;
  }
  ctx.putImageData(img, 0, 0);
  let hsv = rgbToHsv(hexToRgb(initial));
  const place = () => {
    const a = hsv[0] * Math.PI * 2, r = hsv[1] * size / 2;
    knob.style.left = size / 2 + Math.cos(a) * r + "px"; knob.style.top = size / 2 + Math.sin(a) * r + "px";
    knob.style.background = rgbToHex(hsvToRgb(hsv[0], hsv[1], 1));
  };
  const pick = (e) => {
    const b = cv.getBoundingClientRect(), dx = e.clientX - b.left - size / 2, dy = e.clientY - b.top - size / 2;
    hsv = [((Math.atan2(dy, dx) / (Math.PI * 2)) + 1) % 1, Math.min(1, Math.hypot(dx, dy) / (size / 2)), 1];
    place(); onchange(rgbToHex(hsvToRgb(hsv[0], hsv[1], 1)));
  };
  let drag = false;
  wrap.addEventListener("pointerdown", e => { drag = true; wrap.setPointerCapture(e.pointerId); pick(e); });
  wrap.addEventListener("pointermove", e => drag && pick(e));
  wrap.addEventListener("pointerup", () => { drag = false; });
  wrap.set = (hex) => { hsv = rgbToHsv(hexToRgb(hex)); hsv[2] = 1; place(); };
  place();
  return wrap;
}

// ------------------------------------------------------------------ page
App.pages.lighting = {
  st: null,
  render(el) {
    this.el = el;
    this.o = null;
    this.view = this.view || "effects";
    this.viewChips = h("div.chips");
    this.statusPill = h("span.pill");
    el.append(plainHead("Lights", "Pick a colour or effect for every light in your PC.", "Lighting", "Every RGB device, every LED, one stream - all moving in sync.",
      this.statusPill, this.viewChips,
      askBtn("Help me pick a lighting look. ", { screen: "lighting", label: "Describe a look" }),
      h("button.btn", { title: "Copy diagnostics to paste when asking for help", onclick: () => this.copyReport() }, icon("info"), "Copy report"),
      h("button.btn", { onclick: async () => { toast("Rescanning devices…"); await App.api.light_rescan(); this.load(); } }, icon("refresh"), "Rescan"),
      h("span.act", h("button.btn", { onclick: () => this.setState({ effect: "Off" }, true) }, icon("power"), "All off"), infoBtn("light.off"))));
    this.bootLine = h("div");
    this.body = h("div", h("div.empty", h("div.spinner"), h("div.mt", "Starting the lighting service…")));
    el.append(this.bootLine, this.body);
    App.api.light_reset();          // every LED starts clean each time this page opens
    this.load();
    clearInterval(this.poll);
    this.poll = setInterval(() => this.refreshStatus(), 1500);
  },
  async copyReport() { const t = await App.api.light_report(); navigator.clipboard.writeText(t).then(() => toast("Lighting report copied - paste it to Claude"), () => toast(t.slice(0, 300))); },
  async load() {
    const st = await App.api.light_state();
    this.st = st;
    if (!this.o) this.o = Object.assign({}, st.state);
    this.drawStatus();
    if (st.status !== "running") return this.renderNotRunning(st);
    if (!st.devices.length) return this.renderNoDevices();
    this.renderMain();
  },
  async refreshStatus() {
    if (!document.body.contains(this.body)) return clearInterval(this.poll);
    const st = await App.api.light_state();
    const was = this.st?.status, n = this.st?.devices.length;
    this.st = Object.assign(this.st || {}, { status: st.status, msg: st.msg, error: st.error, stats: st.stats, boot: st.boot });
    this.drawStatus();
    if (st.status !== was || st.devices.length !== n) { this.st = st; this.load(); }
    else if (this.notRunMsg) this.notRunMsg.textContent = st.msg || st.error || "Starting…";
  },
  drawStatus() {
    const st = this.st, s = st.stats || {};
    const b = st.boot;           // what the automatic check after a Windows restart found
    if (this.bootLine) this.bootLine.replaceChildren(b ? h("div.row.small", { style: { gap: "8px", margin: "0 0 12px" } }, dot(b.state), h("span", b.say)) : "");
    const on = st.status === "running";
    this.statusPill.className = "pill " + (on ? "good" : st.status === "paused" ? "" : "bad");
    this.statusPill.textContent = on ? `● Streaming ${s.leds || 0} LEDs · ${Math.round(s.fps || 0)} fps` : st.status === "paused" ? "Paused" : "○ " + (st.status || "stopped");
  },
  renderNotRunning(st) {
    this.notRunMsg = h("div.muted", st.msg || st.error || "Starting…");
    const missing = st.status === "missing", mine = st.status === "user_openrgb";
    const starting = st.status === "starting" || (!st.error && st.status !== "paused" && !missing && !mine);
    this.body.replaceChildren(h("div.card", { style: { maxWidth: "820px" } },
      cardHead(missing ? "The lighting service is missing" : mine ? "Your own OpenRGB is open" : st.status === "paused" ? "Lighting is paused" : "Starting the lighting service", "light"),
      h("div.row", { style: { marginBottom: "14px" } }, starting ? h("div.spinner") : null, this.notRunMsg),
      h("div.small.muted", { style: { lineHeight: "1.8", marginBottom: "16px" } },
        missing ? "RigLab's lighting service comes with RigLab, but its files aren't there. Reinstall RigLab to put it back - your settings are kept."
          : mine ? "Two programs can't control the same lights. Close OpenRGB and RigLab takes over by itself within a few seconds - or, in OpenRGB, open the SDK Server tab and press Start Server so RigLab can use it."
          : st.status === "paused" ? "RigLab has handed your RGB devices back so another program can use them."
          : ["RigLab runs its lighting service hidden in the background - you never need to open it. ", h("br"),
             "The first start can take 10-30 seconds while every device is found. Close iCUE, Armoury Crate, RGB Fusion and SignalRGB - they fight over the same hardware."]),
      h("div.row.wrap",
        h("button.btn.primary", { onclick: async () => { await App.api.light_connect(); toast("Starting…"); this.load(); } }, icon("refresh"), st.status === "paused" ? "Resume" : mine ? "Try again" : "Restart lighting"),
        h("button.btn.ghost", { onclick: () => this.copyReport() }, icon("info"), "Copy report"))));
  },
  renderNoDevices() {
    this.body.replaceChildren(h("div.card", { style: { maxWidth: "800px" } }, cardHead("No RGB devices found", "light"),
      h("div.muted", { style: { lineHeight: "1.8" } }, "The lighting service is running but found nothing. Close other RGB apps (iCUE, Armoury Crate, RGB Fusion, SignalRGB) and make sure RigLab runs as administrator - motherboard and RAM lighting needs it."),
      h("div.row.mt", h("button.btn.primary", { onclick: async () => { await App.api.light_rescan(); this.load(); } }, icon("refresh"), "Rescan"),
        h("button.btn", { onclick: () => this.copyReport() }, icon("info"), "Copy report"))));
  },
  renderMain() {
    const st = this.st, o = this.o;
    if (this.view === "layout" && isSimple()) this.view = "effects";
    this.viewChips.replaceChildren(...[["effects", "Effects"], ...(isSimple() ? [] : [["layout", "Layout"]]), ["map", "LED map & paint"], ["devices", "Devices & setup"]].map(([k, l]) =>
      h("div.chip" + (this.view === k ? ".on" : ""), { onclick: () => { this.view = k; this.wiz = null; this.renderMain(); } }, l)));
    const setup = st.setup || [];
    const nerr = st.native_error ? banner("bad", "alert", "<b>Direct USB:</b> " + st.native_error) : null;
    const warn = setup.length && this.view !== "devices" ? banner("info", "info", `<b>Confirm LED counts:</b> ${setup.map(x => `${x.key} › ${x.zone}`).join(", ")}. ` +
      "Fan hubs and addressable headers can't report what's plugged in, so RigLab is using a guess for now. A 30-second wizard sets the exact count so every LED maps correctly.",
      h("button.btn.sm", { onclick: () => { this.view = "devices"; this.wiz = { key: setup[0].key, zone: setup[0].zone }; this.renderMain(); } }, "Set up now")) : null;
    if (this.view === "devices") {
      this.mapView = null;
      this.body.replaceChildren(...[nerr, warn, this.devicesView()].filter(Boolean));
      this.animate();
      return;
    }
    // ---- left: devices (on/off)
    this.devList = h("div.stack", { style: { gap: "4px" } });
    const left = h("div.stack",
      h("div.card", { style: { padding: "14px" } }, h("div.row", { style: { marginBottom: "8px", padding: "0 4px" } }, h("h3", { style: { margin: 0 } }, "Devices"), h("div.spacer"),
        h("span.small.muted", "in sync")), this.devList,
        h("div.small.faint", { style: { marginTop: "10px", padding: "0 4px" } }, "Every switched-on device is part of one picture round your PC, so a wave really travels from the case to your keyboard. Fine-tune counts, colour order and brightness under Devices & setup.")));
    // ---- centre: your rig, live
    const devs = st.devices.filter(d => d.settings.enabled);
    this.space = FxLib.space(FxLib.pieces(devs));
    this.clock = FxLib.clock();
    this.stageName = h("span.eff"); this.stageSub = h("span.muted"); this.stageCv = h("canvas.fx-stage");
    this.quick = h("div.fx-quick");
    const centre = h("div.stack", { style: { gap: "16px" } },
      h("div.stage", h("div.stage-title", this.stageName, this.stageSub,
        h("button.btn.primary.fx-open", { onclick: () => EffectsHub.open() }, icon("light"), "Effects")), this.stageCv),
      h("div.card", cardHead("Quick picks", "star"), this.quick,
        h("div.small.faint.mt", "Your favourites and the effects you used last. Open Effects for all 70, with search.")));
    // ---- right: the effect's own settings (changes apply straight away; Undo is in Change history)
    this.setBox = h("div");
    const right = h("div.card", { style: { padding: "16px" } }, h("h3", { style: { marginBottom: "8px" } }, "Effect settings"), this.setBox,
      h("div.small.faint", { style: { marginTop: "12px" } }, "Changes go to every LED straight away and are saved for this effect."));
    if (this.view === "map") { this.mapView = ledMapView(this); centre.replaceChildren(this.mapView.el); } else this.mapView = null;
    if (this.view === "layout") { this.layoutView = fxLayoutView(this); centre.replaceChildren(this.layoutView.el); } else this.layoutView = null;
    const note = st.upgrade_note ? banner("info", "info", `Your old effect '<b>${fxEsc(st.upgrade_note.old)}</b>' has been upgraded to '<b>${fxEsc(st.upgrade_note.new)}</b>'.`,
      h("button.btn.sm", { onclick: async () => { await App.api.light_note_seen(); st.upgrade_note = null; this.renderMain(); } }, "OK")) : null;
    this.body.replaceChildren(...[note, nerr, warn, h("div.light-layout", left, centre, right)].filter(Boolean));
    this.drawDevices(); this.drawEffect();
    this.animate();
  },
  /* the current effect: name, quick picks and its settings */
  drawEffect() {
    const o = this.o, e = FxLib.BY_NAME[o.effect] || {};
    this.stageName.textContent = o.effect;
    this.stageSub.textContent = e.desc || "";
    const hub = this.st.hub || {}, names = [...new Set([...(hub.favourites || []), ...(hub.recent || []), "Rainbow Wave", "Aurora", "Static Colour", "Breathing"])].filter(n => FxLib.BY_NAME[n]).slice(0, 8);
    this.quick.replaceChildren(...names.map(n => h("button.chip" + (n === o.effect ? ".on" : ""), { "aria-pressed": n === o.effect,
      onclick: async () => { if (FxLib.BY_NAME[n].flashing && !(await fxFlashWarning(n))) return; await this.setState(Object.assign({}, FxLib.defaults(n), (this.st.fx_settings || {})[n] || {}, { effect: n }), true); this.renderMain(); } },
      (hub.favourites || []).includes(n) ? "★ " : "", n)));
    this.setBox.replaceChildren(fxSettings(o, (patch) => { Object.assign(o, patch); this.changed(); }, { custom: this.st.custom_palette }));
  },
  hubClosed() { this.o = null; this.load(); },
  drawDevices() {
    this.devList.replaceChildren(...this.st.devices.map(d => {
      const cv = h("canvas"); d._cv = cv;                       // filled by animate() with this device's colours
      return h("div.dev", { onclick: (e) => { if (e.target.closest(".switch")) return; this.view = "devices"; this.wiz = null; this.focus = d.key; this.renderMain(); } },
        h("div.icon-badge", icon(DEV_ICONS[d.type] || "light")),
        h("div", h("div.name", d.name), h("div.meta", `${d.type} · ${d.leds} LEDs`, d.zones.some(z => z.unconfirmed) ? h("span.pill.info", { style: { marginLeft: "6px" } }, "confirm LEDs") : null)),
        switchEl(d.settings.enabled, async v => { d.settings.enabled = v; await App.api.light_device(d.key, { enabled: v }); }),
        cv);
    }));
  },
  // ------------------------------------------------------------------ devices & setup
  devicesView() {
    if (this.wiz) return this.wizardView();
    const st = this.st;
    const card = (d) => {
      const s = d.settings, set = async (k, v) => { s[k] = v; this.st = await App.api.light_device(d.key, { [k]: v }); };
      return h("div.card" + (this.focus === d.key ? ".sel" : ""), { style: { padding: "16px" } },
        h("div.row", h("div.icon-badge", icon(DEV_ICONS[d.type] || "light")),
          h("div", { style: { flex: 1, minWidth: 0 } }, h("h3", { style: { margin: 0 } }, d.name), h("div.small.muted", `${d.type}${d.vendor ? " · " + d.vendor : ""} · ${d.leds} LEDs · ${d.zones.length} zone${d.zones.length === 1 ? "" : "s"}${d.wireless ? " · wireless (10 updates a second)" : ""}`),
            d.native ? h("span.pill.good", { style: { marginTop: "4px", display: "inline-block" } }, "RigLab's own driver (experimental)") : null),
          switchEl(s.enabled, v => set("enabled", v))),
        h("div", { style: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: "12px", marginTop: "14px" } },
          h("label.small.muted", "Brightness", sliderRow("", 5, 100, Math.round(s.brightness * 100), 1, "%", v => { clearTimeout(this.bt); this.bt = setTimeout(() => set("brightness", v / 100), 150); })),
          h("label.small.muted", "Colour order", h("select", { style: { width: "100%" }, onchange: e => set("order", e.target.value) }, st.orders.map(x => h("option", { selected: s.order === x }, x))),
            h("div.faint", "Red shows as green/blue? Change this.")),
          h("label.small.muted", "How colours are sent", h("select", { style: { width: "100%" }, onchange: e => set("method", e.target.value) },
            [["stream", "Per-LED stream (Direct)"], ["static", "Compatibility (one colour)"]].map(([v, l]) => h("option", { value: v, selected: s.method === v }, l))),
            h("div.faint", "Only use Compatibility if this device stays dark.")),
          h("div.opt", h("div", h("div.t", "Reverse direction"), h("div.d", "Effects run the wrong way round?")), switchEl(s.reverse, v => set("reverse", v))),
          h("label.small.muted", "Colour correction", h("select", { style: { width: "100%" }, onchange: e => set("gamma", e.target.value) },
            [["auto", "Automatic"], ["off", "Off"], ["standard", "Standard"], ["strong", "Strong"]].map(([v, l]) => h("option", { value: v, selected: (s.gamma || "auto") === v }, l))),
            h("div.faint", "Dim colours look washed out or steppy? Try Standard or Strong."))),
        h("div.nav-label", { style: { padding: "14px 0 4px" } }, "Zones"),
        ...d.zones.map(z => h("div.row.small", { style: { padding: "6px 0", borderBottom: "1px solid var(--line)" } },
          h("b", { style: { flex: 1 } }, z.name),
          h("span" + (z.unconfirmed ? ".pill.info" : ".muted"), z.empty ? "nothing connected" : `${z.leds} LEDs${z.per ? ` · ${Math.round(z.leds / z.per)} × ${z.per}-LED fans` : ""}${z.unconfirmed ? " (guess)" : ""}`),
          z.resizable ? h("button.btn.sm" + (z.unconfirmed ? ".primary" : ""), { onclick: () => { this.wiz = { key: d.key, zone: z.name }; this.renderMain(); } }, z.unconfirmed ? "Set up" : "Change") : null,
          h("button.btn.sm.ghost", { onclick: () => { App.api.light_identify(d.key, z.name); toast(`${z.name} flashing white for 3 s`); } }, "Identify"))),
        h("div.row.mt", h("button.btn.sm", { onclick: () => { App.api.light_identify(d.key, null); toast(`${d.name} flashing white for 3 s`); } }, icon("light"), "Identify device")));
    };
    return h("div.stack", { style: { gap: "14px" } },
      h("div.card", { style: { padding: "14px 16px" } }, h("div.row.wrap",
        h("div.small.muted", { style: { flex: 1, minWidth: "260px", lineHeight: "1.7" } }, "RigLab found these devices automatically and streams every LED on them. If something looks wrong - wrong LED count, swapped colours, an effect running backwards - fix it here. Changes apply instantly."),
        h("button.btn.sm.ghost", { onclick: async () => { const p = st.status !== "paused"; await App.api.light_pause(p); toast(p ? "Lighting paused - devices released" : "Resuming…"); this.load(); } }, icon("power"), "Release devices"))),
      ...st.devices.map(card), ownDriversCard(st, async (v) => { this.st = await App.api.light_own_drivers(v); this.load(); }));
  },
  wizardView() {
    const w = this.wiz, st = this.st;
    const d = st.devices.find(x => x.key === w.key), z = d && d.zones.find(x => x.name === w.zone);
    if (!z) { this.wiz = null; return this.devicesView(); }
    const isNode = /lighting node|commander|hub|fan/i.test(d.name + " " + z.name);
    w.kind = w.kind || (isNode ? "fans" : "strip");
    w.per = w.per || z.per || 16;
    w.fans = w.fans || (z.per ? Math.max(1, Math.round(z.leds / z.per)) : 3);
    w.count = w.count || (z.unconfirmed ? Math.min(z.max || 60, 30) : z.leds || 30);
    const maxStrip = Math.min(z.max || 300, Math.max(120, w.count + 40));
    const spec = () => w.kind === "fans" ? { kind: "fans", per: w.per, size: w.per * w.fans } : { kind: "strip", count: w.count, size: maxStrip };
    const push = () => { clearTimeout(this.wt); this.wt = setTimeout(() => App.api.light_test(d.key, z.name, spec()), 120); };
    const body = h("div");
    const close = async (save) => {
      if (save === "empty") this.st = await App.api.light_zone(d.key, z.name, z.min || 0, 0, true);
      else if (save) { const sp = spec(); this.st = await App.api.light_zone(d.key, z.name, w.kind === "fans" ? sp.size : w.count, w.kind === "fans" ? w.per : 0, false); toast(`${z.name}: ${w.kind === "fans" ? sp.size : w.count} LEDs saved`); }
      else await App.api.light_test(d.key, z.name, null);
      this.wiz = null; this.load();
    };
    const draw = () => {
      const preview = h("canvas", { style: { width: "100%", height: "40px" } });
      const sp = spec(), cols = [];
      const COLS = [[255, 0, 0], [0, 255, 0], [0, 80, 255], [255, 200, 0], [255, 0, 255], [0, 255, 255], [255, 255, 255], [255, 90, 0]];
      if (w.kind === "fans") for (let i = 0; i < sp.size; i++) cols.push(COLS[Math.floor(i / w.per) % COLS.length]);
      else for (let i = 0; i < Math.min(sp.size, w.count + 6); i++) cols.push(i === w.count - 1 ? [255, 0, 0] : i < w.count ? [0, 0, 60] : [0, 0, 0]);
      body.replaceChildren(
        h("div.chips", { style: { margin: "4px 0 16px" } }, [["fans", "Fans / rings"], ["strip", "LED strip / other"]].map(([k, l]) =>
          h("div.chip" + (w.kind === k ? ".on" : ""), { onclick: () => { w.kind = k; draw(); push(); } }, l))),
        w.kind === "fans" ? h("div.stack", { style: { gap: "12px" } },
          h("div.row.wrap", h("label.small.muted", { style: { flex: 1, minWidth: "220px" } }, "Fan model", h("select", { style: { width: "100%" }, onchange: e => { w.per = +e.target.value; draw(); push(); } },
            Object.entries(st.fan_types).map(([n, c]) => h("option", { value: c, selected: c === w.per }, `${n} - ${c} LEDs`)))),
            h("label.small.muted", "Fans on this channel", h("div.row", h("button.btn.sm", { onclick: () => { w.fans = Math.max(1, w.fans - 1); draw(); push(); } }, "−"),
              h("b", { style: { minWidth: "28px", textAlign: "center" } }, w.fans), h("button.btn.sm", { onclick: () => { w.fans = Math.min(8, w.fans + 1); draw(); push(); } }, "+")))),
          h("div.small", { style: { lineHeight: "1.8" } }, h("b", "Look at your fans now. "), "Each fan should be ", h("b", "one solid colour"), ", and each fan a different colour (red, green, blue…).",
            h("ul.small.muted", { style: { paddingLeft: "18px", margin: "6px 0" } },
              h("li", "A fan shows two colours → wrong fan model, pick another."),
              h("li", "The last fan is dark → add a fan. Colours spill past the last fan → remove one."),
              h("li", "Fans on a splitter show the same colours - count them once.")))) :
          h("div.stack", { style: { gap: "12px" } },
            sliderRow("LEDs", 1, maxStrip, w.count, 1, "", v => { w.count = v; draw(); push(); }),
            h("div.small", { style: { lineHeight: "1.8" } }, h("b", "Look at the strip now. "), "Move the slider until the ", h("b", "red LED is the very last LED"), " on the strip. Everything before it glows dim blue; nothing after it should be lit.")),
        h("div.small.muted", { style: { margin: "12px 0 6px" } }, "What RigLab is sending:"), preview,
        h("div.row.mt.wrap", h("button.btn.primary", { onclick: () => close(true) }, icon("check"), "Looks right - save"),
          h("button.btn", { onclick: () => close("empty") }, "Nothing is plugged in here"),
          h("button.btn.ghost", { onclick: () => close(false) }, "Cancel")));
      requestAnimationFrame(() => drawLeds(preview, cols.length ? cols : [[0, 0, 0]], { glow: false, gap: 0.15, round: false }));
    };
    draw(); push();
    return h("div.card", { style: { maxWidth: "820px", padding: "18px" } },
      h("div.row", h("h3", { style: { margin: 0 } }, `LED setup · ${d.name} › ${z.name}`), h("div.spacer"), h("span.small.muted", `allowed ${z.min ?? 0}-${z.max ?? "?"} LEDs`)),
      h("div.small.muted", { style: { margin: "6px 0 10px" } }, "RigLab is lighting this channel with a test pattern right now. Adjust until what you see in your case matches the description."),
      body);
  },
  // ------------------------------------------------------------------ effects
  async setState(patch, announce) {
    Object.assign(this.o, patch);
    await App.api.light_set(Object.assign({}, this.o));
    if (announce) toast(this.o.effect === "Off" ? "All lights off" : this.o.effect);
  },
  changed() {
    clearTimeout(this.deb);
    this.deb = setTimeout(() => this.setState({}), 120);
  },
  apply() { this.changed(); },
  animate() {
    cancelAnimationFrame(this.raf);
    let lastDraw = 0;
    const step = (ms) => {
      if (!document.body.contains(this.body)) return;
      if (EffectsHub.el || ms - lastDraw < 32) { this.raf = requestAnimationFrame(step); return; }   // ~30 fps; the Hub draws its own
      lastDraw = ms;
      const o = this.o, name = FxLib.resolve(o.effect)[0], t = this.clock ? this.clock(o, ms / 1000) : ms / 1000;
      const cols = this.space ? FxLib.renderAvg(name, this.space, t, Object.assign(FxLib.defaults(name), o), { hour: FxLib.nowHour(), inputs: FxLib.previewInputs(t), c1: o.color, c2: o.color2, custom: this.st.custom_palette })
        .map(c => c.map(v => v * (o.brightness ?? 1))) : [];
      if (this.mapView) this.mapView.draw(cols, this.space);
      if (this.stageCv && this.space && document.body.contains(this.stageCv)) {
        FxLib.drawRig(this.stageCv, this.space, cols, { bg: "#05060a" });
        for (const d of this.st.devices) if (d._cv && document.body.contains(d._cv)) {
          const mine = cols.filter((_, i) => this.space.where[i][0] === d.key);
          const n = Math.min(28, Math.max(1, mine.length));
          const shown = mine.length ? [...Array(n)].map((_, k) => mine[Math.floor(k * mine.length / n)].map(v => v * 255 * d.settings.brightness)) : [[25, 28, 36]];
          drawLeds(d._cv, d.settings.enabled ? shown : Array(n).fill([25, 28, 36]), { glow: false, gap: 0.15, round: false });
        }
      }
      this.raf = requestAnimationFrame(step);
    };
    this.raf = requestAnimationFrame(step);
  },
  leave() { cancelAnimationFrame(this.raf); clearInterval(this.poll); if (this.wiz) App.api.light_test(this.wiz.key, this.wiz.zone, null); },
};

/* RigLab's own clean-room USB drivers: off by default; everything else always goes through the lighting service */
function ownDriversCard(st, set) {
  return h("div.card", { style: { padding: "14px 16px" } },
    h("div.opt", h("div", h("div.t", "Use RigLab's own drivers (experimental)"),
      h("div.d", "For a few devices RigLab can talk to the hardware itself instead of through the lighting service. Leave this off unless you're testing.")),
      switchEl(!!st.own_drivers, set)),
    h("div.small.muted.mt", (st.native_supported || []).map(x => h("div", "• " + x.name + " - " + x.state))));
}
