// RigLab licence server + RigLab Assistant pass-through - one Cloudflare Worker + one D1 database. See server/README.md.
// Secrets (set with `npx wrangler secret put NAME`, never in this repo or the app):
//   STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, LICENSE_SIGNING_KEY, RESEND_API_KEY (optional, for emails)
// Settings (wrangler.toml [vars]): PRICE_PRO_MONTH, PRICE_PRO_YEAR, PRICE_LIFETIME, DEVICE_LIMIT, TRIAL_DAYS,
//   FROM_EMAIL, SITE_URL
import { messages as assistantMessages, quota as assistantQuota } from "./assistant.js";
import { DAY, importSigningKey, makeKey, normKey, signToken, tokenPayload, validEmail, verifyStripe } from "./lib.js";

const json = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
const err = (msg, status = 400) => json({ error: msg }, status);
const now = () => Math.floor(Date.now() / 1000);

async function stripe(env, path, params = {}, method = "POST") {
  const body = new URLSearchParams();
  const add = (k, v) => {
    if (v === undefined || v === null) return;
    if (typeof v === "object") for (const [kk, vv] of Object.entries(v)) add(`${k}[${kk}]`, vv);
    else body.append(k, String(v));
  };
  for (const [k, v] of Object.entries(params)) add(k, v);
  const r = await fetch("https://api.stripe.com/v1/" + path + (method === "GET" ? "?" + body : ""), {
    method, headers: { Authorization: "Bearer " + env.STRIPE_SECRET_KEY, "Content-Type": "application/x-www-form-urlencoded" },
    body: method === "GET" ? undefined : body,
  });
  const d = await r.json();
  if (!r.ok) throw new Error(d.error?.message || "Stripe error");
  return d;
}

async function email(env, to, subject, text) {
  if (!env.RESEND_API_KEY || !to) { console.log("email (not sent - no RESEND_API_KEY):", to, subject); return; }
  await fetch("https://api.resend.com/emails", {
    method: "POST", headers: { Authorization: "Bearer " + env.RESEND_API_KEY, "Content-Type": "application/json" },
    body: JSON.stringify({ from: env.FROM_EMAIL, to, subject, text }),
  });
}

const getLic = (env, key) => env.DB.prepare("SELECT * FROM licences WHERE id = ?").bind(normKey(key)).first();
const devices = (env, key) => env.DB.prepare("SELECT machine_id, machine_name AS name, last_seen FROM activations WHERE licence_id = ? ORDER BY last_seen DESC").bind(key).all().then((r) => r.results || []);

function usable(lic) {
  if (!lic) return "That licence key wasn't found. Check it against your purchase email.";
  if (lic.status === "refunded") return "This licence was refunded, so it can't be activated.";
  if (lic.plan !== "lifetime" && lic.expires_at < now()) return "This subscription has ended. Renew it from the billing page to keep Pro.";
  return null;
}

async function issue(env, lic, machineId, machineName) {
  const limit = Number(env.DEVICE_LIMIT || 3);
  const have = await devices(env, lic.id);
  if (!have.some((d) => d.machine_id === machineId) && have.length >= limit)
    return err(`This key is already on ${limit} PCs. Remove one in RigLab (Settings → Plan & licence) on that PC, or ask support.`, 409);
  await env.DB.prepare("INSERT INTO activations (licence_id, machine_id, machine_name, last_seen) VALUES (?, ?, ?, ?) " +
    "ON CONFLICT (licence_id, machine_id) DO UPDATE SET machine_name = excluded.machine_name, last_seen = excluded.last_seen")
    .bind(lic.id, machineId, String(machineName || "PC").slice(0, 60), now()).run();
  const token = await signToken(tokenPayload(lic, machineId), await importSigningKey(env.LICENSE_SIGNING_KEY));
  return json({ token, key: lic.id, plan: lic.plan, message: lic.plan === "trial" ? "Your 14-day Pro trial has started." : "RigLab Pro is active on this PC." });
}

const PLANS = (env) => ({ pro_month: { price: env.PRICE_PRO_MONTH, mode: "subscription" }, pro_year: { price: env.PRICE_PRO_YEAR, mode: "subscription" },
  lifetime: { price: env.PRICE_LIFETIME, mode: "payment" } });

async function createLicence(env, { plan, email: to, customer, subscription, expires_at }) {
  const id = makeKey();
  await env.DB.prepare("INSERT INTO licences (id, email, plan, status, stripe_customer, stripe_subscription, expires_at, created) VALUES (?, ?, ?, 'active', ?, ?, ?, ?)")
    .bind(id, (to || "").toLowerCase(), plan, customer || null, subscription || null, expires_at ?? null, now()).run();
  await email(env, to, "Your RigLab licence key",
    `Thanks for buying RigLab!\n\nYour licence key: ${id}\n\nIn RigLab, open Settings → Plan & licence, paste the key and click Activate.\n` +
    `It works on up to ${env.DEVICE_LIMIT || 3} PCs. Lost it? Use "Restore my licence" in the same place.\n`);
  return id;
}

async function webhook(req, env) {
  const raw = await req.text();
  if (!(await verifyStripe(raw, req.headers.get("Stripe-Signature"), env.STRIPE_WEBHOOK_SECRET))) return err("bad signature", 400);
  const ev = JSON.parse(raw);
  const seen = await env.DB.prepare("INSERT OR IGNORE INTO stripe_events (id, type, received) VALUES (?, ?, ?)").bind(ev.id, ev.type, now()).run();
  if (!seen.meta.changes) return json({ ok: true, duplicate: true });          // Stripe retries: handle each event once
  const o = ev.data.object;
  switch (ev.type) {
    case "checkout.session.completed": {                                        // a purchase: make a key and email it
      const plan = o.metadata?.plan === "lifetime" ? "lifetime" : "subscription";
      let exp = null;
      if (plan === "subscription" && o.subscription) exp = (await stripe(env, "subscriptions/" + o.subscription, {}, "GET")).current_period_end
        ?? now() + 31 * DAY;
      await createLicence(env, { plan, email: o.customer_details?.email || o.customer_email, customer: o.customer, subscription: o.subscription, expires_at: exp });
      break;
    }
    case "invoice.paid": {                                                      // renewal: extend to the new period end
      const end = o.lines?.data?.[0]?.period?.end;
      if (o.subscription && end) await env.DB.prepare("UPDATE licences SET expires_at = ?, status = 'active' WHERE stripe_subscription = ?").bind(end, o.subscription).run();
      break;
    }
    case "invoice.payment_failed": {                                            // card failed: Stripe retries; we just tell them
      const lic = await env.DB.prepare("SELECT * FROM licences WHERE stripe_subscription = ?").bind(o.subscription).first();
      if (lic) {
        await env.DB.prepare("UPDATE licences SET status = 'past_due' WHERE id = ?").bind(lic.id).run();
        await email(env, lic.email, "RigLab: your payment didn't go through",
          "Your card payment for RigLab Pro failed. Stripe will try again over the next few days. To update your card, open RigLab → Settings → Plan & licence → Billing.\nRigLab keeps working meanwhile, and its safety features are always free.");
      }
      break;
    }
    case "customer.subscription.deleted":                                       // cancelled: Pro until the paid period ends
      await env.DB.prepare("UPDATE licences SET status = 'canceled', expires_at = ? WHERE stripe_subscription = ?").bind(o.current_period_end || now(), o.id).run();
      break;
    case "charge.refunded": {                                                   // refund: Pro stops at the next re-check
      if (o.refunded) await env.DB.prepare("UPDATE licences SET status = 'refunded', expires_at = ? WHERE stripe_customer = ?").bind(now(), o.customer).run();
      break;
    }
  }
  return json({ ok: true });
}

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (url.pathname === "/v1/assistant/quota") return assistantQuota(req, env).catch(() => err("Couldn't check your allowance.", 500));
    if (url.pathname === "/v1/assistant/messages" && req.method === "POST") {
      try { return await assistantMessages(req, env, ctx); } catch (e) {
        console.log("assistant error", e?.message);
        return new Response(JSON.stringify({ error: "RigLab Assistant hit a problem on the server. Please try again in a minute.", code: "server" }),
          { status: 500, headers: { "Content-Type": "application/json" } });
      }
    }
    if (req.method !== "POST") return url.pathname === "/" ? new Response("RigLab licence server") : err("not found", 404);
    if (url.pathname === "/v1/stripe-webhook") return webhook(req, env);
    let b;
    try { b = await req.json(); } catch { return err("bad request"); }
    const mid = String(b.machine_id || "").slice(0, 64);
    try {
      switch (url.pathname) {
        case "/v1/activate": case "/v1/refresh": {
          const lic = await getLic(env, b.key);
          const bad = usable(lic);
          if (bad) return err(bad, url.pathname === "/v1/refresh" ? 403 : 404);
          if (!mid) return err("missing PC id");
          return issue(env, lic, mid, b.machine_name);
        }
        case "/v1/trial": {
          if (!validEmail(b.email) || !mid) return err("Type your email so your trial can be found again later.");
          const used = await env.DB.prepare("SELECT 1 FROM trials WHERE email = ? OR machine_id = ?").bind(b.email.toLowerCase(), mid).first();
          if (used) return err("A free trial was already used on this PC or email. You can still buy Pro or Lifetime.", 409);
          await env.DB.prepare("INSERT INTO trials (email, machine_id, started) VALUES (?, ?, ?)").bind(b.email.toLowerCase(), mid, now()).run();
          const id = makeKey();
          await env.DB.prepare("INSERT INTO licences (id, email, plan, status, expires_at, created) VALUES (?, ?, 'trial', 'active', ?, ?)")
            .bind(id, b.email.toLowerCase(), now() + Number(env.TRIAL_DAYS || 14) * DAY, now()).run();
          return issue(env, await getLic(env, id), mid, b.machine_name);
        }
        case "/v1/restore": {                                                    // same answer either way (privacy)
          if (!validEmail(b.email)) return err("Type the email you bought RigLab with.");
          const rows = (await env.DB.prepare("SELECT id, plan FROM licences WHERE email = ? AND status != 'refunded' AND plan != 'trial'").bind(b.email.toLowerCase()).all()).results || [];
          if (rows.length) await email(env, b.email, "Your RigLab licence key", "Your RigLab licence key(s):\n\n" + rows.map((r) => `${r.id} (${r.plan})`).join("\n") +
            "\n\nIn RigLab, open Settings → Plan & licence, paste the key and click Activate.");
          return json({ ok: true });
        }
        case "/v1/deactivate": {
          const lic = await getLic(env, b.key);
          if (!lic) return err("That licence key wasn't found.", 404);
          await env.DB.prepare("DELETE FROM activations WHERE licence_id = ? AND machine_id = ?").bind(lic.id, mid).run();
          return json({ ok: true, message: "That PC was removed. It goes back to Free." });
        }
        case "/v1/devices": {
          const lic = await getLic(env, b.key);
          if (!lic) return err("That licence key wasn't found.", 404);
          return json({ devices: await devices(env, lic.id) });
        }
        case "/v1/checkout": {
          const p = PLANS(env)[b.plan];
          if (!p) return err("unknown plan");
          const s = await stripe(env, "checkout/sessions", {
            mode: p.mode, "line_items[0][price]": p.price, "line_items[0][quantity]": 1, success_url: env.SITE_URL + "/thanks",
            cancel_url: env.SITE_URL + "/pricing", metadata: { plan: b.plan === "lifetime" ? "lifetime" : "subscription" },
            customer_email: validEmail(b.email) ? b.email : undefined, allow_promotion_codes: true,
            ...(p.mode === "payment" ? { customer_creation: "always" } : {}),
          });
          return json({ url: s.url });
        }
        case "/v1/portal": {
          const lic = await getLic(env, b.key);
          if (!lic?.stripe_customer) return err("This licence has no billing account (trials and gifted keys don't).", 404);
          const s = await stripe(env, "billing_portal/sessions", { customer: lic.stripe_customer, return_url: env.SITE_URL });
          return json({ url: s.url });
        }
        case "/v1/crash": case "/v1/feedback": {                                 // opt-in reports, already scrubbed by the app
          await env.DB.prepare("INSERT INTO reports (kind, app, body, received) VALUES (?, ?, ?, ?)")
            .bind(url.pathname.slice(4), String(b.app || "").slice(0, 20), JSON.stringify(b).slice(0, 10000), now()).run();
          return json({ ok: true });
        }
      }
    } catch (e) {
      console.log("error", e?.message);
      return err("Something went wrong on the licence server. Please try again in a minute.", 500);
    }
    return err("not found", 404);
  },
};
