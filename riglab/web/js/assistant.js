/* RigLab Assistant (3.17): the chat panel, action cards, "Ask about this" buttons and the assistant's settings.

The conversation loop runs in Python (riglab/assistant/session.py); this screen sends what the person types,
shows what comes back (streamed text, friendly "Checking…" lines, action cards), and passes the clicks back.
Nothing changes on the PC unless the person clicks Do it on a card. */
"use strict";

const RISK_WORD = { none: "None", low: "Low", medium: "Medium", high: "High" };
const STARTERS = {
  any: ["Is my PC healthy?", "Why is my PC slow?", "Why is it so hot or loud?", "Why did it crash?", "Will this game run well?", "Make my lighting match"],
  cooling: ["Why is it so hot or loud?", "Make my fans quieter", "Is my cooling OK?"],
  lighting: ["Make my lights look like a sunset", "Match all my devices to blue", "Turn off the lights at night"],
  crashes: ["Why did it crash?", "Explain my last blue screen", "Is it my hardware?"],
  dashboard: ["Is my PC healthy?", "What should I fix first?", "Why is my PC slow?"],
  benchmark: ["Will this game run well?", "What should I upgrade first?", "Is my PC as fast as it should be?"],
  storage: ["Why is my drive so full?", "Is my drive healthy?"],
  tweaks: ["Why does my PC take so long to start?", "Set up Windows for gaming"],
};
const TOPIC = { "Why did it crash?": "crash", "Explain my last blue screen": "crash", "Will this game run well?": "game_doctor",
  "What should I upgrade first?": "upgrade", "My game stutters": "game_doctor" };

/* ------------------------------------------------------------------ action cards (chat AND Health Check "Fix it") */
function riskOf(r) { return RISK_WORD[r] || "Low"; }

function restoreLine(p) {
  if (!p || !p.needs_restore_point) return null;
  const r = p.restore || {};
  if (r.days_since_last != null && r.days_since_last <= 1)
    return h("div.ac-rp.good", icon("check"), `Covered by your safety backup from ${r.latest ? r.latest.when : "the last 24 hours"}.`);
  if (r.enabled === false)
    return h("div.ac-rp.warn", icon("alert"), p.risk === "high" ? "Restore points are off, so RigLab won't make this high-risk change." :
      "Restore points are off, so there's no safety backup. You can still go ahead.");
  return h("div.ac-rp", icon("shield"), "RigLab makes a safety backup (restore point) first. It can take a minute.");
}

function actionCard(c, { onDo, onNo } = {}) {
  const p = c.preview || {};
  const risk = riskOf(c.risk || p.risk);
  const info = () => modal({ title: c.title || p.title, buttons: [{ label: "Got it", value: true, cls: "primary" }], body: h("div.info-card",
    h("div.info-k", "What it does"), h("div.info-v", c.what || p.title),
    h("div.info-k", "Risk"), h("div.info-v", riskPill(risk), h("span.small.muted", { style: { marginLeft: "8px" } }, XD.risks[risk] || "")),
    h("div.info-k", "Can it be undone?"), h("div.info-v", p.reversible ? (p.undo || "Yes") : "No - but it doesn't change your settings"),
    h("div.info-k", "Safety backup"), h("div.info-v", p.needs_restore_point ? "Yes, before it runs" : "Not needed"),
    h("div", { style: { gridColumn: "1 / -1" } }, riskKey())) });
  const btns = h("div.ac-btns");
  const card = h("div.ac" + (c.state && c.state !== "waiting" ? ".ac-" + c.state : ""), { "data-card": c.id || "" },
    h("div.ac-head", icon("sparkle"), h("div.ac-title", c.title || p.title), riskPill(risk),
      h("button.ibtn", { type: "button", title: "What will this do?", "aria-label": "What will this do?", onclick: info }, "i")),
    c.what ? h("div.ac-what", c.what) : null,
    c.why ? h("div.ac-why.small.muted", h("b", "Why: "), c.why) : null,
    p.blocked ? h("div.ac-rp.bad", icon("alert"), p.blocked) : restoreLine(p),
    btns,
    details("Show details", h("pre.log.small", JSON.stringify({ tool: c.tool || p.name, settings: c.args || {} }, null, 2))));
  const setState = (state, text) => {
    card.className = "ac ac-" + state;
    const words = { running: "Doing it…", done: "Done", declined: "Not now", failed: "Didn't work", reverted: "Put back", kept: "Kept" };
    btns.replaceChildren(h("div.ac-state", state === "running" ? h("div.spinner.sm") : icon(state === "done" || state === "kept" ? "check" : state === "failed" ? "alert" : "undo"),
      h("span", words[state] || state), text && text !== (words[state] || state) ? h("span.small.muted", " - " + text) : null));
  };
  if (!c.state || c.state === "waiting") {
    btns.append(h("button.btn.primary", { disabled: !!p.blocked, onclick: () => { setState("running"); onDo && onDo(); } }, "Do it"),
      h("button.btn", { onclick: () => { setState("declined"); onNo && onNo(); } }, "Not now"));
  } else setState(c.state, c.result);
  card.setState = setState;
  return card;
}

/* "Fix it" on a Health Check card: the same card, then the same registry tool. */
async function fixWithCard(tool, args, why) {
  let p;
  try { p = await App.api.tool_preview(tool, args || {}); } catch (e) { toast(String(e), true); return; }
  const c = { title: p.title, what: "", why, risk: p.risk, args, tool, preview: p };
  const box = h("div");
  const decision = await new Promise((resolve) => {
    const m = modal({ title: "Fix it", body: box, buttons: [{ label: "Close", value: false }] });
    box.append(actionCard(c, { onDo: () => resolve(true), onNo: () => resolve(false) }));
    m.then(() => resolve(false));
  });
  document.querySelectorAll(".modal-bg").forEach(b => b.remove());
  if (!decision) return;
  const busy = p.needs_restore_point ? busyModal("Checking for a safety backup, then making the change…") : null;
  let r;
  try { r = await App.api.tool_run(tool, { ...(args || {}), _accept_no_restore_point: true }, true, "fix"); } finally { if (busy) busy.close(); }
  toast(r.ok ? (r.msg || "Done") : r.error, !r.ok);
  if (r.ok) setTimeout(() => Health.load(true), 1500);
}

/* ------------------------------------------------------------------ "Ask about this" */
function askBtn(question, opts = {}) {
  return h("button.btn.sm.ghost.ask-btn", { title: "Ask RigLab Assistant about this", onclick: (e) => { e.stopPropagation(); Assistant.open({ ask: question, screen: opts.screen || App.pageId, topic: opts.topic }); } },
    icon("sparkle"), opts.label || "Ask about this");
}

/* ------------------------------------------------------------------ the panel */
const Assistant = {
  el: null, conv: null, seq: 0, timer: null, busy: false, status: null, lastText: null, bubbles: {}, cards: {},

  async open(opts = {}) {
    if (!this.el) this.build();
    this.el.classList.add("open");
    document.body.classList.add("asst-open");
    this.screen = opts.screen || App.pageId;
    try { this.status = await App.api.assistant_status(); } catch { this.status = { enabled: true, consent: false }; }
    if (!this.status.enabled) return this.drawOff();
    if (!this.status.consent) return this.drawConsent(opts);
    if (!this.conv || opts.fresh) await this.newChat(opts);
    else this.drawChat();
    if (opts.ask) this.send(opts.ask, { topic: opts.topic || TOPIC[opts.ask] });
    this.input && this.input.focus();
    this.quota();
  },
  close() { if (this.el) this.el.classList.remove("open"); document.body.classList.remove("asst-open"); },

  build() {
    this.head = h("div.asst-head");
    this.body = h("div.asst-body", { role: "log", "aria-live": "polite" });
    this.foot = h("div.asst-foot");
    this.el = h("aside.asst", { "aria-label": "RigLab Assistant" }, this.head, this.body, this.foot);
    document.body.append(this.el);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && this.el.classList.contains("open") && !document.querySelector(".modal-bg")) this.close(); });
    this.drawHead();
  },

  drawHead() {
    this.quotaEl = h("span.asst-quota.small.muted");
    this.head.replaceChildren(h("div.asst-title", icon("sparkle"), h("b", "RigLab Assistant")), this.quotaEl, h("div.spacer"),
      h("button.btn.sm.ghost", { title: "New chat", onclick: () => this.newChat({}) }, icon("plus")),
      h("button.btn.sm.ghost", { title: "Past chats (saved on this PC only)", onclick: () => this.drawHistory() }, icon("clock")),
      h("button.btn.sm.ghost", { title: "See what's sent", onclick: () => this.whatsSent() }, icon("eye")),
      h("button.btn.sm.ghost", { title: "Close", "aria-label": "Close RigLab Assistant", onclick: () => this.close() }, icon("x")));
  },

  async quota() {
    let q;
    try { q = await App.api.assistant_quota(); } catch { q = null; }
    if (!this.quotaEl) return;
    this.quotaEl.textContent = !q || !q.set_up ? "" : q.offline ? "" : q.unlimited ? "Unlimited chats (test build)" : `${q.left} of ${q.total} chats left this month`;
  },

  drawOff() {
    this.foot.replaceChildren();
    this.body.replaceChildren(h("div.asst-empty", h("p", "RigLab Assistant is switched off."),
      h("button.btn.primary", { onclick: async () => { await App.api.assistant_settings({ enabled: true }); this.open({}); } }, "Switch it on"),
      h("p.small.muted", "The free Health Check works without it.")));
  },

  /* First use: what is sent and what never is. Nothing leaves the PC before "I agree". */
  drawConsent(opts) {
    this.foot.replaceChildren();
    this.body.replaceChildren(h("div.asst-consent",
      h("h3", "Before your first chat"),
      h("p", "RigLab Assistant uses an AI service on the internet to understand your PC. Here's exactly what that means:"),
      h("div.consent-grid",
        h("div.consent-col.good", h("b", "What gets sent"), h("ul",
          h("li", "Your PC's parts (like \"RTX 4070\" and \"16 GB memory\")"),
          h("li", "Readings like temperatures, fan speeds and how busy it is"),
          h("li", "Error codes from crashes, and the Health Check's results"),
          h("li", "What you type in the chat"))),
        h("div.consent-col.bad", h("b", "What is never sent"), h("ul",
          h("li", "Your files, photos or documents"),
          h("li", "Your name, your PC's name, passwords or e-mail"),
          h("li", "Serial numbers, IP or network addresses"),
          h("li", "What you browse or do online")))),
      h("p.small.muted", "The AI looks at your PC but can't change anything by itself: every change is a card you click Do it on. Chats are saved on this PC only (you can clear them). The AI company doesn't keep your chats for training. You can switch the assistant off any time in Settings."),
      h("div.row.wrap", { style: { gap: "8px" } },
        h("button.btn.primary", { onclick: async () => { await App.api.assistant_settings({ consent: true }); this.open(opts); } }, "I agree - start chatting"),
        h("button.btn", { onclick: () => this.close() }, "Not now"),
        h("button.btn.ghost.sm", { onclick: () => privacyPage() }, "Privacy policy"))));
  },

  async newChat(opts) {
    clearTimeout(this.timer);
    this.seq = 0; this.bubbles = {}; this.cards = {}; this.busy = false;
    let r;
    try { r = await App.api.assistant_start(opts.screen || this.screen || App.pageId, opts.topic || null); } catch (e) { r = { ok: false, msg: String(e) }; }
    if (!r.ok) {
      if (r.code === "consent") return this.drawConsent(opts);
      if (r.code === "off") return this.drawOff();
      this.body.replaceChildren(h("div.asst-empty", r.msg));
      return;
    }
    this.conv = r.id;
    this.drawChat();
  },

  drawChat() {
    const list = STARTERS[this.screen] || STARTERS.any;
    const all = [...new Set([...list, ...STARTERS.any])].slice(0, 6);
    this.log = h("div.asst-log");
    this.starters = h("div.asst-starters", h("div.small.muted", "Not sure what to ask? Try one of these:"),
      h("div.asst-chips", all.map(q => h("button.chip", { onclick: () => this.send(q, { topic: TOPIC[q] }) }, q))));
    this.body.replaceChildren(this.starters, this.log);
    this.input = h("textarea.inp.asst-input", { rows: 2, placeholder: "Ask about your PC…", "aria-label": "Your question",
      onkeydown: (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); this.send(this.input.value); } } });
    this.sendBtn = h("button.btn.primary", { onclick: () => this.send(this.input.value) }, icon("send"), "Send");
    this.stopBtn = h("button.btn", { hidden: true, onclick: () => App.api.assistant_stop(this.conv) }, icon("stop"), "Stop");
    this.deeperBtn = h("button.btn.sm.ghost", { hidden: true, title: "Use a stronger AI for a harder look (counts as part of this chat)",
      onclick: () => this.send("Please dig deeper into this.", { deeper: true }) }, icon("search"), "Dig deeper");
    this.foot.replaceChildren(h("div.asst-compose", this.input, h("div.asst-actions", this.sendBtn, this.stopBtn)),
      h("div.asst-under.small.muted", this.deeperBtn, h("span", "RigLab Assistant can make mistakes. Changes only happen when you click Do it.")));
    if (this.status && this.status.suggestion) this.log.append(h("div.asst-note", icon("alert"), this.status.suggestion.title + ". " + this.status.suggestion.text));
  },

  async send(text, opts = {}) {
    text = String(text || "").trim();
    if (!text || this.busy) return;
    if (!this.conv) await this.newChat({ topic: opts.topic });
    this.input.value = "";
    this.starters && this.starters.remove();
    let r;
    try { r = await App.api.assistant_send(this.conv, text, !!opts.deeper); } catch (e) { r = { ok: false, msg: String(e) }; }
    if (!r.ok) { toast(r.msg || "Couldn't send", true); return; }
    this.setBusy(true);
    this.poll();
  },

  setBusy(b) {
    this.busy = b;
    if (!this.sendBtn) return;
    this.sendBtn.hidden = b; this.stopBtn.hidden = !b;
    this.input.disabled = b;
    if (!b) { this.input.focus(); this.deeperBtn.hidden = !this.lastText; }
  },

  poll() {
    clearTimeout(this.timer);
    this.timer = setTimeout(async () => {
      let r;
      try { r = await App.api.assistant_poll(this.conv, this.seq); } catch { r = null; }
      if (r) for (const e of r.events) this.show(e);
      if (r && (r.busy || r.events.some(e => e.kind !== "done"))) this.poll();
      else { this.setBusy(false); this.quota(); }
    }, this.busy ? 200 : 1000);
  },

  show(e) {
    this.seq = Math.max(this.seq, e.seq);
    const scroll = () => { this.body.scrollTop = this.body.scrollHeight; };
    switch (e.kind) {
      case "user": this.log.append(h("div.msg.me", e.text)); this.lastText = null; break;
      case "text": {
        let b = this.bubbles[e.seq];
        if (!b) { b = this.bubbles[e.seq] = h("div.msg.ai"); this.log.append(b); }
        b.replaceChildren(...mdLite(e.text));
        this.lastText = e.text;
        break;
      }
      case "status": {
        if (this.bubbles["s" + e.seq]) break;
        const d = h("div.msg.status", h("span.dotty"), h("span", e.text),
          h("button.linkish.small", { title: "Show details", onclick: () => modal({ title: "What RigLab looked at", cls: "wide",
            body: h("pre.log.small", { style: { whiteSpace: "pre-wrap", maxHeight: "60vh", overflow: "auto", userSelect: "text" } },
              JSON.stringify({ tool: e.tool, args: e.args }, null, 1) + (e.result ? "\n\n" + e.result : "")) }) }, "details"));
        this.bubbles["s" + e.seq] = d;
        this.log.append(d);
        break;
      }
      case "card": {
        if (this.cards[e.card.id]) break;
        const c = actionCard(e.card, { onDo: () => App.api.assistant_decide(this.conv, e.card.id, "do", true), onNo: () => App.api.assistant_decide(this.conv, e.card.id, "not_now") });
        this.cards[e.card.id] = c;
        this.log.append(c);
        break;
      }
      case "card_update": { const c = this.cards[e.id]; if (c && e.state !== "running") c.setState(e.state, e.text); break; }
      case "keep": this.keepBar(e); break;
      case "blocked": this.log.append(h("div.msg.blocked", icon("shield"), h("span", h("b", "RigLab blocked a suggestion: "), e.text))); break;
      case "notice": this.log.append(h("div.msg.status", e.text)); break;
      case "error": this.log.append(this.errorBox(e)); break;
      case "done": break;
    }
    scroll();
  },

  keepBar(e) {
    const c = this.cards[e.id];
    let left = e.seconds;
    const n = h("b", String(left));
    const bar = h("div.ac-keep", h("span", "Keep these settings? Putting them back in ", n, " s."),
      h("button.btn.sm.primary", { onclick: () => { App.api.assistant_keep(this.conv, e.id, true); stop(); bar.replaceChildren(h("span.small", "Kept. RigLab is watching temperatures for a minute.")); } }, "Keep"),
      h("button.btn.sm", { onclick: () => { App.api.assistant_keep(this.conv, e.id, false); stop(); bar.remove(); } }, "Put back"));
    const t = setInterval(() => { left -= 1; n.textContent = String(Math.max(0, left)); if (left <= 0) stop(); }, 1000);
    const stop = () => clearInterval(t);
    (c || this.log).append(bar);
  },

  errorBox(e) {
    const kids = [icon("alert"), h("span", e.text)];
    const btns = [];
    if (e.code === "quota" || e.code === "long") btns.push(e.plan === "free" ? h("button.btn.sm.primary", { onclick: () => { this.close(); showUpgrade("assistant_more"); } }, "See RigLab Pro") : null);
    if (e.code === "offline" || e.code === "busy" || e.code === "not_set_up" || e.code === "quota")
      btns.push(h("button.btn.sm", { onclick: () => { this.close(); go("dashboard"); } }, "Open the free Health Check"));
    return h("div.msg.err", ...kids, h("div.row", { style: { gap: "6px", marginTop: "6px" } }, btns));
  },

  async whatsSent() {
    const r = await App.api.assistant_last_sent();
    modal({ title: "What was sent last time", cls: "wide", body: h("div",
      h("p.small.muted", "This is exactly what RigLab sent with your last message (after removing names, addresses and serial numbers)."),
      h("pre.log.small", { style: { maxHeight: "60vh", overflow: "auto", whiteSpace: "pre-wrap", userSelect: "text" } }, r.text)) });
  },

  async drawHistory() {
    const list = await App.api.assistant_history();
    this.foot.replaceChildren(h("div.row", { style: { gap: "8px" } },
      h("button.btn.sm", { onclick: () => this.newChat({}) }, icon("plus"), "New chat"),
      h("button.btn.sm.danger", { onclick: async () => { await App.api.assistant_history_clear(); this.drawHistory(); toast("Chat history cleared."); } }, icon("trash"), "Clear history")));
    this.body.replaceChildren(h("div.asst-hist", h("div.small.muted", "Saved on this PC only."),
      list.length ? list.map(c => details(`${new Date(c.time * 1000).toLocaleString([], { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })} · ${c.title || "Chat"}`,
        ...c.items.map(i => i.kind === "card" ? h("div.msg.status", "Suggested: " + ((i.card || {}).what || "")) : h("div.msg." + (i.kind === "user" ? "me" : i.kind === "error" ? "err" : "ai"), ...(i.kind === "text" ? mdLite(i.text) : [i.text])))))
        : h("div.asst-empty", "No saved chats.")));
  },
};

/* Very small markdown: paragraphs, - lists, 1. lists, **bold**. Everything else is plain text (never HTML). */
function mdLite(text) {
  const out = [];
  let list = null;
  const inline = (s) => s.split(/(\*\*[^*]+\*\*)/).map(p => p.startsWith("**") && p.endsWith("**") ? h("b", p.slice(2, -2)) : p);
  for (const line of String(text).split("\n")) {
    const m = line.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)$/);
    if (m) {
      const ordered = /^\s*\d/.test(line);
      if (!list || list.ordered !== ordered) { list = h(ordered ? "ol" : "ul"); list.ordered = ordered; out.push(list); }
      list.append(h("li", ...inline(m[1])));
    } else if (line.trim()) { list = null; out.push(h("p", ...inline(line))); }
    else list = null;
  }
  return out.length ? out : [h("p", "")];
}

/* ------------------------------------------------------------------ settings card + privacy page */
function assistantSettingsCard() {
  const box = h("div.card", { "data-anchor": "assistant" });
  const draw = async () => {
    let s;
    try { s = await App.api.assistant_status(); } catch { return; }
    const set = async (k, v) => { await App.api.assistant_settings({ [k]: v }); draw(); };
    box.replaceChildren(cardHead("RigLab Assistant", "sparkle"),
      h("div.sub", "An AI helper that looks at your PC and explains what's going on. It never changes anything unless you click Do it."),
      h("div.opt", h("div", h("div.t", "RigLab Assistant"), h("div.d", "Off: the chat button does nothing and nothing is ever sent. Everything else in RigLab works the same.")), switchEl(s.enabled, v => set("enabled", v))),
      h("div.opt", h("div", h("div.t", "Offer help when something gets too hot"), h("div.d", "When a too-hot warning pops up, it also offers to let RigLab Assistant take a look. Off until you turn it on.")), switchEl(s.proactive, v => set("proactive", v))),
      h("div.opt", h("div", h("div.t", "Keep my chats on this PC"), h("div.d", "Chats are only ever saved here. Turning this off deletes them.")), switchEl(s.keep_history, v => set("keep_history", v))),
      h("div.row.wrap", { style: { gap: "8px" } },
        h("button.btn.sm", { onclick: () => Assistant.open({}) }, icon("sparkle"), "Open RigLab Assistant"),
        h("button.btn.sm", { onclick: async () => { await App.api.assistant_history_clear(); toast("Chat history cleared."); } }, icon("trash"), "Clear chat history"),
        s.consent ? h("button.btn.sm", { onclick: () => set("consent", false) }, "Ask me again before sending anything") : null,
        h("button.btn.sm.ghost", { onclick: () => privacyPage() }, "Privacy policy")));
  };
  draw();
  return box;
}

function privacyPage() {
  modal({ title: "RigLab Assistant: privacy", cls: "wide", body: h("div.privacy",
    h("p", "RigLab works offline. RigLab Assistant is the only part that uses an AI service, and only after you agree."),
    h("h4", "What is sent, and when"), h("p", "Only when you send a message: your PC's parts, readings (temperatures, fan speeds, usage), crash error codes, Health Check results, what RigLab changed, and what you typed. RigLab removes names, your PC's name, e-mail addresses, licence keys, serial numbers, IP and network (MAC) addresses and folder paths with your name first. \"See what's sent\" shows the exact last message."),
    h("h4", "What is never sent"), h("p", "Your files, photos and documents, passwords, browsing, and anything when you're not chatting."),
    h("h4", "Where it goes"), h("p", "To RigLab's own server (Cloudflare), which checks your plan and passes the message to Anthropic's Claude AI. RigLab's server keeps only counts and timings (how many chats, how long they took, what they cost) - never what you wrote. Anthropic processes the message to answer it and, under its commercial terms, doesn't use it to train its AI."),
    h("h4", "On your PC"), h("p", "Chats are saved on this PC only, so you can look back. Clear them any time in Settings → RigLab Assistant, or switch saving off."),
    h("h4", "Your choices"), h("p", "Switch RigLab Assistant off completely in Settings. The Health Check, fan control, lighting and every other feature keep working without it."),
    h("p.small.muted", "The full privacy policy is on RigLab's website.")) });
}

/* the button in the top bar (every screen) */
function assistantTopButton() {
  return h("button.btn.sm.asst-top", { title: "Ask RigLab Assistant about this screen", onclick: () => Assistant.open({ screen: App.pageId }) }, icon("sparkle"), h("span", "Ask RigLab"));
}
