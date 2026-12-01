# RigLab Assistant: how it works (plain words)

**What it is:** a chat inside RigLab. You ask "Why is my PC loud?", and it looks at your PC's real readings,
explains what's going on in simple words, and suggests one fix at a time.

**How it stays safe**
- **It can look at anything, but it can't change anything by itself.** Every change shows up as a card with
  **Do it** and **Not now**. Nothing happens until you click Do it.
- **Unsafe values are blocked in the code, not just in the AI's instructions.** Every RigLab tool has hard limits
  (for example fans can't go below 30%, graphics card tuning stays in small steps, never voltage). If the AI asks
  for something outside them, RigLab refuses before anything happens, and the AI is told why.
- **Medium and high risk changes** follow RigLab's restore-point rule (a safety backup first). After the change,
  there's a 15-second "Keep these settings?" countdown, then a 1-minute temperature watchdog. If you don't click
  Keep, or it gets too hot, RigLab puts it back.
- **No remote control.** The tools run only inside RigLab on your PC. The server just passes messages to the AI.

**How a chat flows**
1. You type a question. RigLab adds a small summary of your PC (parts, temperatures, Health Check findings), with
   names and serial numbers removed.
2. RigLab sends it to **your server** (Cloudflare). The server checks the licence and how many chats are left,
   adds the assistant's instructions, and passes it to Claude.
3. Claude answers, or asks to use a tool. Look-only tools ("check temperatures") run straight away. Change tools
   become cards.
4. Results go back to Claude, and it keeps going until it has an answer (at most 12 tool uses per message).

**The pieces (for whoever maintains it)**
| Piece | Where |
|---|---|
| Every RigLab capability, registered once (buttons and AI share it) | `riglab/tools/catalog.py`, `registry.py` |
| What each Api method does | `docs/ai/capability-map.md` |
| Offline Health Check rules (free, no AI) | `riglab/health/rules.yaml` |
| PC snapshot, redaction, 30-minute history | `riglab/assistant/` |
| The chat loop, cards, safety net | `riglab/assistant/session.py` |
| The assistant's instructions (versioned) | `riglab/assistant/system_prompt.md` |
| The chat panel | `riglab/web/js/assistant.js` |
| Server (licence, chats left, spend cap, streaming) | `server/src/assistant.js` |
| Pretend PCs and 40 test scenarios | `riglab/mock/`, `tests/ai_scenarios/` |
| Real-AI scorecard | `tools/ai_scorecard.py` (GitHub: Actions → AI scorecard) |

**How to update it**
- **Change what the assistant says or does:** edit `riglab/assistant/system_prompt.md`, change the version line
  at the top, then run `python tools/export_assistant.py`. Run the scorecard. When it's merged to `main`, the
  server updates itself. No RigLab update is needed.
- **Add a health rule:** add it to `rules.yaml`. The tests check it.
- **Add a tool:** register it in `catalog.py`, add it to the capability map and to at least one scenario, then
  run `python tools/export_assistant.py`. The tests fail until all of that is done.
- **Change chats per month, the spend cap or the model:** `server/wrangler.toml`, then Deploy server.

**What it costs:** see `SETUP-FOR-EDEN.md` → "What it costs to run". Normal chats are well under 1 cent. The
monthly cap and email alerts stop surprises.
