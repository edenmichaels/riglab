/* The seven 3D looks for Home's PC model (3.16). Made only from simple shapes in code with three.js (MIT):
   no image files, no imported models, no brand logos. Kept light on the graphics card: every part sharing a
   material is merged into one drawing call, RGB lights are glowing colours (no real lights to work out),
   and the floor is one flat surface. Loaded with three.js, only when the 3D picture is shown. */
"use strict";
function RigLooks(T) {
/* ---------- the seven styles ----------
   Light on the graphics card by design: every part that shares a material is merged into ONE drawing call,
   lights are glowing colours (no real lights to calculate), and the floor is one flat surface.
   A style sets: background, which colours parts get (mat), optional outlines (edges / outline),
   how the RGB colour shows (tint), and a few cheap lights. */
const W_ = 0xffffff;
const STYLES = [
  { id: "linework", name: "Linework polygon", isNew: true, desc: "Low-poly shapes with every edge drawn as a fine line, like a technical sketch. The lighting glows along the edges.",
    tags: ["Modern", "Crisp edges"], bg: "#0c1017", flat: true,
    lights: (s) => { s.add(new T.HemisphereLight(0xe6ecff, 0x0a0c10, 1.1)); const k = new T.DirectionalLight(W_, 1.1); k.position.set(2, 3, 1.5); s.add(k); },
    colours: { shell: 0x1c222e, dark: 0x12161e, metal: 0x3a4252, board: 0x141a22, fan: 0x2a3140, fanframe: 0x1a1f29, front: 0x171c26, shroud: 0x1a202b,
      rad: 0x232a36, ramheat: 0x262d3a, gpushroud: 0x1f2530, key: 0x202632, screen: 0x0b0e14, pump: 0x1d232e },
    edges: { color: 0x8a97ab, opacity: .7, angle: 20, glass: [0x6f86a8, .35], led: true, idle: 0x56627a },
    glass: [0x9fb4c8, .07], tint: (c) => c },
  { id: "neon", name: "Neon night", desc: "A dark case with smooth shapes and glowing RGB - the current look.",
    tags: ["Dark themes", "Bright lights"], bg: "#0b0e14",
    lights: (s) => { s.add(new T.HemisphereLight(0xdde6ff, 0x101014, .9)); const k = new T.DirectionalLight(W_, 1.2); k.position.set(2, 3, 2.5); s.add(k); },
    colours: { shell: 0x262b35, dark: 0x0e1014, metal: 0x8a909a, board: 0x16181d, fan: 0x2a2e36, front: 0x15181e, key: 0x1b1e25, screen: 0x0a0c10 },
    glass: [0x9fb4c8, .1], tint: (c) => c },
  { id: "studio", name: "Clean studio", desc: "Bright, soft and tidy, like a product photo. White case and softer lights.",
    tags: ["Light themes", "Soft"], bg: "#e9edf3", blob: .28,
    lights: (s) => { s.add(new T.HemisphereLight(W_, 0xb9c2d0, 1.6)); const k = new T.DirectionalLight(W_, 1.4); k.position.set(1.5, 3, 2); s.add(k); },
    colours: { shell: 0xf4f6f9, dark: 0xcfd5de, metal: 0xd9dde4, board: 0x3a3f4a, fan: 0xe9edf2, fanframe: 0xdfe3ea, front: 0xeef1f5, key: 0xf7f8fa, screen: 0x1e232c },
    glass: [W_, .16], tint: (c) => c.clone().lerp(new T.Color(W_), .35) },
  { id: "holo", name: "Hologram", desc: "See-through glowing outlines, like a sci-fi scan. The lightest to draw.",
    tags: ["Lightest", "Sci-fi"], bg: "#05080d", unlit: true, ghost: .2,
    colours: { all: 0x0a1a24 }, edges: { color: 0x0794c4, opacity: .85, angle: 25, glass: [0x0794c4, .35], led: true, idle: 0x6fb2c8 },
    glass: [0x0a2a3a, .05], tint: (c) => c },
  { id: "toon", name: "Cartoon", desc: "Bold flat colours with dark outlines, like a game. Very clear at small sizes.",
    tags: ["Playful", "Easy to read"], bg: "#1a1f2e", toon: true, outline: 0x0b0d14,
    lights: (s) => { s.add(new T.AmbientLight(W_, .7)); const k = new T.DirectionalLight(W_, 1.6); k.position.set(2, 3, 2); s.add(k); },
    colours: { shell: 0x5b6bd6, dark: 0x2b3157, metal: 0xc9ced8, board: 0x2e7d5b, fan: 0x3c4466, front: 0x4a58bd, key: 0xe9ecf5, screen: 0x15182a, gpushroud: 0x2b3157 },
    glass: [0xbfe6ff, .14], tint: (c) => c },
  { id: "blueprint", name: "Blueprint", desc: "White lines on blue paper, like a design drawing. Calm and technical.",
    tags: ["Technical", "Calm"], bg: "#123a73", unlit: true, ghost: .55,
    colours: { all: 0x174a8f }, edges: { color: 0xe6f0ff, opacity: .9, angle: 25, glass: [0xe6f0ff, .3], led: true, idle: 0x9db8e0 },
    glass: [0x174a8f, .04], tint: (c) => c.clone().lerp(new T.Color(W_), .15) },
  { id: "chrome", name: "Chrome & glass", desc: "Shiny metal with reflections, like a showpiece. The fanciest of the seven.",
    tags: ["Showpiece", "Reflections"], bg: "#0c0f15", env: true,
    lights: (s) => { s.add(new T.HemisphereLight(W_, 0x0a0a10, .5)); const k = new T.DirectionalLight(W_, 1.3); k.position.set(2, 3, 2); s.add(k); },
    colours: { shell: 0xb9c0cc, dark: 0x1a1d24, metal: 0xe6e9ee, board: 0x1a1d24, fan: 0x30343c, front: 0x8f97a4, key: 0x2a2e36, screen: 0x0a0c10 },
    metal: { shell: 1, metal: 1, front: 1, fanframe: .8 }, glass: [W_, .2], tint: (c) => c },
];
const ALIAS = { fanframe: "dark", front: "shell", shroud: "shell", pump: "dark", rad: "dark", ramheat: "dark", gpushroud: "dark", key: "dark", screen: "dark" };

function materialFor(style, role, cache) {
  if (cache[role]) return cache[role];
  const pick = (r) => style.colours.all ?? style.colours[r] ?? (r === "snow" ? 0xe4e8ee : style.colours[ALIAS[r]] ?? style.colours.shell);
  let m;
  if (role === "glass") m = new T.MeshBasicMaterial({ color: style.glass[0], transparent: true, opacity: style.glass[1], depthWrite: false });
  else if (role === "led") m = new T.MeshBasicMaterial({ vertexColors: true });                   // glowing, no lighting maths
  else if (style.unlit) m = new T.MeshBasicMaterial({ color: pick(role), transparent: true, opacity: style.ghost, depthWrite: false });
  else if (style.toon) m = new T.MeshToonMaterial({ color: pick(role) });
  else {
    const metal = (style.metal || {})[role] ?? (role === "metal" ? .6 : .15);
    m = new T.MeshStandardMaterial({ color: pick(role), roughness: style.env ? .22 : .65, metalness: metal, flatShading: !!style.flat });
  }
  return (cache[role] = m);
}

/* ---------- merging: many little parts -> one drawing call per material ---------- */
function mergeGeos(list, scaleEach = 0) {
  const parts = list.map(({ geo, matrix }) => {
    let g = geo.index ? geo.toNonIndexed() : geo.clone();
    if (scaleEach) { g.computeBoundingBox(); const c = new T.Vector3(); g.boundingBox.getCenter(c); g.translate(-c.x, -c.y, -c.z); g.scale(scaleEach, scaleEach, scaleEach); g.translate(c.x, c.y, c.z); }
    g.applyMatrix4(matrix);
    return g;
  });
  let n = 0; for (const g of parts) n += g.attributes.position.count;
  const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), ranges = [];
  let o = 0;
  for (const g of parts) {
    const c = g.attributes.position.count;
    pos.set(g.attributes.position.array, o * 3);
    if (g.attributes.normal) nor.set(g.attributes.normal.array, o * 3);
    ranges.push([o, c]); o += c; g.dispose();
  }
  const out = new T.BufferGeometry();
  out.setAttribute("position", new T.BufferAttribute(pos, 3));
  out.setAttribute("normal", new T.BufferAttribute(nor, 3));
  return { geo: out, ranges, count: n };
}

function consolidate(world, style, spinners) {
  world.updateMatrixWorld(true);
  const spinSet = new Set(spinners), buckets = new Map(), meshes = [];
  world.traverse(o => { if (o.isMesh) meshes.push(o); });
  for (const m of meshes) {
    let home = world;
    for (let p = m.parent; p && p !== world; p = p.parent) if (spinSet.has(p)) { home = p; break; }
    const rel = new T.Matrix4().multiplyMatrices(new T.Matrix4().copy(home.matrixWorld).invert(), m.matrixWorld);
    const led = m.userData.led, key = home.uuid + "|" + (led ? "led:" + led : m.userData.role);
    if (!buckets.has(key)) buckets.set(key, { home, role: led ? "led" : m.userData.role, led, pieces: [] });
    buckets.get(key).pieces.push({ geo: m.geometry, matrix: rel, idx: m.userData.ledIndex });
    m.parent.remove(m);
  }
  const cache = {}, leds = {}, E = style.edges;
  for (const b of buckets.values()) {
    if (b.led) b.pieces.sort((a, c) => a.idx - c.idx);
    const { geo, ranges, count } = mergeGeos(b.pieces);
    if (b.led) geo.setAttribute("color", new T.BufferAttribute(new Float32Array(count * 3), 3));
    const mesh = new T.Mesh(geo, materialFor(style, b.role, cache));
    if (b.role === "glass") mesh.renderOrder = 2;
    b.home.add(mesh);
    let line = null, lranges = null;
    if (E && (b.role !== "led" || E.led)) {
      const ls = b.pieces.map(p => ({ geo: new T.EdgesGeometry(p.geo, E.angle), matrix: p.matrix }));
      const lm = mergeGeos(ls);
      const [col, op] = b.role === "glass" ? E.glass : [E.color, E.opacity];
      if (b.led) lm.geo.setAttribute("color", new T.BufferAttribute(new Float32Array(lm.count * 3), 3));
      line = new T.LineSegments(lm.geo, new T.LineBasicMaterial(b.led ? { vertexColors: true } : { color: col, transparent: op < 1, opacity: op }));
      b.home.add(line); lranges = lm.ranges; ls.forEach(x => x.geo.dispose());
    }
    if (style.outline && b.role !== "glass" && b.role !== "led") {
      const o = mergeGeos(b.pieces, 1.05);
      b.home.add(new T.Mesh(o.geo, new T.MeshBasicMaterial({ color: style.outline, side: T.BackSide })));
    }
    if (b.led) (leds[b.led] ||= []).push(...ranges.map((r, i) => ({ mesh, r, line, lr: lranges && lranges[i] })));
    b.pieces.forEach(p => p.geo.dispose());
  }
  return leds;
}

/* ---------- the floor: carries on in every direction under the PC, finish chosen in Settings ---------- */
const FLOORS = {
  theme: { theme: true },
  oak: { name: "Light oak", wood: ["#c89a68", "#a87a4b", "#d9b183"] },
  walnut: { name: "Walnut", wood: ["#5e3d28", "#3e2617", "#76503a"] },
  black: { name: "Black", color: 0x1b1d22 },
  white: { name: "White", color: 0xeceef1 },
  grey: { name: "Grey", color: 0x6b717c },
  navy: { name: "Navy", color: 0x1f2d4a },
};
const woodTex = {};
function wood(id) {                       // a timber-grain picture, drawn once in code (no image files)
  if (woodTex[id]) return woodTex[id];
  const [base, dark, light] = FLOORS[id].wood, c = document.createElement("canvas"); c.width = 1024; c.height = 512;
  const g = c.getContext("2d"); g.fillStyle = base; g.fillRect(0, 0, 1024, 512);
  let seed = id === "oak" ? 7 : 13; const rnd = () => ((seed = (seed * 9301 + 49297) % 233280) / 233280);
  for (let plank = 0; plank < 4; plank++) {                       // four boards side by side
    const y0 = plank * 128, shade = rnd() * .12 - .06;
    g.fillStyle = shade > 0 ? `rgba(255,255,255,${shade})` : `rgba(0,0,0,${-shade})`; g.fillRect(0, y0, 1024, 128);
    for (let i = 0; i < 26; i++) {                                // wavy grain lines along the board
      const y = y0 + rnd() * 128, amp = 2 + rnd() * 6, f = .004 + rnd() * .01, ph = rnd() * 6;
      g.strokeStyle = rnd() < .7 ? dark : light; g.globalAlpha = .12 + rnd() * .25; g.lineWidth = .6 + rnd() * 1.8;
      g.beginPath(); for (let x = 0; x <= 1024; x += 16) g.lineTo(x, y + Math.sin(x * f + ph) * amp); g.stroke();
    }
    g.globalAlpha = .35; g.fillStyle = dark; g.fillRect(0, y0, 1024, 1.5);    // the join between boards
  }
  g.globalAlpha = 1;
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4;
  return (woodTex[id] = t);
}
function addFloor(sc, style, id, themeColour) {
  // a floor that carries on in every direction, with the PC in the middle; it fades into the background far away
  const d = FLOORS[id] || FLOORS.theme, size = 40;
  let opts = { color: d.theme ? themeColour : d.color };
  if (d.wood) { const t = wood(id).clone(); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(size / 1.6, size / .8); t.needsUpdate = true; opts = { map: t, color: 0xffffff }; }
  let m;
  if (style.unlit) { m = new T.MeshBasicMaterial(opts); m.color.multiplyScalar(.6); }      // no lights in the drawing styles, so keep the floor calm
  else if (style.toon) m = new T.MeshToonMaterial(opts);
  else m = new T.MeshStandardMaterial({ ...opts, roughness: d.wood ? .62 : .5, metalness: 0, envMapIntensity: .4 });
  const f = new T.Mesh(new T.PlaneGeometry(size, size).rotateX(-Math.PI / 2), m);
  sc.add(f);
  sc.fog = new T.Fog(style.bg, 3.5, 9);
}

/* ---------- 3.17.4: a futuristic studio, the same for every look - a backdrop that's bright at the top with a
   soft beam of light coming down onto a desk. The desk is picked in Customise; shiny desks show a reflection of
   the PC, and the RGB spills coloured light onto the desk (rig3d.js adds those lights). Only the PC changes
   between looks. ---------- */
const STUDIO = { top: "#f4f8ff", mid: "#aab6c9", low: "#2a3242", bottom: "#0b0f17", fog: 0x1a2130 };
// reflect: how mirror-like the top is (0 = not at all). rough/metal: how it catches light.
const DESKS = {
  glass: { name: "Smoked glass", color: 0x10141c, rough: .08, metal: .3, reflect: .62 },
  carbon: { name: "Carbon fibre", tex: "carbon", color: 0xffffff, rough: .32, metal: .45, reflect: .34 },
  grid: { name: "Neon grid", tex: "grid", color: 0xffffff, rough: .2, metal: .2, reflect: .45, glow: true },
  black: { name: "Gloss black", color: 0x0d0f13, rough: .18, metal: .1, reflect: .42 },
  marble: { name: "White marble", tex: "marble", color: 0xffffff, rough: .15, metal: 0, reflect: .3 },
  walnut: { name: "Walnut", wood: ["#5e3d28", "#3e2617", "#76503a"], color: 0xffffff, rough: .45, metal: 0, reflect: .16 },
  oak: { name: "Light oak", wood: ["#c89a68", "#a87a4b", "#d9b183"], color: 0xffffff, rough: .5, metal: 0, reflect: .12 },
};
const DESK_W = 3.4, DESK_D = 1.9, DESK_Z = .18, DESK_T = .06;
const canvasTex = (w, h, draw, rep) => {
  const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d"), w, h);
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4;
  if (rep) { t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(rep[0], rep[1]); }
  return t;
};
const deskTex = {};
function deskTexture(id) {
  if (deskTex[id]) return deskTex[id];
  const d = DESKS[id];
  let t = null;
  if (d.wood) { FLOORS[id] ||= { wood: d.wood }; t = wood(id).clone(); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(1.4, 1.6); t.needsUpdate = true; }
  else if (d.tex === "carbon") t = canvasTex(64, 64, (g) => {                     // 2x2 twill weave
    g.fillStyle = "#15171c"; g.fillRect(0, 0, 64, 64);
    for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) {
      const gr = g.createLinearGradient(x * 16, y * 16, x * 16 + ((x + y) % 2 ? 16 : 0), y * 16 + ((x + y) % 2 ? 0 : 16));
      gr.addColorStop(0, "#2b2f37"); gr.addColorStop(.5, "#1a1d23"); gr.addColorStop(1, "#30343d");
      g.fillStyle = gr; g.fillRect(x * 16 + 1, y * 16 + 1, 14, 14);
    }
  }, [40, 22]);
  else if (d.tex === "grid") t = canvasTex(256, 256, (g) => {                       // dark glass with a glowing grid
    g.fillStyle = "#070a12"; g.fillRect(0, 0, 256, 256);
    g.strokeStyle = "rgba(60,220,255,.85)"; g.lineWidth = 2; g.shadowColor = "#3cdcff"; g.shadowBlur = 8;
    for (let i = 0; i <= 256; i += 64) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, 256); g.stroke(); g.beginPath(); g.moveTo(0, i); g.lineTo(256, i); g.stroke(); }
  }, [6, 3.4]);
  else if (d.tex === "marble") t = canvasTex(512, 512, (g) => {                     // soft grey veins on white
    g.fillStyle = "#eef0f2"; g.fillRect(0, 0, 512, 512);
    let seed = 5; const rnd = () => ((seed = (seed * 9301 + 49297) % 233280) / 233280);
    for (let v = 0; v < 14; v++) {
      g.strokeStyle = `rgba(120,128,140,${.08 + rnd() * .22})`; g.lineWidth = .5 + rnd() * 2.5;
      let x = rnd() * 512, y = 0; g.beginPath(); g.moveTo(x, y);
      while (y < 512) { x += (rnd() - .5) * 40; y += 10 + rnd() * 20; g.lineTo(x, y); }
      g.stroke();
    }
  }, [1.5, 1]);
  return (deskTex[id] = t);
}
function deskId(v) { return DESKS[v] ? v : "glass"; }

let studioBg = null;
function studioBackdrop() {
  if (studioBg) return studioBg;
  return (studioBg = canvasTex(4, 512, (g) => {
    const gr = g.createLinearGradient(0, 0, 0, 512);
    gr.addColorStop(0, STUDIO.top); gr.addColorStop(.32, STUDIO.mid); gr.addColorStop(.62, STUDIO.low); gr.addColorStop(1, STUDIO.bottom);
    g.fillStyle = gr; g.fillRect(0, 0, 4, 512);
  }));
}
/* the studio: backdrop, beam of light from above, the desk, and soft lights. Returns the desk's reflect amount. */
function addStudio(sc, style, desk) {
  const id = deskId(desk), d = DESKS[id];
  sc.background = studioBackdrop();
  sc.fog = new T.Fog(STUDIO.fog, 6, 14);
  // soft lights (no harsh key light): sky from above, a gentle top light, and a cool rim from behind
  sc.add(new T.HemisphereLight(0xeef4ff, 0x141a26, style.unlit ? .9 : .55));
  const top = new T.DirectionalLight(0xffffff, style.unlit ? .4 : .55); top.position.set(.4, 6, 1.2); sc.add(top);
  const rim = new T.DirectionalLight(0x7fdcff, .45); rim.position.set(-2.5, 2.2, -3); sc.add(rim);
  // the beam of light coming down onto the desk
  const beamTex = canvasTex(4, 256, (g) => {
    const gr = g.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0, "rgba(255,255,255,.9)"); gr.addColorStop(.7, "rgba(255,255,255,.18)"); gr.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = gr; g.fillRect(0, 0, 4, 256);
  });
  const beam = new T.Mesh(new T.CylinderGeometry(.35, 1.45, 4.2, 40, 1, true),
    new T.MeshBasicMaterial({ map: beamTex, transparent: true, opacity: .1, blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide, fog: false }));
  beam.position.y = 2.1; beam.renderOrder = 3; sc.add(beam);
  // the desk: a top (see-through by `reflect`, so the mirrored PC under it shows as a reflection), a solid edge
  // all the way round, and a dark base under the reflection
  const map = deskTexture(id);
  const topMat = new T.MeshStandardMaterial({ color: d.color, map, roughness: d.rough, metalness: d.metal,
    transparent: d.reflect > 0, opacity: 1 - d.reflect, envMapIntensity: .6 });
  if (d.glow) { topMat.emissive = new T.Color(0xffffff); topMat.emissiveMap = map; topMat.emissiveIntensity = .55; }
  const deskTop = new T.Mesh(new T.PlaneGeometry(DESK_W, DESK_D).rotateX(-Math.PI / 2), topMat);
  deskTop.position.set(0, 0, DESK_Z); deskTop.renderOrder = 1; sc.add(deskTop);
  const edgeMat = new T.MeshStandardMaterial({ color: map ? 0xffffff : d.color, map, roughness: .4, metalness: d.metal });
  for (const [w, dd, x, z] of [[DESK_W, .02, 0, DESK_Z + DESK_D / 2], [DESK_W, .02, 0, DESK_Z - DESK_D / 2], [.02, DESK_D, DESK_W / 2, DESK_Z], [.02, DESK_D, -DESK_W / 2, DESK_Z]]) {
    const e = new T.Mesh(new T.BoxGeometry(w, DESK_T, dd), edgeMat); e.position.set(x, -DESK_T / 2, z); sc.add(e);
  }
  const glowStrip = new T.Mesh(new T.BoxGeometry(DESK_W, .006, .006), new T.MeshBasicMaterial({ color: 0x5fe3ff }));   // a thin light along the front edge
  glowStrip.position.set(0, -.004, DESK_Z + DESK_D / 2 + .012); sc.add(glowStrip);
  const base = new T.Mesh(new T.PlaneGeometry(DESK_W, DESK_D).rotateX(-Math.PI / 2),
    new T.MeshBasicMaterial({ color: new T.Color(d.color).multiplyScalar(map ? .12 : .5), map: map || null }));
  if (map) base.material.color.setScalar(.14);
  base.position.set(0, -1.6, DESK_Z); sc.add(base);
  // a soft shadow under the PC
  const shadow = new T.Mesh(new T.PlaneGeometry(1.1, 1.1).rotateX(-Math.PI / 2),
    new T.MeshBasicMaterial({ map: SOFT, color: 0x000000, transparent: true, opacity: .45, depthWrite: false }));
  shadow.position.y = .003; shadow.renderOrder = 2; sc.add(shadow);
  return { reflect: d.reflect, deskTop };
}

/* soft round patch texture: the shadow under the PC in the studio style */
const SOFT = (() => {
  const c = document.createElement("canvas"); c.width = c.height = 64;
  const g = c.getContext("2d"), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r; g.fillRect(0, 0, 64, 64);
  return new T.CanvasTexture(c);
})();

/* ---------- build one PC in one style (shapes made in code, real PC proportions) ---------- */
const DUMMY = new T.MeshBasicMaterial();
function buildPc(scene, model, style) {
  /* Everything is measured in millimetres like a real PC (120 mm fans, 300 mm graphics card, 133 mm RAM),
     then the whole scene is scaled down: 1 unit = 450 mm. */
  const MM = 1 / 450, spinners = [];
  const world = new T.Group(); world.scale.setScalar(MM); scene.add(world);
  // parts are placed one by one here, then merged by material at the end (consolidate) so drawing is cheap
  const put = (geo, role, x, y, z, parent) => {
    const m = new T.Mesh(geo, DUMMY); m.userData.role = role;
    m.position.set(x, y, z); parent.add(m); return m;
  };
  const box = (w, h, d, role, x, y, z, p) => put(new T.BoxGeometry(w, h, d), role, x, y, z, p);
  const cyl = (r, len, role, axis, x, y, z, p, seg = 12) => {
    const g = new T.CylinderGeometry(r, r, len, seg);
    if (axis === "x") g.rotateZ(Math.PI / 2); if (axis === "z") g.rotateX(Math.PI / 2);
    return put(g, role, x, y, z, p);
  };
  const ledN = {};
  const led = (part, m) => { m.userData.led = part; m.userData.ledIndex = (ledN[part] = (ledN[part] || 0) + 1); return m; };

  /* a real-looking case fan: square frame with a round opening, 7 curved blades, hub, LED ring. Faces +z. */
  const fan = (size, part, parent) => {
    const g = new T.Group(); parent.add(g);
    const s = size / 2, hole = size * .47;
    const sq = new T.Shape(); sq.moveTo(-s, -s); sq.lineTo(s, -s); sq.lineTo(s, s); sq.lineTo(-s, s); sq.lineTo(-s, -s);
    const h = new T.Path(); h.absarc(0, 0, hole, 0, Math.PI * 2, true); sq.holes.push(h);
    const frame = new T.ExtrudeGeometry(sq, { depth: 25, bevelEnabled: false, curveSegments: 8 }); frame.translate(0, 0, -12.5);
    put(frame, "fanframe", 0, 0, 0, g);
    led(part, put(new T.TorusGeometry(hole - 2, 2.5, 3, 20), "led", 0, 0, 12.5, g));
    const blades = new T.Group(); g.add(blades); spinners.push(blades);
    blades.userData.part = part;                                                     // so it spins at that part's real fan speed
    const hub = size * .18;
    for (let i = 0; i < 5; i++) {                                                     // 5 swept blades (flat, few corners)
      const b = new T.Shape(); b.moveTo(hub, -9); b.lineTo(hole * .75, -14); b.lineTo(hole - 3, 2); b.lineTo(hole - 6, 16); b.lineTo(hub, 11); b.lineTo(hub, -9);
      const bg = new T.ShapeGeometry(b);
      const arm = new T.Group(); arm.rotation.z = i / 5 * Math.PI * 2; blades.add(arm);
      const m = put(bg, "fan", 0, 0, 0, arm); m.rotation.x = .35;
    }
    cyl(hub, 20, "fanframe", "z", 0, 0, 0, blades, 8);
    return g;
  };
  /* finned heatsink block (air cooler, VRM) */
  const fins = (w, h, d, n, role, x, y, z, p) => {
    const g = new T.Group(); g.position.set(x, y, z); p.add(g);
    for (let i = 0; i < n; i++) box(w, 1.6, d, role, 0, -h / 2 + (i + .5) * h / n, 0, g);
    return g;
  };

  let unitsH = .5;
  if (model.form === "laptop") {
    // a 15-inch gaming laptop: thin base with keys, touchpad and side vents; lid with a bezel and a lit screen
    const lap = new T.Group(); world.add(lap);
    box(360, 18, 250, "shell", 0, 9, 0, lap);
    box(360, 4, 250, "dark", 0, 2, 0, lap);                                          // darker underside
    for (let i = 0; i < 8; i++) box(14, 6, 2, "dark", -77 + i * 22, 9, -126, lap);    // vent on the back edge only
    box(330, 2, 125, "dark", 0, 18.5, -38, lap);                                     // key deck
    for (let r = 0; r < 6; r++) for (let i = 0; i < 15; i++) box(18, 3, 16, "key", -147 + i * 21, 20.5, -90 + r * 20, lap);
    box(100, 3, 112, "key", 0, 20.5, -90 + 5 * 20, lap).scale.set(1, 1, .14);       // space bar
    for (let i = 0; i < 12; i++) led("laptop_kb", box(25, 1, 118, "led", -137 + i * 25, 19.6, -38, lap));    // glow under the keys
    box(110, 1.5, 65, "dark", 0, 18.6, 75, lap);                                      // touchpad
    led("laptop_kb", box(300, 3, 2, "led", 0, 6, 125.5, lap));                        // light bar along the front
    const lid = new T.Group(); lid.position.set(0, 18, -125); lid.rotation.x = -.26; lap.add(lid);
    cyl(7, 300, "dark", "x", 0, 0, 0, lid, 8);                                        // hinge
    box(360, 235, 7, "shell", 0, 120, -4, lid);
    if (!style.unlit) led("laptop_kb", box(40, 40, 1, "led", 0, 125, -8, lid)).rotation.z = Math.PI / 4;   // (hidden in see-through styles so the screen stays blank)   // glowing logo on the back of the lid
    box(344, 205, 1, "dark", 0, 125, 0, lid);                                         // bezel
    box(330, 190, 1, "screen", 0, 127, .8, lid);
    unitsH = 250 * MM;
  } else {
    // case shapes in mm: width, height, depth, motherboard height, motherboard depth
    const kind = model.caseKind || model.size, open = kind === "open";
    const SZ = { full: [235, 540, 500, 305, 244], atx: [220, 470, 460, 305, 244], matx: [210, 420, 420, 244, 244], itx: [200, 340, 380, 170, 170],
      open: [200, 520, 440, 170, 170] }[kind] || [220, 470, 460, 305, 244];
    const [W, H, D, bH, bD] = SZ, t = 4, pc = new T.Group(); world.add(pc);
    const feet = open ? 14 : 18, plateFront = -W / 2 + 6;
    const y0 = feet;                                                                // inside floor height
    if (open) {
      /* open test bench (based on the Thermaltake Core P1, white "snow" finish, no glass):
         one upright plate on two legs, Mini-ITX board up top, graphics card mounted flat below it on a riser,
         power supply on a bracket at the bottom, and a column for fans or a 240 mm radiator at the front edge */
      box(6, H, D, "snow", -W / 2 + 3, y0 + H / 2, 0, pc);                           // the plate
      for (const z of [-1, 1]) box(230, 14, 40, "snow", -60, 7, z * (D / 2 - 50), pc); // legs
      for (const y of [y0 + 22, y0 + H - 22]) for (const z of [-1, 1]) cyl(5, 60, "metal", "x", plateFront + 30, y, z * (D / 2 - 22), pc, 6);   // corner posts
      box(140, 86, 150, "dark", plateFront + 72, y0 + 50, -70, pc);                   // power supply on its bracket
      cyl(52, 2, "metal", "y", plateFront + 72, y0 + 94, -70, pc, 16);                // its fan grille
      box(6, 40, 160, "snow", plateFront + 3, y0 + 50, -70, pc);                      // bracket
    } else {
    for (const x of [-1, 1]) for (const z of [-1, 1]) box(30, feet, 50, "dark", x * (W / 2 - 25), feet / 2, z * (D / 2 - 40), pc);
    box(W, t, D, "shell", 0, y0 + t / 2, 0, pc);                                    // bottom
    box(W, t, D, "shell", 0, y0 + H - t / 2, 0, pc);                                // top (vented)
    box(t, H, D, "shell", -W / 2 + t / 2, y0 + H / 2, 0, pc);                       // solid side
    box(W, H, t, "shell", 0, y0 + H / 2, -D / 2 + t / 2, pc);                       // back
    box(W, H, 6, "shell", 0, y0 + H / 2, D / 2 - 3, pc);                            // front: plain and flat
    box(6, H - 10, D - 10, "glass", W / 2 - 3, y0 + H / 2, 0, pc);                  // tempered glass
    // the outside is kept plain: the only detail is a vent on the back, and only where the back fan sits
    if (model.fans.rear) for (let i = 0; i < 6; i++) box(100, 4, 1.5, "dark", -W / 2 + 85, y0 + H - 145 + i * 18, -D / 2 - .75, pc);
    }

    // power supply cover along the bottom
    const sh = model.size === "itx" ? 0 : 95;
    if (sh) { box(W - 2 * t, sh, D - 126, "shroud", 0, y0 + t + sh / 2, -57, pc); led("strip", box(W - 2 * t - 10, 4, 4, "led", 0, y0 + t + sh + 2, D / 2 - 182, pc)); }

    // motherboard on the solid side
    const bx = -W / 2 + t + 8, top = y0 + H - 30, back = -D / 2 + 20;
    const by = top - bH / 2, bz = back + bD / 2;
    const board = new T.Group(); board.position.set(bx, by, bz); pc.add(board);     // board space: y up, z towards front, x out
    box(2, bH, bD, "board", 0, 0, 0, board);
    box(26, 45, 75, "dark", 13, bH / 2 - 30, -bD / 2 + 45, board);                  // IO cover
    led("board", box(1, 30, 60, "led", 26.5, bH / 2 - 32, -bD / 2 + 45, board));
    fins(22, 50, 26, 3, "metal", 12, bH / 2 - 75, -bD / 2 + 95, board);             // VRM heatsinks
    fins(22, 26, 60, 3, "metal", 12, bH / 2 - 30, -bD / 2 + 125, board);
    const cpuY = bH / 2 - 85, cpuZ = -bD / 2 + 125;
    box(4, 45, 45, "dark", 3, cpuY, cpuZ, board);                                   // CPU socket
    // RAM sticks, beside the CPU towards the front
    const slots = model.size === "itx" ? 2 : 4;
    for (let i = 0; i < Math.min(model.ram, slots); i++) {
      const z = cpuZ + 72 + i * 11;
      box(40, 133, 7, "ramheat", 21, cpuY + 5, z, board);
      led("ram", box(6, 128, 7.5, "led", 43, cpuY + 5, z, board));
    }
    for (let i = Math.min(model.ram, slots); i < slots; i++) box(8, 140, 6, "dark", 5, cpuY + 5, cpuZ + 72 + i * 11, board);   // empty slots
    // chipset heatsink and PCIe slots
    box(10, 45, 45, "metal", 6, -bH / 2 + 50, cpuZ + 60, board);
    const slotY = cpuY - 95;
    for (let i = 0; i < (model.size === "itx" ? 1 : 3); i++) box(10, 9, 90, "dark", 6, slotY - i * 45, -bD / 2 + 75, board);

    // CPU cooler
    if (model.cooler.type === "aio") {
      cyl(33, 36, "pump", "x", 22, cpuY, cpuZ, board, 12);
      led("cooler", put(new T.TorusGeometry(26, 2.5, 3, 20).rotateY(Math.PI / 2), "led", 41, cpuY, cpuZ, board));
      // radiator: behind the front fans, or under the top fans
      const n = (model.cooler.radiator || 240) / 120, len = n * 124 + 30, top = model.cooler.mount === "top";
      let end;
      if (model.cooler.mount === "side") { box(27, len, 120, "rad", plateFront + 22, y0 + H - 25 - len / 2, D / 2 - 75, pc); end = new T.Vector3(plateFront + 40, y0 + H - 70, D / 2 - 110); }
      else if (top) { box(120, 27, len, "rad", 5, y0 + H - 30 - 14, D / 2 - 90 - (n - 1) * 62, pc); end = new T.Vector3(-40, y0 + H - 60, D / 2 - 90); }
      else { box(120, len, 27, "rad", 0, y0 + H - 25 - len / 2, D / 2 - 6 - 27 - 30, pc); end = new T.Vector3(-30, y0 + H - 60, D / 2 - 75); }
      for (const dy of [-10, 10]) {
        const a = new T.Vector3(bx + 40, by + cpuY + dy, bz + cpuZ), b = end.clone().add(new T.Vector3(0, dy, 0));
        const tube = new T.Mesh(new T.TubeGeometry(new T.QuadraticBezierCurve3(a, new T.Vector3(bx + 90, a.y + 40, (a.z + b.z) / 2), b), 8, 5, 5), DUMMY);
        tube.userData.role = "dark"; pc.add(tube);
      }
    } else if (model.cooler.type === "low") {                                    // low-profile: flat heatsink with a fan on top
      fins(30, 92, 92, 5, "metal", 18, cpuY, cpuZ, board);
      const f = fan(92, "cooler", board); f.rotation.y = Math.PI / 2; f.position.set(48, cpuY, cpuZ);
    } else {
      fins(155, 125, 55, 9, "metal", 82, cpuY + 10, cpuZ, board);                   // tower heatsink
      for (const dz of [-14, 0, 14]) cyl(3, 150, "metal", "x", 78, cpuY - 52, cpuZ + dz, board, 6);   // heat pipes
      box(18, 125, 55, "metal", 160, cpuY + 10, cpuZ, board);                         // top cap
      const where = model.cooler.fan || "front";                                       // which side of the heatsink the fan sits on
      for (const side of where === "both" ? [1, -1] : where === "back" ? [-1] : [1]) { const f = fan(120, "cooler", board); f.position.set(82, cpuY + 10, cpuZ + side * 41); }
    }

    // graphics card in the top slot: PCB edge-on, fans facing down
    if (model.gpu) {
      const L = { high: 330, mid: 260, entry: 190 }[model.gpu.tier], thick = { high: 62, mid: 45, entry: 38 }[model.gpu.tier];
      const gy = slotY - thick / 2 - 6, gz = -bD / 2 + 12 + L / 2;
      const gpu = new T.Group();
      if (open) { gpu.position.set(plateFront + 8 + thick / 2, y0 + 110, back + 12 + L / 2); gpu.rotation.z = Math.PI / 2; pc.add(gpu); }   // flat on the plate, fans facing you
      else { gpu.position.set(0, gy, gz); board.add(gpu); }
      box(125, thick - 8, L, "gpushroud", 70, -4, 0, gpu);                          // shroud
      box(125, 4, L, "metal", 70, thick / 2 - 2, 0, gpu);                           // backplate
      box(4, thick + 8, 18, "metal", 70, 0, -L / 2 - 8, gpu).position.set(70, 0, -L / 2 - 9);   // bracket
      led("gpu", box(2, 8, L * .55, "led", 133, thick / 2 - 14, L * .1, gpu));       // RGB along the top edge
      const fsz = model.gpu.fans === 1 ? 100 : Math.min(95, (L - 30) / model.gpu.fans);
      for (let i = 0; i < model.gpu.fans; i++) {
        const f = fan(fsz, "gpu", gpu); f.rotation.x = Math.PI / 2;
        f.position.set(70, -thick / 2 - 6, -L / 2 + 15 + (L - 30) / model.gpu.fans * (i + .5));
      }
    }

    // case fans: front intake, rear exhaust, top
    const fs = 120, frontZ = D / 2 - 6 - 13;
    for (let i = 0; i < model.fans.front; i++) {
      if (open) { const f = fan(fs, "fans", pc); f.rotation.y = Math.PI / 2; f.position.set(plateFront + (model.cooler.mount === "side" ? 50 : 22), y0 + H - 25 - fs / 2 - i * (fs + 4), D / 2 - 75); }
      else fan(fs, "fans", pc).position.set(0, y0 + H - 25 - fs / 2 - i * (fs + 4), frontZ);
    }
    for (let i = 0; i < (model.fans.bottom || 0); i++) { const f = fan(fs, "fans", pc); f.rotation.x = -Math.PI / 2; f.position.set(25, y0 + t + 15, D / 2 - 80 - i * (fs + 4)); }
    if (model.fans.rear) { const f = fan(fs, "fans", pc); f.rotation.y = Math.PI; f.position.set(-W / 2 + 85, y0 + H - 100, -D / 2 + 17); }
    for (let i = 0; i < model.fans.top; i++) { const f = fan(fs, "fans", pc); f.rotation.x = -Math.PI / 2; f.position.set(5, y0 + H - 17, D / 2 - 90 - i * (fs + 4)); }

    const H_ = y0 + H;
    unitsH = H_ * MM;
    // the open bench is turned so its plate (and the parts on it) faces you; a normal case faces you with its front
    if (open) pc.rotation.y = -Math.PI / 2;
  }
  const leds = consolidate(world, style, spinners);
  return { leds, spinners, world, H: unitsH, target: new T.Vector3(0, unitsH * .5, 0),
    dist: (model.form === "laptop" ? 1.95 : 2.0 + unitsH * .9) * .84 };            // 3.17.2: starts closer to the PC
}


  return { STYLES, buildPc, addFloor, addStudio, SOFT, FLOORS, DESKS, deskId };
}
