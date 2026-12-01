# RigLab licence server

Easiest: GitHub → Actions → **Set up server** → Run workflow does all of this for you (see docs/ai/SETUP-FOR-EDEN.md).

A Cloudflare Worker (free plan is enough to start) with a D1 database. It:

* creates a licence key and emails it when Stripe says someone paid (`checkout.session.completed`)
* extends subscriptions on renewal (`invoice.paid`), warns on failed payments (`invoice.payment_failed`),
  ends Pro at the end of a cancelled period (`customer.subscription.deleted`) and straight away on refund
  (`charge.refunded`); every Stripe event is handled once, even if Stripe sends it twice
* activates keys on up to `DEVICE_LIMIT` PCs, lists and removes PCs, starts one 14-day trial per email and PC,
  and emails lost keys ("Restore my licence") with the same reply for unknown emails
* signs licence files with Ed25519 so RigLab can check them **offline** (7-day files, 21 days of offline grace)
* stores opt-in crash reports and feedback

The app never contains secret keys: it only knows the server address and the *public* signing key.

## Deploy (step by step)

Needs Node.js 20+ (nodejs.org → LTS) and a free Cloudflare account.

```
cd server
npm install
npx wrangler login
npx wrangler d1 create riglab-licences          # paste the database_id it prints into wrangler.toml
npx wrangler d1 execute riglab-licences --remote --file=schema.sql
npx wrangler secret put LICENSE_SIGNING_KEY     # private key from: python tools/gen_license_keypair.py
npx wrangler secret put LICENSE_PUBLIC_KEY      # the public half of the same pair (the assistant checks licences with it)
npx wrangler secret put STRIPE_SECRET_KEY       # Stripe → Developers → API keys (test key first)
npx wrangler secret put STRIPE_WEBHOOK_SECRET   # after adding the webhook endpoint (below)
npx wrangler secret put RESEND_API_KEY          # optional: emails (resend.com)
npx wrangler deploy
```

Then: Stripe → Developers → Webhooks → **Add endpoint** `https://<your worker>/v1/stripe-webhook` with the five
events above. Put the worker address in `riglab/core/licclient.py` (`SERVER`) and the public key in
`riglab/core/license.py` (`PUBLIC_KEYS`).

## Endpoints (all POST, JSON)

`/v1/activate` `/v1/refresh` `/v1/deactivate` `/v1/devices` `/v1/trial` `/v1/restore` `/v1/checkout`
`/v1/portal` `/v1/stripe-webhook` `/v1/crash` `/v1/feedback`

## Tests

`npm test` (or `node --test test/`). `tests/test_launch.py` also checks that RigLab accepts a token signed here.
Full purchase testing: `docs/STRIPE-TEST-PLAN.md`.

## Costs

Cloudflare Workers free plan: 100,000 requests/day; D1 free: 5 GB. RigLab makes about one request per PC per
week, so the free plan covers tens of thousands of users.
