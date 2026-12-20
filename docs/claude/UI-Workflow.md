# Changing how RigLab looks (in Claude Code)

Eden likes how RigLab works but wants it to look better. Look changes should be quick and cheap.

## Preview without building

The screens in `riglab/web/` run in any normal browser. With no Python behind them, `js/demo.js` kicks in
("Preview mode") and fills every screen with realistic fake numbers.

1. Start a preview server: `python -m http.server 8000 --directory riglab/web`
2. Open http://localhost:8000 (Claude Code can open and screenshot it, or Eden opens it in Chrome).
3. Edit `app.css` (most look changes) or a `js/pages_*.js` file. Refresh the browser to see it.

No installer build, no restarting RigLab, no tests needed between tweaks.

## While Eden is asking for changes

- Touch only the files the change needs (usually `app.css`, sometimes one `pages_*.js`).
- Keep a running list of what changed in your reply so Eden can follow along.
- Don't bump the version for each tweak.

## When Eden says "send it out"

1. Bump the PATCH version (`APP_VERSION` in `riglab/core/config.py` and `WEB_VERSION` in `riglab/web/js/app.js`),
   add a short note to `README.txt` and `CHANGELOG.md`.
2. Run `python -m pytest -q`, commit, push, merge to `main`, tag `vX.Y.Z` so GitHub builds the installer.
3. Check at 1280, 1920 and 2560 px wide before sending.

## History

The claude.ai "RigLab UI preview" artifact (https://claude.ai/artifact/8WW21xdNz7vCW757LKJFXo) was the old way
of doing this. Its last unsent changes (from 2 Dec 2026) were merged into this code on 20 Dec 2026:

- Home "Your PC is mostly fine" issue row: the amber dot no longer stretches into a bar on wide windows
  (row is a grid: dot · message · Fix it · Ask; `.home-health-side` min-width is `min(100%, 360px)`).
- Fit to screen: windows wider than 1920 px scale up (up to 1.5× at 2880+), on top of Text size
  (`Theme.fit()` / `Theme.zoom()` / `Theme.refit()` in `app.js`).
- Full-screen button on the top bar (after Aa) and F11 (`Api.win_fullscreen` in `riglab/api.py`,
  icons `fullscreen` / `fullscreen_exit`, capability-map row, `tools/make_icons.py` entries).

The artifact is now out of date (it's 3.17.0); don't use it as a source any more.
