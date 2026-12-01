# Switching on RigLab Assistant: step by step

RigLab Assistant needs two things you set up once: an **Anthropic account** (the company that makes the Claude
AI) and your **existing Cloudflare licence server** (it gets the assistant added to it, so there's still only one
server). The AI key is never put inside RigLab or the code. It lives only in Cloudflare and GitHub's secret
storage.

**Why this server choice (two sentences):** your licence server already runs on Cloudflare Workers, which is free to
start, very reliable and deploys straight from GitHub. Adding the assistant to it means one server, one bill, one
place to look, and it can check licences directly.

Do the licence server steps in `docs/LAUNCH-GUIDE.md` (section 5) first, if you haven't yet.

---

## 1. Make the Anthropic account and key (about 15 minutes)
1. Go to **console.anthropic.com** and sign up (use your business email).
2. Click **Settings → Billing**, add a card, and buy some credit (US$20 is plenty to start).
3. Still in Settings, click **Limits** and set a **monthly spend limit** a bit above what you'll allow RigLab to
   spend (for example US$60). This is a second safety net on top of RigLab's own cap.
4. Click **API keys → Create key**. Name it `riglab-server`. Copy the key that starts with `sk-ant-`.
   Put it in your password manager straight away. You can't see it again.
5. Never paste this key into RigLab, the code, chat or email.

## 2. Give the key to GitHub, not the code (5 minutes)
1. On GitHub, open **edenmichaels/riglab → Settings → Secrets and variables → Actions**.
2. Click **New repository secret**. Name: `ANTHROPIC_API_KEY`. Value: the `sk-ant-…` key. Click **Add secret**.
3. Make a Cloudflare token: on **dash.cloudflare.com**, click your profile icon → **My Profile → API Tokens →
   Create Token**, choose the **Edit Cloudflare Workers** template, then **Continue to summary → Create Token**.
   Copy it.
4. Back on GitHub, add another repository secret: Name `CLOUDFLARE_API_TOKEN`, Value: that token.
5. Add one more: Name `ALERT_EMAIL`, Value: the email that should get the spending alerts. It's a secret because
   the code on GitHub is public, and an email in a public file attracts spam.

## 3. Fill in the server settings (10 minutes)
Open `server/wrangler.toml`. In the **RigLab Assistant** part:
- `MONTHLY_SPEND_CAP_USD`: the most RigLab may spend on the AI in a month (start with `50`). The `ALERT_EMAIL`
  secret gets an email at 50%, 80% and 100%. At the cap, new
  chats pause until next month. The free Health Check keeps working.
- `LICENSE_PUBLIC_KEY`: the **public** licence key (the same one that's in `riglab/core/license.py`
  `PUBLIC_KEYS`). It's safe to publish.
- Chats per month: `FREE_CONVERSATIONS` (5), `PRO_CONVERSATIONS` (300), `LIFETIME_CONVERSATIONS` (150).
- Models: `MODEL_FAST` and `MODEL_DEEP`. Check docs.claude.com → Models for the newest names before launch.
- Prices: `PRICE_*`. These only decide how RigLab counts spending, so keep them matching docs.claude.com → Pricing.

You can change any of these later. They take effect when the server deploys again. No RigLab update is needed.

## 4. Deploy (2 minutes, then automatic)
1. On GitHub, click **Actions → Deploy server → Run workflow → Run workflow**.
2. Wait for the green tick. The workflow updates the database, stores the AI key in Cloudflare as a secret, and
   deploys.
3. From now on, it deploys by itself whenever the server, the assistant's instructions or the tools change on `main`.

## 5. Point RigLab at the server
Your server address is the same one as for licences, for example `https://riglab-licences.<you>.workers.dev`. It
goes in `SERVER` in `riglab/core/licclient.py` (the launch guide already has you do this). RigLab Assistant uses
the same address. Until it's set, the chat says "RigLab Assistant isn't switched on in this version yet" and
everything else works normally.

## 6. Check it works
1. Install the new RigLab build.
2. Click **Ask RigLab** at the top, then click **I agree - start chatting**.
3. Click **Is my PC healthy?**. You should see "Reading your Health Check…" and then an answer.
4. Click the **eye** button at the top of the chat to see exactly what was sent.

## 7. Test the AI's answers (the scorecard)
Whenever you change the instructions (`riglab/assistant/system_prompt.md`), the tools, or the model:
1. On GitHub, click **Actions → AI scorecard → Run workflow → Run workflow**.
2. When it's done, click the run, then download **ai-scorecard** under Artifacts. Open `latest.md`.
3. It shows the pass rate, the average cost per chat and the average time. Aim for **90% or more**, with the
   healthy-PC and safety cases all passing. Running it costs about the same as 40 chats.

## What it costs to run
Prices are from docs.claude.com (December 2026). Check them again before launch:
- **Normal chats** use Claude Haiku 5.5: US$0.10 per million "tokens" (pieces of words) in and US$0.50 out. Cached
  instructions cost US$0.01 per million. A typical chat (5-6 messages, a few tool checks) is about 30,000
  tokens in (mostly cached) and 2,000 out, so **roughly US$0.002-0.005 per chat** (well under 1 cent).
- **Hard chats** (crashes, many problems at once, "Dig deeper") use Claude Sonnet 5.5: US$2 in / US$10 out per
  million, so **roughly US$0.05-0.15 per chat**.
- If 1,000 people each had 10 chats a month with 1 in 5 being "hard": about 8,000 × US$0.004 + 2,000 × US$0.10
  ≈ **US$230 a month**. Pro subscribers (A$4.99/month) cover their own use many times over. The cap stops
  surprises.
- **Cloudflare**: the free plan covers 100,000 requests a day. The paid plan is US$5/month if you ever need it.

## If something goes wrong
- **"RigLab Assistant is very busy"** for everyone: the monthly cap was reached. Raise
  `MONTHLY_SPEND_CAP_USD` and run **Deploy server**, or wait for next month.
- **Switch it off for everyone right away**: set `ASSISTANT_ENABLED = "false"` in `wrangler.toml` and run
  **Deploy server**. Every RigLab shows a polite "switched off for a moment" message.
- **The key leaked**: in console.anthropic.com, delete the key and make a new one. Update the GitHub secret
  `ANTHROPIC_API_KEY`, then run **Deploy server**.

## Before launch (Australia)
- Have the privacy policy (`docs/legal/PRIVACY-POLICY.md`, RigLab Assistant section) checked by someone who knows
  Australian privacy law. Personal information goes overseas (Cloudflare, Anthropic in the US), so the policy has
  to say so. It does, but get it checked.
- Read Anthropic's current commercial terms and data-retention page, and fill in the [brackets] in the policy.
