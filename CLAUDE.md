# RigLab — notes for Claude Code

Read this first, every session. It holds everything decided about RigLab in the claude.ai chats so far.
Longer background is in `docs/claude/`.

## What RigLab is

A Windows desktop app (Python + pywebview, ships as `RigLab.exe` from an Inno Setup installer) for PC health
checks, diagnostics, RGB lighting, fan control, overclocking/GPU tuning, an in-game overlay and a built-in AI
assistant ("RigLab Assistant"). Current version: **3.19.0**. Owner: Eden Michaels (GitHub `edenmichaels/riglab`).

Eden's own PC (the main test machine) has Logitech G560 speakers, a SteelSeries Apex 3 keyboard and a Corsair
Lighting Node Pro. There is **no AMD graphics card** in it any more.

## How Eden works

- **Eden is not a programmer.** Explain every decision in plain language. When he has to do something (click a
  setting, make an account, paste a key), say exactly what to click.
- Eden writes prompts in claude.ai and pastes them here. Do the work end to end: code, tests, commit, push.
- **RigLab is one piece of software.** Never label work "Part A/B/C/D" anywhere: replies, commits, branches or the app.
- When something is done, tell him in plain words what changed, what he can try, and what (if anything) he needs to do.

## Product rules (don't break these)

- **Zero-Bloat & Offline-First.** Safety monitoring, stock resets and the free Health Check always work offline
  and are never paywalled.
- **Simple view by default**, Advanced view as a toggle. Simple view hides things but never removes them.
  Plain language at a 10–12 year old reading level; technical detail only in Advanced view or behind "Show details".
  For any technical feature, offer the simple option first.
- **Risk level on every action** (Low / Medium / High) with an ⓘ info card.
- **Restore-point rule:** High-risk actions are blocked without a restore point; Medium-risk actions ask first;
  a restore point from the last 24 hours counts as covered.
- **The AI assistant never acts on its own.** It can read anything; every change is an action card the user clicks.
  Hard limits are enforced in the tool registry (code), not only in the prompt. No remote control of anyone's PC.
- **No API keys in the app or repo.** The AI key and Stripe keys live only as GitHub/Cloudflare secrets.
- **Users install RigLab only.** OpenRGB and PawnIO are bundled in the installer (OpenRGB stays a separate program).
  No custom kernel driver.
- **Closed-source, sold commercially → clean-room only.** No GPL/EUPL code (OpenRGB, WLED, FastLED etc.) may be
  copied in. RigLab's own device drivers, lighting effects and palettes are written from scratch from public
  standard maths/protocol knowledge. `tests/test_effects.py::test_no_wled_or_fastled_code_or_names_left` guards this.
- **Developer edition for now.** `EDITION = "developer"` in `riglab/core/config.py`: every release is Eden's
  full-access build. No Free/Pro public release until Eden says so. Payments will use Stripe (Free / Pro / Lifetime,
  one-time and subscription); the licensing code already exists.

## Code map (short)

| Where | What |
|---|---|
| `main.py`, `riglab/app.py` | Start-up, window, tray |
| `riglab/api.py` | Every method the screens call (`Api` class) |
| `riglab/core/` | Hardware, sensors, fans, RGB/lighting engine (`fx*.py`), OC, overlay, licensing, config |
| `riglab/core/devices/` | RigLab's own clean-room device drivers |
| `riglab/web/` | The UI: `index.html`, `app.css`, `js/pages_*.js`, `js/demo.js` (preview mode with fake data) |
| `riglab/tools/` | Tool registry shared by buttons and the AI (`catalog.py`, `registry.py`) |
| `riglab/assistant/` | RigLab Assistant: snapshot, redaction, chat loop, `system_prompt.md` |
| `riglab/health/rules.yaml` | Offline Health Check rules |
| `riglab/mock/`, `tests/ai_scenarios/` | Pretend PCs for testing |
| `server/` | Cloudflare Worker: licence check, chat quotas, spend cap, AI pass-through |
| `tools/` | Build/export scripts (`export_fx.py`, `export_assistant.py`, `make_icons.py`, `ai_scorecard.py` …) |
| `installer/` | Inno Setup installer script |
| `docs/` | Launch guide, devices, privacy, Stripe test plan, `docs/ai/` (assistant setup and capability map) |
| `docs/claude/` | Background from the claude.ai project (effects guide, assistant docs, workflow) |

## Everyday commands

- **Python environment lives outside Dropbox**: `C:\Users\edenm\.venvs\riglab` (Python 3.12, from
  `requirements.txt` + pytest). Never make a `.venv` inside this folder — Dropbox would sync thousands of files.
  Run things with `C:/Users/edenm/.venvs/riglab/Scripts/python`.
- The git repo is the inner `RigLab\RigLab` folder; the outer `RigLab` folder only holds `.claude/launch.json`
  (the `ui-preview` server for Claude's browser pane, port 8000).
- Tests: `python -m pytest -q -p no:cacheprovider` (843 pass on Windows as of 20 Dec 2026; 838 + 5 skipped on
  Linux). Run before every commit. The Windows overlay tests open real windows briefly — that's expected.
- Eden's installed RigLab.exe is usually running. Starting RigLab from source (`python main.py`) **closes it**
  (single-instance takeover), so ask before doing that; use the UI preview instead where possible.
- UI preview without hardware: open `riglab/web/index.html` in a normal browser, or
  `python -m http.server 8000 --directory riglab/web` and go to http://localhost:8000. It uses `js/demo.js`
  (fake numbers). Use this for look-and-feel tweaks — no build needed.
- After changing effects: `python tools/export_fx.py`. After changing the assistant prompt or tools:
  `python tools/export_assistant.py`. After adding icons: `python tools/make_icons.py`.

## Releasing a version

1. Bump `APP_VERSION` in `riglab/core/config.py` **and** `WEB_VERSION` in `riglab/web/js/app.js` (a test checks
   they match). MINOR for features, PATCH for fixes.
2. Add a "NEW IN x.y.z" note to `README.txt` (the update screen shows it), an entry in `CHANGELOG.md`,
   and update the version in `README.md`'s download link.
3. Run the tests, commit, push, then tag `vX.Y.Z` and push the tag. GitHub Actions (`release.yml`) builds the
   installer on Windows and makes a draft Release. CI (`ci.yml`) runs on pushes to `main` and on PRs.

## Branches — read this

`main` is out of date (3.17.0). The newest work was stacked on feature branches and never merged:
`effects-hub` (3.18.0) → `per-led-diagram` (3.19.0). This folder is `per-led-diagram` + the Claude Code setup,
on a branch called `claude-code`. **First job in Claude Code: push `claude-code`, open a PR into `main`,
merge it, and work from `main` from then on** (one short-lived branch per change, merged when tests pass).
The old branches (`feature/*`, `licensing`, `home-3d`, etc.) are all already inside this code and can be deleted
once Eden agrees. `feature/overlay-fps`, `feature/simple-mode`, `feature/simple-polish` each have 1–3 old commits
(3.7–3.9 era) that were superseded; don't revive them.

## Open ideas / what's next

- Commercial launch prep: public edition switch, Stripe live mode, code signing (`docs/CODE-SIGNING.md`),
  privacy policy checked for Australia, advertising (`docs/LAUNCH-GUIDE.md`).
- Fan curves, profiles and audio lighting, built in the Simple-view style.
- Eden likes how everything works but wants the UI to look better — expect lots of visual tweak requests.
- Long-term: fully standalone, auto-detects whatever hardware is in any PC.
