/* The Effects Hub (3.18): a big pop-out panel for picking a lighting effect, instead of a long list.
   Category tabs, Favourites and Recently used, a search box (names and moods), a star on every tile, small live
   previews, and the chosen effect's settings in a side section. Clicking a tile tries it live on your devices
   and the 3D PC; Apply keeps it (logged in Change history with Undo); Cancel goes back. Flashing effects ask
   first. Tiles only animate while they're on screen, and nothing animates once the Hub is closed. */
"use strict";

const fxEsc = (t) => String(t ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const FX_BADGES = [["music", "Reacts to music", "sound"], ["screen", "Uses screen", "monitor"], ["flashing", "Flashing", "alert"]];

/* ---------------------------------------------------------------- photosensitivity warning */
async function fxFlashWarning(name) {
  return modal({ title: "This effect flashes",
    body: h("div", h("p", `${name} has sudden bright flashes. If you or anyone nearby is sensitive to flashing lights (for example, photosensitive epilepsy), don't use it.`),
      h("p.small.muted", "You can stop it any time: pick another effect, or press All off.")),
    buttons: [{ label: "Don't use it", value: false }, { label: "I understand, show it", value: true, cls: "primary" }] });
}

/* ---------------------------------------------------------------- palette swatch */
function fxPalSwatch(name, st, custom) {
  const cols = FxLib.palColours(name, st.color, st.color2, custom).map(c => `rgb(${c.map(v => Math.round(v * 255)).join(",")})`);
  return h("i.fx-sw", { style: { background: `linear-gradient(90deg, ${cols.join(", ")})` } });
}

/* ---------------------------------------------------------------- the settings for one effect
   st: a full lighting state. onChange(patch) is called on every change. Simple view shows the basic controls. */
function fxSettings(st, onChange, { custom = null, onCustom = null } = {}) {
  const e = FxLib.BY_NAME[st.effect] || FxLib.BY_NAME["Rainbow Wave"], simple = isSimple();
  const box = h("div.fx-set");
  const set = (k, v) => { st[k] = v; onChange({ [k]: v }); };
  const row = (label, ctl, hint) => h("div.fx-row", h("div.fx-lab", label, hint ? h("span.small.muted", " " + hint) : null), ctl);
  const slider = (id, label, min, max, step, val, fmt, onv) => {
    const out = h("span.fx-val", fmt(val));
    const r = h("input", { type: "range", min, max, step, value: val, "aria-label": label,
      oninput: (ev) => { const v = +ev.target.value; out.textContent = fmt(v); onv(v); } });
    return row(label, h("div.fx-slide", r, out));
  };
  const parts = [];
  if (e.animated) parts.push(slider("speed", "Speed", 0.1, 3, 0.05, st.speed ?? 1, v => v.toFixed(2).replace(/0$/, "") + "×", v => set("speed", v)));
  parts.push(slider("brightness", "Brightness", 5, 100, 1, Math.round((st.brightness ?? 1) * 100), v => v + "%", v => set("brightness", v / 100)));
  if (e.palette) {
    const cur = FxLib.palResolve(st.palette || e.palette);
    const chips = h("div.fx-pals", FxLib.PAL_NAMES.map(p => h("button.fx-pal" + (p === cur ? ".on" : ""), { type: "button", "aria-pressed": p === cur, title: p,
      onclick: () => { set("palette", p); box.replaceWith(fxSettings(st, onChange, { custom, onCustom })); } }, fxPalSwatch(p, st, custom), h("span", p))));
    parts.push(row("Palette", chips));
    if (cur === "Your colours") parts.push(row("Your colours", h("div.fx-cols",
      h("label.fx-colour", h("input", { type: "color", value: st.color || "#00c8ff", oninput: ev => set("color", ev.target.value) }), "Colour 1"),
      h("label.fx-colour", h("input", { type: "color", value: st.color2 || "#ff00a0", oninput: ev => set("color2", ev.target.value) }), "Colour 2"))));
    if (cur === "Custom") parts.push(row("Custom palette", fxCustomBuilder(custom, (cols) => { custom = cols; onCustom && onCustom(cols); onChange({ custom: cols }); }), "2 to 5 colours"));
  }
  if (e.direction) parts.push(row("Direction", h("select", { "aria-label": "Direction", onchange: ev => set("direction", ev.target.value) },
    FX_META.directions.map(d => h("option", { selected: (st.direction || e.direction) === d }, d)))));
  for (const p of e.params) {
    if (simple && !p.simple) continue;
    const v = st[p.id] ?? p.default;
    if (p.kind === "colour") parts.push(row(p.label, h("label.fx-colour", h("input", { type: "color", value: v, oninput: ev => set(p.id, ev.target.value) }), h("span.mono.small", v))));
    else if (p.kind === "choice") parts.push(row(p.label, h("div.seg", p.choices.map(c => h("button" + (c === v ? ".on" : ""), { type: "button", "aria-pressed": c === v,
      onclick: (ev) => { set(p.id, c); ev.currentTarget.parentElement.querySelectorAll("button").forEach(b => { b.classList.toggle("on", b === ev.currentTarget); b.setAttribute("aria-pressed", b === ev.currentTarget); }); } }, c)))));
    else parts.push(slider(p.id, p.label, p.min, p.max, p.step, v, x => (Number.isInteger(p.step) && p.step >= 1 ? Math.round(x) : (+x).toFixed(2)) + (p.unit || ""), x => set(p.id, x)));
  }
  if (simple && e.params.some(p => !p.simple)) parts.push(h("div.small.muted", "More controls (size, detail, trails…) are in Advanced view."));
  parts.push(h("button.linkbtn.small", { type: "button", onclick: () => { const d = FxLib.defaults(e.name); Object.assign(st, d); onChange(d); box.replaceWith(fxSettings(st, onChange, { custom, onCustom })); } }, "Put this effect's settings back to normal"));
  box.append(...parts);
  return box;
}

function fxCustomBuilder(cols, onDone) {
  cols = FxLib.cleanCustom(cols) || ["#ff2a6d", "#05d9e8", "#b026ff"];
  const wrap = h("div.fx-cols");
  const draw = () => {
    wrap.replaceChildren(...cols.map((c, i) => h("span.fx-cc",
      h("input", { type: "color", value: c, "aria-label": `Colour ${i + 1}`, oninput: ev => { cols[i] = ev.target.value; onDone(cols.slice()); } }),
      cols.length > 2 ? h("button.ibtn", { type: "button", title: "Remove this colour", "aria-label": `Remove colour ${i + 1}`, onclick: () => { cols.splice(i, 1); draw(); onDone(cols.slice()); } }, icon("close")) : null)),
    cols.length < 5 ? h("button.btn.sm", { type: "button", onclick: () => { cols.push("#ffffff"); draw(); onDone(cols.slice()); } }, "+ Add colour") : null);
  };
  draw();
  return wrap;
}

/* ---------------------------------------------------------------- the Hub */
const EffectsHub = {
  el: null,
  async open() {
    if (this.el) return;
    let L;
    try { L = await App.api.light_state(); } catch { L = null; }
    if (!L) { toast("Lighting isn't ready yet", true); return; }
    this.L = L;
    this.saved = Object.assign({}, L.state);                     // what Cancel goes back to
    this.st = Object.assign({}, L.state);
    this.custom = L.custom_palette || null;
    this.fav = (L.hub && L.hub.favourites) || [];
    this.recent = (L.hub && L.hub.recent) || [];
    this.previewing = false;
    this.tab = FxLib.BY_NAME[this.st.effect] && FxLib.BY_NAME[this.st.effect].category && FX_META.categories.includes(FxLib.BY_NAME[this.st.effect].category)
      ? FxLib.BY_NAME[this.st.effect].category : "All";
    this.query = "";
    // tiles: a small pretend rig with its three fans side by side, so waves and spins read clearly at tile size
    this.tileSpace = FxLib.space(FxLib.pieces(FxLib.DEMO_DEVICES.map(d => d.key === "Demo fan hub" ? Object.assign({}, d, { zones: [{ name: "Channel 1", leds: 36, per: 12 }] }) : d),
      { "Demo fan hub|Channel 1#0": { x: -0.5, y: 0.62, z: 0 }, "Demo fan hub|Channel 1#1": { x: 0, y: 0.62, z: 0 }, "Demo fan hub|Channel 1#2": { x: 0.5, y: 0.62, z: 0 },
        "Demo strip|Strip#0": { x: 0, y: 0.25, z: 0 } }));
    // the big picture: your real lights, showing exactly what RigLab sends them (the preview runs on them too)
    this.diagram = new LightDiagram.Diagram({ compact: true });
    this.diagram.setDevices(L.devices || []);
    this.diagram.start();
    this.search = h("input.fx-search", { type: "search", placeholder: "Search effects - try calm, music or fire", "aria-label": "Search effects",
      oninput: (ev) => { this.query = ev.target.value; this.drawGrid(); } });
    this.tabs = h("div.fx-tabs", { role: "tablist" });
    this.grid = h("div.fx-grid", { role: "list" });
    this.side = h("div.fx-side");
    this.foot = h("div.fx-foot");
    this.notes = h("div.fx-notes");
    this.el = h("div.fx-hub-bg", { onclick: (ev) => { if (ev.target === this.el) this.cancel(); } },
      h("section.fx-hub", { role: "dialog", "aria-modal": "true", "aria-label": "Effects" },
        h("header.fx-head", h("h2", icon("light"), "Effects"), this.search,
          h("button.ibtn.fx-x", { title: "Close (puts your effect back)", "aria-label": "Close", onclick: () => this.cancel() }, icon("close"))),
        this.tabs, this.notes,
        h("div.fx-body", h("div.fx-left", this.grid), this.side),
        this.foot));
    this.key = (ev) => { if (ev.key === "Escape") this.cancel(); };
    document.addEventListener("keydown", this.key);
    document.body.append(this.el);
    // narrow layout (settings under the tiles) from the Hub's real width, which includes the text-size zoom
    const hubEl = this.el.querySelector(".fx-hub");
    this.ro = new ResizeObserver(() => hubEl.classList.toggle("fx-narrow", hubEl.clientWidth < 760));
    this.ro.observe(hubEl);
    this.io = new IntersectionObserver(es => es.forEach(x => x.target._vis = x.isIntersecting), { root: this.grid, rootMargin: "60px" });
    this.drawNotes(); this.drawTabs(); this.drawGrid(); this.drawSide(); this.drawFoot();
    this.search.focus();
    this.loop();
  },
  drawNotes() {
    const L = this.L, bits = [];
    if (L.upgrade_note) bits.push(banner("info", "info", `Your old effect '<b>${fxEsc(L.upgrade_note.old)}</b>' has been upgraded to '<b>${fxEsc(L.upgrade_note.new)}</b>'.`,
      h("button.btn.sm", { onclick: async () => { await App.api.light_note_seen(); L.upgrade_note = null; this.drawNotes(); } }, "OK")));
    for (const n of L.notes || []) bits.push(banner("warn", "alert", fxEsc(n)));
    this.notes.replaceChildren(...bits);
  },
  drawTabs() {
    const tabs = ["Favourites", "Recently used", "All", ...FX_META.categories];
    this.tabs.replaceChildren(...tabs.map(t => h("button.chip" + (t === this.tab ? ".on" : ""), { role: "tab", "aria-selected": t === this.tab,
      onclick: () => { this.tab = t; this.query = ""; this.search.value = ""; this.drawTabs(); this.drawGrid(); } },
      t === "Favourites" ? icon("star") : null, t, t === "Favourites" ? h("span.fx-count", String(this.fav.length)) : null)));
  },
  list() {
    if (this.query.trim()) return FxLib.search(this.query);              // searching looks through everything
    if (this.tab === "All") return FxLib.EFFECTS.map(e => e.name);
    return FxLib.search("", { favourites: this.fav, recent: this.recent, category: this.tab });
  },
  drawGrid() {
    this.io && this.io.disconnect();
    const names = this.list();
    if (!names.length) {
      this.grid.replaceChildren(h("div.fx-empty", this.query ? `No effects match "${this.query}". Try a mood like calm, party or music.`
        : this.tab === "Favourites" ? "No favourites yet. Click the ☆ on any effect to keep it here." : "Effects you apply will show up here."));
      return;
    }
    this.grid.replaceChildren(...names.map(n => this.tile(n)));
  },
  tile(name) {
    const e = FxLib.BY_NAME[name], cv = h("canvas.fx-cv", { "aria-hidden": "true" });
    const fav = this.fav.includes(name);
    const badges = FX_BADGES.filter(([k]) => e[k]).map(([k, label, ic]) => h("span.fx-badge." + k, icon(ic), label));
    const el = h("div.fx-tile" + (name === this.st.effect ? ".on" : ""), { role: "listitem" },
      h("button.fx-pick", { type: "button", "aria-label": `${name}: ${e.desc}`, "aria-pressed": name === this.st.effect, onclick: () => this.pick(name) },
        cv, h("div.fx-name", name), h("div.fx-desc", e.desc), badges.length ? h("div.fx-badges", badges) : null),
      h("button.fx-star" + (fav ? ".on" : ""), { type: "button", title: fav ? "Remove from favourites" : "Add to favourites", "aria-label": (fav ? "Remove " : "Add ") + name + (fav ? " from" : " to") + " favourites",
        "aria-pressed": fav, onclick: (ev) => { ev.stopPropagation(); this.star(name); } }, fav ? "★" : "☆"));
    cv._fx = name;
    cv._clock = FxLib.clock();
    this.io && this.io.observe(cv);
    return el;
  },
  async star(name) {
    const on = !this.fav.includes(name);
    try { const r = await App.api.light_favourite(name, on); this.fav = r.favourites || this.fav; } catch { /* preview mode */ }
    this.drawTabs(); this.drawGrid();
  },
  async pick(name) {
    const e = FxLib.BY_NAME[name];
    if (e.flashing && !(await fxFlashWarning(name))) return;
    const savedFor = (this.L.fx_settings || {})[name] || {};
    this.st = Object.assign({ brightness: this.st.brightness ?? 1, color: this.st.color, color2: this.st.color2 }, FxLib.defaults(name), savedFor, { effect: name });
    this.grid.querySelectorAll(".fx-tile").forEach(t => { const on = t.querySelector(".fx-name").textContent === name; t.classList.toggle("on", on); t.querySelector(".fx-pick").setAttribute("aria-pressed", on); });
    this.preview();
    this.drawSide(); this.drawFoot();
  },
  preview() {
    clearTimeout(this.pt);
    this.previewing = true;
    this.pt = setTimeout(() => { App.api.light_preview(Object.assign({}, this.st, this.custom ? { custom: this.custom } : {})).catch(() => {}); }, 60);
  },
  drawSide() {
    const e = FxLib.BY_NAME[this.st.effect] || FxLib.BY_NAME["Rainbow Wave"];
    const badges = FX_BADGES.filter(([k]) => e[k]).map(([k, label, ic]) => h("span.fx-badge." + k, icon(ic), label));
    this.side.replaceChildren(
      h("div.fx-big", this.diagram.el),
      h("div.fx-side-head", h("h3", e.name), h("div.small.muted", e.desc), badges.length ? h("div.fx-badges", badges) : null,
        h("div.small.faint", "The picture shows what your real lights are showing right now.")),
      fxSettings(this.st, () => { this.preview(); this.drawFoot(); }, { custom: this.custom, onCustom: (c) => { this.custom = c; } }));
  },
  drawFoot() {
    const changed = JSON.stringify(this.st) !== JSON.stringify(this.saved);
    this.foot.replaceChildren(
      h("div.small.muted", changed ? h("span", icon("eye"), ` Trying ${this.st.effect} on your lights - Apply to keep it.`) : `Now showing: ${this.saved.effect}`),
      h("div.spacer"),
      h("button.btn", { onclick: () => this.cancel() }, changed ? "Cancel" : "Close"),
      h("button.btn.primary", { disabled: !changed, onclick: () => this.apply() }, icon("check"), "Apply"));
  },
  async apply() {
    const st = Object.assign({}, this.st, this.custom ? { custom: this.custom } : {});
    try { await App.api.light_set(st); } catch (x) { toast(String(x), true); return; }
    toast(`${this.st.effect} is on - Undo is in Change history`);
    this.saved = Object.assign({}, this.st);
    this.close();
  },
  async cancel() {
    if (this.previewing) { try { await App.api.light_preview(null); } catch { /* preview mode */ } }
    this.close();
  },
  close() {
    cancelAnimationFrame(this.raf);
    if (this.diagram) { this.diagram.stop(); this.diagram = null; }
    clearTimeout(this.pt);
    this.io && this.io.disconnect();
    this.ro && this.ro.disconnect();
    if (this.key) document.removeEventListener("keydown", this.key);
    if (this.el) this.el.remove();
    this.el = null;
    const page = App.page;                                     // the page that's open (Lighting or Home) refreshes
    if (page && page.hubClosed) page.hubClosed();
  },
  /* animation: the big preview every frame; tiles ~15 times a second, only the ones on screen, a few per frame */
  loop() {
    let last = 0, turn = 0;
    const step = (ms) => {
      if (!this.el || !document.body.contains(this.el)) return;
      const t = ms / 1000;
      if (ms - last > 80) {                                                       // tiles: a third of them each time, ~4 times a second each
        last = ms;
        const vis = [...this.grid.querySelectorAll("canvas.fx-cv")].filter(c => c._vis);
        const per = Math.max(1, Math.ceil(vis.length / 3));
        for (let i = 0; i < per && vis.length; i++) {
          const cv = vis[(turn + i) % vis.length], n = cv._fx, s = Object.assign(FxLib.defaults(n), (this.L.fx_settings || {})[n] || {});
          const ph = cv._clock({ effect: n, speed: s.speed }, t);
          FxLib.drawRig(cv, this.tileSpace, FxLib.renderAvg(n, this.tileSpace, ph, s, { hour: FxLib.nowHour(), inputs: FxLib.previewInputs(ph), c1: this.st.color, c2: this.st.color2, custom: this.custom }),
            { bg: "#07090e", dot: 1.5, glow: false });
        }
        turn += per;
      }
      this.raf = requestAnimationFrame(step);
    };
    this.raf = requestAnimationFrame(step);
  },
};

/* ---------------------------------------------------------------- Layout (Advanced view): drag lights round the PC
   The same picture as everywhere else; drag a fan, strip or zone to where it really is, so waves travel the right
   way. Saved straight away (Undo is in Change history). */
function fxLayoutView(page) {
  const V = {};
  V.diagram = page.diagramFor({ move: true, onMove: (moved) => { page.moved = moved; clearTimeout(V.t); V.t = setTimeout(() => App.api.light_space_save(moved), 250); }, onPick: null });
  V.el = h("div.card", { style: { padding: "14px" } },
    h("div.row.wrap", { style: { marginBottom: "10px", gap: "10px" } }, h("h3", { style: { margin: 0 } }, "Where your lights are"), h("div.spacer"),
      h("button.btn.sm.ghost", { onclick: async () => { await App.api.light_space_save(null); page.moved = {}; V.diagram.moved = {}; V.diagram.setDevices(page.st.devices, {}); toast("Lights put back where RigLab placed them"); } }, "Put all back")),
    V.diagram.el,
    h("div.small.muted.mt", "Your PC from its glass side (front on the right), with the desk in front. Effects use these places: a wave really travels from one light to the next in the order you see here. For fans, it's quickest to pick Front, Back, Top or Bottom under Devices & setup."));
  return V;
}
