/* Settings → Plan & licence: Free / Pro / Lifetime, activate a key, 14-day trial, restore by email, this PC's
   devices, billing. Also the friendly "this is a Pro feature" sheet (shown once per click, never on a timer).
   The split comes from riglab/tiers.json via license_status() - safety features are listed as always free. */
"use strict";

const Plan = {
  st: null,
  async load() { try { Plan.st = await App.api.license_status(); } catch { Plan.st = null; } return Plan.st; },
  word(st) {
    if (!st) return "Free";
    return { developer: "Developer edition - everything unlocked", unlocked: "Everything unlocked (test build)", lifetime: "Lifetime", subscription: "Pro", trial: "Pro trial" }[st.plan] || "Free";
  },
  T() { return (Plan.st && Plan.st.tiers) || window.DEMO_TIERS; },
};

/* the one upgrade sheet: what the feature is, what Pro costs, and three clear choices. No countdowns, no repeats. */
async function showUpgrade(feature) {
  const T = Plan.T(), P = T.prices_aud;
  const what = T.pro[feature] || "This feature";
  const v = await modal({ title: "That's a RigLab Pro feature", cls: "upgrade",
    body: h("div",
      h("p", h("b", what), " is part of RigLab Pro."),
      h("p.small.muted", "Everything that keeps your PC safe - temperatures, alerts, fan control and Reset to stock - stays free forever and works offline."),
      h("div.row.wrap.mt", { style: { gap: "8px" } },
        h("span.pill.good", `Pro A$${P.pro_month}/month`), h("span.pill.good", `A$${P.pro_year}/year`), h("span.pill.good", `Lifetime A$${P.lifetime} once`))),
    buttons: [{ label: "Not now", value: false }, { label: "Try Pro free for 14 days", value: "trial" }, { label: "See plans", value: "plans", cls: "primary" }] });
  if (v) { App.pages.plan.want = v; go("plan"); }
}

/* any api reply with {locked: feature} opens the sheet - so every Pro button behaves the same way */
function wrapApi(api) {
  return new Proxy(api, { get(t, k) {
    const f = t[k];
    if (typeof f !== "function") return f;
    return async (...a) => {
      const r = await f.apply(t, a);
      if (r && typeof r === "object" && typeof r.locked === "string") showUpgrade(r.locked);
      else if (k === "change_undo" && r && r.ok !== false) celebrate("undone");
      else if (APPLY_CALLS.has(k) && r !== false && !(r && (r.ok === false || r.error))) celebrate("tick");
      return r;
    };
  } });
}

App.pages.plan = {
  async render(el) {
    this.el = el;
    el.append(plainHead("Plan & licence", "Your RigLab plan. Safety features are always free and never need the internet.",
      "Plan & licence", "Tier from tiers.json; signed offline licence; re-checked weekly when online."));
    this.box = h("div", h("div.card.skeleton", { style: { height: "160px" } }));
    el.append(this.box);
    await Plan.load();
    this.draw();
    const want = this.want; this.want = null;
    if (want === "trial") this.focus("trial");
  },
  focus(id) { const x = this.el.querySelector(`[data-focus="${id}"] input`); if (x) x.focus(); },
  async call(fn, ...a) {
    const btns = this.el.querySelectorAll("button"); btns.forEach(b => (b.disabled = true));
    let r;
    try { r = await App.api[fn](...a); } finally { btns.forEach(b => (b.disabled = false)); }
    if (r.status) Plan.st = r.status;
    toast(r.ok ? (r.msg || "Done") : r.error, !r.ok);
    this.draw();
    return r;
  },
  draw() {
    const st = Plan.st || {}, T = Plan.T(), P = T.prices_aud, pro = !!st.pro;
    if (st.plan === "developer") return this.drawDeveloper(st);
    const field = (ph, id, type = "text") => h("input.inp", { placeholder: ph, type, "aria-label": ph, id: "plan-" + id, autocomplete: type === "email" ? "email" : "off" });
    const val = (id) => (this.el.querySelector("#plan-" + id) || {}).value || "";
    const list = (o) => h("ul.plan-list", Object.values(o).map(t => h("li", icon("check"), t)));
    const status = h("div.card", cardHead("Your plan", "shield"),
      h("div.row.wrap", { style: { gap: "10px", alignItems: "center" } },
        h("span.pill." + (pro ? "good" : "info"), Plan.word(st)),
        st.status === "grace" ? h("span.pill.warn", `Offline - Pro keeps working for ${safe(st.days_left)} more days`) : null,
        st.plan === "trial" || st.plan === "subscription" ? h("span.small.muted", st.status === "active" ? `${safe(st.days_left)} days until it renews or ends` : "") : null,
        st.key_hint ? h("span.small.muted", "Key " + st.key_hint + " on " + safe(st.machine)) : null),
      st.message ? h("div.small.muted.mt", st.message) : null,
      st.plan === "subscription" || st.plan === "lifetime" ? h("div.row.mt.apply-row", { style: { gap: "8px" } },
        st.plan === "subscription" ? h("button.btn.sm", { onclick: () => this.call("license_manage") }, icon("link"), "Billing & cancel") : null,
        h("button.btn.sm", { onclick: () => this.call("license_refresh") }, icon("refresh"), "Check now")) : null);
    const col = (name, price, sub, items, btn) => h("div.plan-col" + (btn && btn.best ? ".best" : ""),
      h("div.plan-name", name), h("div.plan-price", price), h("div.small.muted", sub), items, btn ? h("button.btn" + (btn.best ? ".primary" : ""), { onclick: btn.on }, btn.label) : null);
    const plans = h("div.card.mt", cardHead("Plans", "star"),
      h("div.plan-grid",
        col("Free", "A$0", "Forever", h("div", list(T.always_free), list(T.free))),
        col("Pro", `A$${P.pro_month}/mo`, `or A$${P.pro_year}/year · cancel any time`, list(T.pro), pro ? null : { label: "Get Pro", best: true, on: () => this.call("license_buy", "pro_month") }),
        col("Lifetime", `A$${P.lifetime}`, "Pay once, Pro forever on up to " + T.device_limit + " PCs", h("div.small", "Everything in Pro, plus every future update."),
          st.plan === "lifetime" ? null : { label: "Buy Lifetime", on: () => this.call("license_buy", "lifetime") })),
      h("div.small.muted.mt", "Prices in Australian dollars, tax included. 14-day refunds - see the refund policy on the website."));
    const key = h("div.card.mt", { "data-focus": "key" }, cardHead("I have a licence key", "key"),
      h("div.row.wrap", { style: { gap: "8px" } }, field("RIGL-XXXX-XXXX-XXXX", "key"),
        h("button.btn.primary", { onclick: () => this.call("license_activate", val("key")) }, "Activate")),
      h("div.small.muted.mt", `Your key works on ${T.device_limit} PCs. Remove an old PC below to free a spot.`));
    const trial = pro ? null : h("div.card.mt", { "data-focus": "trial" }, cardHead("Try Pro free for 14 days", "clock"),
      h("div.row.wrap", { style: { gap: "8px" } }, field("Your email", "trial-email", "email"),
        h("button.btn.primary", { onclick: () => this.call("license_trial", val("trial-email")) }, "Start trial")),
      h("div.small.muted.mt", "No card needed. When it ends you go back to Free - nothing is deleted."));
    const restore = h("div.card.mt", { "data-focus": "restore" }, cardHead("Restore my licence", "mail"),
      h("div.row.wrap", { style: { gap: "8px" } }, field("Email you bought with", "restore-email", "email"),
        h("button.btn", { onclick: () => this.call("license_restore", val("restore-email")) }, "Email me my key")),
      h("div.small.muted.mt", "New PC or reinstalled Windows? We'll email your key so you can activate again."));
    const devs = st.key_hint ? h("div.card.mt", cardHead("PCs using this licence", "monitor"), this.devBox = h("div.small.muted", "Loading…")) : null;
    this.box.replaceChildren(status, plans, key, trial || "", restore, devs || "");
    if (devs) this.loadDevices();
  },
  /* Eden's own builds (config.EDITION = "developer"): no plans, nothing to buy, everything unlocked */
  drawDeveloper(st) {
    const id = st.machine_id || "";
    this.box.replaceChildren(
      h("div.card", cardHead("Your plan", "shield"),
        h("div.row.wrap", { style: { gap: "10px", alignItems: "center" } }, h("span.pill.good", Plan.word(st))),
        h("div.small.muted.mt", "This is a developer build. Every feature is switched on, there are no limits and nothing to buy. Plans and licences only appear in the public release.")),
      h("div.card.mt", cardHead("RigLab Assistant on this PC", "sparkle"),
        h("div.small", "To give this PC developer chats with RigLab Assistant (no monthly limit), add its ID to the GitHub secret ", h("b.mono", "DEVELOPER_MACHINES"),
          " and run Set up server. More than one PC? Put their IDs in the same secret, separated by commas."),
        id ? h("div.row.wrap.mt", { style: { gap: "8px", alignItems: "center" } }, h("code.mono", { style: { wordBreak: "break-all" } }, id),
          h("button.btn.sm", { onclick: async () => { try { await navigator.clipboard.writeText(id); toast("Copied this PC's ID"); } catch { toast("Couldn't copy - select the ID and press Ctrl+C", true); } } }, icon("copy"), "Copy"))
          : h("div.small.muted.mt", "Couldn't read this PC's ID.")));
  },
  async loadDevices() {
    const r = await App.api.license_devices();
    if (!this.devBox) return;
    if (!r.ok) { this.devBox.textContent = r.error; return; }
    this.devBox.replaceChildren(h("div", `${r.devices.length} of ${r.limit} PCs`),
      ...r.devices.map(d => h("div.row", { style: { gap: "8px", marginTop: "6px" } }, icon("monitor"), h("span", d.name + (d.machine_id === r.this ? " (this PC)" : "")),
        h("button.btn.sm", { style: { marginLeft: "auto" }, onclick: async () => {
          const ok = await modal({ title: "Remove this PC?", body: h("p", `${d.name} goes back to Free. You can activate it again any time.`), buttons: [{ label: "Cancel", value: false }, { label: "Remove", value: true, cls: "primary" }] });
          if (ok) await this.call("license_deactivate", d.machine_id === r.this ? null : d.machine_id);
        } }, "Remove"))));
  },
};
