/* PC Info, and Free up space (storage clean-up). */
"use strict";

// =================================================================== PC Info
App.pages.explain = {
  async render(el) {
    this.el = el;
    el.append(plainHead("PC Info", "What's inside your PC, what each part does, and what it's good for.",
      "PC summary", "A plain-English summary of the hardware inventory. Full specs are on the Hardware page."),
      h("div", { style: { margin: "-8px 0 12px" } }, colourKey({ grey: false, label: "What do the coloured dots mean?" })));
    const box = h("div.card", h("div.empty", h("div.spinner"), h("div.mt", "Reading your hardware… (a few seconds)")));
    el.append(box);
    let r;
    try { r = await App.api.explain_pc(); } catch (e) { box.replaceChildren(h("div.empty", "RigLab couldn't read your hardware: " + e)); return; }
    if (!document.body.contains(el)) return;
    if (!r.items.length) { box.replaceChildren(h("div.empty", "RigLab couldn't read your hardware yet.")); return; }
    box.replaceChildren(...r.items.map(i => h("div.explain-item",
      h("div.icon-badge", icon(i.icon)), i.state === "none" ? h("span", { style: { width: "12px" } }) : dot(i.state, (XD.legend || {})[i.state]),
      h("div", { style: { minWidth: 0 } }, h("div.tl-name", i.title), h("div", { style: { lineHeight: 1.55, marginTop: "2px" } }, i.say),
        details(isSimple() ? "Show details" : "Technical details", h("pre.log", i.details))))),
      h("div.row.mt", h("button.btn", { onclick: () => go("hardware") }, icon("chip"), "See every detail (Hardware page)")));
  },
};

// =================================================================== Free up space
App.pages.storage = {
  async render(el) {
    this.el = el;
    el.append(plainHead("Free up space", "See what's filling your drives and clear out what you don't need. Your own files only go to the Recycle Bin, so you can get them back.",
      "Storage cleanup", "Drive space, temporary files, old Windows Update downloads and the largest files in your user folders."));
    this.top = h("div.card", h("div.empty", h("div.spinner")));
    this.junkBox = h("div.card.mt");
    this.updBox = h("div.card.mt");
    this.bigBox = h("div.card.mt", { "data-anchor": "big" });
    el.append(this.top, h("div.grid.g2", this.junkBox, this.updBox), this.bigBox);
    this.drawJunk();
    let st;
    try { st = await App.api.storage_state(); } catch (e) { this.top.replaceChildren(h("div.empty", String(e))); return; }
    if (!document.body.contains(el)) return;
    this.st = st;
    this.drawDrives(); this.drawUpdates(); this.drawBig(st.big);
    if (st.big && st.big.running) this.pollBig();
  },
  drawDrives() {
    const d = this.st.drives || [];
    this.top.replaceChildren(cardHead(isSimple() ? "Your drives" : "Drive space", "disk"),
      ...(d.length ? d.map(x => {
        const state = light("disk_free", x.pct_free);
        return h("div.tl-row", dot(state, (XD.legend || {})[state]),
          h("div", { style: { minWidth: 0 } }, h("div.tl-name", x.name), h("div.small.muted", `${fmt.bytes(x.free)} free of ${fmt.bytes(x.total)} · ${lightSay("disk_free", state)}`),
            h("div.bar", { style: { marginTop: "6px", maxWidth: "420px" } }, h("i", { style: { width: (100 - (x.pct_free || 0)) + "%", background: `var(--${state === "none" ? "accent" : state})` } }))));
      }) : [h("div.small.muted", "RigLab couldn't read your drives.")]),
      h("div", { style: { paddingTop: "8px" } }, colourKey()));
  },
  drawJunk() {
    const txt = h("div.small.muted", { style: { minHeight: "1.4em" } }, "");
    this.junkBox.replaceChildren(cardHead("Temporary files", "trash"),
      h("div.sub", "Files Windows and games made for a short time and don't need any more. Your own files are never touched."),
      h("div.row.wrap", { style: { gap: "10px" } },
        actionBtn("junk.scan", async () => { txt.textContent = "Looking…"; const r = await App.api.junk(false); txt.textContent = `${fmt.bytes(r.bytes)} can be freed (${fmt.n(r.files)} files).`; }, { icon: "search", always: true }),
        actionBtn("junk.clean", async () => { txt.textContent = "Cleaning…"; const r = await App.api.junk(true); txt.textContent = `Freed ${fmt.bytes(r.bytes)} (${fmt.n(r.files)} files).`; }, { icon: "trash", always: true })),
      txt);
  },
  drawUpdates() {
    const u = this.st.updates || {};
    const txt = h("div.small.muted", u.files ? `${fmt.bytes(u.bytes)} of old Windows update downloads (${fmt.n(u.files)} files, older than 10 days).` : "No old Windows update downloads to remove.");
    this.updBox.replaceChildren(cardHead("Old Windows update files", "download"),
      h("div.sub", "Windows keeps the downloads for updates it has already installed. They're safe to remove."),
      actionBtn("storage.updates", async () => { const r = await App.api.storage_clean_updates(); toast(r.msg, !r.ok); txt.textContent = r.ok ? `Freed ${fmt.bytes(r.bytes)}.` : r.msg; },
        { icon: "trash", always: true, disabled: !u.files }), txt);
  },
  drawBig(b) {
    const head = cardHead(isSimple() ? "Biggest files in your folders" : "Largest files (user folders)", "folder");
    const sub = h("div.sub", "Looks in Downloads, Desktop, Documents, Videos, Pictures and Music for files over 200 MB.");
    if (!b || (!b.running && !b.files)) {
      this.bigBox.replaceChildren(head, sub, actionBtn("storage.big", () => this.startBig(), { icon: "search", always: true }));
      return;
    }
    if (b.running) {
      this.bigBox.replaceChildren(head, sub, h("div.row", h("div.spinner"), h("span.small.muted", `Looking through your folders… ${Math.round(b.elapsed || 0)} s`)));
      return;
    }
    const files = b.files || [];
    this.bigBox.replaceChildren(head, sub,
      files.length ? h("div", files.map(f => h("div.file-row",
        h("span.pill", f.kind),
        h("div", { style: { minWidth: 0 } }, h("div.nm", { title: f.path }, f.name), h("div.small.muted.nm", { title: f.folder }, f.folder)),
        h("b.mono", fmt.bytes(f.size)),
        h("div.row", { style: { gap: "6px" } },
          h("button.btn.sm", { onclick: () => App.api.storage_show(f.path) }, icon("folder"), "Show"),
          actionBtn("storage.recycle", async () => {
            const yes = await modal({ title: "Move to the Recycle Bin?", body: [h("p", h("b", f.name), ` (${fmt.bytes(f.size)})`), h("p.small.muted", f.folder),
              h("p", "You can put it back from the Recycle Bin. Empty the Recycle Bin to actually free the space.")],
              buttons: [{ label: "Cancel", value: false }, { label: "Move to Recycle Bin", value: true, cls: "primary" }] });
            if (!yes) return;
            const r = await App.api.storage_recycle(f.path);
            toast(r.msg, !r.ok);
            if (r.ok) this.drawBig(await App.api.storage_big_status());
          }, { cls: "sm", label: "Recycle", always: true })))))
        : h("div.small.muted", "No files over 200 MB in your folders."),
      h("div.row.mt", { style: { gap: "10px" } }, h("button.btn.sm", { onclick: () => this.startBig() }, icon("refresh"), "Look again"),
        b.finished ? null : h("span.small.muted", "Stopped after 2 minutes - these are the biggest found so far.")));
  },
  async startBig() { this.drawBig(await App.api.storage_big_start()); this.pollBig(); },
  pollBig() {
    clearTimeout(this.t);
    this.t = setTimeout(async () => {
      if (!document.body.contains(this.el)) return;
      const b = await App.api.storage_big_status();
      this.drawBig(b);
      if (b.running) this.pollBig();
    }, 1000);
  },
};

// =================================================================== Tools: a grid of big tiles, like a phone's home screen
/* Favourites ("pins"): the star on a Tools tile, and the dock along the bottom of Home - one list, in the
   user's order, unlimited (3.15). Saved as ui.pins and logged in Change history, so Undo works. */
const Pins = {
  get() { const p = (App.info.ui || {}).pins; return Array.isArray(p) ? p : [...(window.DEFAULT_PINS || [])]; },
  has(id) { return Pins.get().includes(id); },
  async save(p) {
    const known = (window.FEATURES || []).filter(f => f.tile).map(f => f.id);
    p = HomeLogic.Fav.clean(p, known.length ? known : null);
    (App.info.ui ||= {}).pins = p;
    try { await App.api.ui_set({ pins: p }); } catch { /* preview */ }
    return true;
  },
  add(id) { return Pins.save(HomeLogic.Fav.add(Pins.get(), id)); },
  remove(id) { return Pins.save(HomeLogic.Fav.remove(Pins.get(), id)); },
  move(from, to) { return Pins.save(HomeLogic.Fav.move(Pins.get(), from, to)); },
  async toggle(id) { return Pins.has(id) ? Pins.remove(id) : Pins.add(id); },
};

function toolTile(f, { onPin } = {}) {
  const S = isSimple(), adv = S && f.simple.link, t = f.tile;
  const pinned = Pins.has(f.id), cap = (App.caps || {})[f.id];
  const star = h("button.tile-star" + (pinned ? ".on" : ""), { title: pinned ? "Remove from favourites" : "Add to favourites", "aria-pressed": pinned,
    "aria-label": (pinned ? "Unpin " : "Pin ") + t.short + (pinned ? " from Home" : " to Home"),
    onclick: async (e) => { e.stopPropagation(); if (await Pins.toggle(f.id)) { if (onPin) onPin(); else star.replaceWith(toolTile(f).querySelector(".tile-star")); } } }, icon("star"));
  return h("div.tile" + (adv ? ".tile-adv" : ""), { role: "button", tabIndex: 0, "data-tool": f.id, title: adv ? "An advanced feature - opens in Advanced view" : t.desc,
    onclick: () => openFeature(f), onkeydown: (e) => { if (e.key === "Enter") openFeature(f); } },
    star, h("div.tile-icon", icon(t.icon)), h("div.tile-name", t.short), h("div.tile-desc", t.desc),
    cap && !cap.ok ? h("div.tile-na", { title: cap.why }, dot("none"), " Not supported on your PC") : null,
    adv ? h("div.tile-adv-tag", "Advanced view →") : null);
}

/* 3.13: tools are grouped (window.TOOL_GROUPS). A row of group buttons picks one group or "All"; the choice is
   remembered (ui.tools_group). Favourites (the starred tools - the same ones Home shows) sit at the top. The search
   box looks across every group. Simple view still marks the technical tools "opens in Advanced view". */
App.pages.tools = {
  render(el) {
    this.el = el;
    const F = (window.FEATURES || []).filter(f => f.tile), G = window.TOOL_GROUPS || [];
    el.append(plainHead("Tools", "Everything RigLab can do, in groups. Tap a tool to open it. Tap the star to make it a favourite (it shows on Home too).",
      "Tools", "Grouped tools. Star = favourite (the dock on Home). Search looks in every group."));
    const ui = () => (App.info.ui ||= {});
    let group = G.some(g => g.id === ui().tools_group) ? ui().tools_group : "all", q = "";
    const search = h("input.inp.tools-search", { type: "search", placeholder: "Search tools…", "aria-label": "Search tools",
      oninput: (e) => { q = e.target.value.trim().toLowerCase(); draw(); } });
    const chips = h("div.group-chips", { role: "tablist", "aria-label": "Tool groups" });
    const pick = (id) => { group = id; ui().tools_group = id; try { App.api.ui_set({ tools_group: id }); } catch { /* preview */ } draw(); };
    const drawChips = () => chips.replaceChildren(...[{ id: "all", name: "All", icon: "grid" }, ...G].map(g =>
      h("button.chip" + (group === g.id ? ".on" : ""), { role: "tab", "aria-selected": group === g.id, title: g.desc || "Every tool", onclick: () => pick(g.id) }, icon(g.icon), g.name)));
    const match = (f) => !q || (f.name + " " + f.keywords + " " + f.tile.short + " " + f.tile.desc).toLowerCase().includes(q);
    const grid = (list) => h("div.tile-grid", list.map(f => toolTile(f, { onPin: draw })));
    const draw = () => {
      drawChips();
      const favs = Pins.get().map(id => F.find(f => f.id === id)).filter(Boolean).filter(match);
      const parts = [];
      if (favs.length && !q) parts.push(h("h2.home-h2", icon("star"), " Favourites"), grid(favs));
      const groups = q || group === "all" ? G : G.filter(g => g.id === group);
      for (const g of groups) {
        const list = F.filter(f => f.group === g.id && match(f));
        if (!list.length) continue;
        parts.push(h("section.tool-group", { "data-group": g.id },
          h("h2.home-h2.mt", icon(g.icon), " " + g.name, h("span.small.muted", { style: { marginLeft: "10px", fontWeight: 400 } }, g.desc)), grid(list)));
      }
      if (!parts.length) parts.push(emptyState("search", `No tools match "${q}".`, "Try a shorter word, like fan, clean or speed."));
      this.grid.replaceChildren(...parts);
    };
    if (!App.caps) App.api.capabilities().then(c => { App.caps = c || {}; if (document.body.contains(el)) draw(); }).catch(() => { App.caps = {}; });
    this.grid = h("div");
    el.append(h("div.row.wrap.tools-bar", { style: { gap: "12px", alignItems: "center" } }, chips, search), this.grid);
    draw();
  },
};

// =================================================================== Themes
/* a plain on/off row for appearance choices (no risk, so no ⓘ card) */
function prefRow(title, desc, checked, set) {
  return h("div.opt", h("div", h("div.t", title), h("div.d", desc)),
    switchEl(!!checked, async (v) => { try { await set(v); } catch (e) { toast(String(e), true); } }));
}

App.pages.themes = {
  render(el) {
    el.append(plainHead("Themes", "Pick how RigLab looks. Changes apply straight away and are saved. Green, yellow and red stay easy to read in every theme.",
      "Themes", "Colour palettes and highlight colour. Applies instantly (ui.theme / ui.accent). Licences are in Settings → About."));
    const box = h("div");
    const ui = () => (App.info.ui ||= {});
    const draw = () => {
      const cur = Theme.cur;
      box.replaceChildren(
        h("div.card", cardHead("Theme", "palette"),
          h("div.theme-grid", THEMES.map(([id, name]) => {
            const pvTheme = id === "system" ? (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark") : id;
            return h("button.theme-card" + (cur.theme === id ? ".on" : ""), { "aria-pressed": cur.theme === id, title: name, "data-theme-id": id,
              onclick: () => { ui().theme = id; ui().accent = "theme"; Theme.set({ theme: id, accent: "theme" }); } },
              h("div.theme-pv", { "data-theme": pvTheme }, h("div.side"), h("div.main", h("div.ln"), h("div.ln.m"),
                h("div.dots", h("i", { style: { background: "var(--good)" } }), h("i", { style: { background: "var(--warn)" } }), h("i", { style: { background: "var(--bad)" } }),
                  h("i", { style: { background: "var(--accent)", marginLeft: "auto" } })))),
              h("div.theme-name", { "data-theme": pvTheme }, name, cur.theme === id ? " ✓" : ""));
          }))),
        h("div.card.mt", cardHead("Highlight colour", "sliders"), h("div.sub", "The colour for buttons, links and selected items. 'Theme's own' uses the theme's colour."),
          h("div.row.wrap", { style: { gap: "12px" } }, Object.entries(THEME_ACCENTS).map(([k, l]) => {
            const pal = { theme: ["var(--accent)", "var(--accent-2)"], cyan: ["#36d6ff", "#8f6bff"], violet: ["#a37bff", "#ff5fb8"], emerald: ["#2fe0a0", "#2fb5ff"], amber: ["#ffb636", "#ff6b3d"], crimson: ["#ff4d6d", "#ff9a3d"], ocean: ["#4d8dff", "#36d6ff"], mono: ["#c7cedb", "#7d8799"] }[k];
            const on = (cur.accent || "theme") === k;
            return h("div", { style: { textAlign: "center" } }, h("div.theme-swatch" + (on ? ".on" : ""), { role: "button", tabIndex: 0, title: l, "aria-label": l + " highlight colour", "aria-pressed": on,
              style: { background: k === "theme" ? `linear-gradient(135deg, ${pal[0]} 50%, ${pal[1]} 50%)` : `linear-gradient(135deg, ${pal[0]}, ${pal[1]})` },
              onclick: () => { ui().accent = k; Theme.set({ accent: k }); } }), h("div.small.muted", { style: { marginTop: "4px" } }, k === "theme" ? "Theme's own" : l));
          }))),
        h("div.card.mt", cardHead("Style and effects", "sparkle"),
          h("div.sub", "All of these are light on your PC and stop while RigLab is minimised. 'Reduce animations' (Aa menu) makes them all still."),
          prefRow("Glass cards", "See-through cards over a slow colour background. Uses solid cards on low-power PCs.", ui().style === "glass", async (v) => {
            ui().style = v ? "glass" : "solid"; await App.api.ui_set({ style: ui().style }); const g = Glass.apply();
            if (g.weak) toast("Your PC is low-power, so RigLab keeps solid cards to stay fast.");
          }),
          prefRow("Match app colour to my lighting", "The highlight colour slowly follows your RGB lighting. Green, yellow and red never change, and text stays readable.", !!ui().accent_follow, async (v) => {
            if (v) { const st = await Plan.load(); if (st && st.locked && st.locked.includes("accent_lighting")) { showUpgrade("accent_lighting"); draw(); return; } }
            ui().accent_follow = v; await App.api.ui_set({ accent_follow: v }); AccentFollow.start();
          }),
          h("div.opt", h("div", h("div.t", "Lighting preview on Home"),
              h("div.d", "3D: a model of your PC glowing with your lighting (turns into 2D by itself if your PC can't show 3D, or with Reduce animations). 2D: a flat drawing. Off: no picture.")),
            h("div.seg", ["3d", "2d", "off"].map(v => h("button" + (HomeLogic.migratePreview(ui().rig_preview) === v ? ".on" : ""),
              { "aria-pressed": HomeLogic.migratePreview(ui().rig_preview) === v, onclick: async () => { ui().rig_preview = v; await App.api.ui_set({ rig_preview: v }); draw(); } },
              { "3d": "3D", "2d": "2D", off: "Off" }[v])))),
          HomeLogic.migratePreview(ui().rig_preview) === "3d" ? rigLookSettings(ui, draw) : null,
          prefRow("Logo when RigLab opens", "A short animated logo while RigLab starts. Click to skip it.", (() => { try { return localStorage.getItem("riglab.splash") !== "off"; } catch { return true; } })(), (v) => {
            try { localStorage.setItem("riglab.splash", v ? "on" : "off"); } catch { /* preview */ }
          }),
          App.demo ? null : prefRow("RigLab's own title bar", "Puts the window buttons in RigLab's top bar. Windows Snap (dragging to a screen edge) only works with the normal title bar. Restart RigLab to see it.", !!ui().titlebar, async (v) => {
            ui().titlebar = v; await App.api.ui_set({ titlebar: v }); toast("Restart RigLab to switch title bars.");
          })),
        h("div.card.mt", cardHead("How the status colours look in this theme", "info"), colourKey({ risk: true, label: "Show the colour and risk key" }),
          h("div.small.muted", { style: { marginTop: "8px" } }, "Theme palettes are used under the MIT licence. Credits are in Settings → About.")));
    };
    draw();
    el.append(box);
  },
};


/* 3.16 Settings → Themes: how the 3D PC on Home looks. Desktop or laptop is detected, never chosen here, and
   the lights always copy your real lighting. "Detected" means RigLab's own guess from your hardware. */
function rigLookSettings(ui, redraw) {
  const save = async (k, v) => { ui()[k] = v; await App.api.ui_set({ [k]: v }); redraw(); };
  const look = RigModel.lookId(ui().rig_look), desk = RigModel.floorId(ui().rig_floor), build = RigModel.cleanBuild(ui().rig_build);
  const DESK_SW = { glass: "linear-gradient(135deg,#2a3242,#0b0f17)", carbon: "repeating-linear-gradient(45deg,#2b2f37 0 3px,#15171c 3px 6px)",
    grid: "linear-gradient(#070a12,#070a12) padding-box, repeating-linear-gradient(90deg,#3cdcff 0 1px,transparent 1px 5px)", black: "#0d0f13",
    marble: "linear-gradient(120deg,#eef0f2 40%,#b9c0c8 45%,#eef0f2 52%)", walnut: "linear-gradient(90deg,#5e3d28,#3e2617,#5e3d28)",
    oak: "linear-gradient(90deg,#c89a68,#a87a4b,#c89a68)" };
  if (Date.now() - RigLookDetected.loaded > 20000) {   // find out (now and then) whether it's a laptop / has a liquid cooler
    RigLookDetected.loaded = Date.now();
    App.api.rig_hardware().then(hw => { const m = RigModel.build(hw || {}); RigLookDetected.aio = m.cooler.type === "aio"; RigLookDetected.laptop = m.form === "laptop"; redraw(); }).catch(() => {});
  }
  const setPart = (k, v) => { const b = { ...build }; if (v) b[k] = v; else delete b[k]; save("rig_build", b); };
  const part = (k) => {
    const [label, list] = RigModel.BUILD_OPTIONS[k];
    return h("div.rig-part", h("div.small.muted", label),
      h("div.rig-chips", [["", "Detected"], ...list].map(([v, name]) => h("button.chip" + ((build[k] || "") === v ? ".on" : ""),
        { "aria-pressed": (build[k] || "") === v, onclick: () => setPart(k, v) }, name))));
  };
  return h("div.rig-look-set",
    h("div.opt.col", h("div", h("div.t", "3D PC look"), h("div.d", "How your PC is drawn. It always stands in the same studio, and its fans and lights copy the real ones.")),
      h("div.rig-looks", RigModel.LOOKS.map(([id, name, desc]) => h("button.rig-look" + (id === look ? ".on" : ""),
        { "aria-pressed": id === look, onclick: () => save("rig_look", id) }, h("b", name), h("span.small.muted", desc))))),
    h("div.opt.col", h("div", h("div.t", "Desk"), h("div.d", "What your PC stands on. Shiny desks reflect the PC and its lights.")),
      h("div.rig-chips", RigModel.FLOORS.map(([id, name]) => h("button.chip" + (id === desk ? ".on" : ""), { "aria-pressed": id === desk, onclick: () => save("rig_floor", id) },
        h("i.rig-sw", { style: { background: DESK_SW[id] } }), name)))),
    RigLookDetected.laptop ? h("div.small.muted", "This PC is a laptop, so Home shows a laptop.") : h("div.opt.col", h("div", h("div.t", "My PC's parts"),
        h("div.d", "RigLab guesses these from your hardware. If the picture doesn't match your PC, pick what you really have. Laptops always show a laptop.")),
      h("div.rig-parts", ["case", "cooler", ...(((build.cooler || "") === "air" || (!build.cooler && !RigLookDetected.aio)) ? ["fanpos"] : []), "fans", "gpu"].map(part),
        Object.keys(build).length ? h("button.btn.sm.ghost", { onclick: () => save("rig_build", {}) }, "Use what RigLab detected for everything") : null)));
}
/* 3.17.1: the same choices in a side panel opened from the 3D picture on Home ("Customise"), so the PC changes
   right in front of you. Not a modal: Home stays live behind it. Escape or the X closes it. */
const RigEditor = {
  el: null,
  open(onChange) {
    this.close();
    const ui = () => (App.info.ui ||= {});
    const body = h("div.rig-edit-body");
    const draw = () => {
      if (!this.el) return;
      const mode = HomeLogic.migratePreview(ui().rig_preview);
      body.replaceChildren(
        h("div.opt.col", h("div", h("div.t", "Picture on Home"), h("div.d", "3D: your PC in 3D. 2D: a flat drawing. Off: no picture.")),
          h("div.seg", ["3d", "2d", "off"].map(v => h("button" + (mode === v ? ".on" : ""),
            { "aria-pressed": mode === v, onclick: async () => { ui().rig_preview = v; await App.api.ui_set({ rig_preview: v }); draw(); onChange && onChange(); } },
            { "3d": "3D", "2d": "2D", off: "Off" }[v])))),
        mode === "3d" && LightPreview.mode === "2d" && LightPreview.why ? h("div.banner.warn.small", { style: { display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" } },
          h("span", LightPreview.why, " Your choices below are still saved."),
          !/didn't load|can't show/.test(LightPreview.why) ? h("button.btn.sm.primary", { onclick: async () => { Rig3D.force(true); LightPreview.tooSlow = false; onChange && await onChange(); draw(); } }, "Show 3D anyway") : null) : null,
        mode === "3d" && Rig3D.forced() ? h("div.small.muted", "3D is forced on for this PC. ",
          h("button.linkbtn", { onclick: async () => { Rig3D.force(false); onChange && await onChange(); draw(); } }, "Let RigLab decide again")) : null,
        mode === "3d" ? rigLookSettings(ui, () => { draw(); onChange && onChange(); })
          : h("div.small.muted", "Pick 3D to choose a look, a desk and your PC's parts."));
    };
    this.key = (e) => { if (e.key === "Escape") this.close(); };
    document.addEventListener("keydown", this.key);
    this.el = h("aside.rig-edit", { role: "dialog", "aria-label": "Customise your 3D PC" },
      h("div.rig-edit-head", icon("palette"), h("b", "Customise your 3D PC"),
        h("button.ibtn", { title: "Close", "aria-label": "Close", onclick: () => this.close(), style: { marginLeft: "auto" } }, icon("close"))),
      h("div.small.muted", "Changes show straight away and are saved. Undo works too."),
      body);
    document.body.append(this.el);
    draw();
    this.el.querySelector(".ibtn").focus();
  },
  close() {
    if (this.key) document.removeEventListener("keydown", this.key);
    this.key = null;
    if (this.el) { this.el.remove(); this.el = null; }
  },
};
/* whether the detected PC has a liquid cooler (so "Cooler fan" only shows for air towers); filled in once */
const RigLookDetected = { aio: false, laptop: false, loaded: 0 };
