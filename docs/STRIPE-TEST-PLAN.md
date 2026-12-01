# Stripe test plan (do all of this in Stripe **test mode** before going live)

Set up first: licence server deployed with **test** keys (LAUNCH-GUIDE section 5), a RigLab build with your
public key in `PUBLIC_KEYS` and your server in `licclient.SERVER`. Test card: **4242 4242 4242 4242**, any future
date, any CVC. Stripe test clocks (Billing → Test clocks) let you jump time forward for renewals.

| # | Test | Steps | Pass when |
|---|---|---|---|
| 1 | Buy Pro monthly | RigLab → Settings → Plan & licence → Get Pro → pay with 4242… | Email with a RIGL-… key arrives; Stripe shows an active subscription; webhook log shows `checkout.session.completed` 200 |
| 2 | Activate | Paste the key → Activate | "Pro" pill; GPU tuning, overlay, lighting effects work; Change history shows "Activated a RigLab licence" |
| 3 | Device limit | Activate the same key on 3 PCs (or 3 Windows VMs), then a 4th | 4th says "already on 3 PCs"; removing one PC in "PCs using this licence" frees a spot |
| 4 | Renew | Test clock: advance 1 month | `invoice.paid` 200; in RigLab click "Check now" → still Pro, days left reset |
| 5 | Failed payment | Change the customer's card to **4000 0000 0000 0341** (attaches, then fails), advance the clock | `invoice.payment_failed`; email "your payment didn't go through"; RigLab keeps Pro until the paid period + grace ends |
| 6 | Cancel | Plan & licence → Billing & cancel → Cancel | `customer.subscription.deleted` at period end; after it, "Check now" → Free; safety features still work |
| 7 | Refund | Stripe → Payments → the payment → Refund | `charge.refunded`; next re-check → Free; re-activating the key says it was refunded |
| 8 | Restore | Uninstall RigLab (choose "No" to keep settings), reinstall → Plan & licence → Restore my licence → your email | Email with the key arrives; unknown emails get the same on-screen message (privacy) |
| 9 | Offline grace | Activate Pro, then turn off Wi-Fi / unplug network for longer than the token (7 days - change the PC clock forward 10 days) | Pro still works with "Offline - Pro keeps working for N more days"; after 7 + 21 days it says Pro is paused, safety features still work |
| 10 | Clock tricks | Set the PC clock back a year | RigLab doesn't give more time (it remembers the latest time seen) |
| 11 | Trial | Fresh PC → welcome → Try Pro for 14 days → email | 14 days of Pro; a second trial on the same PC or email is refused politely |
| 12 | Lifetime | Buy Lifetime | Key works; no expiry; works offline forever |
| 13 | Duplicate webhook | Stripe → Webhooks → event → Resend | Server answers `duplicate: true`; no second key is emailed |
| 14 | Bad webhook | `curl -X POST <server>/v1/stripe-webhook -d '{}'` | 400 "bad signature" |
| 15 | No internet at all | Unplug network, start RigLab | Opens normally; licence screen says it couldn't reach the server; nothing freezes |

Write the date and pass/fail next to each line. Go live only when all 15 pass.
