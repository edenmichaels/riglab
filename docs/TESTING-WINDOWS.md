# Testing RigLab on clean Windows 10 and 11

## Get a clean Windows for free

* **Windows Sandbox** (Windows 11/10 Pro): Start → "Turn Windows features on or off" → tick **Windows Sandbox** →
  restart. Each time you open it you get a fresh Windows that's wiped when closed. Copy the installer in with
  Ctrl+C / Ctrl+V. (No real sensors or fans inside it - good for install, first run, licences and the screens.)
* **A spare USB SSD / old PC:** the only way to test fans, lighting and sensors on real hardware.
* **Hyper-V virtual machine** (Pro editions): Microsoft offers free time-limited Windows development VMs.

Test on **Windows 10 22H2** and **Windows 11 24H2 or newer**, at 100% and 150% display scaling, and on a small
screen (1366 x 768) as well as a big one.

## Measure performance (the budget)

Run `python tools/perf_probe.py` on the test PC while RigLab is running (instructions in `docs/PERFORMANCE.md`).

## PC test checklist

Tick each one. Anything that fails: write what you clicked and what happened, and send RigLab's diagnostic info
(Settings → About → Copy diagnostic info).

**Install**
- [ ] Installer properties → Details show "RigLab" and version 3.13.0 (and Digital Signatures once signing is set up)
- [ ] Installs with one admin prompt; Start menu has "RigLab"; RigLab opens after install
- [ ] Windows Defender shows no warning for any RigLab file (no WinRing0 anywhere in `C:\Program Files\RigLab`)

**First run**
- [ ] Logo appears, then Welcome; "Skip setup" works; Esc / click skips the logo
- [ ] Plan step (only when online licensing is set up), quick health check, lighting search, then the tour
- [ ] The window fits the screen on a 1366 x 768 laptop

**Everyday**
- [ ] Home: health dial, live rig picture glows with your lighting (grey parts = not found), click opens Lighting
- [ ] Home: Favourites and "Your month" (says "Check back after a few days" on a new install)
- [ ] Tools: group buttons, the last group is remembered after restart, search finds "fan" across all groups
- [ ] Tools: tools your PC can't use say "Not supported on your PC" (hover to see why)
- [ ] PC Health: small trend lines under the four dials; hover shows value and time
- [ ] Every Save/Apply is bottom-right; after Apply a green tick appears; Undo shows "Undone"
- [ ] Keyboard only: Tab moves through everything with a visible outline; Space toggles switches; Esc closes boxes
- [ ] Themes: try 3 themes and all 4 text sizes - nothing overlaps or is unreadable
- [ ] Themes → Glass cards, Match app colour to my lighting (accent follows RGB slowly; green/yellow/red don't change)
- [ ] Aa → Reduce animations: rig picture, splash, glass background and ticks stop moving
- [ ] Minimise RigLab for 1 minute: Task Manager shows RigLab near 0% CPU and no GPU use

**Hardware**
- [ ] Sensors show CPU and GPU temperatures (RigLab setup says PawnIO installed; if not, Install PawnIO works)
- [ ] Fan curve applies; Reset to stock / hand fans back to motherboard works
- [ ] Lighting: devices found by themselves; effect changes; Lights off
- [ ] Overlay shows in a borderless game; clicks go through
- [ ] A game with anti-cheat (e.g. Valorant/Fortnite) starts normally with RigLab running

**Licences** - see `docs/STRIPE-TEST-PLAN.md`

**Updates and support**
- [ ] Settings → About → Check now says "You have the latest version" (or offers one with notes + Update later)
- [ ] Copy diagnostic info: paste into Notepad - no user name, PC name or email in it
- [ ] What uses the internet: list opens

**Uninstall**
- [ ] Settings → Apps → RigLab → Uninstall asks "keep your settings?"; **Yes** keeps `%APPDATA%\RigLab`, **No** removes it
- [ ] `C:\Program Files\RigLab` is gone; Start menu entry gone; Task Scheduler has no RigLab task
- [ ] Reinstall after "Yes": fan curves, lighting and licence are still there
