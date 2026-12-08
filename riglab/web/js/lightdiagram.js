/* The Lighting diagram (3.19): a clean, labelled picture of every light, drawn ONLY from the colours RigLab really
   sent to each device (api.light_frame()), never from a separate simulation. If a device only gets one colour, the
   diagram shows one colour for it.

   Layout (the same shared layout the effects use - FxLib.pieces): the PC case from its glass side in the middle
   (front on the right, back on the left), fans as rings of LED dots where they're mounted, strips as lines of
   dots, the keyboard below as its zones, speakers left and right as their front and back zones, the mouse to
   the right. Case devices are numbered on the picture and named in a list just above it; desk devices are named
   right beside them. Hover any LED or zone for device, channel, fan, LED number and colour; click to open that
   device's setup.

   new LightDiagram({ onPick(key, zone), compact, move, onMove(moved) }) -> .el; .setDevices(devices, moved);
   .start() polls light_frame ~15 times a second while it's on screen; .stop(). */
"use strict";

const CAP_TAGS = { perled: "Per-LED", zones: "Zones", whole: "Whole device", notsetup: "Not set up" };
function capTag(cap, extra = "") {
  const words = (FxLib.LY.CAP_WORDS[cap] || FxLib.LY.CAP_WORDS.whole)[1];
  return h("span.cap-tag.cap-" + (CAP_TAGS[cap] ? cap : "whole") + extra, { title: words }, CAP_TAGS[cap] || "Whole device");
}
const STATUS_WORDS = { live: "Live", waiting: "Waiting", stale: "Not responding", error: "Couldn't send", off: "Off" };
function statusDot(state) { return h("span.ld-dot.ldd-" + (state || "waiting"), { title: STATUS_WORDS[state] || "", "aria-label": STATUS_WORDS[state] || "" }); }
/* the colour key: what the tags and dots mean (shown under every diagram) */
function lightKey() {
  const W = FxLib.LY.CAP_WORDS;
  return h("div.ld-key", { role: "note", "aria-label": "Colour key" },
    h("span.ld-key-h", "Key:"),
    ...["perled", "zones", "whole", "notsetup"].map(c => h("span.ld-key-i", capTag(c), " ", W[c][1].replace(/\.$/, ""))),
    h("span.ld-key-i", statusDot("live"), " Live: getting frames"), h("span.ld-key-i", statusDot("stale"), " Not responding"),
    h("span.ld-key-i", statusDot("off"), " Switched off"));
}

const LightDiagram = (() => {
  const MOUNT_WORDS = { front: "front", rear: "back", top: "top", bottom: "bottom", extra: "extra" };
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  /* "3 front fans", "2 front fans + 1 back fan" */
  function fanWords(ps) {
    const by = {};
    for (const p of ps) by[p.mount || "extra"] = (by[p.mount || "extra"] || 0) + 1;
    return Object.entries(by).map(([m, n]) => plural(n, `${MOUNT_WORDS[m] || m} fan`, `${MOUNT_WORDS[m] || m} fans`)).join(" + ");
  }
  /* the named groups on the picture: one per hub channel, one per speaker side, one per other device */
  function groups(devs, ps) {
    const out = [];
    for (const d of devs) {
      const mine = ps.filter(p => p.key === d.key);
      if (!mine.length) continue;
      const role = FxLib.role(d);
      const split = role !== "speaker" && role !== "keyboard" && (d.zones || []).some(z => z.unconfirmed && z.leds > 0);
      if (role === "hub" || split) {
        for (const z of d.zones) {
          const zp = mine.filter(p => p.zone === z.name);
          if (!zp.length) continue;
          const rings = zp.filter(p => p.shape === "ring");
          const what = z.unconfirmed ? "not set up yet" : rings.length ? fanWords(rings) : role === "hub" ? "LED strip" : plural(z.leds, "LED", "LEDs");
          out.push({ id: d.key + "|" + z.name, key: d.key, zone: z.name, ps: zp, cap: z.cap || (z.unconfirmed ? "notsetup" : "perled"),
            text: `${d.name} — ${z.name}: ${what}`, short: `${z.name}: ${what}`, where: "case", role });
        }
      } else if (role === "speaker") {
        for (const s of ["left", "right"]) {
          const sp = mine.filter(p => p.side === s);
          if (sp.length) out.push({ id: d.key + "|" + s, key: d.key, side: s, ps: sp, cap: d.cap, text: `${d.name} — ${s === "left" ? "Left" : "Right"}`,
            short: s === "left" ? "Left speaker" : "Right speaker", where: "desk", role });
        }
      } else {
        const desk = ["keyboard", "mouse", "mousemat", "headset"].includes(role);
        out.push({ id: d.key, key: d.key, ps: mine, cap: d.cap, text: d.name, short: d.name.split(" ").slice(-2).join(" "), where: desk ? "desk" : "case", role });
      }
    }
    return out;
  }
  /* frame (api.light_frame().devices) -> for every piece, the colour of each of its LEDs, exactly as sent.
     A device set to Reverse was sent each zone back to front, so it's turned back round here. */
  function mapFrame(frameDevs, ps) {
    const by = {};
    for (const f of frameDevs || []) by[f.key] = f;
    return ps.map(p => {
      const f = by[p.key];
      if (!f || !f.cols || !f.cols.length) return null;
      let off = 0, n = 0, found = false;
      for (const [name, cnt] of f.zones) { if (name === p.zone) { n = cnt; found = true; break; } off += cnt; }
      if (!found) return null;
      const out = [];
      for (let k = 0; k < p.count; k++) {
        const idx = p.start + k, i = off + (f.reverse ? n - 1 - idx : idx);
        out.push(idx < n && f.cols[i] ? f.cols[i] : null);
      }
      return out;
    });
  }
  const hex = (c) => "#" + c.map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");

  class Diagram {
    constructor(opts = {}) {
      this.o = opts;
      this.lane = h("div.ld-lane");
      this.cv = h("canvas.ld-cv");
      this.labels = h("div.ld-labels");
      this.tip = h("div.ld-tip", { role: "tooltip" });
      this.tip.hidden = true;
      this.live = h("span.ld-live");
      this.warn = h("div.ld-warn");
      this.stage = h("div.ld-stage", this.cv, this.labels, this.tip);
      this.el = h("div.ldg" + (opts.compact ? ".ld-compact" : "") + (opts.move ? ".ld-move" : ""),
        h("div.ld-head", this.live, h("span.ld-head-sub", opts.move ? "Drag a fan, strip or zone to where it really is." : "Showing exactly what RigLab sends to each device.")),
        this.lane, this.stage, this.warn, opts.compact ? null : lightKey());
      this.devs = []; this.ps = []; this.frame = null; this.moved = {}; this.seq = -1; this.seqAt = 0; this.fps = 0; this.frames = [];
      this.cv.addEventListener("pointermove", e => this.hover(e));
      this.cv.addEventListener("pointerleave", () => { this.tip.hidden = true; this.hot = null; });
      this.cv.addEventListener("pointerdown", e => this.down(e));
      this.cv.addEventListener("pointerup", e => this.up(e));
      this.ro = new ResizeObserver(() => { this.layout(); this.draw(); });
      this.ro.observe(this.stage);
    }
    setDevices(devs, moved) {
      this.allDevs = devs || [];
      this.devs = this.allDevs.filter(d => d.settings && d.settings.enabled !== false).map(d => d.cap ? d : Object.assign({}, d, { cap: FxLib.capability(d)[0] }));
      if (moved) this.moved = moved;
      this.ps = FxLib.pieces(this.devs, this.moved);
      this.gs = groups(this.devs, this.ps);
      this.layout();
      this.draw();
    }
    setFrame(fr) {
      this.frame = fr;
      const now = performance.now();
      if (fr && fr.seq !== this.seq) { this.seq = fr.seq; this.seqAt = now; this.frames.push(now); }
      while (this.frames.length && now - this.frames[0] > 1000) this.frames.shift();
      this.cols = mapFrame(fr && fr.devices, this.ps);
      this.drawStatus();
      this.draw();
    }
    /* ------------------------------------------------------------ geometry: units -> pixels */
    bodies() {
      const B = [], LY = FxLib.LY, ps = this.ps;
      const caseRoles = new Set(["hub", "cooler", "gpu", "ram", "board", "strip", "other"]);
      if (ps.some(p => caseRoles.has(p.role))) B.push({ kind: "case", x0: LY.CASE.x0, x1: LY.CASE.x1, y0: LY.CASE.y0, y1: LY.CASE.y1 });
      for (const s of ["left", "right"]) {
        const sp = ps.filter(p => p.side === s);
        if (!sp.length) continue;
        const ys = sp.map(p => FxLib.centre(p)[1]), x = LY.SPEAKER_X[s];
        B.push({ kind: "speaker", side: s, x0: x - 0.13, x1: x + 0.13, y0: Math.min(...ys) - 0.13, y1: Math.max(...ys) + 0.09, key: sp[0].key });
      }
      for (const g of (this.gs || []).filter(g => g.where === "desk" && g.role !== "speaker")) {
        const bb = this.bbox(g.ps), pad = g.role === "keyboard" ? 0.045 : 0.05;
        B.push({ kind: g.role, x0: bb.x0 - pad, x1: bb.x1 + pad, y0: bb.y0 - pad, y1: bb.y1 + pad, key: g.key });
      }
      return B;
    }
    leds(p) { return FxLib.ledXyz(p, 1); }
    bbox(list) {
      let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
      for (const p of list) {
        const half = p.block ? p.block * 0.45 : p.place ? 0.09 : p.shape === "ring" ? p.radius * 1.15 : 0.02;
        const hy = p.block ? 0.06 : p.place ? 0.06 : half;
        for (const [x, y] of this.leds(p)) { x0 = Math.min(x0, x - half); x1 = Math.max(x1, x + half); y0 = Math.min(y0, y - hy); y1 = Math.max(y1, y + hy); }
      }
      return { x0, x1, y0, y1 };
    }
    layout() {
      const W = this.stage.clientWidth || 600;
      this.narrow = W < 560;
      if (!this.ps.length) { this.stage.style.height = "120px"; this.view = null; this.labels.replaceChildren(); this.lane.replaceChildren(); return; }
      this.bodyList = this.bodies();
      const bb = this.bbox(this.ps);
      for (const b of this.bodyList) { bb.x0 = Math.min(bb.x0, b.x0); bb.x1 = Math.max(bb.x1, b.x1); bb.y0 = Math.min(bb.y0, b.y0); bb.y1 = Math.max(bb.y1, b.y1); }
      const padX = 14, padTop = 34, padBot = 40;        // room for the names above the speakers and under the desk
      const maxH = this.o.compact ? 300 : Math.max(260, Math.min(560, W * 0.72));
      let k = (W - padX * 2) / (bb.x1 - bb.x0);
      const Hh = (bb.y1 - bb.y0) * k + padTop + padBot;
      if (Hh > maxH) k = (maxH - padTop - padBot) / (bb.y1 - bb.y0);
      const H = Math.round((bb.y1 - bb.y0) * k + padTop + padBot);
      this.stage.style.height = H + "px";
      const ox = (W - (bb.x1 - bb.x0) * k) / 2 - bb.x0 * k, oy = padTop + bb.y1 * k;
      this.view = { k, ox, oy, W, H };
      this.place();
    }
    px(x, y) { const v = this.view; return [x * v.k + v.ox, -y * v.k + v.oy]; }
    /* dots, blocks and rings in pixels, plus everything the mouse can point at */
    shapes() {
      const out = [], v = this.view;
      this.ps.forEach((p, pi) => {
        const L = this.leds(p), n = p.count;
        let spacing = 0.05;
        if (p.shape === "ring") spacing = 2 * Math.PI * p.radius / Math.max(1, n);
        else if (p.shape === "line" && n > 1) spacing = Math.hypot(p.b[0] - p.a[0], p.b[1] - p.a[1]) / (n - 1);
        else if (p.shape === "grid") { const cols = Math.ceil(n / (p.rows || 6)); spacing = Math.min(Math.abs(p.b[0] - p.a[0]) / Math.max(1, cols - 1), Math.abs(p.b[1] - p.a[1]) / 5); }
        const r = Math.min(6.5, spacing * v.k * 0.4);
        if (p.single && p.shape === "line") {             // not set up: every LED gets the same colour, so one bar
          const [ax, ay] = this.px(L[0][0], L[0][1]), [bx, by] = this.px(L[L.length - 1][0], L[L.length - 1][1]);
          const th = 7;
          out.push({ pi, k: 0, kind: "rect", bar: true, x: Math.min(ax, bx) - th / 2, y: Math.min(ay, by) - th / 2, w: Math.abs(bx - ax) + th, h: Math.abs(by - ay) + th, cx: (ax + bx) / 2, cy: (ay + by) / 2 });
          return;
        }
        const seg = p.shape === "line" && r < 2.2;        // LEDs too close for dots: touching segments of a strip
        L.forEach(([x, y], k) => {
          const [X, Y] = this.px(x, y);
          if (seg) {
            const step = spacing * v.k, horiz = Math.abs(p.b[0] - p.a[0]) >= Math.abs(p.b[1] - p.a[1]), th = Math.max(2, Math.min(5, v.k * 0.022));
            out.push(horiz ? { pi, k, kind: "rect", x: X - step / 2, y: Y - th / 2, w: step, h: th, cx: X, cy: Y, seg: true }
              : { pi, k, kind: "rect", x: X - th / 2, y: Y - step / 2, w: th, h: step, cx: X, cy: Y, seg: true });
          } else if (p.block) {                                  // a keyboard zone: a key-shaped block
            const w = Math.max(6, (p.block * 0.84) * v.k), hh = Math.max(9, Math.min(w * 0.75, 0.09 * v.k));
            out.push({ pi, k, kind: "rect", x: X - w / 2, y: Y - hh / 2, w, h: hh, cx: X, cy: Y });
          } else if (p.place) {                           // a speaker zone: a separate labelled block
            const w = Math.max(14, 0.17 * v.k), hh = Math.max(9, 0.095 * v.k);
            out.push({ pi, k, kind: "rect", x: X - w / 2, y: Y - hh / 2, w, h: hh, cx: X, cy: Y });
          } else if (p.shape === "point") {
            const rr = Math.max(4, Math.min(9, 0.028 * v.k));
            out.push({ pi, k, kind: "dot", cx: X, cy: Y, r: rr });
          } else out.push({ pi, k, kind: "dot", cx: X, cy: Y, r: Math.max(1.4, r) });
        });
      });
      return out;
    }
    /* names: case groups in the list above the picture (numbered), desk devices right beside them */
    place() {
      const v = this.view, gs = this.gs || [];
      this.shp = this.shapes();
      const caseGs = gs.filter(g => g.where === "case"), deskGs = gs.filter(g => g.where === "desk");
      let num = 0;
      for (const g of gs) g.num = null;
      for (const g of caseGs) g.num = ++num;
      // desk labels: try beside their device with the full name, then the short name, then a number in the list
      const boxes = [];                                   // things a label must not cover (px rects)
      for (const s of this.shp) boxes.push(s.kind === "rect" ? { x0: s.x, y0: s.y, x1: s.x + s.w, y1: s.y + s.h } : { x0: s.cx - s.r, y0: s.cy - s.r, x1: s.cx + s.r, y1: s.cy + s.r });
      for (const b of this.bodyList) { const [x0, y1] = this.px(b.x0, b.y0), [x1, y0] = this.px(b.x1, b.y1); boxes.push({ x0, y0, x1, y1, body: b.kind }); }
      this.labels.replaceChildren();
      const placed = [];
      const hit = (r) => r.x0 < 2 || r.x1 > v.W - 2 || r.y0 < 0 || r.y1 > v.H || boxes.some(b => r.x0 < b.x1 && r.x1 > b.x0 && r.y0 < b.y1 && r.y1 > b.y0)
        || placed.some(b => r.x0 < b.x1 + 4 && r.x1 > b.x0 - 4 && r.y0 < b.y1 && r.y1 > b.y0);
      for (const g of deskGs) {
        const bb = this.bbox(g.ps), body = this.bodyList.find(b => (g.side ? b.kind === "speaker" && b.side === g.side : b.key === g.key && b.kind === g.role));
        const src = body || bb;
        const [ax0, ay1] = this.px(src.x0, src.y0), [ax1, ay0] = this.px(src.x1, src.y1);
        const cx = (ax0 + ax1) / 2;
        const el = h("div.ld-label", { role: "button", tabIndex: 0, onclick: () => this.o.onPick && this.o.onPick(g.key, g.zone),
          onkeydown: e => { if (e.key === "Enter") this.o.onPick && this.o.onPick(g.key, g.zone); } });
        this.labels.append(el);
        let ok = false;
        for (const text of [g.text, g.short]) {
          el.replaceChildren(h("span.ld-label-t", text), capTag(g.cap, ".sm"));
          const w = el.offsetWidth, hh = el.offsetHeight;
          const spots = g.role === "speaker" ? [[cx - w / 2, ay0 - hh - 4], [cx - w / 2, ay1 + 4]] : [[cx - w / 2, ay1 + 4], [cx - w / 2, ay0 - hh - 4]];
          for (const [x, y] of spots) {
            const xx = Math.max(4, Math.min(v.W - w - 4, x)), r = { x0: xx, y0: y, x1: xx + w, y1: y + hh };
            if (!hit(r)) { el.style.left = xx + "px"; el.style.top = y + "px"; placed.push(r); ok = true; break; }
          }
          if (ok) break;
        }
        if (!ok) { el.remove(); g.num = ++num; }
      }
      this.placed = placed;
      // the numbered list just above the picture
      this.lane.replaceChildren(...gs.filter(g => g.num).sort((a, b) => a.num - b.num).map(g => h("button.ld-lane-i", { type: "button",
        onclick: () => this.o.onPick && this.o.onPick(g.key, g.zone), title: "Open this device's setup" },
        h("span.ld-num", g.num), h("span.ld-lane-t", this.o.compact && this.narrow ? g.short : g.text), capTag(g.cap, ".sm"),
        g.cap === "notsetup" && !this.o.compact ? h("span.ld-lane-n", "can only show one colour") : null)));
      // where each number goes on the picture: a free spot just outside the group
      this.badges = [];
      for (const g of gs.filter(g => g.num)) {
        const bb = this.bbox(g.ps), [x0, y1] = this.px(bb.x0, bb.y0), [x1, y0] = this.px(bb.x1, bb.y1), R = 8;
        const cands = [[(x0 + x1) / 2, y0 - R - 2], [x1 + R + 2, y0 + R], [x0 - R - 2, y0 + R], [x1 + R + 2, (y0 + y1) / 2], [x0 - R - 2, (y0 + y1) / 2],
          [x1 + R + 2, y1 - R], [x0 - R - 2, y1 - R], [(x0 + x1) / 2, y1 + R + 2]];
        const free = (x, y) => x - R > 0 && x + R < v.W && y - R > 0 && y + R < v.H && !this.shp.some(s => (s.kind === "rect" ? x + R > s.x && x - R < s.x + s.w && y + R > s.y && y - R < s.y + s.h : Math.hypot(x - s.cx, y - s.cy) < R + s.r + 1))
          && !this.badges.some(b => Math.hypot(b.x - x, b.y - y) < 2 * R + 2) && !placed.some(r => x + R > r.x0 && x - R < r.x1 && y + R > r.y0 && y - R < r.y1);
        const c = cands.find(([x, y]) => free(x, y)) || cands[0];
        this.badges.push({ x: c[0], y: c[1], n: g.num, g });
      }
    }
    /* ------------------------------------------------------------ drawing */
    fit() {
      const r = this.cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1, W = this.view.W, H = this.view.H;
      const pw = Math.max(1, Math.round(r.width * dpr)), ph = Math.max(1, Math.round(r.height * dpr));
      if (this.cv.width !== pw || this.cv.height !== ph) { this.cv.width = pw; this.cv.height = ph; }
      const ctx = this.cv.getContext("2d");
      ctx.setTransform(pw / W, 0, 0, ph / H, 0, 0);     // draw in layout pixels whatever the text size or screen
      return ctx;
    }
    draw() {
      if (!this.view || !this.stage.isConnected) return;
      const ctx = this.fit(), v = this.view, k = v.k;
      ctx.clearRect(0, 0, v.W, v.H);
      const byKey = {};
      for (const f of (this.frame && this.frame.devices) || []) byKey[f.key] = f;
      // device outlines (quiet), problems in amber/red
      ctx.lineWidth = 1.2;
      for (const b of this.bodyList) {
        const [x0, y1] = this.px(b.x0, b.y0), [x1, y0] = this.px(b.x1, b.y1);
        const st = b.key && byKey[b.key] ? byKey[b.key].status : "live";
        ctx.strokeStyle = st === "stale" || st === "error" ? "rgba(255,92,108,.8)" : "rgba(200,210,235,.22)";
        ctx.setLineDash(st === "stale" || st === "error" ? [5, 4] : []);
        ctx.beginPath(); ctx.roundRect(x0, y0, x1 - x0, y1 - y0, Math.min(14, (x1 - x0) * 0.08)); ctx.stroke();
        if (b.kind === "case" && !this.ps.some(p => p.mount === "bottom")) {     // which way the case faces, under it
          ctx.fillStyle = "rgba(200,210,235,.42)"; ctx.font = "10.5px Segoe UI, Inter, sans-serif"; ctx.textBaseline = "top";
          ctx.textAlign = "right"; ctx.fillText("front →", x1, y1 + 4);
          ctx.textAlign = "left"; ctx.fillText("← back", x0, y1 + 4);
        }
      }
      ctx.setLineDash([]);
      // fan housings and "Fan 1" in the middle; strips not set up get a dashed amber outline
      for (const p of this.ps) {
        const st = (byKey[p.key] || {}).status;
        if (p.shape === "ring") {
          const [cx, cy] = this.px(p.centre[0], p.centre[1]), R = p.radius * k;
          ctx.strokeStyle = st === "stale" || st === "error" ? "rgba(255,92,108,.7)" : "rgba(200,210,235,.2)";
          ctx.beginPath(); ctx.arc(cx, cy, R * 1.15, 0, Math.PI * 2); ctx.stroke();
          if (p.label) {
            const fs = Math.max(8, Math.min(12.5, R * 0.36));
            ctx.fillStyle = "rgba(225,230,245,.82)"; ctx.font = `600 ${fs}px Segoe UI, Inter, sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
            ctx.fillText(R > 30 ? p.label : String(p.fan || ""), cx, cy);
          }
        } else if (p.single) {
          const L = this.leds(p), [ax, ay] = this.px(L[0][0], L[0][1]), [bx, by] = this.px(L[L.length - 1][0], L[L.length - 1][1]);
          ctx.strokeStyle = "rgba(255,192,70,.75)"; ctx.setLineDash([4, 3]);
          ctx.beginPath(); ctx.roundRect(Math.min(ax, bx) - 7, Math.min(ay, by) - 7, Math.abs(bx - ax) + 14, Math.abs(by - ay) + 14, 6); ctx.stroke(); ctx.setLineDash([]);
        }
      }
      // the lights: a soft glow (kept tight so LEDs never run into each other), then each LED crisp on top
      const cols = this.cols || [];
      const colourOf = (s) => { const c = cols[s.pi] && cols[s.pi][s.k]; return c ? c : null; };
      const g = this._glow ||= document.createElement("canvas"), gw = Math.max(1, Math.round(v.W / 2)), gh = Math.max(1, Math.round(v.H / 2));
      if (g.width !== gw || g.height !== gh) { g.width = gw; g.height = gh; }
      const gc = g.getContext("2d");
      gc.clearRect(0, 0, gw, gh);
      let rmin = 6;
      for (const s of this.shp) {
        const c = colourOf(s);
        if (!c || c[0] + c[1] + c[2] < 24) continue;
        gc.fillStyle = `rgb(${c[0]},${c[1]},${c[2]})`;
        gc.beginPath();
        if (s.kind === "rect") gc.rect(s.x / 2, s.y / 2, s.w / 2, s.h / 2); else { gc.arc(s.cx / 2, s.cy / 2, s.r * 0.7, 0, Math.PI * 2); rmin = Math.min(rmin, s.r); }
        gc.fill();
      }
      ctx.save(); ctx.globalAlpha = 0.55; ctx.filter = `blur(${Math.max(1.5, rmin * 0.9)}px)`; ctx.drawImage(g, 0, 0, v.W, v.H); ctx.restore();
      for (const s of this.shp) {
        const c = colourOf(s);
        const fill = c ? `rgb(${Math.max(c[0], 16)},${Math.max(c[1], 18)},${Math.max(c[2], 24)})` : "rgba(70,78,96,.55)";
        ctx.fillStyle = fill;
        ctx.beginPath();
        if (s.seg) ctx.rect(s.x + 0.25, s.y, Math.max(0.5, s.w - 0.5), s.h);
        else if (s.kind === "rect") ctx.roundRect(s.x, s.y, s.w, s.h, Math.min(4, s.h * 0.3)); else ctx.arc(s.cx, s.cy, s.r, 0, Math.PI * 2);
        ctx.fill();
        if (this.hot && this.hot.pi === s.pi && this.hot.k === s.k) { ctx.strokeStyle = "#fff"; ctx.lineWidth = 2; ctx.stroke(); ctx.lineWidth = 1.2; }
      }
      // speaker zones: "Front" / "Back" under each block
      if (k > 120) for (const p of this.ps.filter(p => p.place)) {
        const [X, Y] = this.px(p.centre[0], p.centre[1]);
        ctx.fillStyle = "rgba(210,218,235,.75)"; ctx.font = "10px Segoe UI, Inter, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "top";
        ctx.fillText(p.label, X, Y + Math.max(9, 0.095 * k) / 2 + 2);
      }
      // the numbers that match the list above
      for (const b of this.badges || []) {
        ctx.fillStyle = "rgba(20,24,34,.92)"; ctx.strokeStyle = "rgba(230,235,250,.7)"; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.arc(b.x, b.y, 8, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#fff"; ctx.font = "600 10.5px Segoe UI, Inter, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(String(b.n), b.x, b.y + 0.5);
      }
      if (this.dragging) this.drawStatus();
    }
    drawStatus() {
      const fr = this.frame, now = performance.now();
      const running = fr && fr.running;
      const fresh = running && now - this.seqAt < 2500;
      this.live.className = "ld-live " + (fresh ? "on" : "off");
      this.live.replaceChildren(statusDot(fresh ? "live" : "stale"), fresh ? `Live · ${this.frames.length} updates a second on screen` :
        running ? "Not live - no new frames are arriving" : "Not live - the lighting service isn't running");
      const bad = ((fr && fr.devices) || []).filter(d => d.status === "stale" || d.status === "error");
      this.warn.replaceChildren(...bad.map(d => h("div.ld-warn-i", icon("alert"), h("span", h("b", d.name + ": "), d.say))));
    }
    /* ------------------------------------------------------------ pointing */
    at(e) {
      const r = this.cv.getBoundingClientRect(), v = this.view;
      return [(e.clientX - r.left) * v.W / r.width, (e.clientY - r.top) * v.H / r.height];
    }
    find(x, y) {
      let best = null, bd = 12;
      for (const s of this.shp || []) {
        const d = s.kind === "rect" ? (x >= s.x && x <= s.x + s.w && y >= s.y && y <= s.y + s.h ? 0 : Math.hypot(x - s.cx, y - s.cy) - Math.min(s.w, s.h) / 2)
          : Math.hypot(x - s.cx, y - s.cy) - s.r;
        if (d < bd) { bd = d; best = s; }
      }
      return best;
    }
    describe(s) {
      if (this.ps[s.pi].single) s = Object.assign({}, s, { k: 0, all: true });
      const p = this.ps[s.pi], d = this.devs.find(x => x.key === p.key) || { name: p.key }, c = this.cols && this.cols[s.pi] && this.cols[s.pi][s.k];
      const parts = [h("b", d.name)];
      const role = FxLib.role(d);
      if (role === "hub" || (d.zones || []).length > 1 && !p.place && !p.block) parts.push(" · " + p.zone);
      if (p.fan) parts.push(` · Fan ${p.fan}`);
      if (p.place) parts.push(` · ${p.side === "left" ? "Left" : "Right"} ${p.place === "back" ? "back" : p.place === "front" ? "front" : ""}`.trimEnd());
      if (p.block) parts.push(` · Zone ${(p.zone_index0 || 0) + s.k + 1} of ${p.zones_total}`);
      else if (s.all) parts.push(` · all ${p.count} LEDs`);
      else if (p.count > 1) parts.push(` · LED ${p.start + s.k + 1}${p.fan ? ` (${s.k + 1} of ${p.count} on this fan)` : ` of ${p.count}`}`);
      const line2 = c ? h("div.ld-tip-c", h("i", { style: { background: hex(c) } }), `${hex(c)} · red ${c[0]}, green ${c[1]}, blue ${c[2]}`) : h("div.ld-tip-c", "No colour received yet");
      return [h("div", ...parts), p.single ? h("div.ld-tip-n", "Not set up yet, so the whole channel shows one colour. Click to set it up.") : null, line2];
    }
    hover(e) {
      if (!this.view) return;
      const [x, y] = this.at(e);
      if (this.dragging) return this.drag(x, y);
      const s = this.find(x, y);
      this.hot = s;
      this.cv.style.cursor = s ? (this.o.move ? "grab" : "pointer") : "";
      if (!s) { this.tip.hidden = true; this.draw(); return; }
      this.tip.replaceChildren(...this.describe(s).filter(Boolean));
      this.tip.hidden = false;
      const tw = this.tip.offsetWidth, th = this.tip.offsetHeight;
      this.tip.style.left = Math.max(4, Math.min(this.view.W - tw - 4, x + 14)) + "px";
      this.tip.style.top = (y + th + 18 > this.view.H ? y - th - 10 : y + 16) + "px";
      this.draw();
    }
    down(e) {
      if (!this.view) return;
      const [x, y] = this.at(e), s = this.find(x, y);
      if (!s) return;
      if (this.o.move) {
        const p = this.ps[s.pi], c = FxLib.centre(p);
        this.dragging = { p, from: [x, y], c0: c };
        this.cv.setPointerCapture(e.pointerId);
      } else this.picked = s;
    }
    drag(x, y) {
      const D = this.dragging, v = this.view;
      const nx = D.c0[0] + (x - D.from[0]) / v.k, ny = D.c0[1] - (y - D.from[1]) / v.k;
      this.moved[D.p.id] = { x: +nx.toFixed(3), y: +ny.toFixed(3), z: +D.c0[2].toFixed(3) };
      this.ps = FxLib.pieces(this.devs, this.moved);
      this.gs = groups(this.devs, this.ps);
      this.cols = mapFrame(this.frame && this.frame.devices, this.ps);
      this.shp = this.shapes();
      this.draw();
    }
    up(e) {
      if (this.dragging) {
        this.dragging = null;
        this.layout(); this.draw();
        if (this.o.onMove) this.o.onMove(Object.assign({}, this.moved));
        return;
      }
      const [x, y] = this.at(e), s = this.find(x, y);
      if (s && this.picked && s.pi === this.picked.pi && this.o.onPick) { const p = this.ps[s.pi]; this.o.onPick(p.key, p.zone); }
      this.picked = null;
    }
    /* ------------------------------------------------------------ live frames */
    start() {
      this.stop();
      const tick = async () => {
        if (!this.el.isConnected) { if (this.wasOn) this.stop(); return; }   // not on the page yet, or left it
        this.wasOn = true;
        const hubOpen = !this.o.compact && typeof EffectsHub !== "undefined" && EffectsHub.el;   // the Hub shows its own
        if (!document.hidden && !hubOpen && !this.pending && App.api.light_frame) {
          this.pending = true;
          try { this.setFrame(await App.api.light_frame()); } catch { /* keep the last */ }
          this.pending = false;
        }
      };
      this.timer = setInterval(tick, 66);              // about 15 times a second
      tick();
    }
    stop() { clearInterval(this.timer); this.timer = null; }
    /* self-check used by the tests and the screenshot sweep: anything overlapping or off the picture? */
    problems() {
      const out = [], v = this.view;
      if (!v) return out;
      const sh = this.shp;
      for (let i = 0; i < sh.length; i++) for (let j = i + 1; j < sh.length; j++) {
        const a = sh[i], b = sh[j];
        if (a.pi === b.pi && a.kind === "dot" && b.kind === "dot" && this.ps[a.pi].shape === "point") continue;   // a single-spot zone's LEDs share one place on purpose
        const box = s => s.kind === "rect" ? [s.x, s.y, s.x + s.w, s.y + s.h] : [s.cx - s.r, s.cy - s.r, s.cx + s.r, s.cy + s.r];
        const A = box(a), B = box(b);
        if (a.seg && b.seg && a.pi === b.pi) continue;     // a dense strip's segments touch on purpose
        const ov = a.kind === "dot" && b.kind === "dot" ? Math.hypot(a.cx - b.cx, a.cy - b.cy) < a.r + b.r - 0.01
          : A[0] < B[2] - 0.01 && A[2] > B[0] + 0.01 && A[1] < B[3] - 0.01 && A[3] > B[1] + 0.01;
        if (ov) out.push(`LEDs overlap: ${this.ps[a.pi].id}[${a.k}] and ${this.ps[b.pi].id}[${b.k}]`);
      }
      for (const s of sh) if (s.cx < 0 || s.cx > v.W || s.cy < 0 || s.cy > v.H) out.push("LED off the picture: " + this.ps[s.pi].id);
      const P = this.placed || [];
      for (let i = 0; i < P.length; i++) for (let j = i + 1; j < P.length; j++) {
        const a = P[i], b = P[j];
        if (a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0) out.push("labels overlap");
      }
      for (const r of P) if (r.x0 < 0 || r.x1 > v.W || r.y0 < 0 || r.y1 > v.H) out.push("label off the picture");
      return out;
    }
  }
  return { Diagram, mapFrame, groups, fanWords };
})();
