# Changelog

Version numbers: MAJOR.MINOR.PATCH. MINOR for new features (like 3.13), PATCH for fixes only (3.13.1).
The full plain-English notes for each version are in README.txt ("NEW IN ...") and are what the update screen shows.

## 3.13.0 - launch readiness
- Plans & licences (Free / Pro / Lifetime, from `riglab/tiers.json`), signed offline licence files, 14-day trial,
  restore by email, device limit, Stripe checkout and billing portal; licence server in `server/`
- First-run welcome; signed auto-updates (off by default); opt-in crash reports; diagnostics; feedback; privacy list
- Tools grouped with search and Favourites; "Not supported on your PC" messages
- Visual refresh: live rig picture, sparklines, monthly summary, glass style, accent follows lighting, custom title bar,
  splash, empty-state drawings, Inter font, Lucide icons, Apply tick / Undone animation, skeletons, keyboard focus
- Licences: own OpenRGB client (no GPL library), liquidctl left out of sale builds, pystray kept replaceable,
  WinRing0 removed, PawnIO; credits in About; docs/THIRD-PARTY-LICENCES.md
- Installer: keep-settings question on uninstall, version info, publisher links, signing pipeline (exe, installer, uninstaller)
- Docs: LAUNCH-GUIDE, CODE-SIGNING, STRIPE-TEST-PLAN, TESTING-WINDOWS, PERFORMANCE, PRIVACY-INTERNET, legal templates

## 3.12.0
- Five-place menu, Tools grid, search, calmer Home, new dials, Speed Test redesign, self-finding lights, rebuilt overlay

## 3.11.0
- Overlay fixes, lighting after restart, and more (see README.txt)
