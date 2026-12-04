/* Home (3.15): three open areas instead of many boxes.
     welcome (left)   - greeting, the health dial and a few plain-words facts, stretching to the bottom
     lighting (right) - the 3D model of this PC playing the real lighting, with on/off and a quick effect picker
     favourites dock  - along the bottom: unlimited, drag to reorder, × to remove, + to add (same list as Tools)
   On narrow windows the lighting area moves under the welcome area. */
"use strict";

const MAIN_PRESETS = ["gaming", "balanced", "quiet", "power_saver"];
const QUICK_EFFECTS = ["Static Colour", "Breathing", "Rainbow Wave", "Aurora", "Colour Cycle"];

App.pages.home = {
  render(el) {
    this.el = el;
    const ui = App.info.ui || {};
    this.notes = h("div.home-notes");
    this.hello = h("h1.home-hello");
    this.drawHello();
    this.issue = h("div.home-issue");
    this.facts = h("div.home-facts");
    this.mode = h("div.home-mode", { "data-anchor": "presets" });
    this.month = h("div.home-month");
    this.preview = h("div.home-preview");
    this.lightRow = h("div.home-light-row");
    this.effects = h("div.home-effects");
    this.demoPick = App.demo ? h("div.home-demo-pc") : null;
    this.dock = h("div.home-dock");
    el.append(this.notes, h("div.home-wrap", h("div.home3",
      h("section.home-welcome", { "aria-label": "Welcome" },
        this.hello,
        h("div.home-health", healthDial({ link: true, size: 190 }), h("div.home-health-side", this.issue, this.facts)),
        this.mode, this.month,
        h("div.home-more", h("button.btn.ghost.sm", { onclick: () => go("dashboard") }, "More about my PC's health →"), colourKey())),
      h("aside.home-lighting", { "aria-label": "Lighting" },
        h("div.home-sec-title", icon("light"), "Lighting",
          h("button.btn.sm.ghost", { onclick: () => RigEditor.open(() => this.mountPreview()), style: { marginLeft: "auto" }, title: "Change the 3D look, the floor and your PC's parts" }, icon("palette"), "Customise"),
          h("button.btn.sm.ghost", { onclick: () => go("lighting") }, "Open →")),
        h("div.home-preview-wrap", this.preview,
          h("button.rig-edit-btn", { title: "Customise your 3D PC", "aria-label": "Customise your 3D PC", onclick: (e) => { e.stopPropagation(); RigEditor.open(() => this.mountPreview()); } }, icon("palette"), "Customise")), this.lightRow, this.effects, this.demoPick),
      h("section.home-dock-wrap", { "aria-label": "Favourites" }, this.dock))));
    Health.load();
    Health.subs.add(this.onHealth = () => this.drawIssue());
    this.drawIssue();
    this.drawFacts(App.snap);
    this.drawMode();
    this.drawDock();
    this.loadLight();
    this.loadNotes();
    this.loadMonth();
    this.loadStorage();
    this.mountPreview();
    this.loadSuggestion();
    if (this.demoPick) this.drawDemoPick();
  },
  leave() {
    if (typeof RigEditor !== "undefined") RigEditor.close();
    LightPreview.unmount();
    if (this.onHealth) Health.subs.delete(this.onHealth);
  },
  tick(s) { this.drawFacts(s); if (Math.random() < 0.02) this.drawHello(); },

  drawHello() {
    const ui = App.info.ui || {};
    this.hello.textContent = HomeLogic.greeting(new Date(), ui.display_name, App.info.windows_name);
  },

  /* one line about health and the single most important thing to look at */
  drawIssue() {
    const r = Health.last, items = (r && r.items) || [];
    const top = items.find(i => i.state === "bad") || items.find(i => i.state === "warn");
    if (!r || r.score == null) {
      this.issue.replaceChildren(h("div.home-line", dot("none"), h("span", "No health check yet - it takes about a minute.")));
      return;
    }
    const overall = r.score >= 80 ? "good" : r.score >= 55 ? "warn" : "bad";
    this.issue.replaceChildren(
      h("div.home-line", dot(overall), h("span", overall === "good" ? "Your PC is healthy." : overall === "warn" ? "Your PC is mostly fine." : "Your PC needs some attention.")),
      top ? h("div.home-line.home-top", dot(top.state), h("span", h("b", top.title), " - " + (top.say || "")),
        top.tool ? h("button.btn.sm.primary", { onclick: () => fixWithCard(top.tool, top.tool_args, top.say) }, "Fix it")
          : top.action ? h("button.btn.sm.primary", { onclick: () => Health.fix(top.action.id) }, "Fix it")
          : h("button.btn.sm", { onclick: () => go(top.page || "dashboard") }, "View"),
        askBtn(top.ask || `About my Health Check: ${top.title}. ${top.say || ""}`, { screen: "home", label: "Ask" })) : null,
      h("div.home-line.small.muted", icon("clock"), h("span", `Last checked ${ago(r.time)}.`)));
  },

  /* a few live facts in plain words */
  drawFacts(s) {
    const m = (s && s.summary) || {};
    const word = (v, a, b) => v == null ? "" : v < a ? "good" : v < b ? "warn" : "bad";
    const temp = m.cpu_temp != null ? Math.round(m.cpu_temp) : null;
    const busy = m.cpu_load != null ? Math.round(m.cpu_load) : null;
    const st = this.storage;
    const fact = (ic, label, value, state, title) => h("div.home-fact", { title },
      h("span.home-fact-ic", icon(ic)), h("span.home-fact-l", label), h("span.home-fact-v", state ? dot(state) : null, value,
        state === "warn" || state === "bad" ? h("button.ibtn.ask-mini", { title: "Ask RigLab Assistant about this", "aria-label": "Ask RigLab Assistant about this",
          onclick: () => Assistant.open({ ask: `My ${label.toLowerCase()} shows ${value}. Is that a problem?`, screen: "home" }) }, icon("sparkle")) : null));
    this.facts.replaceChildren(
      fact("thermo", "Processor temperature", temp == null ? "Not available" : `${temp}°C - ${temp < 70 ? "cool" : temp < 85 ? "warm" : "hot"}`, word(temp, 70, 85),
        temp == null ? "Needs the sensor driver" : "Under 70° is cool, 70-85° is warm, over 85° is hot"),
      fact("cpu", "How busy your PC is", busy == null ? "Not available" : `${busy}% - ${busy < 30 ? "relaxed" : busy < 75 ? "working" : "very busy"}`, word(busy, 75, 95)),
      fact("disk", "Free space", st ? `${st.free_gb} GB free on ${st.drive}` : "…", st ? (st.pct_free >= 15 ? "good" : st.pct_free >= 8 ? "warn" : "bad") : null,
        "Windows needs about 15% free to run well"));
  },
  async loadStorage() {
    try { this.storage = await App.api.storage_free(); } catch { this.storage = null; }
    if (this.el.isConnected) this.drawFacts(App.snap);
  },

  /* the preset in use, with a quick way to change it (each one still shows what changes first) */
  async drawMode() {
    let st = null;
    try { st = await App.api.preset_state(); } catch { st = null; }
    if (!st || !this.el.isConnected) return;
    const cur = st.cards.find(c => c.id === st.active);
    this.mode.replaceChildren(
      h("div.home-mode-now", icon(cur ? cur.icon : "sliders"), h("span", "Mode: ", h("b", cur ? cur.name : "Your own settings"))),
      h("div.home-chips", st.cards.filter(c => MAIN_PRESETS.includes(c.id)).map(c =>
        h("button.chip" + (c.id === st.active ? ".on" : ""), { "aria-pressed": c.id === st.active, title: c.desc,
          onclick: () => presetPanel(c.id, () => { this.drawMode(); this.loadLight(); }) }, icon(c.icon), c.name)),
        h("button.chip", { title: "Every preset", onclick: () => modal({ title: "Presets", cls: "wide",
          body: h("div", h("p.small.muted", "Set up your whole PC in one go. You'll see what changes first."), presetCards(() => { this.drawMode(); this.loadLight(); })),
          buttons: [{ label: "Close", value: true }] }) }, "More…")));
  },

  async loadMonth() {
    let m = null;
    try { m = await App.api.monthly_summary(); } catch { m = null; }
    if (!m || !this.el.isConnected) return;
    this.month.replaceChildren(m.enough
      ? h("button.home-line.home-month-line", { onclick: () => go("history"), title: "Open Change history" }, icon("calendar"),
        h("span", h("b", "This month: "), m.lines.join(" · ")), h("span.muted", "→"))
      : h("div.home-line.small.muted", icon("calendar"), h("span", "Your monthly summary appears after a few days of use.")));
  },

  /* opt-in proactive help: after a too-hot warning, offer RigLab Assistant (Settings → RigLab Assistant) */
  async loadSuggestion() {
    let s;
    try { s = await App.api.assistant_status(); } catch { return; }
    if (!s || !s.suggestion || !s.enabled || !this.el.isConnected) return;
    this.el.prepend(h("div.mt", banner("warn", "thermo", `<b>${safe(s.suggestion.title)}</b>. Want RigLab Assistant to take a look?`,
      h("button.btn.sm.primary", { onclick: () => Assistant.open({ ask: `${s.suggestion.title}. ${s.suggestion.text} What's going on?`, screen: "home" }) }, icon("sparkle"), "Take a look"))));
  },

  // ------------------------------------------------------------------ lighting panel
  async mountPreview() {
    await LightPreview.mount(this.preview, { onClick: () => go("lighting") });
    if (LightPreview.why && this.el.isConnected) this.preview.append(h("div.small.muted.home-preview-why", LightPreview.why, " ",
      LightPreview.mode === "2d" && !/didn't load|can't show/.test(LightPreview.why)
        ? h("button.linkbtn", { onclick: (e) => { e.stopPropagation(); Rig3D.force(true); LightPreview.tooSlow = false; this.mountPreview(); } }, "Show 3D anyway") : null));
  },
  hubClosed() { this.loadLight(); },
  async loadLight() {
    let st = null;
    try { st = await App.api.light_state(); } catch { st = null; }
    if (!this.el.isConnected) return;
    const running = st && st.status === "running";
    const eff = st && st.state ? st.state.effect : null;
    const on = running && eff && eff !== "Off";
    const n = st && st.devices ? st.devices.length : 0;
    if (!running && st && st.status === "starting" && (this.lightTries = (this.lightTries || 0) + 1) < 30) setTimeout(() => this.loadLight(), 2000);
    if (LightPreview.inst && st) LightPreview.inst.setLighting(st);
    this.lightRow.replaceChildren(
      h("div", h("div.home-eff-name", on ? safe(eff) : running ? "Lights off" : "Lighting not running"),
        h("div.small.muted", running ? `${n} device${n === 1 ? "" : "s"}` : (st && (st.msg || st.error)) || "Open Lighting to start it.")),
      running ? switchEl(!!on, async (v) => {
        try { await App.api.light_set({ effect: v ? (st.last_effect || "Rainbow Wave") : "Off" }); } catch (e) { toast(String(e), true); }
        this.loadLight();
      }) : null);
    const avail = new Set((st && st.effects) || QUICK_EFFECTS);
    const favs = ((st && st.hub && st.hub.favourites) || []).filter(e => avail.has(e));
    const quick = [...new Set([...favs, ...QUICK_EFFECTS])].filter(e => avail.has(e)).slice(0, 6);
    this.effects.replaceChildren(...(running ? quick.map(e =>
      h("button.chip" + (e === eff ? ".on" : ""), { "aria-pressed": e === eff, onclick: async () => {
        if (typeof FxLib !== "undefined" && FxLib.BY_NAME[e] && FxLib.BY_NAME[e].flashing && !(await fxFlashWarning(e))) return;
        try { await App.api.light_set({ effect: e }); } catch (x) { toast(String(x), true); }
        this.loadLight();
      } }, favs.includes(e) ? "★ " + e : e)) : []),
      running ? h("button.chip.primary", { onclick: () => EffectsHub.open() }, icon("light"), "Effects…") : "");
  },
  /* preview mode only: switch between a few made-up PCs to see the model change */
  drawDemoPick() {
    const pcs = App.api.demoPcList || [];
    this.demoPick.replaceChildren(h("span.small.muted", "Preview PC:"), ...pcs.map((p, i) =>
      h("button.chip" + ((App.api.demoPc || 0) === i ? ".on" : ""), { onclick: () => { App.api.demoPc = i; this.drawDemoPick(); this.mountPreview(); } }, p)));
  },

  // ------------------------------------------------------------------ favourites dock
  drawDock() {
    const F = (window.FEATURES || []).filter(f => f.tile);
    const list = Pins.get().map(id => F.find(f => f.id === id)).filter(Boolean);
    const track = h("div.dock-track", { role: "list" });
    list.forEach((f, i) => {
      const item = h("div.dock-item", { role: "listitem", draggable: true, "data-id": f.id, title: f.tile.desc,
        ondragstart: (e) => { e.dataTransfer.setData("text/plain", String(i)); item.classList.add("dragging"); },
        ondragend: () => item.classList.remove("dragging"),
        ondragover: (e) => { e.preventDefault(); item.classList.add("drop"); },
        ondragleave: () => item.classList.remove("drop"),
        ondrop: async (e) => { e.preventDefault(); item.classList.remove("drop"); await Pins.move(+e.dataTransfer.getData("text/plain"), i); this.drawDock(); },
        oncontextmenu: async (e) => { e.preventDefault(); await Pins.remove(f.id); this.drawDock(); },
        onkeydown: async (e) => {                                   // keyboard: Alt+arrows move, Delete removes
          if (e.altKey && (e.key === "ArrowLeft" || e.key === "ArrowRight")) { await Pins.move(i, i + (e.key === "ArrowLeft" ? -1 : 1)); this.drawDock(); this.dock.querySelector(`[data-id="${f.id}"] .dock-open`)?.focus(); }
          if (e.key === "Delete") { await Pins.remove(f.id); this.drawDock(); }
        } },
        h("button.dock-open", { onclick: () => openFeature(f), "aria-label": `Open ${f.tile.short}` }, h("span.dock-ic", icon(f.tile.icon)), h("span.dock-name", f.tile.short)),
        h("button.dock-x", { title: `Remove ${f.tile.short} from favourites`, "aria-label": `Remove ${f.tile.short} from favourites`,
          onclick: async () => { await Pins.remove(f.id); this.drawDock(); } }, icon("close")));
      track.append(item);
    });
    const add = h("button.dock-add", { title: "Add a favourite", "aria-label": "Add a favourite", onclick: () => this.pickFavourite() }, icon("plus"), h("span", "Add"));
    track.append(add);
    const left = h("button.dock-arrow.left", { title: "Scroll left", "aria-label": "Scroll favourites left", onclick: () => track.scrollBy({ left: -280, behavior: "smooth" }) }, icon("chevron_left"));
    const right = h("button.dock-arrow.right", { title: "Scroll right", "aria-label": "Scroll favourites right", onclick: () => track.scrollBy({ left: 280, behavior: "smooth" }) }, icon("chevron_right"));
    const edges = () => {
      const more = track.scrollWidth - track.clientWidth;
      this.dock.classList.toggle("more-left", track.scrollLeft > 4);
      this.dock.classList.toggle("more-right", track.scrollLeft < more - 4);
    };
    track.addEventListener("scroll", edges, { passive: true });
    track.addEventListener("wheel", (e) => { if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { track.scrollBy({ left: e.deltaY }); e.preventDefault(); } }, { passive: false });
    this.dock.replaceChildren(h("div.home-sec-title", icon("star"), "Favourites",
      h("span.small.muted", { style: { fontWeight: 400 } }, list.length ? "Drag to reorder · right-click or × to remove" : "Add the tools you use most")),
      h("div.dock-body", left, track, right));
    requestAnimationFrame(edges);
    new ResizeObserver(edges).observe(track);
  },
  async pickFavourite() {
    const F = (window.FEATURES || []).filter(f => f.tile && !Pins.has(f.id));
    if (!F.length) { toast("Every tool is already a favourite."); return; }
    const G = window.TOOL_GROUPS || [];
    let pick = null;
    const body = h("div.fav-picker", G.map(g => {
      const items = F.filter(f => f.group === g.id);
      return items.length ? h("div", h("div.small.muted", { style: { margin: "10px 0 6px" } }, g.name),
        h("div.home-chips", items.map(f => h("button.chip", { onclick: (e) => { pick = f.id; e.currentTarget.closest(".modal").querySelector(".modal-btns .btn")?.click(); } }, icon(f.tile.icon), f.tile.short)))) : null;
    }));
    const ok = await modal({ title: "Add a favourite", body, buttons: [{ label: "Done", value: true, cls: "primary" }] });
    if (ok && pick) { await Pins.add(pick); this.drawDock(); }
  },

  async loadNotes() {
    let notes = [];
    try { notes = (await App.api.startup_notes()) || []; } catch { /* none */ }
    if (!this.el.isConnected) return;
    const light = notes.filter(n => n.kind === "light");
    this.notes.replaceChildren(...light.map(n => h("div.quiet-note", dot("warn"), h("span", n.text), h("button.btn.sm.ghost", { onclick: () => go("lighting") }, "Lighting →"))));
  },
};
