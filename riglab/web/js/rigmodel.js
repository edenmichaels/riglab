/* Hardware → 3D model description. Pure logic, no drawing, so it can be tested and improved on its own
   (tests/test_home.py runs it in Node). rig3d.js draws whatever this returns; the 2D picture uses it too.

   In (from RigLab's detection, api.rig_hardware(); every field may be missing):
     { laptop, board: "TUF GAMING B650-PLUS WIFI", gpus: ["NVIDIA GeForce RTX 4070 SUPER", ...],
       ram_sticks: 2, fans: [{name, rpm}], pump: true/false,
       lights: [{name, type: "Motherboard"|"Gpu"|"Dram"|"Ledstrip"|"Cooler"|"Fan"|"Keyboard"|"Speaker"|"Mouse"|...,
                 zones: [{name, leds}]}] }
   Out:
     { form: "tower"|"laptop", size: "atx"|"matx"|"itx", gpu: null|{tier, fans, length}, cooler: {type, radiator?},
       fans: {front, rear, top}, ram: n, parts: {part: [device names]}, peripherals: {keyboard, speakers, mouse},
       notes: [plain-English lines saying what was guessed] } */
"use strict";
(function (root) {
  const LIT_PARTS = ["fans", "strip", "ram", "board", "gpu", "cooler", "keyboard", "speakers", "mouse", "laptop_kb"];

  function boardSize(board) {
    const b = String(board || "").toUpperCase();
    if (!b.trim()) return null;
    if (/\b(MINI-?)?ITX\b|\b[A-Z]?\d{3}I\b|\bX\d{3}\s?I\b|-I\b|\bI\s?(AORUS|GAMING)\b/.test(b)) return "itx";
    if (/M-?ATX|MICRO|\b[A-Z]?\d{3}M\b|\b[A-Z]?\d{3}M-|\bD3HP\b/.test(b)) return "matx";
    return "atx";
  }

  const INTEGRATED = /(intel\(r\)\s*)?(uhd|iris|hd)\s*graphics|radeon\(tm\)\s*graphics|radeon\s*graphics$|vega\s*\d*\s*graphics|radeon\s*\d{3}m\b|microsoft basic/i;
  function gpuTier(name) {
    const n = String(name || "");
    if (!n.trim() || INTEGRATED.test(n)) return null;            // integrated graphics: no card to show
    let m = n.match(/(?:RTX|GTX)\s*(\d)(\d)(\d)0/i);            // NVIDIA 1060, 3080, 4070, 5090…
    if (m) { const t = +m[3]; return t >= 7 ? "high" : t >= 6 ? "mid" : "entry"; }   // 4090 → 9, 3060 → 6
    m = n.match(/RX\s*(\d)(\d)(\d)0/i);                          // AMD RX 6600, 7900, 9070…
    if (m) {
      const series = +m[1], a = +m[2], b = +m[3];
      const t = series >= 9 ? b : a;                             // RX 9070 → 7, RX 7900 → 9
      return t >= 7 ? "high" : t >= 6 ? "mid" : "entry";
    }
    if (/arc\s*[ab]\s*7/i.test(n)) return "mid";
    if (/arc/i.test(n)) return "entry";
    if (/titan|quadro|rtx\s*a\d|radeon pro/i.test(n)) return "high";
    if (/nvidia|geforce|radeon|amd/i.test(n)) return "mid";       // a graphics card we can't place: middle size
    return null;
  }
  const GPU_SHAPE = { high: { fans: 3, length: 1.0 }, mid: { fans: 2, length: 0.78 }, entry: { fans: 1, length: 0.58 } };

  const AIO_NAMES = /lighting node|commander|kraken|capellix|\baio\b|liquid|h1[0-5]0i|elite lcd|pump|icue h\d/i;
  const HUB_NAMES = /lighting node|commander|fan hub|argb hub|led controller/i;

  function partFor(dev, laptop) {
    const t = String(dev.type || "").toLowerCase(), n = String(dev.name || "");
    if (t.includes("keyboard")) return laptop ? "laptop_kb" : "keyboard";
    if (t.includes("speaker")) return "speakers";
    if (t.includes("mouse")) return "mouse";
    if (t.includes("gpu")) return "gpu";
    if (t.includes("dram")) return "ram";
    if (t.includes("cooler")) return "cooler";
    if (t.includes("fan")) return "fans";
    if (HUB_NAMES.test(n) || t.includes("ledstrip")) return "fans";   // e.g. Corsair Lighting Node Pro: fans and strips
    if (t.includes("motherboard")) return "board";
    return null;
  }

  function build(hw) {
    hw = hw || {};
    const notes = [];
    const lights = Array.isArray(hw.lights) ? hw.lights : [];
    const laptop = !!hw.laptop;
    const out = { form: laptop ? "laptop" : "tower", size: "atx", gpu: null, cooler: { type: "air" },
      fans: { front: 0, rear: 0, top: 0 }, ram: 0, parts: {}, peripherals: { keyboard: false, speakers: false, mouse: false }, notes };
    const add = (part, name) => { (out.parts[part] ||= []).includes(name) || out.parts[part].push(name); };

    // lighting devices → parts of the model
    for (const d of lights) {
      const part = partFor(d, laptop);
      if (!part) continue;
      if (part === "fans" && HUB_NAMES.test(d.name || "")) {
        add("fans", d.name);
        if ((d.zones || []).length > 1) add("strip", d.name);          // a second channel usually runs a strip
      } else if (part === "board") {
        add("board", d.name);
        if ((d.zones || []).some(z => /d_?led|argb|addressable|header/i.test(z.name || "") && (z.leds || 0) > 0)) add("strip", d.name);
      } else add(part, d.name);
    }
    out.peripherals.keyboard = !laptop && !!out.parts.keyboard;
    out.peripherals.speakers = !!out.parts.speakers;
    out.peripherals.mouse = !!out.parts.mouse;

    if (laptop) {
      const gpus = (hw.gpus || []).map(gpuTier).filter(Boolean);
      out.gpu = gpus.length ? { tier: gpus[0], fans: 0, length: 0 } : null;
      notes.push("This looks like a laptop, so a laptop is shown.");
      return out;
    }

    // case size from the motherboard name
    const sz = boardSize(hw.board);
    out.size = sz || "atx";
    notes.push(sz ? `Case size from your motherboard (${{ atx: "ATX", matx: "Micro-ATX", itx: "Mini-ITX" }[sz]}).`
                  : "Motherboard size unknown, so a normal mid-tower is shown.");

    // graphics card: the biggest one found
    const tiers = (hw.gpus || []).map(gpuTier).filter(Boolean);
    const best = ["high", "mid", "entry"].find(t => tiers.includes(t));
    out.gpu = best ? { tier: best, ...GPU_SHAPE[best] } : null;
    if (!best) notes.push((hw.gpus || []).length ? "Only built-in graphics found, so no graphics card is shown." : "No graphics card detected.");

    // cooler: liquid (AIO) if a pump or an AIO/lighting hub is found, otherwise an air cooler
    const fans = Array.isArray(hw.fans) ? hw.fans : [];
    const pump = !!hw.pump || fans.some(f => /pump/i.test(f.name || "")) || lights.some(d => AIO_NAMES.test(d.name || ""));
    if (pump) {
      out.cooler = { type: "aio", radiator: out.size === "atx" ? 360 : 240 };   // the pump head lights up if a Cooler device exists
    } else {
      out.cooler = { type: "air" };
      notes.push("No liquid cooler found, so an air cooler is shown.");
    }

    // case fans: spinning fan readings (not the CPU fan, pump or graphics card) and fans on lighting hubs
    const spinning = fans.filter(f => (f.rpm || 0) > 0 && !/pump|cpu|gpu|graphics/i.test(f.name || "")).length;
    let lit = 0;
    for (const d of lights) {
      if (!HUB_NAMES.test(d.name || "") && !/fan/i.test(d.type || "")) continue;
      const zones = (d.zones || []).filter(z => (z.leds || 0) > 0);
      lit += zones.length ? Math.max(1, Math.round((zones[0].leds || 0) / 16)) : 0;   // first channel: about 16 LEDs a fan
    }
    let total = Math.max(spinning, lit);
    if (!total) { total = 3; notes.push("Case fans couldn't be counted, so 3 are shown."); }
    const max = { atx: 6, matx: 5, itx: 3 }[out.size];
    total = Math.min(total, max);
    const frontMax = out.size === "itx" ? 2 : 3;
    const front = out.cooler.type === "aio" ? Math.min(frontMax, Math.max(2, total - 1)) : Math.min(frontMax, Math.max(1, total - 1));
    const rear = total > front ? 1 : 0;
    out.fans = { front, rear, top: Math.max(0, Math.min(out.size === "itx" ? 0 : 3, total - front - rear)) };

    // memory sticks
    const slots = out.size === "itx" ? 2 : 4;
    const sticks = parseInt(hw.ram_sticks, 10);
    out.ram = Number.isFinite(sticks) && sticks > 0 ? Math.min(sticks, slots) : 2;
    if (!(sticks > 0)) notes.push("Memory sticks couldn't be counted, so 2 are shown.");

    if (!lights.length) notes.push("No RGB devices found yet, so the model's lights stay off.");
    return out;
  }

  /* ---------------- 3.16: the looks, floors and "my PC's parts" choices (Settings → Themes) ----------------
     Pure data and logic here so Settings can list them without loading three.js, and tests can check them. */
  const LOOKS = [
    ["neon", "Neon night", "Dark, smooth shapes with glowing RGB. Matches RigLab's dark themes."],
    ["linework", "Linework polygon", "Low-poly shapes with every edge drawn as a fine line, like a technical sketch."],
    ["studio", "Clean studio", "Bright, soft and tidy, like a product photo. White case and softer lights."],
    ["holo", "Hologram", "See-through glowing outlines, like a sci-fi scan. The lightest to draw."],
    ["toon", "Cartoon", "Bold flat colours with dark outlines, like a game. Very clear at small sizes."],
    ["blueprint", "Blueprint", "White lines on blue paper, like a design drawing."],
    ["chrome", "Chrome & glass", "Shiny metal with reflections, like a showpiece."],
  ];
  const FLOORS = [["theme", "Theme colour"], ["oak", "Light oak"], ["walnut", "Walnut"], ["black", "Black"],
    ["white", "White"], ["grey", "Grey"], ["navy", "Navy"]];
  // every choice also has "auto" = use what RigLab detected
  const BUILD_OPTIONS = {
    case: ["Case", [["full", "Full tower"], ["atx", "ATX mid-tower"], ["matx", "Micro-ATX"], ["itx", "Mini-ITX"], ["open", "Open test bench"]]],
    cooler: ["CPU cooler", [["air", "Air tower"], ["low", "Low-profile air"], ["aio240", "Liquid 240 mm"], ["aio360", "Liquid 360 mm"]]],
    fanpos: ["Cooler fan", [["front", "Front"], ["back", "Back"], ["both", "Both sides"]]],
    fans: ["Case fans", [["quiet", "Just 1"], ["standard", "Front + back"], ["airflow", "Front, back + top"], ["max", "Every slot"]]],
    gpu: ["Graphics card", [["high", "Big (3 fans)"], ["mid", "Medium (2 fans)"], ["entry", "Small (1 fan)"], ["none", "None"]]],
  };
  const lookId = (v) => LOOKS.some(l => l[0] === v) ? v : "neon";
  const floorId = (v) => FLOORS.some(f => f[0] === v) ? v : "theme";
  /* keep only known choices (anything else, or a missing setting, means "auto") */
  function cleanBuild(b) {
    const out = {};
    if (b && typeof b === "object") for (const [k, [, list]] of Object.entries(BUILD_OPTIONS))
      if (list.some(o => o[0] === b[k])) out[k] = b[k];
    return out;
  }
  /* the detected model, described as choices */
  function detectedBuild(m) {
    const f = m.fans || {}, n = (f.front || 0) + (f.rear || 0) + (f.top || 0);
    return { case: m.size || "atx", cooler: m.cooler && m.cooler.type === "aio" ? (m.cooler.radiator === 360 ? "aio360" : "aio240") : "air",
      fanpos: "front", fans: n <= 1 ? "quiet" : f.top ? (n >= 6 ? "max" : "airflow") : "standard", gpu: m.gpu ? m.gpu.tier : "none" };
  }
  /* the detected model + the user's choices -> what the 3D picture draws. Real parts limits are kept:
     a Mini-ITX case or the open bench can't hold a 360 mm radiator, small cases have fewer fan spots, and so on.
     Keyboards, speakers and mice are not drawn - they are listed beside the picture instead (extras). */
  function customise(base, choices) {
    const m = JSON.parse(JSON.stringify(base || build({})));
    m.peripherals = { keyboard: false, speakers: false, mouse: false };
    if (m.form === "laptop") return m;
    const c = { ...detectedBuild(m), ...cleanBuild(choices) };
    const k = c.case, open = k === "open", small = k === "itx" || open;
    m.caseKind = k; m.size = k === "full" ? "atx" : open ? "itx" : k;
    const frontMax = small ? 2 : 3, topMax = small ? 1 : k === "matx" ? 2 : 3;
    const detectedFans = !(choices && choices.fans) && !(choices && choices.case);
    let front = { quiet: 0, standard: small ? 1 : 2, airflow: frontMax, max: frontMax }[c.fans];
    let top = { quiet: 0, standard: 0, airflow: small ? 0 : 2, max: topMax }[c.fans];
    let rear = 1;
    if (detectedFans && base && base.fans) ({ front, top, rear } = base.fans);       // nothing chosen: keep the counted fans
    if (open) { front = c.fans === "quiet" ? 1 : 2; top = 0; rear = 0; }           // the bench has one column of 1 or 2 fans
    if (c.cooler.startsWith("aio")) {
      const size = small ? 240 : c.cooler === "aio360" ? 360 : 240;                // 360 mm won't fit a small case
      const mount = open ? "side" : size === 240 && !small ? "top" : "front";
      m.cooler = { type: "aio", radiator: size, mount };
      if (open) front = 2;
      else if (mount === "top") top = Math.max(top, size / 120);
      else front = Math.max(front, size / 120);
    } else m.cooler = { type: c.cooler, fan: c.fanpos };
    m.fans = { front: Math.min(front, frontMax), rear, top: Math.min(top, topMax) };
    if (m.cooler.mount === "top") m.fans.top = Math.max(m.fans.top, m.cooler.radiator / 120);
    if (m.cooler.mount === "front") m.fans.front = Math.max(m.fans.front, m.cooler.radiator / 120);
    m.gpu = c.gpu === "none" ? null : { tier: c.gpu, ...GPU_SHAPE[c.gpu] };
    m.ram = Math.min(m.ram || 2, small ? 2 : 4);
    return m;
  }
  /* lit devices that aren't part of the PC: shown as a list with a live light bar each */
  const EXTRA_KINDS = { keyboard: ["Keyboard", 12], speakers: ["Speakers", 6], mouse: ["Mouse", 3] };
  function extras(m) {
    if (!m || m.form === "laptop") return [];
    const out = [];
    for (const [part, [kind, leds]] of Object.entries(EXTRA_KINDS))
      for (const name of (m.parts || {})[part] || []) out.push({ part, name, kind, leds });
    return out;
  }

  const api = { build, gpuTier, boardSize, partFor, LIT_PARTS, LOOKS, FLOORS, BUILD_OPTIONS, lookId, floorId, cleanBuild,
    detectedBuild, customise, extras };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else Object.assign(root, { RigModel: api });
})(typeof window !== "undefined" ? window : globalThis);
