# RigLab launch guide (Queensland, Australia)

Plain-English steps to go from "it works on my PC" to "people can buy it". Do them roughly in this order.
Prices and rules are as at November 2026 - check the linked official pages before you pay for anything.
**This is general information, not legal, tax or financial advice. Book one session with an accountant before
your first sale** (many offer a fixed-price "starting a side business" chat).

---

## 1. Become a business (about 30 minutes, A$0–A$47)

1. **Get an ABN (free).** Go to business.gov.au → "Register for an ABN" (Business Registration Service). Choose
   **sole trader**. You keep your normal job; this is a side business in your own name.
2. **Business name (optional, A$47 for 1 year or A$108 for 3 years).** Only needed if you trade as "RigLab"
   instead of your own name. Register it in the same Business Registration Service form. A business name does
   **not** stop others using "RigLab" - that's a trade mark (IP Australia, optional, later).
3. **GST.** You only *have* to register for GST once your business income reaches **A$75,000 a year**. Below that,
   don't charge GST. (If you use Stripe Managed Payments - section 3 - Stripe handles tax on sales for you.)
4. **Tax as a PAYG employee with a side business.**
   * Your job's tax keeps working as normal. Your RigLab profit (sales minus costs) goes on your yearly tax return
     as business income, in the "business and professional items" part.
   * No tax is taken out of RigLab sales automatically, so **put aside about 30% of profit** in a separate savings
     account. If you owe enough, the ATO will start PAYG instalments (pay-as-you-go quarterly) - that's normal.
   * Costs you can usually claim: code-signing certificate, domain, website, Stripe fees, the Cloudflare plan
     if you pay for it, a share of internet and computer costs. Ask the accountant what share.
5. **Keep records (5 years).** A simple spreadsheet is fine: date, what, amount, receipt link. Download Stripe's
   monthly payout report. Keep receipts as PDFs in one folder. Use a separate bank account for RigLab (most
   banks let you open a free second everyday account).

## 2. Stripe account (about 1 hour)

1. Sign up at stripe.com → country **Australia** → **Individual / sole trader** → enter your ABN.
2. **Verification:** Stripe asks for your licence or passport photo and your bank account for payouts. Use the
   separate RigLab account. Stripe may take a day or two.
3. **Statement descriptor:** Settings → Business → Public details → "RIGLAB" (what shows on card statements).
4. **Fees (standard pricing):** 1.7% + A$0.30 for Australian cards, 3.5% + A$0.30 for overseas cards, +2% if a
   currency is converted. Stripe has announced lower card prices from 1 October 2026; check stripe.com/au/pricing.
   Note: from 1 October 2026 card surcharges aren't allowed in Australia - build fees into the price.
5. **Payouts:** default is daily rolling payouts to your bank, usually about 2-3 business days after a sale.

## 3. Tax on sales overseas: which option?

Selling software to people in other countries can mean collecting *their* sales tax (EU VAT, UK VAT, some US
states...). Two ways to handle it:

| | **Stripe Managed Payments** (merchant of record) | **Stripe Tax** (you are the seller) |
|---|---|---|
| Who is the legal seller | Stripe | You |
| Who registers, collects and pays overseas taxes | Stripe | You (Stripe calculates; you register and file in each place) |
| Cost | About +3.5% per sale on top of payments | 0.5% per sale where you're registered |
| Refund / chargeback handling | Stripe | You |
| Work for you | Almost none | Real paperwork once you pass overseas thresholds |

**Recommendation: start with Stripe Managed Payments.** For a one-person business the extra ~3% is much cheaper
than an accountant filing VAT returns. Nothing is locked in: the licence server only listens for normal Stripe
events, so you can switch a product to plain Stripe (with or without Stripe Tax) later without changing RigLab.
(Paddle is another merchant of record but costs more - 5% + 50c. Avoid Lemon Squeezy: it's being shut down.)

## 4. Products and prices in Stripe

The Free / Pro split lives in one file, `riglab/tiers.json`. Prices there (shown in the app) must match Stripe.

1. Stripe Dashboard → **Test mode ON** (top right).
2. Product catalogue → **Add product** "RigLab Pro":
   * price A$4.99, **recurring monthly** → copy its `price_...` id
   * add another price A$39.99, **recurring yearly** → copy its id
3. Add product "RigLab Lifetime": price A$89, **one-off** → copy its id.
4. Paste the three ids into `server/wrangler.toml` (`PRICE_PRO_MONTH`, `PRICE_PRO_YEAR`, `PRICE_LIFETIME`).
5. Settings → **Customer portal**: turn on "Cancel subscriptions", "Update payment methods", "Invoice history".
6. Settings → Billing → **Subscriptions and emails**: turn on "Retry failed payments" (Smart Retries) and failed
   payment emails.
7. Prices include GST? Below the GST threshold you don't charge GST, so just set the price you want people to pay.

## 5. The licence server (Cloudflare, free to start)

RigLab never contains secret keys. A tiny server (in `server/`) creates licence keys after Stripe says someone
paid, and signs licence files that RigLab checks offline.

**The easy way (recommended):** follow `docs/ai/SETUP-FOR-EDEN.md` sections 1, 3, 4 and 5. GitHub's
**Set up server** button makes the database, the licence keys and your server address, and saves the non-secret
parts in the code for you. For selling, also:
1. Add the GitHub secrets `STRIPE_SECRET_KEY` (Stripe → Developers → API keys → Secret key, test one first) and
   `RESEND_API_KEY` (a free Resend account with your domain verified; set `FROM_EMAIL` in `server/wrangler.toml`).
2. Stripe → Developers → **Webhooks** → Add endpoint `<server address>/v1/stripe-webhook` (the address is in the
   Set up server summary), with the events `checkout.session.completed`, `invoice.paid`, `invoice.payment_failed`,
   `customer.subscription.deleted` and `charge.refunded`. Add its signing secret as the GitHub secret
   `STRIPE_WEBHOOK_SECRET`.
3. Run **Actions → Set up server** again. It keeps everything that exists and copies the new secrets in.
4. Updates are signed separately: run `python tools/gen_license_keypair.py` once. Put the public key in
   `UPDATE_KEYS` in `riglab/core/updates.py`, and the private key in the GitHub secret `UPDATE_SIGNING_KEY`.

The licence private key that Set up server makes lives only inside Cloudflare. Nobody can read it back, not even you.
If it's ever lost or leaked, delete the Cloudflare secret `LICENSE_SIGNING_KEY` and run Set up server again. That
makes a new pair, and you ship a RigLab update. Licences already issued with the old key stop checking out once the
old public key is gone, so keep the old public key next to the new one in `PUBLIC_KEYS` for a while.

**The manual way** (if you'd rather use a terminal; full steps in `server/README.md`): `npx wrangler d1 create
riglab-licences` and paste the id into `wrangler.toml`; run `schema.sql`; make keys with
`tools/gen_license_keypair.py` (public → `PUBLIC_KEYS`, private → `npx wrangler secret put LICENSE_SIGNING_KEY`,
public → `npx wrangler secret put LICENSE_PUBLIC_KEY`); put the other secrets in the same way; `npx wrangler deploy`;
then put the address it prints into `SERVER` in `riglab/core/licclient.py`.

Until `PUBLIC_KEYS` has a key, RigLab treats every feature as unlocked (your test builds). Once you add the key,
the Free / Pro split switches on.

**Where to keep keys safely:** in a password manager (Bitwarden is free) - one entry each for the Stripe secret
key, webhook secret, licence private key, update private key, code-signing login. Never in Dropbox, chat, email
or the repo. If one leaks: make a new one, update the secret, and (for signing keys) add the new public key next
to the old one in the app, release an update, then remove the old one later.

## 6. Test mode, then live

Work through `docs/STRIPE-TEST-PLAN.md` with Stripe in test mode (card 4242 4242 4242 4242). When every line
passes: switch Stripe to live mode, make the same three products/prices, put the live price ids in
`wrangler.toml`, set the live `STRIPE_SECRET_KEY` and a new live webhook secret, `npx wrangler deploy`, and buy
Lifetime yourself once with a real card (then refund it) to prove the live path.

## 7. Code signing (stops the scary blue "Windows protected your PC" box)

See `docs/CODE-SIGNING.md`. Short version: Microsoft's own cheap signing service isn't available to individuals
in Australia yet, so buy an **OV (organisation/individual validated) code-signing certificate** from a reseller
(SSL.com, Certum, Sectigo resellers: roughly A$300-A$700 a year). Since 2023 these come on a cloud HSM or USB
token, not a file. The build already signs RigLab.exe, the installer and the uninstaller once the GitHub secret
is set. A new certificate still shows SmartScreen warnings for a while until enough people have installed it.
Free alternative: the **Microsoft Store** signs apps for you (section 9).

## 8. Legal pages (Australian Consumer Law)

Templates are in `docs/legal/`: `EULA.md`, `PRIVACY-POLICY.md`, `REFUND-POLICY.md`. Fill in the [square brackets],
put them on your website, and link them from the checkout (Stripe → Settings → Public details → terms and
privacy links). Key ACL points: you can't say "no refunds" - consumers always have rights if software has a major
fault or doesn't match its description; your 14-day no-questions refund is *extra* on top of that.

## 9. Website and where to sell

* **Domain:** a .com is about A$20/year (Cloudflare Registrar sells at cost). A .com.au needs your ABN.
* **Pages:** Home (what it does + 3 screenshots + 60-second demo video), Download, Pricing (from `tiers.json`:
  Free / Pro / Lifetime, "safety features always free"), Support (email + FAQ), Privacy, Terms, Refunds.
* **Hosting:** Cloudflare Pages or GitHub Pages - both free.
* **Download link:** the GitHub "latest release" link always points to the newest installer:
  `https://github.com/edenmichaels/riglab/releases/latest`.
* **Support email:** `support@your-domain` (Cloudflare Email Routing forwards it to your Gmail for free). Put the
  same address in `SUPPORT_EMAIL` in `riglab/api.py`.
* **Screenshots / video:** use preview mode (open `riglab/web/index.html` in Chrome) - it shows realistic
  pretend data, so no personal info. Record with the Windows Snipping Tool (it records video) or OBS.
* **Microsoft Store (optional, free):** registration is free for individuals and companies, and Microsoft signs
  Store apps for you. RigLab needs admin rights and a driver, so it would have to be submitted as a normal
  installer (Win32) listing, and Store reviewers look closely at apps that change system settings. Good second
  channel once the website works. You keep 100% when buyers pay through your own Stripe checkout.
* **Where people will find it:** Reddit (r/pcmasterrace, r/buildapc - read each sub's self-promo rules first),
  YouTube (a 60-second "RigLab in one minute"), a Discord server for support.

## 10. Release checklist (every version)

1. Bump `APP_VERSION` (`riglab/core/config.py`), `WEB_VERSION` (`riglab/web/js/app.js`) and the demo version
   (`riglab/web/js/demo.js`); add "NEW IN x.y.z" to `README.txt` and a line to `CHANGELOG.md`.
2. Merge the pull request after testing (`docs/TESTING-WINDOWS.md`).
3. GitHub → Releases → **Draft a new release** → tag `vX.Y.Z` on `main` → **Publish**. The Release workflow
   builds, signs (if set up) and attaches the installer and `update.json`.
4. For sale builds: GitHub → Settings → Secrets and variables → Actions → **Variables** → `RIGLAB_COMMERCIAL` = `1`.
5. Post the "what's new" in Discord.
