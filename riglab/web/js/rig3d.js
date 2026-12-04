/* The 3D lighting preview on Home (3.15, looks added in 3.16). Draws the model described by rigmodel.js with
   three.js (MIT) in one of seven looks (rig3d_looks.js) and always copies the real current lighting on its RGB
   parts, drawn by FxLib (the same engine as the Effects Hub). Desktop or laptop is detected, never chosen.
   Keyboards, speakers and mice aren't drawn: they're listed beside the picture with a live light bar each.

   Everything is built from simple shapes in code - original, low-detail, no brand logos, no imported models.
   Calm and cheap: about 30 frames a second at most, and it stops completely while RigLab is minimised, Home isn't
   on screen, or a game fills the screen. If the PC can't draw 3D well it hands over to the 2D picture. */
"use strict";

const Rig3D = {
  _loading: null,
  /* three.js is ~740 KB, so it (and the looks built on it) only load when the 3D preview is actually shown */
  load() {
    if (window.THREE && typeof RigLooks === "function") return Promise.resolve(true);
    const add = (src) => new Promise((res) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = () => res(true);
      s.onerror = () => res(false);
      document.head.append(s);
    });
    return (this._loading ||= add("js/vendor/three.js").then(ok => ok && add("js/rig3d_looks.js"))
      .then(ok => !!(ok && window.THREE && typeof RigLooks === "function")));
  },
  /* can this PC draw 3D, and is it a real graphics card (not Windows' software fallback)? */
  /* "Show 3D anyway" (Customise panel or the note under the picture): skip the software-graphics, slowness and
     Reduce-animations fallbacks on this PC. A PC with no WebGL at all still gets 2D. */
  forced() { try { return localStorage.getItem("riglab.force3d") === "1"; } catch { return false; } },
  force(on) { try { if (on) localStorage.setItem("riglab.force3d", "1"); else localStorage.removeItem("riglab.force3d"); } catch { /* no storage */ } },
  probe() {
    try {
      const c = document.createElement("canvas");
      const gl = c.getContext("webgl2") || c.getContext("webgl");
      if (!gl) return { webgl: false, softwareGpu: false, renderer: "" };
      const ext = gl.getExtension("WEBGL_debug_renderer_info");
      const name = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
      const lose = gl.getExtension("WEBGL_lose_context");
      if (lose) lose.loseContext();
      const force = Rig3D.forced();
      return { webgl: true, softwareGpu: !force && /swiftshader|llvmpipe|basic render|software|softpipe/i.test(String(name)), renderer: String(name) };
    } catch {
      return { webgl: false, softwareGpu: false, renderer: "" };
    }
  },
};

class RigScene {
  /* opts: { onSlow, look: "neon"|"linework"|..., floor: "theme"|"oak"|... } (Settings → Themes → 3D PC look) */
  constructor(host, model, { onSlow, look, floor } = {}) {
    const T = window.THREE;
    this.T = T;
    Rig3D.kit ||= RigLooks(T);
    this.host = host;
    this.onSlow = onSlow;
    this.light = null;            // the current lighting state
    this.paused = false;
    this.game = false;
    this.frames = [];
    this.extraRows = [];          // keyboard / speakers / mouse light bars beside the picture
    this.renderer = new T.WebGLRenderer({ antialias: true, powerPreference: "low-power" });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.25));
    this.renderer.outputColorSpace = T.SRGBColorSpace;
    this.renderer.toneMapping = T.ACESFilmicToneMapping;    // 3.17.4: softer, filmic light - no harsh highlights
    this.renderer.toneMappingExposure = 1.05;
    host.append(this.renderer.domElement);
    this.camera = new T.PerspectiveCamera(32, 1, 0.05, 50);
    this.cam = { yaw: 0.6, pitch: 0.24, dist: 3, auto: 1, idleAt: 0, drag: null, dir: 1 };
    this.spin = { fans: 6, cooler: 6, gpu: 6 };   // radians a second each fan group turns now (eases to the real speed)
    this.spinWant = { fans: 6, cooler: 6, gpu: 6 };
    this.live = null;                              // {part: [[r,g,b], ...]} - what the real lights show right now
    this.build(model, look, floor);
    this.bindInput();
    this.resize();
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(host);
    this.io = new IntersectionObserver((e) => { this.onScreen = e[0] && e[0].isIntersecting; this.kick(); });
    this.io.observe(host);
    this.onVis = () => this.kick();
    document.addEventListener("visibilitychange", this.onVis);
    this.t0 = performance.now();
    this.last = 0;
    this.kick();
  }

  css(name, fallback) {
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    try { return new this.T.Color(v || fallback); } catch { return new this.T.Color(fallback); }
  }

  // ------------------------------------------------------------------ build the model in the chosen look
  build(m, look, floor) {
    const T = this.T, K = Rig3D.kit;
    const style = K.STYLES.find(s => s.id === look) || K.STYLES.find(s => s.id === "neon");
    this.style = style;
    this.model = m;
    const sc = new T.Scene();
    // 3.17.2: every look stands in the same white studio with a light shining down (rig3d_looks.js addStudio);
    // only the PC itself changes between looks
    if (style.lights) style.lights(sc);
    if (style.env) {                                  // reflections come from a tiny made-up room, worked out once
      const pm = new T.PMREMGenerator(this.renderer), es = new T.Scene();
      es.add(new T.Mesh(new T.SphereGeometry(5, 12, 6), new T.MeshBasicMaterial({ side: T.BackSide, color: 0x1a2130 })));
      [[0, 4, 0, 0xffffff, 4], [4, 1, 2, 0x8fd8ff, 2], [-4, 1, -2, 0xff9ad5, 1.5]].forEach(([x, y, z, c, sz]) => {
        const p = new T.Mesh(new T.PlaneGeometry(sz, sz), new T.MeshBasicMaterial({ color: c, side: T.DoubleSide }));
        p.position.set(x, y, z); p.lookAt(0, 0, 0); es.add(p);
      });
      sc.environment = pm.fromScene(es, 0.04).texture;
      pm.dispose();
    }
    const pc = K.buildPc(sc, m, style);
    this.leds = pc.leds;                               // part -> [{mesh, r: [first, count], line, lr}] in LED order
    this.spinners = pc.spinners;
    this.target = pc.target;
    const studio = K.addStudio(sc, style, floor);
    // a shiny desk shows the PC reflected in it: the same PC turned upside down under the see-through desk top.
    // It shares the real PC's shapes, so its lights change with the real ones; its fans are added to the spinners.
    this.mirrorSpin = [];
    this.hasMirror = studio.reflect > 0 && !!pc.world;
    if (this.hasMirror) {
      const mirror = pc.world.clone();
      mirror.scale.set(pc.world.scale.x, -pc.world.scale.y, pc.world.scale.z);
      mirror.position.y = -pc.world.position.y;
      sc.add(mirror);
      mirror.traverse(o => { if (o.userData && o.userData.part && o.isGroup) this.mirrorSpin.push(o); });
    }
    sc.updateMatrixWorld(true);
    this.addGlow(sc);
    this.scene = sc;
    this.baseDist = pc.dist;
    this.homeDist = this.cam.dist = pc.dist;
    this.laptop = m.form === "laptop";
    // laptops swing round the front; towers round the front and glass side
    this.swing = this.laptop ? { mid: 0, lim: 0.95 } : { mid: 0.6, lim: 0.45 };
    this.cam.yaw = this.swing.mid;
  }

  /* 3.17.4: every light gets a soft glow around it (and its reflection in the desk), and each lit part throws
     its colour onto the desk and the case with a small coloured light - that's the "reflections off the RGB". */
  addGlow(sc) {
    const T = this.T, K = Rig3D.kit;
    this.glows = [];
    const centre = (e) => {
      const p = e.mesh.geometry.attributes.position, v = new T.Vector3(), c = new T.Vector3(), box = new T.Box3();
      for (let i = e.r[0]; i < e.r[0] + e.r[1]; i++) { v.fromBufferAttribute(p, i).applyMatrix4(e.mesh.matrixWorld); c.add(v); box.expandByPoint(v); }
      c.divideScalar(Math.max(1, e.r[1]));
      return { c, size: box.getSize(new T.Vector3()).length() };
    };
    const all = [];
    for (const [part, list] of Object.entries(this.leds)) list.forEach((e, i) => all.push({ part, i, e }));
    const step = Math.max(1, Math.ceil(all.length / 36));          // at most ~36 glows, so it stays light on the graphics card
    for (let k = 0; k < all.length; k += step) {
      const { part, i, e } = all[k], { c, size } = centre(e);
      const mk = (y, op) => {
        const sp = new T.Sprite(new T.SpriteMaterial({ map: K.SOFT, color: 0x000000, transparent: true, blending: T.AdditiveBlending, depthWrite: false, opacity: op, fog: false }));
        sp.position.set(c.x, y, c.z); sp.scale.setScalar(Math.min(.26, Math.max(.07, size * 1.35))); sp.renderOrder = 4; sc.add(sp);
        return sp;
      };
      this.glows.push({ part, i, sprites: [mk(c.y, .5), ...(this.hasMirror ? [mk(-c.y, .22)] : [])] });
    }
    // one coloured light per lit part group (fans, graphics card, cooler, strip/RAM), placed at its middle
    this.rgbLights = [];
    const groups = { fans: ["fans"], gpu: ["gpu"], cooler: ["cooler"], inside: ["strip", "ram", "board"] };
    for (const [g, parts] of Object.entries(groups)) {
      const es = parts.flatMap(p => (this.leds[p] || []).map(e => centre(e).c));
      if (!es.length) continue;
      const mid = es.reduce((a, v) => a.add(v), new T.Vector3()).divideScalar(es.length);
      const L = new T.PointLight(0x000000, 0, 1.4, 2);
      L.position.copy(mid); sc.add(L);
      this.rgbLights.push({ parts, light: L });
    }
  }

  // ------------------------------------------------------------------ lighting: copies the real lights, always
  setLighting(L) { this.light = L; }
  setLive(parts) { this.live = parts ? { parts, at: performance.now() } : null; }
  setFans(speeds) {                                  // real fan speeds (RPM) -> how fast each group turns
    for (const k of Object.keys(this.spinWant)) this.spinWant[k] = RigModel.spinRate(speeds[k]);
    this.kick();
  }
  paint(t) {
    const T = this.T, st0 = this.style, L = this.light, st = (L && L.state) || {}, parts = this.model.parts || {};
    const on = L && L.status === "running" && st.effect && st.effect !== "Off";
    const live = this.live && performance.now() - this.live.at < 1500 ? this.live.parts : null;
    // no live colours (lighting starting, preview mode): draw the effect from the same shared space as the engine
    let sim = null;
    if (on && !live && typeof FxLib !== "undefined") {
      this.fxClock ||= FxLib.clock();
      const counts = Object.fromEntries(Object.entries(this.leds).map(([p, l]) => [p, l.length]));
      try { sim = FxLib.partColours(st, counts, this.fxClock(st)); } catch { sim = null; }
    }
    const frame = (part, n) => {
      if (live && live[part] && live[part].length) return RigModel.spread(live[part], n);   // the real colours, right now
      return sim && sim[part] ? RigModel.spread(sim[part], n) : null;
    };
    const idle = new T.Color(st0.edges ? st0.edges.idle : 0x2a2f3a), sum = [0, 0, 0], col = new T.Color();
    let n = 0;
    const dirty = new Set();
    // 3.17.4: colours glide to their next value instead of jumping (smoother flow, even between live updates)
    const now = performance.now(), dt = Math.min(.2, (now - (this.lastPaint || now)) / 1000);
    this.lastPaint = now;
    const glide = 1 - Math.exp(-dt * 14);
    this.smooth ||= {};
    this.partCols = {};
    for (const [part, list] of Object.entries(this.leds)) {
      const lit = parts[part] || (part === "cooler" && parts.fans && this.model.cooler.type === "aio");
      const want = lit ? frame(part, list.length) : null;
      let cols = null;
      if (want && want.length) {
        const prev = this.smooth[part];
        cols = want.map((w, i) => {
          const p = prev && prev[i];
          return p ? [p[0] + (w[0] - p[0]) * glide, p[1] + (w[1] - p[1]) * glide, p[2] + (w[2] - p[2]) * glide] : w.slice(0, 3);
        });
        this.smooth[part] = cols;
      } else this.smooth[part] = null;
      this.partCols[part] = cols;
      list.forEach((e, i) => {
        const c = cols ? cols[i] || cols[cols.length - 1] : null;
        if (c) { col.setRGB(c[0] / 255, c[1] / 255, c[2] / 255); col.copy(st0.tint(col)); sum[0] += c[0]; sum[1] += c[1]; sum[2] += c[2]; n++; }
        else col.copy(idle).multiplyScalar(st0.edges ? 1 : 0.6);
        const ca = e.mesh.geometry.attributes.color, [o, k] = e.r;
        for (let v = o; v < o + k; v++) ca.setXYZ(v, col.r, col.g, col.b);
        dirty.add(ca);
        if (e.line && e.lr) {
          const la = e.line.geometry.attributes.color;
          for (let v = e.lr[0]; v < e.lr[0] + e.lr[1]; v++) la.setXYZ(v, col.r, col.g, col.b);
          dirty.add(la);
        }
      });
    }
    dirty.forEach(a => { a.needsUpdate = true; });
    // glows and the coloured light thrown onto the desk follow the same colours
    for (const g of this.glows || []) {
      const cols = this.partCols[g.part], c = cols ? cols[g.i] || cols[cols.length - 1] : null;
      for (const sp of g.sprites) { if (c) sp.material.color.setRGB(c[0] / 255, c[1] / 255, c[2] / 255); else sp.material.color.setRGB(0, 0, 0); }
    }
    for (const r of this.rgbLights || []) {
      const cs = r.parts.flatMap(p => this.partCols[p] || []);
      if (!cs.length) { r.light.intensity = 0; continue; }
      const a = cs.reduce((s, c) => [s[0] + c[0], s[1] + c[1], s[2] + c[2]], [0, 0, 0]).map(v => v / cs.length / 255);
      r.light.color.setRGB(a[0], a[1], a[2]);
      r.light.intensity = .45 * Math.max(a[0], a[1], a[2]);
    }
    this.colours = n ? sum.map(v => v / n) : [];
    // keyboard, speakers and mouse: one smooth bar each, same effect, same moment
    for (const row of this.extraRows) {
      const cols = frame(row.part, row.leds);
      row.bar.style.background = cols && cols.length
        ? (cols.length > 1 ? `linear-gradient(90deg,${cols.map(c => `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`).join(",")})` : `rgb(${cols[0].join(",")})`)
        : "";
      row.bar.classList.toggle("off", !cols);
    }
  }

  // ------------------------------------------------------------------ camera: gentle swing, drag to rotate, scroll to zoom
  bindInput() {
    const el = this.renderer.domElement;
    el.style.touchAction = "none";
    el.addEventListener("pointerdown", (e) => {
      this.cam.drag = { x: e.clientX, y: e.clientY, moved: 0 };
      el.setPointerCapture(e.pointerId);
    });
    el.addEventListener("pointermove", (e) => {
      const d = this.cam.drag;
      if (!d) return;
      const dx = e.clientX - d.x, dy = e.clientY - d.y;
      d.moved += Math.abs(dx) + Math.abs(dy);
      d.x = e.clientX; d.y = e.clientY;
      this.cam.yaw -= dx * 0.008;
      this.cam.pitch = Math.max(0.04, Math.min(1.25, this.cam.pitch + dy * 0.006));
      this.cam.idleAt = performance.now();
      this.cam.auto = 0;
      this.kick();
    });
    el.addEventListener("pointerup", () => {
      const d = this.cam.drag;
      this.cam.drag = null;
      if (d && d.moved < 6 && this.onClick) this.onClick();       // a click (not a drag) opens Lighting
    });
    el.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.cam.dist = Math.max(this.homeDist * 0.55, Math.min(this.homeDist * 1.6, this.cam.dist * Math.exp(e.deltaY * 0.001)));
      this.cam.idleAt = performance.now();
      this.cam.auto = 0;
      this.kick();
    }, { passive: false });
  }
  updateCamera(dt, now) {
    const c = this.cam, still = reduceMotion(), w = this.swing;
    if (!c.drag && now - c.idleAt > 3000) {                        // after 3 s alone it eases back to the slow swing
      c.auto = Math.min(1, c.auto + dt * 0.5);
      c.pitch += (0.24 - c.pitch) * Math.min(1, dt * 1.5);
      c.dist += (this.homeDist - c.dist) * Math.min(1, dt * 1.5);
      if (Math.abs(c.yaw - w.mid) > w.lim) c.yaw += (w.mid - c.yaw) * Math.min(1, dt);   // come back round to the front
    }
    if (!still) {                                                  // swing side to side, always seen from the front
      c.yaw += dt * 0.1 * c.auto * c.dir;
      if (c.yaw > w.mid + w.lim) c.dir = -1;
      if (c.yaw < w.mid - w.lim) c.dir = 1;
    }
    const p = this.target;
    this.camera.position.set(p.x + Math.sin(c.yaw) * Math.cos(c.pitch) * c.dist, p.y + Math.sin(c.pitch) * c.dist,
      p.z + Math.cos(c.yaw) * Math.cos(c.pitch) * c.dist);
    this.camera.lookAt(p);
  }

  // ------------------------------------------------------------------ the frame loop (≈30 fps, stops when not needed)
  shouldRun() {
    return !this.dead && !document.hidden && this.onScreen !== false && !this.game && this.host.isConnected;
  }
  kick() {
    if (this.raf || !this.shouldRun()) return;
    this.raf = requestAnimationFrame((n) => this.tick(n));
  }
  tick(now) {
    this.raf = 0;
    if (!this.shouldRun()) { this.paused = true; return; }        // nothing scheduled until something changes
    this.paused = false;
    this.raf = requestAnimationFrame((n) => this.tick(n));
    if (now - this.last < 15) return;                              // up to ~60 fps for a smooth flow (2D if the PC can't keep up)
    const dt = Math.min(0.1, (now - (this.last || now)) / 1000);
    this.last = now;
    const t0 = performance.now();
    const t = (now - this.t0) / 1000;
    this.updateCamera(dt, now);
    if (!reduceMotion()) {
      for (const k of Object.keys(this.spin)) this.spin[k] += (this.spinWant[k] - this.spin[k]) * Math.min(1, dt * 2);
      for (const s of this.spinners) s.rotation.z += dt * (this.spin[s.userData.part] ?? this.spin.fans);
      for (const s of this.mirrorSpin || []) s.rotation.z += dt * (this.spin[s.userData.part] ?? this.spin.fans);
    }
    this.paint(reduceMotion() ? 0 : t);
    this.renderer.render(this.scene, this.camera);
    const cost = performance.now() - t0;
    this.frames.push(cost);
    this.drawn = (this.drawn || 0) + 1;
    this.runTime = (this.runTime || 0) + dt;
    // too slow on this PC? After 4 s of drawing, under 12 pictures a second (or very long frames) -> the 2D picture
    if (!this.slowChecked && this.runTime > 4) {
      this.slowChecked = true;
      const fps = this.drawn / this.runTime, avg = this.frames.reduce((a, b) => a + b, 0) / this.frames.length;
      this.measured = { fps, avgMs: avg };
      if ((fps < 12 || avg > 22) && this.onSlow) this.onSlow(fps);
    }
    if (this.frames.length > 300) this.frames = this.frames.slice(-120);
  }
  resize() {
    const w = Math.max(10, this.host.clientWidth), h = Math.max(10, this.host.clientHeight);
    this.renderer.setSize(w, h, false);
    this.renderer.domElement.style.width = "100%";
    this.renderer.domElement.style.height = "100%";
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    // a narrow or square panel needs the camera a bit further back so the whole PC fits
    const was = this.homeDist;
    this.homeDist = this.baseDist * Math.max(1, 1.45 / Math.max(0.3, w / h));
    if (!this.cam.drag) this.cam.dist *= this.homeDist / was;
    this.kick();
  }
  stats() {
    const f = this.frames.slice(-60), i = this.renderer.info.render;
    return { drawn: this.drawn || 0, fps: this.runTime ? (this.drawn || 0) / this.runTime : 0,
      avgMs: f.length ? f.reduce((a, b) => a + b, 0) / f.length : 0, paused: this.paused, calls: i.calls, triangles: i.triangles };
  }
  destroy() {
    this.dead = true;
    cancelAnimationFrame(this.raf);
    this.ro.disconnect();
    this.io.disconnect();
    document.removeEventListener("visibilitychange", this.onVis);
    this.scene.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      if (o.material) { if (o.material.map && o.material.map !== Rig3D.kit.SOFT) o.material.map.dispose(); o.material.dispose(); }
    });
    if (this.scene.environment) this.scene.environment.dispose();
    this.renderer.dispose();
    try { this.renderer.forceContextLoss(); } catch { /* already gone */ }
    this.renderer.domElement.remove();
  }
}

/* ------------------------------------------------------------------ the Lighting panel's picture
   Chooses 3D, 2D or nothing (Settings → Themes → Lighting preview), builds the model from this PC's hardware,
   keeps it in step with the real lighting, and stops drawing during fullscreen games. */
const LightPreview = {
  inst: null,
  why: "",
  async mount(box, { onClick } = {}) {
    this.unmount();
    const ui = App.info.ui || {};
    const probe = Rig3D.probe();
    const force = Rig3D.forced();
    let choice = HomeLogic.choosePreview(ui.rig_preview, { ...probe, reduceMotion: !force && reduceMotion(), tooSlow: !force && this.tooSlow });
    this.mode = choice.mode;
    this.why = choice.why;
    this.box = box;
    if (choice.mode === "off") { box.replaceChildren(); box.hidden = true; return "off"; }
    box.hidden = false;
    let hw = null;
    try { hw = await App.api.rig_hardware(); } catch { hw = null; }
    // what RigLab detected, plus the parts the user set in Settings → Themes (a laptop is always just a laptop)
    this.model = RigModel.customise(RigModel.build(hw || {}), ui.rig_build);
    if (choice.mode === "3d" && !(await Rig3D.load())) choice = { mode: "2d", why: "The 3D part of RigLab didn't load, so the 2D picture is shown." };
    if (!box.isConnected) return null;
    if (choice.mode === "3d") {
      const stage = h("div.rig3d-stage", { role: "img", "aria-label": "Your PC in 3D, glowing with your lighting. Drag to turn it, scroll to zoom, click to open Lighting." });
      const extras = RigModel.extras(this.model);
      const list = extras.length ? h("div.rig-extras", { "aria-label": "Other lit devices" }, h("div.rig-extras-h", "Also lit"),
        extras.map(x => h("div.rig-extra", h("span.rig-extra-n", { title: x.name }, x.name), h("span.rig-extra-k", x.kind), h("span.rig-extra-bar")))) : null;
      box.replaceChildren(stage);
      // live fan speeds, just under the picture
      this.fanRow = h("div.rig-fans", { "aria-live": "off" });
      const under = h("div.rig-under", this.fanRow, list);
      box.after(under); this.list = under;                       // just under the picture, so it never covers the PC
      try {
        this.inst = new RigScene(stage, this.model, { look: RigModel.lookId(ui.rig_look), floor: RigModel.floorId(ui.rig_floor),
          onSlow: () => { if (Rig3D.forced()) return; this.tooSlow = true; this.mount(box, { onClick }); } });
        this.inst.onClick = onClick;
        if (list) this.inst.extraRows = [...list.querySelectorAll(".rig-extra-bar")].map((bar, i) => ({ bar, part: extras[i].part, leds: extras[i].leds }));
      } catch (e) {
        this.tooSlow = true;
        return this.mount(box, { onClick });
      }
      this.timers = [setInterval(() => this.refresh(), 3000), setInterval(() => this.checkGame(), 5000),
        setInterval(() => this.pollLive(), 250), setInterval(() => this.updateFans(), 1000)];
      this.refresh();
      this.pollLive();
      this.updateFans();
      this.mode = "3d";
    } else {
      box.replaceChildren(h("div.rig2d-stage", { onclick: onClick, role: "button", tabIndex: 0, title: "Open Lighting" }, RigPreview.build2d()));
      RigPreview.attach(box.querySelector(".rig-svg"));
      this.mode = "2d";
    }
    return this.mode;
  },
  async refresh() {
    if (!this.inst || document.hidden) return;
    if (!this.box || !this.box.isConnected) { this.unmount(); return; }
    try { this.inst.setLighting(await App.api.light_state()); } catch { /* keep the last */ }
  },
  /* the colours each device is showing right now, a few times a second (only while the 3D PC is on screen) */
  async pollLive() {
    if (!this.inst || document.hidden || this.inst.paused || this.livePending) return;
    this.livePending = true;
    try {
      const r = App.api.light_live ? await App.api.light_live() : null;
      if (this.inst) this.inst.setLive(r && r.ok && r.devices && r.devices.length ? RigModel.liveParts(this.model, r.devices) : null);
    } catch { if (this.inst) this.inst.setLive(null); }
    finally { this.livePending = false; }
  },
  /* real fan speeds: how fast each fan in the picture turns, and the words under it */
  updateFans() {
    if (!this.inst) return;
    const sp = RigModel.fanSpeeds(((App.snap || {}).sensors) || []);
    this.inst.setFans(sp);
    if (this.fanRow) {
      const words = RigModel.fanWords(sp, this.model);
      this.fanRow.replaceChildren(...words.map(([k, v]) => h("span.rig-fan", h("span.rig-fan-dot" + (/stopped|resting/.test(v) ? ".off" : "")), h("span.muted", k + " "), h("b", v))));
      this.fanRow.hidden = !words.length;
    }
  },
  async checkGame() {
    if (!this.inst || document.hidden) return;
    let g = false;
    try { g = !!(await App.api.game_fullscreen()); } catch { g = false; }
    this.inst.game = g;
    if (!g) this.inst.kick();
  },
  colours() { return this.inst ? this.inst.colours : RigPreview.colours; },
  unmount() {
    (this.timers || []).forEach(clearInterval);
    this.timers = [];
    if (this.inst) { this.inst.destroy(); this.inst = null; }
    if (this.list) { this.list.remove(); this.list = null; }
    this.fanRow = null;
  },
};
