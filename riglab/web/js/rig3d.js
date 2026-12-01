/* The 3D lighting preview on Home (3.15). Draws the model described by rigmodel.js with three.js (MIT) and plays
   the real current lighting effect on its RGB parts, using the same effectFrame() the Lighting page uses.

   Everything is built from simple shapes in code - original, low-detail, no brand logos, no imported models.
   Calm and cheap: about 30 frames a second at most, and it stops completely while RigLab is minimised, Home isn't
   on screen, or a game fills the screen. If the PC can't draw 3D well it hands over to the 2D picture. */
"use strict";

const Rig3D = {
  _loading: null,
  /* three.js is ~740 KB, so it's only loaded when the 3D preview is actually shown */
  load() {
    if (window.THREE) return Promise.resolve(true);
    return (this._loading ||= new Promise((res) => {
      const s = document.createElement("script");
      s.src = "js/vendor/three.js";
      s.onload = () => res(!!window.THREE);
      s.onerror = () => res(false);
      document.head.append(s);
    }));
  },
  /* can this PC draw 3D, and is it a real graphics card (not Windows' software fallback)? */
  probe() {
    try {
      const c = document.createElement("canvas");
      const gl = c.getContext("webgl2") || c.getContext("webgl");
      if (!gl) return { webgl: false, softwareGpu: false, renderer: "" };
      const ext = gl.getExtension("WEBGL_debug_renderer_info");
      const name = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
      const lose = gl.getExtension("WEBGL_lose_context");
      if (lose) lose.loseContext();
      let force = false;
      try { force = localStorage.getItem("riglab.force3d") === "1"; } catch { /* no storage */ }   // developer testing only
      return { webgl: true, softwareGpu: !force && /swiftshader|llvmpipe|basic render|software|softpipe/i.test(String(name)), renderer: String(name) };
    } catch {
      return { webgl: false, softwareGpu: false, renderer: "" };
    }
  },
};

class RigScene {
  constructor(host, model, { onSlow } = {}) {
    const T = window.THREE;
    this.T = T;
    this.host = host;
    this.onSlow = onSlow;
    this.leds = {};               // part -> [materials in LED order]
    this.spinners = [];           // fan blades
    this.glows = [];              // point lights that colour nearby surfaces
    this.light = null;            // the current lighting state
    this.paused = false;
    this.game = false;
    this.frames = [];
    this.renderer = new T.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    this.renderer.outputColorSpace = T.SRGBColorSpace;
    host.append(this.renderer.domElement);
    this.scene = new T.Scene();
    const bg = (() => { try { return new T.Color(getComputedStyle(document.documentElement).getPropertyValue("--bg-2").trim() || "#0d1016"); } catch { return new T.Color("#0d1016"); } })();
    this.scene.fog = new T.Fog(bg, 3.2, 7.5);              // the desk fades into the background - no hard edge
    this.camera = new T.PerspectiveCamera(32, 1, 0.05, 50);
    this.cam = { yaw: 0.45, pitch: 0.3, dist: 3.2, auto: 1, idleAt: 0, drag: null };
    this.build(model);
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

  // ------------------------------------------------------------------ materials
  mat(color, opts = {}) { return new this.T.MeshStandardMaterial({ color, roughness: 0.55, metalness: 0.25, ...opts }); }
  ledMat() { return new this.T.MeshStandardMaterial({ color: 0x222222, emissive: 0x000000, emissiveIntensity: 1.3, roughness: 0.4, metalness: 0 }); }
  css(name, fallback) {
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    try { return new this.T.Color(v || fallback); } catch { return new this.T.Color(fallback); }
  }
  addLed(part, mesh) { (this.leds[part] ||= []).push(mesh.material); return mesh; }
  box(w, h, d, m, x = 0, y = 0, z = 0, parent = this.root) {
    const b = new this.T.Mesh(new this.T.BoxGeometry(w, h, d), m);
    b.position.set(x, y, z);
    parent.add(b);
    return b;
  }

  /* a case fan: an LED ring and spinning blades; facing +z unless rotated */
  fan(parent, r, part = "fans") {
    const T = this.T, g = new T.Group();
    const frame = new T.Mesh(new T.TorusGeometry(r * 1.02, r * 0.09, 6, 24), this.mat(0x15171c));
    const ring = new T.Mesh(new T.TorusGeometry(r * 0.9, r * 0.06, 6, 24), this.ledMat());
    ring.position.z = 0.004;
    this.addLed(part, ring);
    const blades = new T.Group();
    const bm = this.mat(0x2a2e36, { transparent: true, opacity: 0.9 });
    for (let i = 0; i < 7; i++) {
      const b = new T.Mesh(new T.BoxGeometry(r * 0.78, r * 0.2, 0.004), bm);
      b.position.x = r * 0.42;
      const arm = new T.Group();
      arm.rotation.z = (i / 7) * Math.PI * 2;
      b.rotation.x = 0.5;
      arm.add(b);
      blades.add(arm);
    }
    blades.add(new T.Mesh(new T.CylinderGeometry(r * 0.22, r * 0.22, 0.012, 12).rotateX(Math.PI / 2), this.mat(0x1d2027)));
    this.spinners.push(blades);
    g.add(frame, ring, blades);
    parent.add(g);
    return g;
  }

  // ------------------------------------------------------------------ build the model
  build(m) {
    const T = this.T;
    this.model = m;
    this.root = new T.Group();
    this.scene.add(this.root);
    this.scene.add(new T.AmbientLight(0xffffff, 0.3), new T.HemisphereLight(0xdde6ff, 0x101014, 0.7));
    const key = new T.DirectionalLight(0xffffff, 1.1);
    key.position.set(2, 3, 2.5);
    this.scene.add(key);
    // the desk: picks up the coloured glow
    const desk = new T.Mesh(new T.CircleGeometry(9, 48).rotateX(-Math.PI / 2), this.mat(this.css("--panel", "#11141a"), { roughness: 0.35, metalness: 0.3 }));
    this.root.add(desk);
    if (m.form === "laptop") this.buildLaptop(m);
    else this.buildTower(m);
    this.buildPeripherals(m);
    for (let i = 0; i < 2; i++) {
      const p = new T.PointLight(0x000000, 0, 1.4, 2);
      this.glows.push(p);
      this.scene.add(p);
    }
    const H = this.dims ? this.dims.H : 0.4;
    this.glows[0].position.set(this.root.position.x + 0.05, H * 0.55, this.root.position.z + 0.05);   // inside the case
    this.glows[1].position.set(this.kb ? this.kb.x : 0, 0.32, this.kb ? this.kb.z : 0.4);           // over the desk
    const lone = !(m.peripherals.keyboard || m.peripherals.speakers);
    this.target = new T.Vector3(lone ? 0 : -0.05, (this.dims ? this.dims.H : 0.35) * (lone ? 0.48 : 0.36), lone ? 0 : 0.18);
    this.homeDist = m.form === "laptop" ? 1.9 : 2.0 + (this.dims ? this.dims.H : 0.6) * 0.7 + (m.peripherals.keyboard ? 0.3 : 0);
    this.cam.dist = this.homeDist;
  }

  buildTower(m) {
    const T = this.T;
    const S = { atx: [0.46, 1.0, 0.95], matx: [0.42, 0.86, 0.86], itx: [0.36, 0.66, 0.72] }[m.size] || [0.46, 1.0, 0.95];
    const [W, H, D] = S;
    this.dims = { W, H, D };
    const shell = this.mat(this.css("--panel-3", "#20242c"), { roughness: 0.6, metalness: 0.4 });
    const dark = this.mat(0x0c0d10, { roughness: 0.8 });
    const t = 0.018;
    this.box(W, t, D, shell, 0, t / 2 + 0.03, 0);                 // bottom (on little feet)
    this.box(W, t, D, shell, 0, H - t / 2, 0);                    // top
    this.box(t, H, D, shell, -W / 2 + t / 2, H / 2, 0);           // solid side
    this.box(W, H, t, shell, 0, H / 2, -D / 2 + t / 2);           // back
    for (const x of [-1, 1]) for (const z of [-1, 1]) this.box(0.05, 0.03, 0.05, dark, x * (W / 2 - 0.05), 0.015, z * (D / 2 - 0.06));
    // front: a dark mesh panel the front fans sit behind
    this.box(W, H - 0.04, 0.012, this.mat(0x101216, { transparent: true, opacity: 0.55 }), 0, H / 2, D / 2 - 0.006);
    // glass side
    const glass = new T.Mesh(new T.BoxGeometry(0.006, H - 0.03, D - 0.03),
      new T.MeshStandardMaterial({ color: 0x9fb4c8, transparent: true, opacity: 0.12, roughness: 0.05, metalness: 0.6, depthWrite: false }));
    glass.position.set(W / 2 - 0.003, H / 2, 0);
    this.root.add(glass);

    // motherboard (with a small lit area near the IO cover)
    const bx = -W / 2 + t + 0.01;
    const bH = Math.min(H * 0.62, 0.62), bD = Math.min(D * 0.66, 0.62);
    const by = H - 0.06 - bH / 2, bz = -D / 2 + 0.06 + bD / 2;
    this.box(0.01, bH, bD, this.mat(0x16181d), bx, by, bz);
    this.addLed("board", this.box(0.012, 0.09, 0.03, this.ledMat(), bx + 0.008, by + bH * 0.3, bz - bD / 2 + 0.03));

    // memory sticks beside the CPU
    const cpuY = by + bH * 0.22, cpuZ = bz + 0.02;
    for (let i = 0; i < m.ram; i++) {
      const z = cpuZ + 0.11 + i * 0.022;
      this.box(0.045, 0.13, 0.008, this.mat(0x22252c), bx + 0.03, cpuY, z);
      this.addLed("ram", this.box(0.012, 0.13, 0.009, this.ledMat(), bx + 0.058, cpuY, z));
    }

    // CPU cooler
    if (m.cooler.type === "aio") {
      const pump = new T.Mesh(new T.CylinderGeometry(0.045, 0.045, 0.035, 20).rotateZ(Math.PI / 2), this.mat(0x1a1c22));
      pump.position.set(bx + 0.025, cpuY, cpuZ);
      this.root.add(pump);
      const ring = new T.Mesh(new T.TorusGeometry(0.036, 0.006, 6, 24).rotateY(Math.PI / 2), this.ledMat());
      ring.position.set(bx + 0.044, cpuY, cpuZ);
      this.root.add(ring);
      this.addLed("cooler", ring);                            // lit by a Cooler device, else by the fan hub's colour
    } else {
      const tower = this.box(0.12, 0.16, 0.06, this.mat(0x8a909a, { metalness: 0.7, roughness: 0.3 }), bx + 0.075, cpuY + 0.02, cpuZ);
      const f = this.fan(this.root, 0.06, "cooler");
      f.position.set(bx + 0.075, cpuY + 0.02, cpuZ + 0.036);
      tower.name = "air";
    }

    // graphics card, sideways under the CPU with its fans facing down
    if (m.gpu) {
      const len = Math.min(D * 0.8, 0.34 * m.gpu.length + 0.12);
      const gy = by - bH * 0.18, gz = -D / 2 + 0.05 + len / 2;
      this.box(0.13, 0.045, len, this.mat(0x1b1e24), bx + 0.075, gy, gz);
      this.addLed("gpu", this.box(0.004, 0.012, len * 0.7, this.ledMat(), bx + 0.142, gy + 0.012, gz));
      for (let i = 0; i < m.gpu.fans; i++) {
        const f = this.fan(this.root, 0.042, "gpu");
        f.rotation.x = Math.PI / 2;
        f.position.set(bx + 0.075, gy - 0.025, gz - len / 2 + (len / m.gpu.fans) * (i + 0.5));
      }
    }

    // case fans: front (with the radiator behind them for a liquid cooler), rear and top
    const fr = { atx: 0.07, matx: 0.065, itx: 0.06 }[m.size];
    const frontZ = D / 2 - 0.03;
    for (let i = 0; i < m.fans.front; i++) {
      const f = this.fan(this.root, fr);
      f.position.set(0.02, H - 0.1 - fr - i * (fr * 2.15), frontZ);
    }
    if (m.cooler.type === "aio") {
      const n = Math.max(2, m.fans.front);
      this.box(0.3, n * fr * 2.15, 0.03, this.mat(0x15171b), 0.02, H - 0.1 - (n * fr * 2.15) / 2 + fr * 0.08, frontZ - 0.04);
    }
    if (m.fans.rear) {
      const f = this.fan(this.root, fr * 0.85);
      f.rotation.y = Math.PI;
      f.position.set(0.02, by + bH * 0.25, -D / 2 + 0.03);
    }
    for (let i = 0; i < m.fans.top; i++) {
      const f = this.fan(this.root, fr * 0.9);
      f.rotation.x = -Math.PI / 2;
      f.position.set(0.02, H - 0.03, D / 2 - 0.16 - i * fr * 2.1);
    }
    // LED strip along the bottom front edge, in segments so waves travel along it
    for (let i = 0; i < 12; i++) {
      this.addLed("strip", this.box(0.006, 0.008, (D - 0.1) / 12 - 0.004, this.ledMat(), W / 2 - 0.03, 0.06, -D / 2 + 0.05 + (i + 0.5) * ((D - 0.1) / 12)));
    }
    // the PC sits back-left on the desk; keyboard and speakers in front of it
    this.root.position.set(m.peripherals.keyboard || m.peripherals.speakers ? -0.32 : 0, 0, -0.15);
  }

  buildLaptop(m) {
    const T = this.T;
    this.dims = { W: 0.7, H: 0.42, D: 0.48 };
    const shell = this.mat(this.css("--panel-3", "#20242c"), { metalness: 0.5, roughness: 0.4 });
    this.box(0.7, 0.03, 0.48, shell, 0, 0.015, 0.1);
    // keyboard area: a grid of glowing rows
    for (let i = 0; i < 10; i++) for (let r = 0; r < 4; r++)
      this.addLed("laptop_kb", this.box(0.045, 0.003, 0.032, this.ledMat(), -0.25 + i * 0.055, 0.032, 0.0 + r * 0.045));
    const lid = new T.Group();
    lid.position.set(0, 0.03, -0.14);
    lid.rotation.x = -0.32;
    const lidBox = new T.Mesh(new T.BoxGeometry(0.7, 0.44, 0.015), shell);
    lidBox.position.y = 0.22;
    const screen = new T.Mesh(new T.PlaneGeometry(0.64, 0.38), new T.MeshBasicMaterial({ color: this.css("--bg-2", "#0d1016") }));
    screen.position.set(0, 0.22, 0.0081);
    lid.add(lidBox, screen);
    this.root.add(lid);
  }

  buildPeripherals(m) {
    if (m.form === "laptop") return;
    const T = this.T;
    const kb = { x: 0.32, z: 0.55 };
    this.kb = kb;
    if (m.peripherals.keyboard) {
      const g = new T.Group();
      g.position.set(kb.x, 0, kb.z);
      g.rotation.y = -0.25;
      this.box(0.62, 0.025, 0.2, this.mat(0x15171c), 0, 0.0125, 0, g);
      this.box(0.6, 0.012, 0.18, this.mat(0x22252c), 0, 0.03, 0, g);              // key tops
      for (let i = 0; i < 10; i++) this.addLed("keyboard", this.box(0.056, 0.006, 0.012, this.ledMat(), -0.28 + i * 0.062, 0.022, 0.104, g));
      this.scene.add(g);
    }
    if (m.peripherals.speakers) {
      for (const side of [-1, 1]) {
        const x = kb.x + side * 0.52, z = kb.z - 0.18 - (side < 0 ? 0.1 : 0);
        this.box(0.12, 0.2, 0.12, this.mat(0x16181d), x, 0.1, z, this.scene);
        this.addLed("speakers", this.box(0.1, 0.006, 0.1, this.ledMat(), x, 0.004, z, this.scene));   // glow under each speaker
      }
    }
    if (m.peripherals.mouse) {
      const ms = new T.Mesh(new T.CapsuleGeometry(0.03, 0.05, 4, 10).rotateX(Math.PI / 2), this.mat(0x15171c));
      ms.position.set(kb.x + 0.42, 0.025, kb.z + 0.02);
      this.scene.add(ms);
      this.addLed("mouse", this.box(0.012, 0.004, 0.02, this.ledMat(), kb.x + 0.42, 0.05, kb.z + 0.04, this.scene));
    }
  }

  // ------------------------------------------------------------------ lighting
  setLighting(L) { this.light = L; }
  paint(t) {
    const L = this.light, st = (L && L.state) || {}, parts = this.model.parts || {};
    const on = L && L.status === "running" && st.effect && st.effect !== "Off";
    const c1 = hexToRgb(st.color || "#00c8ff"), c2 = hexToRgb(st.color2 || "#ff00a0");
    const sp = st.speed || 1, br = st.brightness ?? 1;
    const cpu = (((App.snap || {}).summary || {}).cpu_temp) ?? 50;
    const sum = [0, 0, 0];
    let n = 0;
    for (const [part, mats] of Object.entries(this.leds)) {
      const lit = on && (parts[part] || (part === "cooler" && parts.fans && this.model.cooler.type === "aio"));
      let cols = null;
      if (lit && typeof effectFrame === "function") {
        try { cols = effectFrame(st.effect, t, mats.length, c1, c2, sp, br, cpu, "rig3d-" + part); } catch { cols = null; }
      }
      mats.forEach((m, i) => {
        const c = cols ? cols[i] || cols[cols.length - 1] : null;
        if (c) {
          m.emissive.setRGB(c[0] / 255, c[1] / 255, c[2] / 255);
          m.color.setRGB(c[0] / 600, c[1] / 600, c[2] / 600);
          sum[0] += c[0]; sum[1] += c[1]; sum[2] += c[2]; n++;
        } else {
          m.emissive.setRGB(0, 0, 0);
          m.color.setRGB(0.13, 0.14, 0.16);
        }
      });
    }
    const avg = n ? sum.map(v => v / n / 255) : [0, 0, 0];
    this.colours = n ? sum.map(v => v / n) : [];
    for (const g of this.glows) { g.color.setRGB(avg[0], avg[1], avg[2]); g.intensity = n ? 0.9 : 0; }
  }

  // ------------------------------------------------------------------ camera: slow turn, drag to rotate, scroll to zoom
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
    el.addEventListener("pointerup", (e) => {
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
    const c = this.cam, still = reduceMotion();
    if (!c.drag && now - c.idleAt > 3000) {                        // after 3 s alone it eases back to the slow turn
      c.auto = Math.min(1, c.auto + dt * 0.5);
      c.pitch += (0.32 - c.pitch) * Math.min(1, dt * 1.5);
      c.dist += (this.homeDist - c.dist) * Math.min(1, dt * 1.5);
    }
    if (!still) c.yaw += dt * 0.12 * c.auto;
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
    if (now - this.last < 32) return;                              // ~30 fps
    const dt = Math.min(0.1, (now - (this.last || now)) / 1000);
    this.last = now;
    const t0 = performance.now();
    const t = (now - this.t0) / 1000;
    this.updateCamera(dt, now);
    if (!reduceMotion()) for (const s of this.spinners) s.rotation.z += dt * 2.2;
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
    this.kick();
  }
  stats() {
    const f = this.frames.slice(-60);
    return { drawn: this.drawn || 0, fps: this.runTime ? (this.drawn || 0) / this.runTime : 0,
      avgMs: f.length ? f.reduce((a, b) => a + b, 0) / f.length : 0, paused: this.paused };
  }
  destroy() {
    this.dead = true;
    cancelAnimationFrame(this.raf);
    this.ro.disconnect();
    this.io.disconnect();
    document.removeEventListener("visibilitychange", this.onVis);
    this.scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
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
    let choice = HomeLogic.choosePreview(ui.rig_preview, { ...probe, reduceMotion: reduceMotion(), tooSlow: this.tooSlow });
    this.mode = choice.mode;
    this.why = choice.why;
    this.box = box;
    if (choice.mode === "off") { box.replaceChildren(); box.hidden = true; return "off"; }
    box.hidden = false;
    let hw = null;
    try { hw = await App.api.rig_hardware(); } catch { hw = null; }
    this.model = RigModel.build(hw || {});
    if (choice.mode === "3d" && !(await Rig3D.load())) choice = { mode: "2d", why: "The 3D part of RigLab didn't load, so the 2D picture is shown." };
    if (!box.isConnected) return null;
    if (choice.mode === "3d") {
      const stage = h("div.rig3d-stage", { role: "img", "aria-label": "Your PC in 3D, glowing with your lighting. Drag to turn it, scroll to zoom, click to open Lighting." });
      box.replaceChildren(stage);
      try {
        this.inst = new RigScene(stage, this.model, { onSlow: () => { this.tooSlow = true; this.mount(box, { onClick }); } });
        this.inst.onClick = onClick;
      } catch (e) {
        this.tooSlow = true;
        return this.mount(box, { onClick });
      }
      this.timers = [setInterval(() => this.refresh(), 3000), setInterval(() => this.checkGame(), 5000)];
      this.refresh();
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
  },
};
