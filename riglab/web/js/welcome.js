/* First run (3.13): welcome → pick a plan (Free, 14-day trial or a key) → quick health check → find lights →
   the usual tour. Every step can be skipped; nothing here changes the PC. Runs once (ui.welcome_done). */
"use strict";

const Welcome = {
  async start() {
    const done = async () => { (App.info.ui ||= {}).welcome_done = true; try { await App.api.ui_set({ welcome_done: true }); } catch { /* preview */ } };
    const step = (n, title, body, buttons) => modal({ title: `${title}`, cls: "welcome", dismiss: false,
      body: h("div", h("div.welcome-steps", [1, 2, 3, 4].map(i => h("span" + (i <= n ? ".on" : ""), { "aria-hidden": "true" }))), body), buttons });

    let v = await step(1, "Welcome to RigLab", h("div",
      h("p", "RigLab keeps an eye on your PC's temperatures and health, controls your fans and lighting, and helps games run smoother."),
      h("p.small.muted", "It never changes anything without showing you first, and everything can be undone from Change history."),
      colourKey({ label: "What the colours mean" })),
      [{ label: "Skip setup", value: "skip" }, { label: "Let's go", value: true, cls: "primary" }]);
    if (v === "skip") { await done(); return; }

    const st = await Plan.load();
    if (st && st.plan === "free" && st.online) {
      v = await step(2, "Choose how to start", h("div",
        h("p", h("b", "Free"), " - health checks, temperatures, alerts, fan control and resets. Free forever."),
        h("p", h("b", "Pro"), " - GPU tuning, lighting effects, the in-game overlay and more. Try it free for 14 days, no card needed."),
        h("p.small.muted", "You can change this any time in Settings → Plan & licence.")),
        [{ label: "Stay on Free", value: "free" }, { label: "I have a key", value: "key" }, { label: "Try Pro for 14 days", value: "trial", cls: "primary" }]);
      if (v === "trial" || v === "key") { App.pages.plan.want = v; await done(); go("plan"); return; }
    }

    v = await step(3, "Quick health check", h("div", h("p", "RigLab can check your PC now. It takes about 20 seconds and only looks - it changes nothing.")),
      [{ label: "Skip", value: false }, { label: "Check my PC", value: true, cls: "primary" }]);
    if (v) {
      const b = busyModal("Checking your PC…");
      let r = null;
      try { r = await App.api.health_quick(); } catch { /* shown below */ }
      b.close();
      if (r && r.score != null) await modal({ title: `Health score: ${r.score}`, body: h("div", h("p", r.summary || ""), h("p.small.muted", "The full report is on PC Health.")) });
    }

    const b2 = busyModal("Looking for RGB lights…");
    let L = null;
    for (let i = 0; i < 6; i++) {                       // the lighting service can take a few seconds to start
      try { L = await App.api.light_state(); } catch { L = null; }
      if (L && L.status !== "starting") break;
      await new Promise(r => setTimeout(r, 1000));
    }
    b2.close();
    const n = ((L && L.devices) || []).length;
    await step(4, n ? `Found ${n} lighting device${n === 1 ? "" : "s"}` : "No RGB lights found yet", h("div",
      h("p", n ? "You can change their colours and effects on the Lighting page." : "That's fine - some PCs have none. If yours does, the Lighting page can help find them."),
      h("p.small.muted", "Next, a short tour shows where everything is.")),
      [{ label: "Show me around", value: true, cls: "primary" }]);
    await done();
    setTimeout(() => Tour.start(), 300);
  },
};
