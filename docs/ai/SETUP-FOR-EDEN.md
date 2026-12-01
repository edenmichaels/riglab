# Switching on RigLab Assistant: step by step

RigLab Assistant needs two things you set up once: an **Anthropic account** (the company that makes the Claude
AI) and your **existing Cloudflare licence server** (it gets the assistant added to it, so there's still only one
server). The AI key is never put inside RigLab or the code. It lives only in Cloudflare and GitHub's secret
storage.

**Why this server choice (two sentences):** your licence server already runs on Cloudflare Workers, which is free to
start, very reliable and deploys straight from GitHub. Adding the assistant to it means one server, one bill, one
place to look, and it can check licences directly.

GitHub does the server setup for you. Your jobs are making two accounts, adding three secrets on GitHub,
and clicking one button.

---

## 1. Cloudflare account and token (about 10 minutes)
1. Go to **dash.cloudflare.com** and sign up (free). Confirm your email.
2. Click the person icon (top right) → **My Profile** → **API Tokens** (on the left) → **Create Token**.
3. At the bottom, next to **Create Custom Token**, click **Get started**.
4. **Token name:** `riglab-github`.
5. Under **Permissions**, add these rows (use **+ Add more** for each new row):
   - **Account** · **Account Settings** · **Read**
   - **Account** · **Workers Scripts** · **Edit**
   - **Account** · **D1** · **Edit**
   - **User** · **Memberships** · **Read**
   - **User** · **User Details** · **Read**
6. Click **Continue to summary**, then **Create Token**. Copy the token into your password manager. Cloudflare
   only shows it once.

## 2. Anthropic account and AI key (about 15 minutes)
1. Go to **console.anthropic.com** and sign up (use your business email).
2. Click **Settings → Billing**, add a card, and buy some credit (US$20 is plenty to start).
3. Still in Settings, click **Limits** and set a **monthly spend limit** a bit above what you'll allow RigLab to
   spend (for example US$60). This is a second safety net on top of RigLab's own cap.
4. Click **API keys → Create key**, name it `riglab-server`, and copy the key that starts with `sk-ant-`. Put it in
   your password manager straight away. You can't see it again.
5. Never paste this key into RigLab, the code, chat or email.

## 3. Three GitHub secrets (5 minutes)
Use a web browser on a computer (the GitHub phone app has no secrets page). Make sure you're signed in as
`edenmichaels`.
1. Go to **github.com/edenmichaels/riglab/settings/secrets/actions**. If GitHub asks for your password or 2FA
   code, enter it.
2. Click **New repository secret**, type the **Name**, paste the **Secret**, then click **Add secret**. Do this three times:
   - `CLOUDFLARE_API_TOKEN`: the Cloudflare token
   - `ANTHROPIC_API_KEY`: the `sk-ant-…` key
   - `ALERT_EMAIL`: the email for spending alerts. It's kept secret because the code on GitHub is public.
   Names can only contain capital letters, numbers and underscores, with no spaces.

## 4. Merge the pull requests
The **Set up server** button only appears once the new code is on `main`. Merge the open pull requests in order:
#9, #10, #11, #12, #13. On each one, click **Merge pull request** → **Confirm merge**.

## 5. Click Set up server (2 minutes)
1. On GitHub, click **Actions** → **Set up server** (on the left) → **Run workflow** → **Run workflow**.
2. Wait for the green tick (about 2 minutes). It:
   - makes the database and your free server address
   - makes the licence keys. The private one goes straight into Cloudflare. It's never shown, and it's not
     stored anywhere else.
   - copies your three secrets into Cloudflare and puts the server online
   - saves the server address and the public key in the code, as a new commit on `main`
3. Click the finished run. The **Summary** shows your server address.
4. From now on, **Deploy server** updates the server by itself whenever its code changes. You can run
   **Set up server** again at any time (after adding a new secret, say). It keeps everything that already exists.

**Good to know:** once the licence public key is in the code, new RigLab builds switch on the Free / Pro split.
Pro features need a licence from then on. That's how it's meant to work once you're selling; the Stripe steps are
in `docs/LAUNCH-GUIDE.md`. Add `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` and `RESEND_API_KEY` as GitHub
secrets when you get to that, then run **Set up server** again.

**Settings you can change later** (`server/wrangler.toml`; then Deploy server runs by itself; no RigLab update needed):
chats per month (`FREE_CONVERSATIONS`, `PRO_CONVERSATIONS`, `LIFETIME_CONVERSATIONS`), the monthly AI budget
(`MONTHLY_SPEND_CAP_USD`, starting at 50, with alert emails at 50/80/100%), the models (`MODEL_FAST`,
`MODEL_DEEP`), and the prices used to count spending (`PRICE_*`, from docs.claude.com → Pricing).

## Your own PCs: unlimited chats (developer access)
Developer builds of RigLab have everything unlocked, but the server needs to know which PCs are yours before it
gives them the developer chat allowance (1,000 a month instead of 5).
1. In RigLab, click **Settings → Plan & licence**. Under **RigLab Assistant on this PC**, click **Copy**.
2. On GitHub, go to **Settings → Secrets and variables → Actions → New repository secret**. Name it
   `DEVELOPER_MACHINES` and paste the ID. For more than one PC, put all the IDs in the same secret, separated by
   commas. To change it later, open the secret and click **Update**.
3. Click **Actions → Set up server → Run workflow**.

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
