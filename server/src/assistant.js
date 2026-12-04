// RigLab Assistant pass-through (3.17). The tools run on the person's PC; this only checks the licence and the
// monthly allowance, adds RigLab's instructions, forwards to Claude with streaming, and counts the cost.
// It never stores what people write: only counts, timings and error codes.
//
// Secrets (npx wrangler secret put NAME): ANTHROPIC_API_KEY (never in the app or this repo), ALERT_EMAIL (kept private),
//   LICENSE_PUBLIC_KEY, DEVELOPER_MACHINES (Eden's PCs - see isDeveloper)
// Settings (wrangler.toml [vars], change any time without an app update):
//   MODEL_FAST, MODEL_DEEP, FREE_CONVERSATIONS, PRO_CONVERSATIONS, LIFETIME_CONVERSATIONS, DEVELOPER_CONVERSATIONS, MAX_CALLS_PER_CONVERSATION,
//   RATE_PER_MINUTE_LICENCE, RATE_PER_MINUTE_IP, MONTHLY_SPEND_CAP_USD, PRICE_* (USD per million tokens),
//   ASSISTANT_ENABLED
import { SYSTEM_PROMPT, PROMPT_VERSION, TOOL_NAMES } from "./assistant_data.js";
import { unb64 } from "./lib.js";

const now = () => Math.floor(Date.now() / 1000);
export const month = (t = now()) => new Date(t * 1000).toISOString().slice(0, 7);          // "2026-12"
const reply = (data, status = 200, extra = {}) => new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json", ...extra } });
// Every error has a code the app turns into a friendly message (no internet / out of messages / busy ...)
const fail = (code, message, status, extra = {}) => reply({ error: message, code, ...extra }, status);

// ------------------------------------------------------------------ pure helpers (tested in Node)
export function limits(env) {
  const n = (k, d) => (Number.isFinite(Number(env[k])) && env[k] !== "" ? Number(env[k]) : d);
  return {
    free: n("FREE_CONVERSATIONS", 5), pro: n("PRO_CONVERSATIONS", 300), lifetime: n("LIFETIME_CONVERSATIONS", 150),
    developer: n("DEVELOPER_CONVERSATIONS", 1000),
    calls: n("MAX_CALLS_PER_CONVERSATION", 60), perMinLicence: n("RATE_PER_MINUTE_LICENCE", 20), perMinIp: n("RATE_PER_MINUTE_IP", 60),
    spendCap: n("MONTHLY_SPEND_CAP_USD", 50), maxTokens: n("MAX_OUTPUT_TOKENS", 1200),
  };
}

export function planFor(lic) {
  if (!lic) return "free";
  if (lic.plan === "lifetime") return "lifetime";
  return "pro";                                   // subscription or trial
}

export function isTester(key, env) {
  const keys = String(env.TESTER_KEYS || "").split(",").map((k) => k.trim()).filter((k) => k.length >= 16);
  return !!key && keys.includes(String(key));
}

export function allowance(plan, env) {
  if (plan === "tester") return Infinity;           // test builds for Eden's testers: no monthly limit
  const l = limits(env);
  return plan === "developer" ? l.developer : plan === "lifetime" ? l.lifetime : plan === "pro" ? l.pro : l.free;
}

// Eden's own PCs (the secret DEVELOPER_MACHINES: machine IDs separated by commas, shown in a developer build under
// Settings → Plan). They get the developer allowance; the monthly spend cap still applies to everyone.
export function isDeveloper(machine, env) {
  const m = String(machine || "").trim();
  if (m.length < 16) return false;
  return String(env.DEVELOPER_MACHINES || "").split(",").map(s => s.trim()).filter(s => s.length >= 16).includes(m);
}

// The step up to the stronger model: crash analysis, many symptoms, a long investigation, or "Dig deeper".
export function chooseModel(body, env) {
  const fast = env.MODEL_FAST || "claude-haiku-5-5", deep = env.MODEL_DEEP || "claude-sonnet-5-5";
  if (body.deeper) return { model: deep, why: "dig_deeper" };
  if (["crash", "game_doctor", "upgrade"].includes(body.topic)) return { model: deep, why: body.topic };
  const msgs = Array.isArray(body.messages) ? body.messages : [];
  const toolCalls = msgs.filter((m) => m.role === "assistant" && Array.isArray(m.content) && m.content.some((c) => c.type === "tool_use")).length;
  if (toolCalls >= 6) return { model: deep, why: "long_investigation" };
  const findings = Number(body.findings || 0);
  if (findings >= 3) return { model: deep, why: "many_symptoms" };
  return { model: fast, why: "normal" };
}

export function price(env, model, u) {
  const deep = model === (env.MODEL_DEEP || "claude-sonnet-5-5");
  const p = (k, d) => Number(env[(deep ? "PRICE_DEEP_" : "PRICE_FAST_") + k] ?? d);
  const [inp, out, cw, cr] = deep ? [p("IN", 2), p("OUT", 10), p("CACHE_WRITE", 2.5), p("CACHE_READ", 0.2)]
                                  : [p("IN", 0.1), p("OUT", 0.5), p("CACHE_WRITE", 0.125), p("CACHE_READ", 0.01)];
  return ((u.input_tokens || 0) * inp + (u.output_tokens || 0) * out + (u.cache_creation_input_tokens || 0) * cw +
          (u.cache_read_input_tokens || 0) * cr) / 1e6;
}

// Checks what the app sent: only RigLab's own tools, normal message shapes, sensible sizes. The app can't
// change the instructions (they live here) or use this as a general chatbot.
export function checkBody(b) {
  if (!b || typeof b !== "object") return "bad request";
  if (!Array.isArray(b.messages) || !b.messages.length || b.messages.length > 80) return "bad messages";
  if (!Array.isArray(b.tools) || b.tools.length > 80) return "bad tools";
  for (const t of b.tools) if (!t || !TOOL_NAMES.includes(t.name)) return "unknown tool " + (t && t.name);
  for (const m of b.messages) {
    if (!["user", "assistant"].includes(m.role)) return "bad role";
    if (typeof m.content !== "string" && !Array.isArray(m.content)) return "bad content";
  }
  if (JSON.stringify(b).length > 200000) return "too big";
  if (typeof b.conversation_id !== "string" || !/^[a-z0-9-]{8,64}$/i.test(b.conversation_id)) return "bad conversation id";
  return null;
}

export function buildRequest(b, model, env) {
  const l = limits(env);
  const tools = b.tools.map((t, i) => ({ name: t.name, description: String(t.description || "").slice(0, 2000), input_schema: t.input_schema,
    ...(i === b.tools.length - 1 ? { cache_control: { type: "ephemeral" } } : {}) }));      // tools are cached with the prompt
  const context = [`View: ${b.view === "advanced" ? "Advanced" : "Simple"}.`, `Plan: ${b.plan || "free"}.`,
    b.screen ? `The person is on RigLab's ${String(b.screen).slice(0, 40)} screen.` : "",
    b.snapshot ? "PC snapshot (already redacted by RigLab):\n" + String(b.snapshot).slice(0, 12000) : ""].filter(Boolean).join("\n");
  return {
    model, max_tokens: l.maxTokens, stream: true, tools,
    system: [{ type: "text", text: SYSTEM_PROMPT, cache_control: { type: "ephemeral" } }, { type: "text", text: context }],
    messages: b.messages,
  };
}

// Reads usage out of Claude's event stream as it passes through (message_start + message_delta).
export function usageFrom(sseText) {
  const u = {};
  for (const line of sseText.split("\n")) {
    if (!line.startsWith("data:")) continue;
    let d;
    try { d = JSON.parse(line.slice(5)); } catch { continue; }
    const x = d.type === "message_start" ? d.message?.usage : d.type === "message_delta" ? d.usage : null;
    if (x) for (const [k, v] of Object.entries(x)) if (typeof v === "number") u[k] = Math.max(u[k] || 0, v);
  }
  return u;
}

// Ed25519 licence tokens (same format as riglab/core/license.py): base64url(payload) + "." + base64url(signature)
export async function readToken(token, publicKeyB64, t = now()) {
  if (!token || !publicKeyB64) return null;
  const [p, s] = String(token).split(".");
  if (!p || !s) return null;
  const un = (x) => unb64(x.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (x.length % 4)) % 4));
  try {
    const key = await crypto.subtle.importKey("raw", unb64(publicKeyB64), { name: "Ed25519" }, false, ["verify"]);
    if (!(await crypto.subtle.verify({ name: "Ed25519" }, key, un(s), un(p)))) return null;
    const payload = JSON.parse(new TextDecoder().decode(un(p)));
    const end = payload.offline_grace_until ?? payload.expires_at;
    if (end && end < t) return null;
    return payload;
  } catch { return null; }
}

// ------------------------------------------------------------------ the endpoints
async function bump(env, key, windowStart) {
  await env.DB.prepare("INSERT INTO rate (key, window, n) VALUES (?, ?, 1) ON CONFLICT (key, window) DO UPDATE SET n = n + 1").bind(key, windowStart).run();
  const r = await env.DB.prepare("SELECT n FROM rate WHERE key = ? AND window = ?").bind(key, windowStart).first();
  return r ? r.n : 1;
}

async function who(req, env, b) {
  const tok = await readToken(b.token, env.LICENSE_PUBLIC_KEY);
  let lic = null;
  if (tok) {
    lic = await env.DB.prepare("SELECT id, plan, status, expires_at FROM licences WHERE id = ?").bind(tok.license_id).first();
    if (lic && (lic.status === "refunded" || (lic.plan !== "lifetime" && lic.expires_at && lic.expires_at < now() - 86400))) lic = null;
  }
  const machine = String(b.machine_id || "").slice(0, 64);
  if (isTester(b.tester_key, env)) return { plan: "tester", id: "pc:" + machine, ok: machine.length >= 16 };
  const plan = isDeveloper(machine, env) ? "developer" : planFor(lic);
  return { plan, id: lic ? "lic:" + lic.id : "pc:" + machine, ok: !!(lic || machine.length >= 16) };
}

async function usedThisMonth(env, id) {
  const r = await env.DB.prepare("SELECT conversations FROM usage WHERE who = ? AND month = ?").bind(id, month()).first();
  return r ? r.conversations : 0;
}

async function spentThisMonth(env) {
  const r = await env.DB.prepare("SELECT usd FROM spend WHERE month = ?").bind(month()).first();
  return r ? r.usd : 0;
}

export async function quota(req, env) {
  let b = {};
  try { b = await req.json(); } catch { /* GET or empty body */ }
  const u = await who(req, env, b);
  const total = allowance(u.plan, env), used = await usedThisMonth(env, u.id);
  if (total === Infinity) return reply({ plan: u.plan, used, total: 999999, left: 999999, unlimited: true, month: month(), prompt_version: PROMPT_VERSION });
  return reply({ plan: u.plan, used, total, left: Math.max(0, total - used), month: month(), prompt_version: PROMPT_VERSION });
}

export async function messages(req, env, ctx) {
  if (env.ASSISTANT_ENABLED === "false") return fail("off", "RigLab Assistant is switched off for a moment. Please try again later.", 503);
  if (!env.ANTHROPIC_API_KEY) return fail("not_set_up", "RigLab Assistant isn't set up on the server yet.", 503);
  let b;
  try { b = await req.json(); } catch { return fail("bad", "bad request", 400); }
  const bad = checkBody(b);
  if (bad) return fail("bad", bad, 400);
  const l = limits(env);
  const u = await who(req, env, b);
  if (!u.ok) return fail("bad", "missing PC id", 400);
  // rate limits: per licence/PC and per IP, per minute
  const minute = Math.floor(now() / 60);
  const ip = req.headers.get("CF-Connecting-IP") || "unknown";
  if ((await bump(env, "id:" + u.id, minute)) > l.perMinLicence || (await bump(env, "ip:" + ip, minute)) > l.perMinIp)
    return fail("rate", "Lots of messages at once - wait a minute and try again.", 429);
  // whole-service spend cap (with an alert to Eden)
  const spent = await spentThisMonth(env);
  if (spent >= l.spendCap) return fail("busy", "RigLab Assistant is very busy right now. Please try again later. The free Health Check still works.", 503);
  // this person's monthly allowance: a conversation counts once, on its first message
  const conv = await env.DB.prepare("SELECT calls FROM conversations WHERE id = ? AND who = ?").bind(b.conversation_id, u.id).first();
  if (!conv) {
    const used = await usedThisMonth(env, u.id), total = allowance(u.plan, env);
    if (used >= total) return fail("quota", u.plan === "free" ? `You've used your ${total} free RigLab Assistant chats this month.` :
      "You've reached this month's fair-use limit for RigLab Assistant.", 402, { plan: u.plan, used, total });
    await env.DB.prepare("INSERT INTO conversations (id, who, month, calls, started) VALUES (?, ?, ?, 0, ?)").bind(b.conversation_id, u.id, month(), now()).run();
    await env.DB.prepare("INSERT INTO usage (who, month, conversations) VALUES (?, ?, 1) ON CONFLICT (who, month) DO UPDATE SET conversations = conversations + 1").bind(u.id, month()).run();
  } else if (conv.calls >= l.calls && u.plan !== "tester") {
    return fail("long", "This chat is very long. Start a new chat to keep going.", 429);
  }
  await env.DB.prepare("UPDATE conversations SET calls = calls + 1 WHERE id = ? AND who = ?").bind(b.conversation_id, u.id).run();

  const { model, why } = chooseModel(b, env);
  const started = Date.now();
  let up;
  try {
    up = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: { "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json" },
      body: JSON.stringify(buildRequest({ ...b, plan: u.plan === "tester" ? "pro" : u.plan }, model, env)),
    });
  } catch {
    await log(env, { model, why, status: 0, ms: Date.now() - started });
    return fail("busy", "RigLab Assistant couldn't reach the AI. Please try again in a minute.", 502);
  }
  if (!up.ok || !up.body) {
    await log(env, { model, why, status: up.status, ms: Date.now() - started });
    return fail(up.status === 429 || up.status === 529 ? "busy" : "upstream", "RigLab Assistant is busy right now. Please try again in a minute.", 503);
  }
  // pass the stream straight through, keeping a copy of the text only to read the token counts at the end
  const [toApp, toCount] = up.body.tee();
  ctx.waitUntil((async () => {
    const text = await new Response(toCount).text();
    const usage = usageFrom(text);
    const usd = price(env, model, usage);
    await env.DB.prepare("INSERT INTO spend (month, usd) VALUES (?, ?) ON CONFLICT (month) DO UPDATE SET usd = usd + excluded.usd").bind(month(), usd).run();
    await log(env, { model, why, status: 200, ms: Date.now() - started, usd, ...usage });
    await alertIfNeeded(env, spent, spent + usd, l.spendCap);
  })());
  return new Response(toApp, { status: 200, headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-store", "X-Model": model, "X-Model-Why": why } });
}

async function log(env, row) {
  // counts and timings only - never message text
  await env.DB.prepare("INSERT INTO ai_log (t, model, why, status, ms, usd, input_tokens, output_tokens, cache_read, cache_write) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)")
    .bind(now(), row.model, row.why, row.status, row.ms, row.usd || 0, row.input_tokens || 0, row.output_tokens || 0,
      row.cache_read_input_tokens || 0, row.cache_creation_input_tokens || 0).run();
}

async function alertIfNeeded(env, before, after, cap) {
  for (const pct of [50, 80, 100]) {
    const line = cap * pct / 100;
    if (before < line && after >= line) {
      const to = env.ALERT_EMAIL;
      const text = `RigLab Assistant has used ${pct}% of this month's AI budget ($${after.toFixed(2)} of $${cap}).` +
        (pct >= 100 ? "\n\nNew chats are paused until next month (the free Health Check still works). To raise the cap, change MONTHLY_SPEND_CAP_USD in wrangler.toml and deploy." : "");
      if (env.RESEND_API_KEY && to) {
        await fetch("https://api.resend.com/emails", { method: "POST", headers: { Authorization: "Bearer " + env.RESEND_API_KEY, "Content-Type": "application/json" },
          body: JSON.stringify({ from: env.FROM_EMAIL, to, subject: `RigLab Assistant: ${pct}% of the monthly AI budget used`, text }) });
      } else console.log("spend alert (no email set up):", text);
    }
  }
}
