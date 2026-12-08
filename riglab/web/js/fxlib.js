/* RigLab's lighting effects for the screen (3.18): the Effects Hub tiles, the 3D PC on Home and demo mode.
   A line-for-line copy of riglab/core/fxlib.py, fxpal.py and fxspace.py (the Python draws your real devices).
   tests/test_effects.py runs both on the same inputs and checks they match. All of it is RigLab's own code:
   standard maths only (sine waves, value noise, smoothstep, Gaussian glows), nothing taken from WLED, FastLED,
   OpenRGB or anyone else. The effect list, palettes and layout numbers come from fx_meta.js. */
"use strict";

const FxLib = (() => {
  const M = FX_META, TAU = Math.PI * 2;
  // ------------------------------------------------------------------ maths helpers
  function hash32(x) {
    x = x >>> 0;
    x ^= x >>> 16; x = Math.imul(x, 0x7feb352d) >>> 0;
    x ^= x >>> 15; x = Math.imul(x, 0x846ca68b) >>> 0;
    x ^= x >>> 16;
    return x >>> 0;
  }
  const h1 = (i) => hash32(i) / 4294967296;
  const h3i = (i, j, k) => hash32((i + hash32((j + hash32(k)) >>> 0)) >>> 0);
  const h3 = (i, j, k) => h3i(i, j, k) / 4294967296;
  const clamp = (v, a, b) => v < a ? a : v > b ? b : v;
  const smoothstep = (e0, e1, x) => { const t = clamp((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t); };
  const mod = (v, m) => ((v % m) + m) % m;
  const frac = (v) => v - Math.floor(v);
  const bump = (d, w) => Math.exp(-((d / w) ** 2));
  const cdist = (a, b) => Math.abs(mod(a - b + 0.5, 1) - 0.5);
  function vnoise(x, y, z) {
    const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z);
    const fx = x - xi, fy = y - yi, fz = z - zi;
    const ux = fx * fx * fx * (fx * (fx * 6 - 15) + 10), uy = fy * fy * fy * (fy * (fy * 6 - 15) + 10), uz = fz * fz * fz * (fz * (fz * 6 - 15) + 10);
    const c = (dx, dy, dz) => h3(xi + dx, yi + dy, zi + dz);
    const x00 = c(0, 0, 0) + (c(1, 0, 0) - c(0, 0, 0)) * ux, x10 = c(0, 1, 0) + (c(1, 1, 0) - c(0, 1, 0)) * ux;
    const x01 = c(0, 0, 1) + (c(1, 0, 1) - c(0, 0, 1)) * ux, x11 = c(0, 1, 1) + (c(1, 1, 1) - c(0, 1, 1)) * ux;
    const y0 = x00 + (x10 - x00) * uy, y1 = x01 + (x11 - x01) * uy;
    return y0 + (y1 - y0) * uz;
  }
  function fbm(x, y, z, oct = 2) {
    let tot = 0, amp = 1, norm = 0;
    for (let o = 0; o < oct; o++) { const f = 2 ** o; tot += amp * vnoise(x * f + o * 17.13, y * f + o * 7.31, z * f + o * 3.77); norm += amp; amp *= 0.5; }
    return tot / norm;
  }
  // ------------------------------------------------------------------ palettes (fxpal.py)
  function hexRgb(h) {
    h = String(h || "").replace("#", ""); if (h.length === 3) h = [...h].map(c => c + c).join("");
    const v = [0, 2, 4].map(i => parseInt(h.substr(i, 2), 16) / 255);
    return v.some(isNaN) ? [1, 1, 1] : v;
  }
  const validHex = (h) => typeof h === "string" && /^#[0-9a-fA-F]{6}$/.test(h);
  const cleanCustom = (c) => Array.isArray(c) && c.length >= 2 && c.length <= 5 && c.every(validHex) ? c.map(x => x.toLowerCase()) : null;
  const PAL_NAMES = [...M.special, ...Object.keys(M.palettes)];
  const palResolve = (n) => { n = M.old_palettes[n || ""] || n || ""; return PAL_NAMES.includes(n) ? n : "Rainbow"; };
  function palColours(name, c1 = "#00c8ff", c2 = "#ff00a0", custom = null) {
    name = palResolve(name);
    const cols = name === "Your colours" ? [c1, c2] : name === "Custom" ? (cleanCustom(custom) || [c1, c2]) : M.palettes[name];
    return cols.map(hexRgb);
  }
  function sample(cols, v, wrap = true) {
    const n = cols.length;
    let x, i0, i1, f;
    if (wrap) { x = (v - Math.floor(v)) * n; i0 = mod(Math.floor(x), n); i1 = (i0 + 1) % n; f = x - Math.floor(x); }
    else { x = clamp(v, 0, 1) * (n - 1); i0 = n > 1 ? Math.min(Math.floor(x), n - 2) : 0; i1 = Math.min(i0 + 1, n - 1); f = x - i0; }
    f = f * f * (3 - 2 * f);
    const a = cols[i0], b = cols[i1];
    return [a[0] * (1 - f) + b[0] * f, a[1] * (1 - f) + b[1] * f, a[2] * (1 - f) + b[2] * f];
  }
  const grad = (stops, v) => sample(stops.map(hexRgb), v, false);
  // ------------------------------------------------------------------ the shared space (fxspace.py)
  function role(d) {
    const t = String(d.type || "").toLowerCase(), n = String(d.name || "").toLowerCase();
    if (/lighting node|commander|fan hub|fan controller|ihub|controller hub/.test(n)) return "hub";
    if (t === "cooler" || /\baio\b|pump|kraken|cooler/.test(n)) return "cooler";
    if (t === "gpu") return "gpu";
    if (t === "dram" || t === "ram") return "ram";
    if (t === "motherboard") return "board";
    if (t === "keyboard" || t === "keypad") return "keyboard";
    if (t === "mouse") return "mouse";
    if (t === "mousemat") return "mousemat";
    if (t === "speaker") return "speaker";
    if (["headset", "headsetstand", "microphone"].includes(t)) return "headset";
    if (t === "ledstrip") return "strip";
    return "other";
  }
  const LY = M.layout;
  const side = (zone, i) => { const z = zone.toLowerCase(); return z.includes("left") ? "left" : z.includes("right") ? "right" : (i % 2 === 0 ? "left" : "right"); };
  const place = (zone) => { const z = zone.toLowerCase(); return /rear|back|secondary|ambient|top/.test(z) ? "back" : /front|primary|main/.test(z) ? "front" : "other"; };
  /* what a device can really show (fxspace.capability): perled / zones / whole / notsetup, and per zone */
  function capability(d) {
    const r = role(d), method = ((d.settings || {}).method) || "stream";
    const zones = (d.zones || []).filter(z => (+z.leds || 0) > 0), zc = {};
    for (const z of zones) zc[z.name] = method === "static" ? "whole" : z.unconfirmed ? "notsetup" : +z.leds === 1 ? "whole" : "perled";
    const total = zones.reduce((a, z) => a + (+z.leds), 0);
    if (!zones.length || method === "static" || total === 1) return ["whole", zc];
    const vals = Object.values(zc);
    if (vals.every(v => v === "notsetup")) return ["notsetup", zc];
    const ready = zones.filter(z => zc[z.name] !== "notsetup");          // a channel not set up is labelled on its own
    if (["keyboard", "speaker", "mouse", "headset", "mousemat"].includes(r) && total <= 24) {
      for (const z of zones) if (zc[z.name] === "perled") zc[z.name] = "zones";
      return ["zones", zc];
    }
    if (ready.every(z => zc[z.name] === "whole")) return [ready.length === 1 ? "whole" : "zones", zc];
    return ["perled", zc];
  }
  /* the shared layout (fxspace.pieces): the same places the effects use and the Lighting diagram draws */
  function pieces(devices, moved = {}) {
    moved = moved || {};
    const out = [], used = new Set(), lanesUsed = {}, seen = {}, speakers = { left: [], right: [] };
    for (const k of Object.keys(LY.LANES)) lanesUsed[k] = 0;
    let points = 0;
    const takeFan = (mount) => {
      const order = LY.MOUNTS[mount] ? LY.MOUNTS[mount].map((_, i) => [mount, i]) : [];
      for (const slot of [...order, ...LY.AUTO_ORDER, ...LY.MOUNTS.extra.map((_, i) => ["extra", i])]) {
        const id = slot[0] + ":" + slot[1];
        if (!used.has(id)) { used.add(id); return [LY.MOUNTS[slot[0]][slot[1]], slot[0]]; }
      }
      return [LY.MOUNTS.extra[LY.MOUNTS.extra.length - 1], "extra"];
    };
    const takeLane = (pref) => {
      for (const m of [pref, ...LY.STRIP_AUTO]) {
        if (LY.LANES[m] && lanesUsed[m] < LY.LANES[m].length) { const [a, b] = LY.LANES[m][lanesUsed[m]]; lanesUsed[m]++; return [a, b, m]; }
      }
      const k = lanesUsed.bottom; lanesUsed.bottom++;
      const y = 0.05 * (k + 1);
      return [[-0.38, y], [0.12, y], "bottom"];
    };
    const takePoint = () => { const i = points++; return i < LY.POINTS_ROW.length ? LY.POINTS_ROW[i] : [-0.38 + 0.06 * (i % 4), 0.31 + 0.04 * (Math.floor(i / 4) - 1)]; };
    const fanPlan = {};
    for (const passAuto of [false, true]) for (const d of devices) {
      if (role(d) !== "hub") continue;
      for (const z of d.zones || []) {
        const n = +z.leds || 0, per = +(z.per || 0), mount = z.mount || "auto";
        if (n <= 0 || !per || n < per || z.unconfirmed || (mount === "auto") !== passAuto) continue;
        fanPlan[d.key + "\u0000" + z.name] = Array.from({ length: Math.floor(n / per) }, () => takeFan(mount));
      }
    }
    for (const d of devices) {
      const r = role(d), k = seen[r] || 0; seen[r] = k + 1;
      const zones = (d.zones || []).filter(z => (+z.leds || 0) > 0);
      const total = zones.reduce((a, z) => a + (+z.leds), 0);
      let kbI = 0;
      zones.forEach((z, zi) => {
        const n = +z.leds, per = +(z.per || 0), zn = z.name;
        const add = (pid, start, count, geo) => out.push(Object.assign({ key: d.key, zone: zn, role: r, id: `${d.key}|${zn}#${pid}`, start, count }, geo));
        const plan = fanPlan[d.key + "\u0000" + zn];
        if (r === "hub" && plan) {
          plan.forEach(([c, mount], i) => add(i, i * per, per, { shape: "ring", centre: [c[0], c[1], 0], plane: "xy", radius: M.fan_r, label: `Fan ${i + 1}`, fan: i + 1, mount }));
          const rest = n % per;
          if (rest) { const [a, b, m] = takeLane("bottom"); add("rest", n - rest, rest, { shape: "line", a: [a[0], a[1], 0], b: [b[0], b[1], 0], label: "Extra LEDs", mount: m }); }
        } else if (r === "hub") {
          const [a, b, m] = takeLane(z.unconfirmed ? "bottom" : (LY.LANES[z.mount] ? z.mount : "top"));
          add(0, 0, n, { shape: "line", a: [a[0], a[1], 0], b: [b[0], b[1], 0], mount: m, single: !!z.unconfirmed, label: z.unconfirmed ? "Not set up" : "Strip" });
        } else if (r === "cooler") {
          if (per && n >= per) for (let i = 0; i < Math.floor(n / per); i++) {
            const [cx, cy] = i < LY.COOLER_SLOTS.length ? LY.COOLER_SLOTS[i] : LY.COOLER_SLOTS[LY.COOLER_SLOTS.length - 1];
            add(i, i * per, per, { shape: "ring", centre: [cx, cy, 0], plane: "xy", radius: LY.COOLER_R, label: `Fan ${i + 1}`, fan: i + 1 });
          } else { const [cx, cy] = LY.COOLER_SLOTS[0]; add(0, 0, n, { shape: n >= 4 ? "ring" : "point", centre: [cx, cy, 0], plane: "xy", radius: LY.COOLER_R, label: "Cooler" }); }
        } else if (r === "gpu") {
          const [[ax, ay], [bx, by]] = LY.GPU_LINE, dy = -0.04 * zi;
          if (n > 1) add(0, 0, n, { shape: "line", a: [ax, ay + dy, 0], b: [bx, by + dy, 0], label: "Graphics card" });
          else add(0, 0, n, { shape: "point", centre: [ax + (bx - ax) * (zi + 0.5) / zones.length, ay, 0], label: "Graphics card" });
        } else if (r === "ram") {
          const x = LY.RAM_X0 + LY.RAM_DX * (k * zones.length + zi);
          if (n > 1) add(0, 0, n, { shape: "line", a: [x, LY.RAM_Y[0], 0], b: [x, LY.RAM_Y[1], 0], label: "RAM" });
          else add(0, 0, n, { shape: "point", centre: [x, (LY.RAM_Y[0] + LY.RAM_Y[1]) / 2, 0], label: "RAM" });
        } else if (r === "board" || r === "strip") {
          if (n > 2) {
            const pref = (LY.LANES[z.mount] ? z.mount : null) || (r === "board" ? "bottom" : "top");
            const [a, b, m] = takeLane(pref);
            add(0, 0, n, { shape: "line", a: [a[0], a[1], 0], b: [b[0], b[1], 0], mount: m, single: !!z.unconfirmed, label: z.unconfirmed ? "Not set up" : "Strip" });
          } else { const [px, py] = takePoint(); add(0, 0, n, { shape: "point", centre: [px, py, 0], label: zn }); }
        } else if (r === "keyboard") {
          const K = LY.KEYBOARD;
          if (total > 24) { const dy = -0.30 * k; add(0, 0, n, { shape: "grid", rows: 6, a: [K.x0, K.grid_top + dy, LY.DESK_Z], b: [K.x1, K.grid_bottom + dy, LY.DESK_Z], label: "Keys" }); }
          else {
            const w = (K.x1 - K.x0) / total, y = K.y - 0.16 * k;
            const a = [K.x0 + w * (kbI + 0.5), y, LY.DESK_Z], b = [K.x0 + w * (kbI + n - 0.5), y, LY.DESK_Z];
            if (n > 1) add(0, 0, n, { shape: "line", a, b, block: w, label: zn, zone_index0: kbI, zones_total: total });
            else add(0, 0, n, { shape: "point", centre: a, block: w, label: zn, zone_index0: kbI, zones_total: total });
            kbI += n;
          }
        } else if (r === "mouse") add(0, 0, n, { shape: "point", centre: [LY.MOUSE[0] + 0.07 * zi + 0.1 * k, LY.MOUSE[1], LY.DESK_Z], label: zn });
        else if (r === "mousemat") {
          const [[ax, ay], [bx, by]] = LY.MOUSEMAT;
          add(0, 0, n, { shape: n > 1 ? "line" : "point", a: [ax, ay, LY.DESK_Z], b: [bx, by, LY.DESK_Z], centre: [(ax + bx) / 2, ay, LY.DESK_Z], label: zn });
        } else if (r === "speaker") {
          const s = zones.length > 1 ? side(zn, zi) : (k % 2 === 0 ? "left" : "right");
          speakers[s].push([z, add, n]);
        } else if (r === "headset") add(0, 0, n, { shape: "point", centre: [LY.HEADSET[0] + 0.07 * zi, LY.HEADSET[1], LY.DESK_Z], label: zn });
        else {
          const [[ax, ay], [bx, by]] = LY.OTHER_LINE, dy = 0.06 * (k + zi);
          add(0, 0, n, { shape: n > 1 ? "line" : "point", a: [ax, ay + dy, -0.3], b: [bx, by + dy, -0.3], centre: [(ax + bx) / 2, ay + dy, -0.3], label: zn });
        }
      });
    }
    for (const s of ["left", "right"]) {
      const taken = {};
      for (const [z, add, n] of speakers[s]) {
        let where = place(z.name);
        if (taken[where]) where = ["front", "back", "other"].find(w => !taken[w]) || "other";
        taken[where] = (taken[where] || 0) + 1;
        const y = LY.SPEAKER_Y[where] + 0.07 * (taken[where] - 1) * (where !== "front" ? 1 : -1), x = LY.SPEAKER_X[s];
        const lbl = where[0].toUpperCase() + where.slice(1);
        if (n > 1) add(0, 0, n, { shape: "line", a: [x - 0.07, y, LY.SPEAKER_Z], b: [x + 0.07, y, LY.SPEAKER_Z], side: s, place: where, label: lbl });
        else add(0, 0, n, { shape: "point", centre: [x, y, LY.SPEAKER_Z], side: s, place: where, label: lbl });
      }
    }
    for (const p of out) {
      const m = moved[p.id];
      if (m && ["x", "y", "z"].every(c => typeof m[c] === "number")) moveTo(p, [m.x, m.y, m.z]);
    }
    return out;
  }
  function centre(p) {
    if (p.shape === "ring" || p.shape === "point") return p.centre.slice();
    return [0, 1, 2].map(i => (p.a[i] + p.b[i]) / 2);
  }
  function moveTo(p, c) {
    const o = centre(p), d = [c[0] - o[0], c[1] - o[1], c[2] - o[2]];
    for (const k of ["centre", "a", "b"]) if (p[k]) p[k] = p[k].map((v, i) => v + d[i]);
    p.moved = true;
  }
  /* (x, y, z, a) for every LED of a piece; ringScale > 1 widens rings (what the effects use), the diagram uses 1 */
  function ledXyz(p, ringScale = 1) {
    const n = Math.max(1, p.count), out = [];
    if (p.shape === "ring") {
      const [cx, cy, cz] = p.centre, r = (p.radius ?? M.fan_r) * ringScale;
      for (let k = 0; k < n; k++) { const a = k / n, s = Math.sin(TAU * a), c = Math.cos(TAU * a); out.push([cx + r * s, cy + r * c, cz, a]); }
    } else if (p.shape === "line") {
      for (let k = 0; k < n; k++) { const f = n > 1 ? k / (n - 1) : 0.5; out.push([0, 1, 2].map(i => p.a[i] + (p.b[i] - p.a[i]) * f).concat([f])); }
    } else if (p.shape === "grid") {
      const rows = p.rows || 6, cols = Math.max(1, Math.ceil(n / rows));
      for (let k = 0; k < n; k++) {
        const r = Math.floor(k / cols), c = k % cols, fx = cols > 1 ? c / (cols - 1) : 0.5, fy = rows > 1 ? r / (rows - 1) : 0.5;
        out.push([p.a[0] + (p.b[0] - p.a[0]) * fx, p.a[1] + (p.b[1] - p.a[1]) * fy, p.a[2], fx]);
      }
    } else { const [cx, cy, cz] = p.centre; for (let k = 0; k < n; k++) out.push([cx, cy, cz, k / n]); }
    return out;
  }
  function space(ps) {
    const S = { pieces: ps, x: [], y: [], z: [], a: [], fi: [], ring: [], cx: [], cy: [], cz: [], few: [], single: [], where: [] };
    const perKey = {};
    for (const p of ps) perKey[p.key] = (perKey[p.key] || 0) + p.count;
    ps.forEach((p, i) => {
      const c = centre(p);
      ledXyz(p, LY.FX_RING).forEach(([x, y, z, a], k) => {
        S.x.push(x); S.y.push(y); S.z.push(z); S.a.push(a); S.fi.push(i); S.ring.push(p.shape === "ring");
        S.cx.push(c[0]); S.cy.push(c[1]); S.cz.push(c[2]); S.few.push(perKey[p.key] <= 4); S.single.push(!!p.single); S.where.push([p.key, p.zone, p.start + k]);
      });
    });
    S.n = S.x.length; S.nf = Math.max(1, ps.length);
    S.lo = S.n ? [Math.min(...S.x), Math.min(...S.y), Math.min(...S.z)] : [0, 0, 0];
    S.hi = S.n ? [Math.max(...S.x), Math.max(...S.y), Math.max(...S.z)] : [1, 1, 1];
    const d = S.x.map((x, i) => Math.hypot(x - M.cpu[0], S.y[i] - M.cpu[1], S.z[i] - M.cpu[2]));
    const dm = Math.max(1e-6, S.n ? Math.max(...d) : 1);
    S.r = d.map(v => v / dm);
    return S;
  }
  function norm(S, axis) {
    const i = "xyz".indexOf(axis), v = S[axis], span = S.hi[i] - S.lo[i];
    return v.map(q => span > 1e-6 ? (q - S.lo[i]) / span : 0.5);
  }
  function along(S, dir) {
    dir = dir || "Left to right";
    if (dir === "Outward") return S.r.slice();
    if (dir === "Inward") return S.r.map(v => 1 - v);
    const [axis, flip] = { "Left to right": ["x", false], "Right to left": ["x", true], "Bottom to top": ["y", false], "Top to bottom": ["y", true],
      "Towards you": ["z", false], "Away from you": ["z", true] }[dir] || ["x", false];
    const u = norm(S, axis);
    return flip ? u.map(v => 1 - v) : u;
  }
  // ------------------------------------------------------------------ what an effect gets (Ctx)
  function ctx(S, t, P, { hour = 12, inputs = {}, c1 = "#00c8ff", c2 = "#ff00a0", custom = null } = {}) {
    const cols = palColours(P.palette || "Rainbow", c1, c2, custom);
    const c = { S, n: S.n, nf: S.nf, t, hour, P, inputs, x: S.x, y: S.y, z: S.z, a: S.a, fi: S.fi, ring: S.ring, r: S.r, cx: S.cx, cy: S.cy, cz: S.cz,
      X: norm(S, "x"), Y: norm(S, "y"), Z: norm(S, "z"), u: along(S, P.direction), lo: S.lo, hi: S.hi, size: +(P.size ?? 1) || 1,
      blur: 1 + 0.5 * Math.max(0, (+(P.speed ?? 1) || 1) - 1),
      pal: (v) => sample(cols, v, true), palc: (v) => sample(cols, v, false),
      colour: (k = "color", d = "#ffffff") => hexRgb(P[k] || d), p: (k, d) => P[k] ?? d };
    return c;
  }
  const add3 = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
  const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
  const mix3 = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
  const each = (c, f) => { const o = new Array(c.n); for (let i = 0; i < c.n; i++) o[i] = f(i); return o; };
  const zeros = (c) => each(c, () => [0, 0, 0]);
  const TEMP = ["#1f6bff", "#00d0ff", "#2dff8a", "#ffe14d", "#ff8a1f", "#ff2a2a"], LOAD = ["#18e06a", "#9be34a", "#ffd23d", "#ff8a1f", "#ff2a2a"];
  const SKY = [[0, "#0a0f2e", "#03051a"], [5, "#2a1d4f", "#0b0d33"], [6, "#ff6a3d", "#5a3a7a"], [7.5, "#ffcf8a", "#8fc4ff"], [12, "#dff1ff", "#6fb6ff"],
    [16.5, "#ffe0a0", "#7fb8ff"], [18.5, "#ff5533", "#6a2a8a"], [20, "#2a1d55", "#0b0d33"], [24, "#0a0f2e", "#03051a"]];
  const DAY = [[0, "#1a2a8f"], [5, "#3b2a8f"], [6.5, "#ff7a4d"], [9, "#ffd9a0"], [12, "#fff3e0"], [16, "#ffd08a"], [18.5, "#ff5a3d"], [20, "#7a2a9f"],
    [22, "#2a2a9f"], [24, "#1a2a8f"]];
  function byHour(table, hour, col = 1) {
    hour = mod(hour, 24);
    let i = 0;
    while (i < table.length - 2 && table[i + 1][0] <= hour) i++;
    let f = (hour - table[i][0]) / (table[i + 1][0] - table[i][0]); f = f * f * (3 - 2 * f);
    return mix3(hexRgb(table[i][col]), hexRgb(table[i + 1][col]), f);
  }
  // ------------------------------------------------------------------ the effects (same order as fxlib.py)
  const FX = {
    "Plasma": (c) => { const s = 3 / c.size, t = c.t; return each(c, i => {
      const X = c.x[i] * s, Y = c.y[i] * s, Z = c.z[i] * s;
      const v = Math.sin(X * 1.3 + t * 0.9) + Math.sin(Y * 1.7 - t * 0.7) + Math.sin((X + Y + Z) * 0.9 + t * 0.5) + Math.sin(Math.sqrt(X * X + Y * Y + 0.25 * Z * Z) * 1.5 - t * 0.8);
      return c.pal(v / 8 + 0.5 + t * 0.02); }); },
    "Noise": (c) => { const s = 2 / c.size, o = Math.trunc(c.p("detail", 2)); return each(c, i => c.pal(fbm(c.x[i] * s, c.y[i] * s + c.z[i] * 0.7 * s, c.t * 0.15, o) * 1.6 + c.t * 0.01)); },
    "Palette Flow": (c) => each(c, i => c.pal(c.u[i] / c.size + c.p("swirl", 0.4) * 0.5 * (vnoise(c.x[i] * 2, c.y[i] * 2, c.t * 0.1) - 0.5) - c.t * 0.08)),
    "Aurora": (c) => { const kn = Math.trunc(c.p("ribbons", 2)), hgt = +c.p("height", 0.6); const base = mul(c.pal(0), 0.08);
      return each(c, i => { let o = base;
        for (let k = 0; k < kn; k++) {
          const yc = 0.08 + 0.8 * vnoise(c.x[i] * 1.2 + k * 5.3, c.z[i] * 0.8, c.t * 0.08 + k), w = 0.06 + 0.16 * hgt;
          const b = bump(c.Y[i] - yc, w) * (0.55 + 0.45 * vnoise(c.x[i] * 4 + k, c.z[i] * 3, c.t * 0.3));
          o = add3(o, mul(c.pal(0.22 * k + 0.15 * c.x[i] + c.t * 0.02), b));
        } return o; }); },
    "Lava Lamp": (c) => { const kn = Math.trunc(c.p("blobs", 5)), B = [];
      for (let k = 0; k < kn; k++) B.push([0.5 + 0.35 * Math.sin(c.t * 0.13 * (1 + 0.3 * h1(k)) + k * 2.1), 0.5 + 0.45 * Math.sin(c.t * 0.09 * (1 + 0.5 * h1(k + 7)) + k * 1.3), 0.5 + 0.4 * Math.sin(c.t * 0.07 + k * 3.7)]);
      return each(c, i => { let f = 0; for (const [bx, by, bz] of B) f += (0.19 * c.size) ** 2 / ((c.X[i] - bx) ** 2 + (c.Y[i] - by) ** 2 + 0.5 * (c.Z[i] - bz) ** 2 + 0.004);
        return mul(c.pal(0.15 + 0.6 * clamp(f / 3, 0, 1) + c.t * 0.01), 0.18 + 0.82 * smoothstep(0.8, 1.6, f)); }); },
    "Ocean Tide": (c) => { const s = c.size; return each(c, i => {
      const wave = 0.5 + 0.5 * Math.sin(c.u[i] * 6 / s - c.t * 0.9 + 0.8 * Math.sin(c.u[i] * 2.3 / s + c.t * 0.3));
      const base = mul(c.pal(0.2 + 0.5 * wave + 0.1 * vnoise(c.x[i] * 3, c.z[i] * 3, c.t * 0.2)), 0.35 + 0.65 * wave);
      const foam = c.p("foam", 0.5) * smoothstep(0.82, 1, wave) * (0.6 + 0.4 * vnoise(c.x[i] * 8, c.z[i] * 8, c.t * 0.5));
      return add3(base, [0.9 * foam, 0.95 * foam, foam]); }); },
    "Nebula": (c) => { const s = 1.5 / c.size, con = +c.p("contrast", 0.6); return each(c, i => {
      const qx = fbm(c.x[i] * s, c.y[i] * s, c.t * 0.05), qy = fbm(c.x[i] * s + 5.2, c.y[i] * s + 1.3, c.t * 0.05);
      const n = fbm(c.x[i] * s + qx * 1.5, c.y[i] * s + qy * 1.5, c.z[i] * 0.5 + c.t * 0.04);
      const b = clamp((n - (1 - con) * 0.5) * 2.2, 0, 1) ** 1.5;
      return mul(c.pal(n * 1.2 + c.t * 0.01), 0.12 + 0.88 * b); }); },
    "Smoke": (c) => { const s = 2 / c.size; return each(c, i => {
      const n = fbm(c.x[i] * s + 0.5 * Math.sin(c.y[i] * 2 + c.t * 0.3), c.y[i] * s - c.t * 0.25 * (0.3 + c.p("rise", 0.5)), c.z[i] * 1.5 * s / 2 + c.t * 0.05);
      return mul(c.pal(n + c.t * 0.01), 0.04 + 0.9 * smoothstep(0.42, 0.75, n)); }); },
    "Ink in Water": (c) => { const s = 1.2 / c.size, sw = +c.p("swirl", 0.6); return each(c, i => {
      const q = fbm(c.x[i] * s, c.y[i] * s, c.t * 0.06);
      return c.pal(fbm(c.x[i] * s + sw * 2 * q, c.y[i] * s - sw * 2 * q, c.z[i] * 0.6 * s + c.t * 0.05) * 2 + c.t * 0.015); }); },
    "Liquid Metal": (c) => { const s = 2 / c.size, sh = +c.p("shine", 0.6), base = mul(c.pal(0.5), 0.07); return each(c, i => {
      const n = fbm(c.x[i] * s, c.y[i] * s + c.t * 0.12, c.z[i] * s, 2), ridge = 1 - Math.abs(2 * n - 1), spec = ridge ** (6 + sh * 14);
      const o = add3(base, mul(c.pal(n * 0.5 + c.t * 0.02), spec * (0.6 + 0.4 * sh))); const w = spec * spec * 0.45; return [o[0] + w, o[1] + w, o[2] + w]; }); },
    "Silk": (c) => { const f = +c.p("folds", 2); return each(c, i => {
      const w = 0.5 + 0.5 * Math.sin(c.y[i] * 2.5 * f + 1.5 * Math.sin(c.x[i] * 1.7 + c.t * 0.3) + c.t * 0.2);
      return mul(c.pal(w * 0.6 + c.t * 0.02 + 0.2 * Math.sin(c.z[i] + c.t * 0.1)), 0.5 + 0.5 * w); }); },
    "Caustics": (c) => { const k = 6 / c.size, t = c.t, hi = c.pal(0.7); return each(c, i => {
      const p1 = Math.sin(c.x[i] * k + t * 0.8 + Math.sin(c.y[i] * k * 0.7 - t * 0.5)), p2 = Math.sin(c.y[i] * k * 0.9 - t * 0.6 + Math.sin(c.z[i] * k * 0.8 + t * 0.4));
      const p3 = Math.sin((c.x[i] + c.z[i]) * k * 0.6 + t * 0.7), q = Math.abs(p1 + p2 + p3) / 3, lines = (1 - q) ** (2 + c.p("sharp", 0.5) * 8);
      const o = add3(mul(c.pal(0.25 + 0.2 * q + t * 0.01), 0.3), mul(hi, lines)); return [o[0] + lines * 0.25, o[1] + lines * 0.25, o[2] + lines * 0.25]; }); },
    "Mist": (c) => { const s = 1 / c.size; return each(c, i => { const n = fbm(c.x[i] * s, c.y[i] * s, c.z[i] * 0.7 * s + c.t * 0.05, 2);
      return mul(c.pal(0.3 + 0.3 * n + c.t * 0.01), 0.22 + 0.35 * c.p("density", 0.4) + 0.25 * n); }); },
    "Colour Drift": (c) => each(c, i => c.pal(c.t * 0.03 + c.p("spread", 0.3) * 0.5 * c.X[i])),
    "Twilight": (c) => each(c, i => mul(c.pal(c.u[i] * 0.55 + 0.1 * Math.sin(c.t * 0.07) + c.t * 0.004), 0.45 + 0.55 * (1 - 0.5 * c.u[i]))),
    "Pastel Dream": (c) => { const s = 1.3 / c.size; return each(c, i => mul(c.pal(fbm(c.x[i] * s, c.y[i] * s, c.z[i] * s * 0.8 + c.t * 0.07, 2) * 1.4 + c.t * 0.02), 0.85)); },
    "Glacier": (c) => { const s = 1.6 / c.size; return each(c, i => {
      const n = fbm(c.x[i] * s, c.y[i] * s + c.t * 0.03, c.z[i] * s, 2), g = c.p("sparkle", 0.3) * smoothstep(0.8, 1, vnoise(c.x[i] * 9, c.y[i] * 9 + c.z[i] * 5, c.t * 0.4)) * 0.7;
      const o = mul(c.pal(0.1 + n * 0.7), 0.55 + 0.45 * n); return [o[0] + g, o[1] + g, o[2] + g]; }); },
    // Motion & Flow
    "Rainbow Wave": (c) => each(c, i => c.pal(c.u[i] * 0.85 / c.size - c.t * 0.25)),
    "Gradient Sweep": (c) => each(c, i => c.pal(c.u[i] * 0.7 / c.size - c.t * 0.2)),
    "Colour Wipe": (c) => { const e = +c.p("edge", 0.15), cyc = c.t * 0.25, k = Math.floor(cyc), f = cyc - k, p = f * (1 + 4 * e) - 2 * e;
      const A = c.pal(k * 0.29), B = c.pal((k + 1) * 0.29); return each(c, i => mix3(A, B, smoothstep(p + e, p - e, c.u[i]))); },
    "Comet": (c) => { const head = frac(c.t * 0.35), size = +c.p("size", 0.08) * c.blur, tail = +c.p("tail", 0.35); return each(c, i => {
      const d = frac(head - c.u[i]), v = Math.max(bump(cdist(c.u[i], head), size), 0.85 * Math.exp(-d / Math.max(0.02, tail * 0.5)) * smoothstep(0, size, d));
      return mul(c.pal(c.t * 0.05 - c.u[i] * 0.2), v); }); },
    "Scanner": (c) => { const pos = 0.5 - 0.5 * Math.cos(c.t * 1.2), w = +c.p("width", 0.12), col = c.pal(0.3 + 0.3 * pos); return each(c, i => mul(col, bump(c.u[i] - pos, w))); },
    "Dual Scanner": (c) => { const p1 = 0.5 - 0.5 * Math.cos(c.t * 1.1), w = +c.p("width", 0.1), A = c.pal(0.15), B = c.pal(0.65);
      return each(c, i => add3(mul(A, bump(c.u[i] - p1, w)), mul(B, bump(c.u[i] - (1 - p1), w)))); },
    "Pulse Ripple": (c) => { const kn = Math.trunc(c.p("rings", 2)), w = +c.p("width", 0.12), R = [];
      for (let k = 0; k < kn; k++) { const ph = frac(c.t * 0.3 + k / kn); R.push([ph, ph * 1.2, c.pal(ph * 1.2 * 0.5 + c.t * 0.03)]); }
      return each(c, i => { let o = [0, 0, 0]; for (const [ph, rad, col] of R) o = add3(o, mul(col, bump(c.r[i] - rad, w) * (1 - ph) ** 1.2 * smoothstep(0, 0.1, ph))); return o; }); },
    "Ripple Rain": (c) => { const kn = Math.trunc(c.p("drops", 4)), w = +c.p("width", 0.1), span = [0, 1, 2].map(i => c.hi[i] - c.lo[i]);
      const diag = Math.hypot(...span) || 1, D = [];
      for (let k = 0; k < kn; k++) { const q = c.t * 0.45 + k / kn, slot = Math.floor(q), f = q - slot;
        D.push([c.lo[0] + span[0] * h3(slot, k, 1), c.lo[1] + span[1] * h3(slot, k, 2), c.lo[2] + span[2] * h3(slot, k, 3), f, c.pal(h3(slot, k, 4))]); }
      return each(c, i => { let o = [0, 0, 0];
        for (const [px, py, pz, f, col] of D) { const d = Math.hypot(c.x[i] - px, c.y[i] - py, c.z[i] - pz) / diag; o = add3(o, mul(col, bump(d - f * 0.9, w) * (1 - f) ** 1.5 * smoothstep(0, 0.08, f))); }
        return o; }); },
    "Spiral": (c) => { const tw = +c.p("twist", 1); return each(c, i => c.pal((c.ring[i] ? c.a[i] : c.X[i]) + (c.cy[i] * 1.5 + c.cz[i] * 0.8) * tw - c.t * 0.25)); },
    "Vortex": (c) => { const arms = +c.p("arms", 2); return each(c, i => {
      const sign = c.fi[i] % 2 === 0 ? 1 : -1, a = c.ring[i] ? c.a[i] : c.X[i], v = (0.5 + 0.5 * Math.cos(TAU * (a * arms - c.t * 0.6 * sign))) ** 2;
      return mul(c.pal(a + c.fi[i] * 0.2 + c.t * 0.05), 0.06 + 0.94 * v); }); },
    "Orbit": (c) => { const kn = Math.trunc(c.p("dots", 3)), size = +c.p("size", 0.1); return each(c, i => {
      const a = c.ring[i] ? c.a[i] : c.X[i], fi = c.fi[i]; let o = [0, 0, 0];
      for (let j = 0; j < kn; j++) { const ang = frac(c.t * (0.25 + 0.15 * h1(fi * 7 + j)) + h1(fi * 3 + j * 11)); o = add3(o, mul(c.pal(j / kn + fi * 0.1), bump(cdist(a, ang), size))); }
      return o; }); },
    "Pendulum Wave": (c) => { const cnt = +c.p("count", 12); return each(c, i => {
      const k = c.u[i] * cnt, disp = Math.sin(TAU * (20 + k) / 30 * c.t * 0.5), v = (0.5 + 0.5 * disp) ** 3;
      return mul(c.pal(c.u[i] * 0.8 + 0.1 * disp), 0.05 + 0.95 * v); }); },
    "Bouncing Balls": (c) => { const kn = Math.trunc(c.p("balls", 3)), size = +c.p("size", 0.08) * c.blur, B = [];
      for (let k = 0; k < kn; k++) { const per = 2.2 + 0.5 * k, f = frac(c.t / per + h1(k)); B.push([4 * f * (1 - f) * 0.86 + 0.08, c.pal(k / kn)]); }
      return each(c, i => { let o = [0, 0, 0]; for (const [hgt, col] of B) o = add3(o, mul(col, bump(c.u[i] - hgt, size))); return o; }); },
    "Chase": (c) => { const dots = +c.p("dots", 4), size = +c.p("size", 0.25); return each(c, i => {
      const v = (0.5 + 0.5 * Math.cos(TAU * (c.u[i] * dots - c.t * 0.6))) ** (1 + (1 - size) * 8); return mul(c.pal(c.u[i] * 0.5 + c.t * 0.05), 0.04 + 0.96 * v); }); },
    "Wave Interference": (c) => { const k = 10 / c.size, cy = (c.lo[1] + c.hi[1]) / 2; return each(c, i => {
      const d1 = Math.hypot(c.x[i] - c.lo[0], c.y[i] - cy, c.z[i] - 0.5), d2 = Math.hypot(c.x[i] - c.hi[0], c.y[i] - cy, c.z[i] - 0.5);
      const b = (Math.sin(d1 * k - c.t * 2) + Math.sin(d2 * k - c.t * 2.26)) / 4 + 0.5; return mul(c.pal(b * 0.7 + c.t * 0.02), 0.15 + 0.85 * b * b); }); },
    "Heartbeat": (c) => { const per = 60 / +c.p("bpm", 70), col = c.colour("color", "#ff2030"); return each(c, i => {
      const tau = frac(c.t / per - c.r[i] * 0.15) * per, env = clamp(bump(tau - 0.1, 0.06) + 0.6 * bump(tau - 0.32, 0.06), 0, 1); return mul(col, 0.06 + 0.94 * env); }); },
    // Nature & Elements
    "Fire": (c) => { const s = 1 / c.size, H = Math.max(0.2, +c.p("height", 0.7)); return each(c, i => {
      const n = fbm(c.x[i] * 3 * s, c.Y[i] * 2.5 * s - c.t * 1.2, c.z[i] * 2 * s + c.t * 0.2, 3); return c.palc(clamp((1 - c.Y[i] / H) * 0.9 + (n - 0.5) * 0.9, 0, 1)); }); },
    "Candle": (c) => { const fl = +c.p("flicker", 0.4), col = c.colour("color", "#ff9330"); return each(c, i => {
      const n = fbm(c.t * 1.8 * (0.3 + fl), c.fi[i] * 1.3 + 0.5 * Math.cos(TAU * c.a[i]), 0.5 + c.Y[i] * 0.8 + 0.5 * Math.sin(TAU * c.a[i]), 2); return mul(col, clamp(0.8 + (n - 0.5) * 0.7 * fl, 0, 1)); }); },
    "Embers": (c) => each(c, i => {
      const g = smoothstep(0.35, 0.9, vnoise(c.x[i] * 5, c.y[i] * 5 + c.t * 0.05, c.z[i] * 5 + c.t * 0.12)), b = vnoise(c.x[i] * 3 + 9, c.y[i] * 3, c.t * 0.25);
      return c.palc(clamp((0.08 + c.p("glow", 0.6) * g * (0.4 + 0.6 * b)) * 1.4, 0, 1)); }),
    "Starfield": (c) => { const dens = +c.p("density", 0.5), bg = mul(c.pal(0.6), 0.03); return each(c, i => {
      const I = Math.floor(c.x[i] * 997 + 0.5), J = Math.floor(c.y[i] * 991 + 0.5), K = Math.floor(c.z[i] * 983 + 0.5) + c.fi[i] * 7;
      const on = h3(I, J, K) < dens ? 1 : 0, per = 3 + 3 * h3(I + 1, J, K), b = (0.5 - 0.5 * Math.cos(TAU * (c.t / per + h3(I, J + 1, K)))) ** 3;
      return add3(bg, mul(c.pal(h3(I, J, K + 1)), b * on)); }); },
    "Fireflies": (c) => { const kn = Math.trunc(c.p("count", 8)), F = [];
      if (!c.n) return [];
      for (let k = 0; k < kn; k++) { const cyc = c.t * 0.25 * (0.6 + 0.8 * h1(k + 2)) + h1(k + 3), slot = Math.floor(cyc), pf = Math.min(c.nf - 1, Math.trunc(h3(slot, k, 7) * c.nf));
        const on = []; for (let i = 0; i < c.n; i++) if (c.fi[i] === pf) on.push(i);
        const j = on.length ? on[Math.min(on.length - 1, Math.trunc(h3(slot, k, 8) * on.length))] : 0;
        F.push([c.x[j] + 0.06 * Math.sin(c.t * 0.7 + k), c.y[j] + 0.05 * Math.sin(c.t * 0.53 + 2 * k), c.z[j], (0.5 - 0.5 * Math.cos(TAU * (cyc - slot))) ** 2, c.pal(h1(k + 4))]); }
      return each(c, i => { let o = [0, 0, 0]; for (const [px, py, pz, g, col] of F) o = add3(o, mul(col, bump(Math.sqrt((c.x[i] - px) ** 2 + (c.y[i] - py) ** 2 + (c.z[i] - pz) ** 2), 0.12) * g)); return o; }); },
    "Rain": (c) => { const tail = +c.p("tail", 0.2), dens = +c.p("density", 0.5); return each(c, i => {
      const [cid, head, trail, slot] = falling(c, i, 0.7, tail, 0.06); return mul(c.pal(0.5 + 0.2 * h1(cid)), Math.max(head, trail) * (h3(cid, slot, 9) < dens ? 1 : 0)); }); },
    "Snowfall": (c) => { const dens = +c.p("density", 0.5), bg = mul(c.pal(0.1), 0.04), w = c.pal(0); return each(c, i => {
      const cid = column(c, i), f = frac(c.t * 0.08 * (0.6 + 0.6 * h1(cid)) + h1(cid + 5)), drop = 1.15 - f * 1.3, sway = 0.03 * Math.sin(c.t * 0.8 + cid);
      return add3(bg, mul(w, bump(c.Y[i] - drop + sway, 0.05) * (h1(cid + 9) < dens ? 1 : 0))); }); },
    "Lightning Storm": (c) => { const rate = +c.p("rate", 0.3), q = c.t * rate * 0.8, slot = Math.floor(q), f = q - slot;
      const flash = h1(slot) < 0.6, env = flash ? Math.exp(-(((f - 0.3) / 0.02) ** 2)) + 0.6 * Math.exp(-(((f - 0.36) / 0.015) ** 2)) : 0, wx = h1(slot + 1);
      const fc = mul(c.pal(0), 0.6).map(v => v + 0.4); return each(c, i => {
        const n = fbm(c.x[i] * 1.5, c.y[i] * 1.5, c.t * 0.1); let o = mul([0.05, 0.07, 0.16], 0.3 + 0.7 * n);
        if (flash) o = add3(o, mul(fc, env * bump(c.X[i] - wx, 0.5))); return o; }); },
    "Forest Canopy": (c) => { const sway = +c.p("wind", 0.5) * 0.3 * Math.sin(c.t * 0.7); return each(c, i => {
      const base = c.pal(0.2 + 0.3 * fbm(c.x[i] * 2, c.y[i] * 2, c.t * 0.05)), spot = smoothstep(0.62, 0.85, vnoise(c.x[i] * 6 + sway * 2, c.y[i] * 6 + c.t * 0.1, c.z[i] * 6));
      return add3(add3(mul(base, 0.35), [spot * 0.8, 0.95 * spot * 0.8, 0.6 * spot * 0.8]), mul(base, spot * 0.3)); }); },
    "Sunrise / Sunset": (c) => { const hz = byHour(SKY, c.hour, 1), sk = byHour(SKY, c.hour, 2); return each(c, i => mix3(hz, sk, smoothstep(0, 1, c.Y[i]))); },
    "Galaxy Spin": (c) => { const arms = +c.p("arms", 2), tw = +c.p("twist", 1.2), half = Math.max(1e-6, Math.max(c.hi[0] - c.lo[0], c.hi[1] - c.lo[1]) / 2);
      const mx = (c.lo[0] + c.hi[0]) / 2, my = (c.lo[1] + c.hi[1]) / 2; return each(c, i => {
      const dx = (c.x[i] - mx) / half, dy = (c.y[i] - my) / half, ang = Math.atan2(dy, dx) / TAU, rad = Math.sqrt(dx * dx + dy * dy + (c.z[i] * 0.3) ** 2);
      const arm = (0.5 + 0.5 * Math.cos(TAU * (ang * arms + rad * tw * 2 - c.t * 0.08))) ** 3, core = bump(rad, 0.15) * 0.6;
      const o = mul(c.pal(rad * 0.8 + c.t * 0.01), 0.06 + 0.9 * arm * (1 - 0.3 * Math.min(rad, 1))); return [o[0] + core, o[1] + core, o[2] + core]; }); },
    "Meteor Shower": (c) => { const kn = Math.trunc(c.p("count", 4)), tail = +c.p("tail", 0.3), dx = 0.514, dy = -0.857, span = [0, 1, 2].map(i => c.hi[i] - c.lo[i]), Ms = [], col = c.pal(0.8);
      for (let k = 0; k < kn; k++) { const q = c.t * 0.26 * (0.7 + 0.6 * h1(k)) + h1(k + 1), slot = Math.floor(q), f = q - slot;
        const sx = c.lo[0] + span[0] * h3(slot, k, 1) - 0.6, sy = c.hi[1] + 0.3; Ms.push([sx + dx * f * 3.0, sy + dy * f * 3.0, smoothstep(0, 0.1, f) * smoothstep(1, 0.8, f)]); }
      return each(c, i => { let o = [0, 0, 0];
        for (const [hx, hy, env] of Ms) { const s = (c.x[i] - hx) * dx + (c.y[i] - hy) * dy, q2 = -(c.x[i] - hx) * dy + (c.y[i] - hy) * dx;
          const hw = 0.08 * c.blur, v = bump(q2, 0.07) * (bump(s, hw) + Math.exp(Math.min(s, 0) / Math.max(0.02, tail)) * smoothstep(hw, -hw, s) * 0.8); o = add3(o, mul(col, v * env)); }
        return o; }); },
    "Bioluminescence": (c) => { const dens = +c.p("density", 0.5); return each(c, i => {
      const n = vnoise(c.x[i] * 4, c.y[i] * 4, c.z[i] * 4 + c.t * 0.15), g = (0.5 + 0.5 * Math.sin(c.t * 0.8 + TAU * vnoise(c.x[i] * 3 + 4, c.y[i] * 3, c.z[i] * 3))) ** 2;
      return add3([0, 0.04, 0.09], mul(c.pal(n + 0.3), smoothstep(1 - dens * 0.6, 1, n) * g)); }); },
    // Energy & Sci-Fi
    "Neon Pulse": (c) => { const bpm = +c.p("bpm", 120); return each(c, i => {
      const beat = c.t * bpm / 60 - c.r[i] * 0.3, k = Math.floor(beat), ph = beat - k, env = (0.5 + 0.5 * Math.cos(TAU * ph)) ** 2;
      return mul(mix3(c.pal(k * 0.17), c.pal((k + 1) * 0.17), smoothstep(0.4, 0.6, ph)), 0.22 + 0.78 * env); }); },
    "Cyber Grid": (c) => { const s = 4 / c.size, head = frac(c.t * 0.3), A = c.pal(0.35), B = c.pal(0.05), C = c.pal(0.7); return each(c, i => {
      const line = Math.max(...[c.x[i], c.y[i], c.z[i]].map(q => bump(Math.abs(frac(q * s + 0.5) - 0.5), 0.08))), scan = bump(cdist(c.u[i], head), 0.06);
      return add3(add3(mul(A, line * 0.35), mul(B, scan)), mul(C, line * scan)); }); },
    "Data Stream": (c) => { const tail = +c.p("tail", 0.35), dens = +c.p("density", 0.5), col = c.pal(0.3); return each(c, i => {
      const [cid, head, trail, slot] = falling(c, i, 0.9, tail, 0.09), on = h3(cid, slot, 9) < dens ? 1 : 0, w = head * on * 0.85;
      const o = mul(col, trail * on); return [o[0] + w, o[1] + w, o[2] + w]; }); },
    "Reactor Core": (c) => { const cs = 0.15 + +c.p("core", 0.4) * 0.4, pulse = 0.7 + 0.3 * Math.sin(c.t * 2), ph = frac(c.t * 0.4), A = c.pal(0.6), Z = mul(c.pal(0.9), 0.05);
      return each(c, i => add3(add3(mul(A, bump(c.r[i], cs) * pulse), mul(c.pal(0.2 + c.r[i] * 0.3), bump(c.r[i] - ph, 0.08) * (1 - 0.6 * ph) * smoothstep(0, 0.08, ph) * smoothstep(1, 0.85, ph))), Z)); },
    "Hyperspace": (c) => { const dens = +c.p("density", 0.5); return each(c, i => {
      const dx = c.x[i], dy = c.y[i] - 0.55, lane = Math.floor((Math.atan2(dy, dx) / TAU + 0.5) * 48), rad = Math.hypot(dx, dy);
      const f = frac(c.t * 0.6 * (0.6 + 0.8 * h1(lane)) + h1(lane + 3)), head = f * 1.6 - 0.1;
      const hw = 0.08 * c.blur, v = (bump(rad - head, hw) + Math.exp(-Math.max(head - rad, 0) / 0.2) * smoothstep(hw, -hw, rad - head) * 0.5) * smoothstep(0, 0.15, f);
      return mul(c.pal(0.2 + 0.3 * h1(lane)), v * (h1(lane + 5) < dens ? 1 : 0)); }); },
    "Holo Shimmer": (c) => { const s = 2 / c.size; return each(c, i => {
      const n = fbm(c.x[i] * s + c.t * 0.1, c.y[i] * s, c.z[i] * s - c.t * 0.07, 2), w = n * 2 + (c.x[i] + c.z[i]) * 0.5 + c.t * 0.05;
      return mul(mul(c.pal(w), 0.7).map(v => v + 0.3), 0.7 + 0.3 * Math.sin(c.t * 0.9 + n * 6)); }); },
    "Synthwave": (c) => { const hz = +c.p("horizon", 0.4), sun = c.pal(0.55), G = c.pal(0.75), Z = mul(c.pal(0), 0.15); return each(c, i => {
      const Y = c.Y[i], g = frac((hz - Y) * 8 + c.t * 0.5), lines = bump(Math.min(g, 1 - g), 0.08);
      const base = Y >= hz ? mul(c.pal(0.1 + (Y - hz) * 0.8), 0.55 + 0.45 * (1 - Y)) : add3(mul(G, lines * 0.8), Z);
      return add3(base, mul(sun, bump(Y - hz, 0.08))); }); },
    "Energy Shield": (c) => { const w = +c.p("width", 0.12), A = c.pal(0.3), P = (c.inputs.pulses || []).slice(-5); return each(c, i => {
      let o = mul(A, 0.07 + 0.05 * vnoise(c.x[i] * 6, c.y[i] * 6, c.t * 0.3));
      for (const age of P) { const rad = age * 0.8; o = add3(o, mul(c.pal(0.6 + rad * 0.2), bump(c.r[i] - rad, w) * Math.exp(-age * 0.8) * smoothstep(0, 0.08, age))); }
      return o; }); },
    "Glitch": (c) => { const amt = +c.p("amount", 0.4), slot = Math.floor(c.t * 6), on = h1(slot) < amt * 0.6, a0 = h1(slot + 1), a1 = a0 + 0.2 + 0.2 * h1(slot + 4);
      const sw = c.pal(h1(slot + 2)), white = h1(slot + 3) < amt * 0.1; return each(c, i => {
        if (white) return [1, 1, 1];
        if (on && c.u[i] > a0 && c.u[i] < a1) return sw;
        return c.pal(c.u[i] * 0.5 + c.t * 0.02); }); },
    // Reactive
    "Audio Spectrum": (c) => { const A = audio(c), sens = +c.p("sens", 1); return each(c, i => {
      const lvl = clamp(interp(A.bands, c.u[i] * (A.bands.length - 1)) * sens, 0, 1), v = 0.1 + 0.9 * smoothstep(0, 0.15, lvl - c.Y[i] * 0.9 + 0.05);
      return mul(c.pal(c.u[i] * 0.8 + lvl * 0.2), v * (0.3 + 0.7 * lvl)); }); },
    "Audio Pulse": (c) => { const A = audio(c), v = 0.12 + 0.88 * Math.min(1, A.level * +c.p("sens", 1)); return each(c, i => mul(c.pal(c.t * 0.03 + c.r[i] * 0.3), v)); },
    "Audio Wave": (c) => { const A = audio(c), sens = +c.p("sens", 1); return each(c, i => mul(c.pal(c.r[i] * 0.6 - c.t * 0.05), 0.08 + 0.92 * clamp(interp(A.hist, c.r[i] * 40) * sens, 0, 1))); },
    "Bass Glow": (c) => { const A = audio(c), v = Math.min(1, A.bass * +c.p("sens", 1)) ** 1.5, col = mul(c.colour("color", "#7a2cff"), 0.03 + 0.97 * v); return each(c, () => col); },
    "Temperature Colour": (c) => { const t = (c.inputs.temp || {})[c.p("source", "CPU")], lo = +c.p("low", 40), hi = +c.p("high", 85);
      const k = t == null ? 0 : Math.min(1, Math.max(0, (+t - lo) / Math.max(1, hi - lo))), col = grad(TEMP, k); return each(c, () => col); },
    "Load Meter": (c) => { const load = (c.inputs.load || {})[c.p("source", "CPU")] || 0; return each(c, i => mul(grad(LOAD, c.Y[i]), 0.06 + 0.94 * smoothstep(load + 0.04, load - 0.04, c.Y[i]))); },
    "Health Glow": (c) => { const col = mul(c.inputs.health || [0.1, 0.85, 0.45], 0.75 + 0.25 * Math.sin(c.t * 0.6)); return each(c, () => col); },
    "Screen Ambient": (c) => { const img = c.inputs.screen, sat = +c.p("sat", 1.2);
      if (!img) { const col = mul([0.25, 0.25, 0.3], 0.6 + 0.2 * Math.sin(c.t * 0.5)); return each(c, () => col); }
      const rows = img.length, cols = img[0].length; return each(c, i => {
        const ry = clamp((1 - c.Y[i]) * (rows - 1), 0, rows - 1), rx = clamp(c.X[i] * (cols - 1), 0, cols - 1), y0 = Math.floor(ry), x0 = Math.floor(rx);
        const y1 = Math.min(y0 + 1, rows - 1), x1 = Math.min(x0 + 1, cols - 1), fy = ry - y0, fx = rx - x0;
        const col = mix3(mix3(img[y0][x0], img[y0][x1], fx), mix3(img[y1][x0], img[y1][x1], fx), fy), g = (col[0] + col[1] + col[2]) / 3;
        return col.map(v => clamp(g + (v - g) * sat, 0, 1)); }); },
    "Time of Day": (c) => each(c, i => byHour(DAY, c.hour + c.r[i] * 0.3)),
    // Simple
    "Static Colour": (c) => { const col = c.colour("color", "#00c8ff"); return each(c, () => col); },
    "Static Gradient": (c) => each(c, i => c.pal(c.u[i] * 0.9)),
    "Breathing": (c) => { const k = (0.5 - 0.5 * Math.cos(c.t * 1.2)) ** 1.5, d = +c.p("depth", 0.85), col = mul(c.colour("color", "#00c8ff"), 1 - d + d * k); return each(c, () => col); },
    "Colour Cycle": (c) => { const col = c.pal(c.t * 0.05); return each(c, () => col); },
    "Two-Tone Split": (c) => { const b = +c.p("blend", 0.08), A = c.colour("color", "#00c8ff"), B = c.colour("color2", "#ff00a0"); return each(c, i => mix3(A, B, smoothstep(0.5 - b, 0.5 + b, c.u[i]))); },
    "Dim Night Mode": (c) => { const col = mul(c.colour("color", "#ff9a3c"), +c.p("level", 0.06)); return each(c, () => col); },
    "Custom Paint": (c) => { const col = c.colour("color", "#00c8ff"); return each(c, () => col); },
    "Off": (c) => zeros(c),
  };
  function column(c, i) { return Math.floor(c.x[i] * 6) + 31 * Math.floor(c.z[i] * 6); }
  function falling(c, i, speed, tail, hw) {
    hw *= c.blur;
    const cid = column(c, i), q = c.t * speed * (0.6 + 0.6 * h1(cid)) * 0.5 + h1(cid + 5), slot = Math.floor(q), f = q - slot;
    const top = 1 + 3 * hw, drop = top - f * (top + 0.2 + tail * 4 + 3 * hw), d = c.Y[i] - drop;
    return [cid, bump(d, hw), Math.exp(-Math.max(d, 0) / Math.max(0.02, tail)) * smoothstep(-hw, hw, d) * 0.6, slot];
  }
  function audio(c) {
    const a = c.inputs.audio || {};
    return { bands: a.bands || new Array(16).fill(0), level: a.level || 0, bass: a.bass || 0, hist: a.hist || new Array(64).fill(0) };
  }
  function interp(arr, idx) {
    const n = arr.length; idx = clamp(idx, 0, n - 1);
    const i0 = n > 1 ? Math.min(Math.floor(idx), n - 2) : 0, f = idx - i0;
    return arr[i0] * (1 - f) + arr[Math.min(i0 + 1, n - 1)] * f;
  }
  /* colours 0..1 for every LED: an array of [r, g, b] */
  function render(name, S, t, settings, opts = {}) {
    if (!S.n) return [];
    const fn = FX[name] || FX["Rainbow Wave"];
    const out = fn(ctx(S, t, settings, opts));
    return out.map(c => c.map(v => Number.isFinite(v) ? clamp(v, 0, 1) : 0));
  }
  // ------------------------------------------------------------------ the effect list (fxcat.py)
  const EFFECTS = M.effects, BY_NAME = Object.fromEntries([...M.effects, ...M.extra].map(e => [e.name, e]));
  function resolve(name) {
    if (BY_NAME[name]) return [name, null];
    if (typeof name === "string") {
      const low = Object.keys(BY_NAME).find(k => k.toLowerCase() === name.toLowerCase());
      if (low) return [low, null];
      if (M.migration[name]) return [M.migration[name], name];
    }
    return ["Rainbow Wave", typeof name === "string" && name ? name : null];
  }
  function defaults(name) {
    const e = BY_NAME[name], d = { speed: 1 };
    if (e.palette) d.palette = e.palette;
    if (e.direction) d.direction = e.direction;
    for (const p of e.params) d[p.id] = p.default;
    return d;
  }
  function search(query, { favourites = [], recent = [], category = null } = {}) {
    let pool;
    if (category === "Favourites") pool = favourites.filter(n => EFFECTS.some(e => e.name === n));
    else if (category === "Recently used") pool = recent.filter(n => EFFECTS.some(e => e.name === n));
    else if (M.categories.includes(category)) pool = EFFECTS.filter(e => e.category === category).map(e => e.name);
    else pool = EFFECTS.map(e => e.name);
    const words = (query || "").toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return pool;
    const hay = (n) => { const e = BY_NAME[n]; return `${n} ${e.desc} ${e.moods} ${e.category}${e.music ? " music audio" : ""}${e.screen ? " screen" : ""}${e.flashing ? " flashing" : ""}`.toLowerCase(); };
    const hits = pool.filter(n => words.every(w => hay(n).includes(w)));
    const key = (n) => [!n.toLowerCase().startsWith(words[0]), !n.toLowerCase().includes(words[0])];
    return hits.sort((a, b) => { const ka = key(a), kb = key(b); return (ka[0] - kb[0]) || (ka[1] - kb[1]); });
  }
  /* A small pretend rig for the Hub tiles and demo mode: three front fans, a strip, a keyboard and two speakers. */
  const DEMO_DEVICES = [
    { key: "Demo fan hub", name: "Demo fan hub (Lighting Node)", type: "Ledstrip", zones: [{ name: "Channel 1", leds: 48, per: 16 }] },
    { key: "Demo strip", name: "Demo case strip", type: "Ledstrip", zones: [{ name: "Strip", leds: 20 }] },
    { key: "Demo keyboard", name: "Demo keyboard", type: "Keyboard", zones: [{ name: "Keyboard", leds: 10 }] },
    { key: "Demo speakers", name: "Demo speakers", type: "Speaker", zones: [{ name: "Left", leds: 1 }, { name: "Right", leds: 1 }] },
  ];
  /* Few-LED devices (4 LEDs or fewer) show the average of a small patch round their spot - exactly what the
     engine sends them (fxengine.py FEW_OFFSETS), so a speaker never flickers. */
  const FEW = [[0.07, 0, 0], [-0.07, 0, 0], [0, 0.07, 0], [0, -0.07, 0], [0, 0, 0.07], [0, 0, -0.07]];
  function withSamples(S) {
    if (S._big !== undefined) return S._big;
    const idx = []; S.few.forEach((f, i) => { if (f) idx.push(i); });
    if (!idx.length) return (S._big = null);
    const B = Object.assign({}, S);
    for (const k of ["x", "y", "z", "a", "fi", "ring", "cx", "cy", "cz", "few"]) B[k] = S[k].slice();
    for (const i of idx) for (const o of FEW) {
      B.x.push(S.x[i] + o[0]); B.y.push(S.y[i] + o[1]); B.z.push(S.z[i] + o[2]);
      for (const k of ["a", "fi", "ring", "cx", "cy", "cz", "few"]) B[k].push(S[k][i]);
    }
    B.n = B.x.length;
    const d0 = Math.max(1e-6, ...S.x.map((x, i) => Math.hypot(x - M.cpu[0], S.y[i] - M.cpu[1], S.z[i] - M.cpu[2])));
    B.r = B.x.map((x, i) => Math.hypot(x - M.cpu[0], B.y[i] - M.cpu[1], B.z[i] - M.cpu[2]) / d0);
    return (S._big = { B, idx });
  }
  function renderAvg(name, S, t, settings, opts = {}) {
    const big = withSamples(S);
    if (!big) return render(name, S, t, settings, opts);
    const all = render(name, big.B, t, settings, opts), out = all.slice(0, S.n).map(c => c.slice()), k = FEW.length;
    big.idx.forEach((i, j) => {
      const acc = out[i].slice();
      for (let q = 0; q < k; q++) { const c = all[S.n + j * k + q]; acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2]; }
      out[i] = acc.map(v => v / (k + 1));
    });
    return out;
  }
  /* Effect time that follows speed smoothly (the same rule as the engine: seconds x speed, never jumping). */
  function clock() {
    let phase = 0, last = null, name = null;
    return (st, now = performance.now() / 1000) => {
      const dt = last == null ? 0 : Math.min(0.25, Math.max(0, now - last)); last = now;
      if (st.effect !== name) { name = st.effect; phase = 0; }
      phase += dt * (+st.speed || 1);
      return phase;
    };
  }
  /* Pretend inputs for previews: live temperature and load when RigLab has them, steady pretend music, a ripple
     every few seconds for Energy Shield, and a gentle pretend screen. */
  function previewInputs(t) {
    const sm = (window.App && App.snap && App.snap.summary) || {};
    const beat = Math.exp(-((t * 2) % 1) * 6);
    const bands = Array.from({ length: 16 }, (_, i) => clamp((i < 3 ? beat : 0.25 + 0.2 * Math.sin(t * 1.7 + i)) * (1 - i / 22), 0, 1));
    const hist = Array.from({ length: 64 }, (_, i) => 0.3 + 0.3 * Math.sin((t - i / 30) * 4) + 0.3 * Math.exp(-(((t - i / 30) * 2) % 1) * 6));
    const screen = Array.from({ length: 9 }, (_, r) => Array.from({ length: 16 }, (_, c) => sample(palColours("Synthwave"), c / 16 + r / 30 + t * 0.03)));
    const pulses = [t % 4, (t + 2) % 4];
    return { audio: { bands, level: 0.35 + 0.5 * beat, bass: beat, hist }, temp: { CPU: sm.cpu_temp ?? 55, GPU: sm.gpu_temp ?? 50 },
      load: { CPU: (sm.cpu_load ?? 35) / 100, GPU: (sm.gpu_load ?? 20) / 100 }, health: [0.1, 0.85, 0.45], pulses, screen };
  }
  function nowHour() { const d = new Date(); return d.getHours() + d.getMinutes() / 60 + d.getSeconds() / 3600; }
  /* A small picture of a set of LEDs, laid out like the Lighting diagram (the Effects Hub's tiles - what an effect
     WOULD look like on a typical setup; the real lights are always shown by lightdiagram.js). */
  function project(x, y) { return [x, -y]; }
  function drawRig(cv, S, cols, { glow = true, dot = 1, bg = null } = {}) {
    const [ctx, w, hh] = fitCanvas(cv);
    ctx.clearRect(0, 0, w, hh);
    if (bg) { ctx.fillStyle = bg; ctx.fillRect(0, 0, w, hh); }
    if (!S.n) return;
    const P = [];
    for (const p of S.pieces) for (const [x, y] of ledXyz(p, 1)) P.push(project(x, y));
    const xs = P.map(p => p[0]), ys = P.map(p => p[1]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const pad = 10, k = Math.min((w - pad * 2) / Math.max(0.2, x1 - x0), (hh - pad * 2) / Math.max(0.2, y1 - y0));
    const ox = (w - (x1 - x0) * k) / 2 - x0 * k, oy = (hh - (y1 - y0) * k) / 2 - y0 * k;
    const r = Math.max(1.6, Math.min(5, k * 0.02)) * dot;
    const pts = P.map(([x, y], i) => [x * k + ox, y * k + oy, cols[i].map(v => Math.round(v * 255)), S.few[i] ? r * 1.8 : r]);
    if (glow) {                         // the glow: every light drawn big on a small layer, blurred once (cheap)
      const g = cv._glow ||= document.createElement("canvas"), gw = Math.max(1, Math.round(w / 3)), gh = Math.max(1, Math.round(hh / 3));
      if (g.width !== gw || g.height !== gh) { g.width = gw; g.height = gh; }
      const gc = g.getContext("2d");
      gc.clearRect(0, 0, gw, gh);
      for (const [x, y, [R, G, B], rr] of pts) {
        if (R + G + B < 30) continue;
        gc.fillStyle = `rgb(${R},${G},${B})`; gc.beginPath(); gc.arc(x / 3, y / 3, rr * 1.1, 0, Math.PI * 2); gc.fill();
      }
      ctx.save(); ctx.globalAlpha = 0.7; ctx.filter = `blur(${Math.max(3, r * 1.6)}px)`; ctx.drawImage(g, 0, 0, w, hh); ctx.restore();
    }
    for (const [x, y, [R, G, B], rr] of pts) {
      ctx.fillStyle = `rgb(${Math.max(R, 18)},${Math.max(G, 20)},${Math.max(B, 26)})`;
      ctx.beginPath(); ctx.arc(x, y, rr, 0, Math.PI * 2); ctx.fill();
    }
  }
  /* The 3D PC and Home's 2D picture: LED colours for each part of the model (fans, cooler, graphics card, RAM,
     strip, motherboard), drawn from the same shared space so a wave travels across the model too. */
  const PART_DEVICES = {
    fans: (n) => ({ key: "fans", name: "Lighting Node", type: "Ledstrip", zones: [{ name: "fans", leds: n, per: Math.max(1, Math.round(n / 3)) }] }),
    cooler: (n) => ({ key: "cooler", name: "CPU cooler", type: "Cooler", zones: [{ name: "c", leds: n }] }),
    gpu: (n) => ({ key: "gpu", name: "Graphics card", type: "Gpu", zones: [{ name: "g", leds: n }] }),
    ram: (n) => ({ key: "ram", name: "RAM", type: "Dram", zones: [{ name: "r", leds: n }] }),
    strip: (n) => ({ key: "strip", name: "Strip", type: "Ledstrip", zones: [{ name: "s", leds: n }] }),
    board: (n) => ({ key: "board", name: "Motherboard", type: "Motherboard", zones: [{ name: "b", leds: n }] }),
    keyboard: (n) => ({ key: "keyboard", name: "Keyboard", type: "Keyboard", zones: [{ name: "k", leds: n }] }),
    mouse: (n) => ({ key: "mouse", name: "Mouse", type: "Mouse", zones: [{ name: "m", leds: n }] }),
  };
  const partCache = new Map();
  function partSpace(counts) {
    const key = JSON.stringify(counts);
    if (partCache.has(key)) return partCache.get(key);
    const devs = Object.entries(counts).filter(([p, n]) => PART_DEVICES[p] && n > 0).map(([p, n]) => PART_DEVICES[p](n));
    const S = space(pieces(devs));
    partCache.set(key, S);
    return S;
  }
  function partColours(st, counts, t) {
    const S = partSpace(counts), name = resolve(st.effect)[0];
    const settings = Object.assign({}, defaults(name), st);
    const cols = renderAvg(name, S, t, settings, { hour: nowHour(), inputs: previewInputs(t), c1: st.color, c2: st.color2 });
    const br = st.brightness ?? 1, out = {};
    S.where.forEach(([key], i) => { (out[key] ||= []).push(cols[i].map(v => v * 255 * br)); });
    return out;
  }
  /* what a device that can only show one colour (or a channel nobody has set up) really gets: the average of the
     effect over it (fxengine.frame does the same before sending) */
  function honest(S, cols, devices) {
    const caps = {};
    for (const d of devices || []) caps[d.key] = d.cap || capability(d)[0];
    const groups = new Map();
    S.where.forEach(([key], i) => {
      const g = caps[key] === "whole" ? "d:" + key : S.single[i] ? "p:" + S.fi[i] : null;
      if (g) { if (!groups.has(g)) groups.set(g, []); groups.get(g).push(i); }
    });
    if (!groups.size) return cols;
    const out = cols.map(c => c.slice());
    for (const idx of groups.values()) {
      const m = [0, 1, 2].map(j => idx.reduce((a, i) => a + cols[i][j], 0) / idx.length);
      for (const i of idx) out[i] = m.slice();
    }
    return out;
  }
  /* the device Test (lighting.dot_pattern): one white dot through every LED or zone in order, the rest dim blue */
  function dotPattern(d, t) {
    const zones = (d.zones || []).filter(z => (+z.leds || 0) > 0), total = zones.reduce((a, z) => a + (+z.leds), 0), out = {};
    if (!total) return out;
    const pos = Math.floor(t * (total <= 12 ? 2.5 : 8)) % total;
    let i = 0;
    for (const z of zones) { out[z.name] = Array.from({ length: +z.leds }, (_, k) => i + k === pos ? [255, 255, 255] : [0, 0, 40]); i += +z.leds; }
    return out;
  }
  /* the LED-count wizard's patterns (lighting.test_pattern) */
  const TEST_COLOURS = [[255, 0, 0], [0, 255, 0], [0, 80, 255], [255, 200, 0], [255, 0, 255], [0, 255, 255], [255, 255, 255], [255, 90, 0]];
  function testPattern(spec, n) {
    if (spec.kind === "solid") return Array.from({ length: n }, () => [255, 255, 255]);
    if (spec.kind === "fans") { const per = Math.max(1, +spec.per || 1); return Array.from({ length: n }, (_, i) => TEST_COLOURS[Math.floor(i / per) % TEST_COLOURS.length].slice()); }
    const last = (+spec.count || n) - 1;
    return Array.from({ length: n }, (_, i) => i === last ? [255, 0, 0] : i < last ? [0, 0, 60] : [0, 0, 0]);
  }
  const rateFor = (d) => d.wireless ? M.wireless_rate : (M.rates[role(d)] || 25);
  return { LY, capability, ledXyz, honest, dotPattern, testPattern, rateFor, hash32, h1, h3, vnoise, fbm, sample, palColours, palResolve, PAL_NAMES, hexRgb, role, pieces, centre, space, along, norm, render,
    FX, EFFECTS, BY_NAME, resolve, defaults, search, DEMO_DEVICES, validHex, cleanCustom, smoothstep, renderAvg, withSamples, clock,
    previewInputs, nowHour, project, drawRig, partSpace, partColours };
})();
