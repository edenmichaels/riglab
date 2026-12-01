/* Home's small rules, kept apart from drawing so they can be tested (tests/test_home.py runs them in Node).
   greeting · favourites (unlimited, ordered) · which lighting preview to show (3D, 2D or off) */
"use strict";
(function (root) {
  /* "Good morning, Eden". Never "null", never blank: a name override from Settings wins, then the Windows
     account's first name, then no name at all ("Good evening"). */
  function greeting(date, override, windowsName) {
    const hr = date.getHours();
    const part = hr < 5 ? "Good evening" : hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening";
    const name = cleanName(override) || cleanName(windowsName);
    return name ? `${part}, ${name}` : part;
  }
  function cleanName(n) {
    if (n === null || n === undefined) return "";
    let s = String(n).trim();
    if (!s || /^(null|undefined|none|nan|user|admin|administrator|owner|default|guest)$/i.test(s)) return "";
    if (s.includes("@")) s = s.split("@")[0];               // a Microsoft-account email: use the bit before @
    s = s.split(/[\s._]+/)[0];                              // first name only
    s = s.replace(/[^\p{L}\p{N}'-]/gu, "");
    if (!s || /^\d+$/.test(s)) return "";
    return (s[0].toUpperCase() + s.slice(1)).slice(0, 24);
  }

  /* Favourites: unlimited, ordered, no repeats, only real tools. */
  const Fav = {
    clean(list, known) {
      const out = [];
      for (const id of Array.isArray(list) ? list : []) {
        if (typeof id === "string" && !out.includes(id) && (!known || known.includes(id))) out.push(id);
      }
      return out;
    },
    add(list, id) { return list.includes(id) ? list.slice() : [...list, id]; },
    remove(list, id) { return list.filter(x => x !== id); },
    move(list, from, to) {
      const out = list.slice();
      if (from < 0 || from >= out.length) return out;
      const [x] = out.splice(from, 1);
      out.splice(Math.max(0, Math.min(to, out.length)), 0, x);
      return out;
    },
  };

  /* Which lighting preview: the setting asks for 3D, 2D or Off. 3D falls back to 2D when the PC can't draw 3D
     (no WebGL, a software-only graphics driver, too slow) or when "Reduce animations" is on. */
  function choosePreview(setting, env) {
    const s = migratePreview(setting);
    if (s === "off") return { mode: "off", why: "" };
    if (s === "2d") return { mode: "2d", why: "" };
    if (env.reduceMotion) return { mode: "2d", why: "Reduce animations is on, so the still 2D picture is shown." };
    if (!env.webgl) return { mode: "2d", why: "This PC's graphics can't show the 3D model here, so the 2D picture is shown." };
    if (env.softwareGpu) return { mode: "2d", why: "Windows is drawing graphics without the graphics card right now, so the 2D picture is shown." };
    if (env.tooSlow) return { mode: "2d", why: "The 3D model was running slowly on this PC, so the 2D picture is shown." };
    return { mode: "3d", why: "" };
  }
  /* settings from 3.13 stored rig_preview as true/false */
  function migratePreview(v) {
    if (v === false || v === "off") return "off";
    if (v === "2d") return "2d";
    return "3d";
  }

  const api = { greeting, cleanName, Fav, choosePreview, migratePreview };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else Object.assign(root, { HomeLogic: api });
})(typeof window !== "undefined" ? window : globalThis);
