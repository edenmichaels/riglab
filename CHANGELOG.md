# Changelog

Version numbers: MAJOR.MINOR.PATCH. MINOR for new features (like 3.13), PATCH for fixes only (3.13.1).
The full plain-English notes for each version are in README.txt ("NEW IN ...") and are what the update screen shows.

## Unreleased (next version)
- Home issue row: the amber dot no longer stretches into a long bar on wide windows
- Fit to screen: windows wider than 1920 px scale everything up a little (up to 1.5x), on top of Text size
- Full-screen button on the top bar (after Aa) and F11

## 3.19.0 - Per-LED control that really works, and a labelled lighting diagram
- **Root cause of fans changing as one, fixed:** a fan-hub channel nobody had set up (a Lighting Node Pro can't say
  what's plugged in) was laid out as one line running front-to-back through the case, so a left-to-right effect gave
  every LED on it the same colour, and the old preview drew it as one diagonal line. Even with fans set up, each fan
  was a tiny patch of the whole desk, so all its LEDs got nearly the same colour. Now: a new shared layout (the PC
  from its glass side, fans as rings where they're mounted), fans widened 2.5x inside the effects so movement shows
  round each fan, and a channel that isn't set up is honestly sent one colour and labelled "Not set up"
- **Set up my lighting:** walks through every channel that isn't set up (fan model, number of fans, where they sit
  or where a strip runs). The LED count is sent to the channel through the SDK every time RigLab starts, and RigLab
  checks it stuck. Logged in Change history with Undo
- **Direct mode:** every device is switched to Direct on start, after a rescan, after wake from sleep and when an
  effect is reapplied - sent again even if the device says it's already there (hardware drops back while asleep)
- **Steady frames:** device rates now divide the 60-a-second loop exactly (hubs, strips and keyboards 30, mice and
  speakers 20, GPUs and RAM 15, wireless 10); frames are paced by the clock, never queued; Windows' 1 ms timer while
  streaming. Measured updates a second are shown per device
- **Honest labels:** Per-LED, Zones, Whole device or Not set up on every device and channel; devices that can only
  show one colour (and Compatibility mode) are sent one colour; the screens no longer say every LED changes on its own
- **New Lighting diagram** (lightdiagram.js): case outline with numbered fan rings, strips as lines, the keyboard's
  zones below, speakers' front/back zones left and right, every device named, capability tags, hover for device /
  channel / fan / LED number / colour, click to open setup, colour key, soft glow that never blurs LEDs together,
  fits every window size, theme and text size. Layout (Advanced) drags lights on the same picture
- **Single source of truth:** the diagram, the LED map, the Hub's picture and the 3D PC on Home show only the colours
  really sent (api.light_frame / light_live), with a Live sign and "not responding" / "couldn't send" warnings. The
  colours the lighting service holds are read back and compared a few seconds after connecting and in the report;
  differences go to the startup log
- **Test button** per device: one dot through its LEDs or zones in order (twice, then stops)
- **Effects checked per device kind:** Rainbow Wave, Fireflies, Rain, Data Stream, Galaxy Spin, Meteor Shower,
  Reactor Core, Aurora, Lava Lamp and Candle adjusted so they show detail on fans and reach the keyboard and speakers
- Demo mode: Eden's rig (Lighting Node Pro with 3 front fans and 1 back fan, Apex 3, G560, plus a header not set up)
- Older settings load; 3.18's dragged positions (old top-down layout) are reset once

## 3.18.0 - New lighting effects and the Effects Hub
- **70 new effects, all RigLab's own code** (clean-room, from the general idea and standard maths only), in six
  groups: Smooth & Ambient, Motion & Flow, Nature & Elements, Energy & Sci-Fi, Reactive and Simple.
  See docs/LIGHTING-EFFECTS.md
- **Licence clean-up:** the old effect pack (fx.py / fx.js, "in the style of WLED / FastLED demos", with FastLED-style
  names) and the older effect lists were removed. No WLED, FastLED or OpenRGB code or palette tables remain.
  A test keeps it that way
- **Effects Hub:** a big pop-out picker from Lighting and Home with category tabs, Favourites (☆), Recently used,
  search by name or mood, live tiles, and badges ("Reacts to music", "Uses screen", "Flashing"). Settings sit
  beside the tiles. Clicking a tile tries it on your lights and the 3D PC; Apply keeps it (Change history,
  Undo); Cancel or Esc goes back. Flashing effects warn first
- **Smooth everywhere:** one shared clock (real time x speed), a steady 60 frames a second, each device at its safe
  rate with smoothing in between, colour correction with a soft toe, crossfades when you switch, motion blur at
  high speed, and few-LED devices (speakers, one-zone keyboards) showing a smooth patch, never random flicker.
  An automated flicker check covers every effect
- **One shared space:** every LED of every device has a place round your PC (fans on the case, keyboard and speakers
  on the desk), so waves really travel from device to device. Drag lights to new places under Lighting -> Layout
  (Advanced view). Colour correction per device under Devices & setup
- **20 new palettes** plus a Custom palette builder (2-5 colours). Every setting previews instantly and is saved per
  effect. Simple view shows the basic controls; Advanced view adds each effect's own (size, trails, sensitivity,
  temperature range...)
- **Reactive effects:** music (RigLab listens to your PC's sound output on Windows, nothing is recorded), CPU or GPU
  temperature and load, the PC Health colour, Screen Ambient (pauses on protected video) and the time of day.
  Energy Shield ripples whenever something happens in RigLab
- **Upgrades:** saved effects from 3.17 and earlier move to the closest new one, keeping your colours, and RigLab
  says so once ("Your old effect 'X' has been upgraded to 'Y'"). Profiles, presets, Undo and "reapply the last
  effect" all keep working. The assistant knows all 70 effects (and can't switch on flashing ones by itself)

## 3.17.4 - A futuristic 3D PC on a desk
- The 3D PC stands on a desk again, in a futuristic studio: a backdrop that's bright at the top and dark at the
  bottom, with a soft beam of light coming down onto the desk. Seven desks to pick in Customise: Smoked glass
  (default), Carbon fibre, Neon grid, Gloss black, White marble, Walnut, Light oak (older floor choices load as
  Smoked glass)
- Shiny desks reflect the PC and its lights
- The RGB throws soft coloured light onto the desk and inside the case, and every light has a gentle glow
- Softer lighting (filmic tone mapping, no harsh key light, a cool rim light from behind)
- Smoother RGB flow: colours glide between updates, and the picture draws at up to 60 frames a second (it still
  switches to 2D by itself on a PC that can't keep up)

## 3.17.3 - Frozen lighting controllers
- When a lighting device RigLab has seen before is missing, Windows can still see it on USB, and no other app is
  holding it, RigLab says its chip has probably frozen and how to wake it: shut down, switch the power supply off
  for 30 seconds, turn back on. Seen with a Corsair Lighting Node Pro after OpenRGB was removed and put back
- Copy diagnostic info: every lighting-service log line about the missing device (by name and USB ID), not
  just the last 25 lines, and a line saying the device isn't answering

## 3.17.2 - A live 3D PC in a white studio, lighting diagnostics
- The 3D PC on Home stands in one neutral white studio for every look: a white backdrop that's brightest at the
  top, with a light shining down onto the PC (a bright pool on the floor and a soft shadow). Only the PC changes
  between looks, so the floor choice is gone (older settings still load)
- The picture starts closer to the PC
- Fans turn at their real speed (CPU, case and graphics card fans each follow their own sensor; a resting
  graphics card fan stands still), with the speeds written under the picture
- The lights show the colours RigLab is actually sending to each device right now (light_live, polled 4 times a
  second while the picture is on screen), falling back to the effect when there's no live data
- Copy diagnostic info now has a Lighting section: what the lighting service found, each fan channel's LED count,
  devices seen before but missing now, apps that may be holding them (such as iCUE), and which RGB controllers
  Windows can see on USB (for example a Corsair Lighting Node Pro)

## 3.17.1 - Customise the 3D PC on Home, developer edition
- Home: a **Customise** button on the 3D picture (and next to Lighting) opens a side panel with the picture type
  (3D / 2D / Off), all seven looks, the floor and "My PC's parts". Changes show on the PC straight away, and Undo works
- When RigLab falls back to the flat 2D picture (no graphics card in use, slow PC, Reduce animations), it says why
  and offers **Show 3D anyway**, with "Let RigLab decide again" to undo it
- Developer edition (riglab/core/config.py EDITION = "developer"): every feature unlocked, no Free / Pro split and
  nothing to buy. Settings → Plan shows "Developer edition" and this PC's ID. Every release stays a developer build
  until Eden says otherwise (a test and the Release workflow both stop a public build)
- Server: PCs listed in the secret DEVELOPER_MACHINES get the developer RigLab Assistant allowance
  (DEVELOPER_CONVERSATIONS, 1000 a month). The monthly spend cap still applies

## 3.17.0 - RigLab Assistant
- One-click server setup: GitHub → Actions → **Set up server** makes the Cloudflare database, the licence keys
  (private key straight into Cloudflare, never shown) and the server address, copies the secrets in and saves the
  non-secret parts in the code. Deploy server waits until setup has been run
- One tool registry (riglab/tools) for buttons and the AI: 57 tools (21 read, 36 action) with plain titles, AI
  descriptions, JSON Schema limits on every number, risk, restore-point rule, undo, plan and hardware checks;
  guard_api() puts the buttons through the same hard limits; docs/ai/capability-map.md covers every Api method
- Offline Health Check rules (riglab/health/rules.yaml, 24 rules) with a safe expression engine; findings join
  the report with Fix it (action card) and Ask about this (Pro); "Check my PC" on Home
- Snapshot (~900 chars), 30-minute 10 s sensor history, redaction (names, PC name, e-mails, licence keys,
  serials, IP/MAC, user paths)
- Chat loop in the app (riglab/assistant/session.py): auto read tools with status lines, action cards (Do it /
  Not now), 15 s keep countdown + 60 s temperature watchdog after Medium/High, 12 tool calls per message,
  retries with backoff, Stop, plain messages for offline / quota / busy / not set up; local history; See what's sent
- Server (Cloudflare Worker): /v1/assistant/messages and /quota - licence token check, monthly chats per plan,
  rate limits, monthly spend cap with e-mail alerts, fast/deep model choice, prompt caching, streaming
  pass-through, counts-only logging; instructions and tool names served from the server
- Chat panel (assistant.js): Ask RigLab on every screen (knows the screen), starters, consent screen, Ask about
  this buttons, Crash Explainer, Fix Plans, Game Doctor, lighting by description, Upgrade Advisor, shareable
  report, opt-in proactive alerts, settings card and privacy page
- Mock PC (riglab/mock), 40 scenarios incl. 5 safety, real-AI scorecard (tools/ai_scorecard.py + workflow),
  readability check; deploy-server workflow; docs/ai/SETUP-FOR-EDEN.md and HOW-IT-WORKS.md; privacy policy
- Fix: light_set, light_device, light_zone, light_test, light_identify and startup_log were missing from the
  real Api since 3.14 (new test: every screen call exists in the real Api)

## 3.16.0 - 3D PC looks, floors and parts
- rig3d_looks.js (new, loaded with three.js only for the 3D picture): seven looks (neon = 3.15 default, linework,
  studio, holo, toon, blueprint, chrome); geometry merged per material (~30-80 draws instead of ~200-500), LED
  colours via vertex colours, no point lights / shadow maps / physical materials; parts modelled in millimetres
- Models: plain flat case outside (vent only at the back fan), real-size fans, AIO (front/top/side radiator),
  air tower (fan front/back/both), low-profile air, GPU tiers, open test bench (Core P1-style, white), laptop
  with hinge, bezel, blank screen, lit keyboard and light bar
- Floor: infinite plane with fog; theme colour (default), oak / walnut timber drawn in code, or solid colours
- rigmodel.js: LOOKS / FLOORS / BUILD_OPTIONS, customise() applies Settings choices with real fit limits,
  extras() lists keyboard / speakers / mouse (shown under the picture with live gradient bars, no longer modelled)
- Settings > Themes: 3D PC look, Floor, My PC's parts ("Detected" by default). New ui keys rig_look, rig_floor,
  rig_build (validated in ui_values; missing = 3.15 behaviour; undo-safe). Camera swings around the front
- Tests: tests/test_rig_looks.py

## 3.15.0 - new Home and a 3D lighting preview
- Home: welcome / lighting / favourites-dock grid, fewer borders, container-query layout (stacks when narrow)
- Greeting with the Windows first name (GetUserNameEx display name), Settings override, never null/blank
- Glance facts: top health issue with Fix/View, temperature, load, free space, last check, mode chips, month line
- Favourites: unlimited, drag-reorder, right-click/× remove, + add, sideways scroll with arrows/fades, synced with Tools
- 3D preview: three.js 0.181.2 (MIT, official build, loaded on demand); rigmodel.js (hardware -> model, tested);
  procedural tower/laptop/peripherals; live effect via effectFrame; orbit/zoom/ease-back; 30 fps cap; stops when
  minimised, off-screen, off Home or during fullscreen games; 2D fallback (no WebGL, software GPU, slow, Reduce
  animations); Settings: 3D / 2D / Off; demo PCs in preview mode

## 3.14.0 - everything in one installer
- OpenRGB 1.1 (official, unmodified) bundled in its own folder; run hidden as a 127.0.0.1-only server on port 6743
  with its own settings; firewall rule blocks other computers; job object ends it with RigLab; restarts after a
  crash (max 5 per 10 minutes) and re-applies the effect; never closes a user's own OpenRGB
- PawnIO: installer task (ticked) runs the official signed installer silently, skips an existing install,
  uninstall offers removal only if RigLab installed it (default keep); Settings add/remove; "Needs the sensor
  driver" cards. Bundled only once the author allows it (until then downloaded at install time, signature checked)
- GPL: OpenRGB licence text, exact source archive attached to each release, docs/THIRD-PARTY.md
- Clean-room device layer (riglab/core/devices): Logitech G560 via HID++ 2.0 (experimental, off by default);
  USB recording + analysis tools; removed the OpenRGB-derived Lighting Node driver and the old corsair_direct

## 3.13.0 - launch readiness
- Plans & licences (Free / Pro / Lifetime, from `riglab/tiers.json`), signed offline licence files, 14-day trial,
  restore by email, device limit, Stripe checkout and billing portal; licence server in `server/`
- First-run welcome; signed auto-updates (off by default); opt-in crash reports; diagnostics; feedback; privacy list
- Tools grouped with search and Favourites; "Not supported on your PC" messages
- Visual refresh: live rig picture, sparklines, monthly summary, glass style, accent follows lighting, custom title bar,
  splash, empty-state drawings, Inter font, Lucide icons, Apply tick / Undone animation, skeletons, keyboard focus
- Licences: own OpenRGB client (no GPL library), liquidctl left out of sale builds, pystray kept replaceable,
  WinRing0 removed, PawnIO; credits in About; docs/THIRD-PARTY.md
- Installer: keep-settings question on uninstall, version info, publisher links, signing pipeline (exe, installer, uninstaller)
- Docs: LAUNCH-GUIDE, CODE-SIGNING, STRIPE-TEST-PLAN, TESTING-WINDOWS, PERFORMANCE, PRIVACY-INTERNET, legal templates

## 3.12.0
- Five-place menu, Tools grid, search, calmer Home, new dials, Speed Test redesign, self-finding lights, rebuilt overlay

## 3.11.0
- Overlay fixes, lighting after restart, and more (see README.txt)
