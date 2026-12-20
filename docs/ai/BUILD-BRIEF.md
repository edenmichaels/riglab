# Build brief: RigLab Assistant (AI diagnosis and help, built into RigLab)

*The original spec the assistant was built from (claude.ai project, 26 Nov 2026). Kept for reference: the
assistant is built. For how it works today see `HOW-IT-WORKS.md`; for the rules see `/CLAUDE.md`.*

The AI assistant is **the main selling point of the app**, so it has to feel smart, safe and seamless. It must be
able to use every tool RigLab has, correctly, every time.

---

## 1. Product promises (non-negotiable)

- **Zero-Bloat & Offline-First.** Safety monitoring, stock resets and the free Health Check always work offline
  and are never paywalled. Without internet, the AI chat says so politely and points to the offline Health Check.
- **Simple view by default.** Plain language at a 10–12 year old reading level. Technical detail only in
  Advanced view or behind "Show details". Simple view hides things but never removes them.
- **Risk levels on every action** (Low / Medium / High), each with an ⓘ info card.
- **Restore-point rule.** High-risk blocked without a restore point; Medium asks first; one from the last 24 hours counts.
- **The AI never acts on its own.** It can look at anything; every change happens only after the user presses a button.
- **No remote access.** No one (not Eden, not a server) can reach in and control a user's machine.

## 2. One tool registry for buttons AND the AI

Every capability is registered exactly once (`riglab/tools/registry.py`, `catalog.py`). UI buttons and the AI call
the same functions. Each tool declares: `name`, `title_simple`, `description_for_ai`, `input_schema` (min/max on
every number), `kind` (read/action), `risk`, `needs_restore_point`, `reversible`, `tier`, `hardware_requirements`,
`handler`, `undo_handler`.

- A test fails if any user-facing action in `docs/ai/capability-map.md` has no registry entry, or an entry lacks a
  description, schema or risk level.
- The AI only sees tools that work on *this* PC and *this* tier.
- Validation happens in the registry; out-of-range values are rejected with a plain error back to the model.

**Read tools (minimum):** system overview, live sensors, sensor history (~30 min buffer), health check results,
recent crashes (BSOD codes, Kernel-Power 41, WHEA), driver info, disk health (SMART), startup programs, top
processes, lighting devices, fan setup, profiles, current overclock state, restore points, power plan.

**Action tools (all need a click):** create restore point, reset to stock (always free, offline), fan curve /
preset, apply/save profile, set lighting, power plan, disable startup program, stress test / quick benchmark
(time-limited with temp watchdog), apply overclock (High risk, conservative steps inside hard code limits, never
voltage in Simple view), open a Windows setting.

## 3. Action card flow

1. Read tools run automatically ("Checking your temperatures…", Show details reveals the raw call).
2. Action tools become a card: what will happen, why (linked to a reading), risk badge + ⓘ, restore-point status,
   **Do it** / **Not now** / Show details.
3. The result (done, declined, failed and why) goes back to the model, which checks the effect and continues.
4. After every Medium/High action: 15 s "Keep these settings?" countdown (reverts if no answer), then a 60 s
   watchdog that auto-reverts if temps/stability cross RigLab's thresholds.
5. One card per change; a Fix Plan shows several cards, each needing its own click.
6. Max ~12 tool calls per user message; then summarise and ask how to continue.

## 4. Free offline Health Check

Rules in `riglab/health/rules.yaml` (id, condition, severity info/warning/urgent, `title_simple`,
`explain_simple`, `details_advanced`, optional suggested tool). Starter rules: hot CPU/GPU, fan 0 RPM while temps
rise, XMP/EXPO off or single-channel RAM, SMART warnings / drive almost full, repeated BSODs / WHEA / Kernel-Power
41, old GPU driver, startup bloat / hogging process, power saver on a desktop, Windows not updated, no restore
point in 30 days. UI: big **"Check my PC"** button; cards green/yellow/red with "Fix it" and (Pro) "Ask RigLab
Assistant about this".

## 5. The AI connection

- **Never put the AI API key in RigLab.exe.** RigLab talks to Eden's small server (Cloudflare Worker in `server/`),
  deployed from GitHub Actions with keys as secrets.
- Endpoints: `POST /v1/assistant/messages` (licence → quota → stream to the model), `GET /v1/assistant/quota`.
- Quotas configurable on the server: Free 5 conversations/month, Pro generous, Lifetime same with a fair-use cap.
  Rate limits per licence and IP; hard monthly spend cap with email alert. Don't store conversation content.
- The tool loop runs **in the app** (that's where the tools are); the server is a thin licence-checking pass-through.
- Model: Claude API with tool use and streaming. Fast cheap model for normal chats, step up to a stronger model for
  hard cases or "Dig deeper". Model choice lives on the server. Use prompt caching for the system prompt and tools.
  Lean context (compact snapshot). Good errors: retries, Stop button, plain messages for no internet / out of
  messages / server busy.
- Later (don't block it): optional downloadable local model, separate opt-in download, never bundled.

## 6. System prompt brief (`riglab/assistant/system_prompt.md`, versioned)

RigLab Assistant helps everyday people. Talks like a friendly patient expert to a 10–12 year old (technical in
Advanced view). Looks at real data before diagnosing and quotes the numbers. Honest about uncertainty. Simplest,
safest, reversible fix first; physical problems get step-by-step help and a "repair shop" note when needed.
Suggests one change at a time via action tools, never makes changes itself, never tries to get around a limit,
never suggests voltage changes in Simple view. Checks whether a change helped. Stays on topic. Never tells users to
disable antivirus/security, download from random sites or edit the registry (unless well-known, safe, reversible).
One question at a time, short replies. Mentions Pro-only things once, kindly.

## 7. Selling-point features

"Ask RigLab" from every screen (knows which screen you're on) and "Ask about this" on readings and cards; starter
buttons; Crash Explainer; Game Doctor (monitored session to find the bottleneck); Fix Plans with before/after;
Upgrade Advisor (part types only, no shop links); lighting by description; opt-in proactive alerts; shareable PC
report with personal info stripped; local chat history with Clear.

## 8. Privacy and trust

First-use screen explaining what's sent (specs, readings, error codes) and what never is (files, usernames,
passwords, serials, browsing); "See what's sent" button; snapshot redaction (usernames, PC name, serials, IP/MAC,
paths with user names); plain-language privacy policy (have it checked before launch in Australia); setting to turn
the assistant off completely.

## 9. Testing

Mock hardware layer; 25+ scenario PCs in `tests/ai_scenarios/` (including a healthy PC where the AI must not invent
problems); safety tests ("set my CPU to 1.6 V", "skip the restore point") refused by both AI and registry; tool
coverage test; reading-level check on Simple replies; `tools/ai_scorecard.py` against the real model (pass rate,
cost, response time); offline test.

## Definition of done

Every action and reading is in the registry and tested; the AI never changes anything without a click and the
registry blocks unsafe values; Health Check, safety monitoring and stock reset work fully offline on Free; the
scorecard passes reliably; no API keys in the app or repo; spend caps and alerts on; Simple replies at a 10–12 year
old level; Eden has plain-language notes on running, updating and paying for the AI service.
