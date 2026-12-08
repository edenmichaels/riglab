RigLab 3.19.0
=============

NEW IN 3.19.0
  - Your fans now show every LED on its own once each fan hub channel is set up. Before, a channel nobody had set
    up was laid out as one line, so all its LEDs got the same colour. Click "Set up my lighting" on the Lighting
    page to set each channel (fan model, how many fans, where they sit).
  - Each device is labelled with what it can really show: Per-LED, Zones (like the Apex 3 and G560) or Whole device.
  - A new, labelled lighting picture: your PC from its glass side with numbered fans, the keyboard's zones, the
    speakers' front and back lights, and names on everything. Hover any light for its number and colour.
  - The picture (and the 3D PC on Home) now shows exactly the colours RigLab sends, with a "Live" sign and a warning
    if a device stops answering.
  - Test button on every device: a dot runs through its lights in order, so you can check the picture matches.

NEW IN 3.18.0
  - 70 new lighting effects, all RigLab's own, in an Effects Hub: click Effects on the Lighting page or on Home.
    Search ("calm", "music", "fire"), star your favourites, and try any effect on your lights before you keep it.
  - Effects now flow across all your devices as one picture, and stay smooth on every device - no flicker.
  - Music effects, temperature and load colours, Screen Ambient and Time of Day react to your PC.
  - Your old effect is upgraded to the closest new one automatically, with your colours kept.

NEW IN 3.17.4
  - The 3D PC now stands on a desk in a futuristic studio. Pick from 7 desks in Customise (glass, carbon fibre,
    neon grid, gloss black, marble, walnut, oak). Shiny desks reflect the PC and its RGB.
  - Softer lighting, a glow around every light, and smoother colour flow.

NEW IN 3.17.3
  - If a lighting controller (like a Corsair Lighting Node Pro) is plugged in but has stopped answering,
    RigLab now tells you how to wake it up: shut down, switch the power supply off for 30 seconds, turn back on.

NEW IN 3.17.2
  - The 3D PC on Home now stands in a white studio with a light shining down on it, whatever look you pick.
  - It starts closer, its fans turn at their real speeds, and its lights show the colours your devices show now.
  - Settings > About > Copy diagnostic info now says what's happening with your lighting devices and fan channels.

NEW IN 3.17.1
  - Home: click "Customise" on the 3D picture of your PC to pick the look, the floor and your PC's parts.
    The picture changes straight away.
  - If RigLab shows the flat 2D picture instead, it says why. Click "Show 3D anyway" to try 3D.
  - This is a developer build: everything is switched on and there's nothing to buy.

NEW IN 3.17.0
  RigLab Assistant - an AI helper that understands your PC
  - Click "Ask RigLab" at the top of any screen. Ask things like "Why is my PC loud?" or "Why did it crash?",
    or pick one of the starter questions. It knows which screen you're on.
  - It looks at your PC's real readings first, explains what's going on in simple words with the real numbers,
    and suggests one fix at a time.
  - It can't change anything by itself. Every change is a card with Do it and Not now. Risky changes get a
    safety backup first, then a 15-second "Keep these settings?" countdown and a one-minute temperature watch.
    If you don't click Keep, or it gets too hot, RigLab puts things back.
  - Unsafe values are blocked by RigLab itself, even if the AI asks for them.
  - It can explain crashes, watch while you play to find what makes a game stutter (Game Doctor), set your
    lights from a description ("like a sunset"), suggest what to upgrade first, and make a PC report to share
    with names and serial numbers removed.
  - Before your first chat it shows exactly what is sent (parts, readings, error codes, your message) and what
    never is (files, names, passwords, serial numbers, browsing). "See what's sent" shows the last message.
    Chats are saved on your PC only. Switch it off any time in Settings.
  - Free: 5 chats a month. Pro: lots more, plus "Ask about this" on every Health Check card.
  - Needs the internet. Without it, everything else in RigLab works and the chat points you to the free
    Health Check.
  A better free Health Check
  - "Check my PC" now also looks for: memory running slower than it should (XMP off), one memory stick instead
    of two, a stopped fan, drives that are failing or nearly full, repeated blue screens, hardware errors,
    sudden power-offs, an old graphics driver, too many startup apps, a program hogging your PC, the battery-
    saving plan on a desktop, Windows not updated, and no recent safety backup. Many have a Fix it button.
  Fixes
  - The Lighting page and Home's light switch work again (3.14 had broken them in the installed app).

NEW IN 3.16.0
  Choose how the 3D PC on Home looks
  - Seven looks to pick from in Settings > Themes > 3D PC look: Neon night (the look you had before), Linework
    polygon, Clean studio, Hologram, Cartoon, Blueprint and Chrome & glass. All seven are light on your
    graphics card and still stop when RigLab is minimised or a game is full screen.
  - Pick what the PC stands on: your theme's colour, light oak, walnut, black, white, grey or navy. The floor
    goes on in every direction with the PC in the middle.
  - My PC's parts: RigLab guesses your case, cooler, fans and graphics card. If the picture doesn't match, pick
    what you really have - Full tower, ATX, Micro-ATX, Mini-ITX or an open test bench; air tower (with the fan on
    the front, back or both sides), low-profile air, or a 240 / 360 mm liquid cooler; how many case fans; and the
    graphics card size. Parts that wouldn't fit in real life (like a 360 mm radiator in a Mini-ITX case) are
    swapped for one that does. "Detected" puts back RigLab's own guess.
  - Desktop or laptop is worked out automatically. Laptops show a laptop with a lit keyboard.
  - The case outside is plain, with a vent only on the back where the back fan sits.
  - Your keyboard, speakers and mouse are listed under the picture, each with a small bar that plays your real
    lighting. The lights on the model always copy your PC's lights.

NEW IN 3.15.0
  A new Home page
  - Three open areas instead of lots of little boxes: a welcome area on the left, lighting on the right and your
    favourites along the bottom. On a narrow window the lighting moves under the welcome area.
  - "Good morning / afternoon / evening" with your first name (from Windows - change it in Settings > General).
  - Under the health dial: how your PC is doing and the one thing to look at (with Fix it or View), the
    processor temperature, how busy your PC is and free space in plain words, when it was last checked, the mode
    you're using (change it in one click) and this month's summary.
  - Favourites: as many as you like. Drag to reorder, right-click or x to remove, + to add. Scrolls sideways when
    full. The same list as the stars in Tools.
  A 3D model of your PC
  - The lighting area shows a 3D model built from what RigLab finds in your PC: tower or laptop, case size, how
    big the graphics card is, liquid or air cooler, fans, memory sticks, and your RGB keyboard and speakers. It
    plays your real lighting effect live. Drag to turn it, scroll to zoom; it drifts back after a few seconds.
  - It stops completely when RigLab is minimised, you're on another page or a game is full screen. If your PC
    can't show 3D (or Reduce animations is on) you get the 2D picture instead. Settings > Themes > Lighting preview:
    3D, 2D or Off.

NEW IN 3.14.0
  - One installer, nothing else to download yourself: RigLab now brings its own lighting service (OpenRGB 1.1,
    the official version) and installs the sensor driver (PawnIO) for you while it installs.
  - The installer asks "Install the sensor driver?" (ticked) and explains it. If you already have it, it's left
    alone. You can add or remove it later in Settings > RigLab setup.
  - Cards that need the sensor driver say "Needs the sensor driver" with an Install button.
  - The lighting service runs hidden in the background (no window, no tray icon), only on this PC, and restarts
    by itself if it ever stops - your last lighting effect comes straight back.
  - If you run your own OpenRGB, RigLab never closes it: it uses it, or waits until you close it.
  - Uninstalling asks whether to remove the sensor driver too (only if RigLab installed it; the answer is "keep"
    unless you choose otherwise).
  - New (off by default): RigLab's own drivers for a few devices, starting with the Logitech G560. Lighting >
    Devices & setup.

NEW IN 3.13.0
  Ready to sell
  - Plans: Free, Pro (monthly or yearly) and Lifetime. Settings > Plan & licence: activate a key, try Pro free for
    14 days, restore your key by email, see and remove your PCs, manage billing. Temperatures, alerts, fan control,
    Reset to stock and Undo are always free and always work offline. (Switched on once the licence server is set up.)
  - First run: a short welcome, plan choice, quick health check and lighting search, then the tour. All skippable.
  - Settings > About: Check for updates (off until you turn it on), Send crash reports (off), Copy diagnostic info,
    Send feedback, and a list of everything that uses the internet.
  - Uninstalling asks whether to keep your settings.
  Easier to find things
  - Tools are in groups (Performance, Health & Maintenance, Cooling, Network, Display & Overlay, System Info) with
    a search box; RigLab remembers your last group. Starred tools are Favourites, at the top and on Home.
  - Tools your PC can't use say "Not supported on your PC" and why.
  New look
  - Home shows a live picture of your PC glowing with your lighting (click it to open Lighting), and "Your month".
  - Small trend lines under temperatures and usage, and your health score over the last weeks.
  - Optional: glass cards, app colour that follows your lighting, RigLab's own title bar (Settings > Themes).
  - New font (Inter) and one icon set (Lucide). A green tick after Apply, "Undone" after Undo, grey placeholder
    cards while a page loads, and a short logo at start (click to skip). Reduce animations turns all of it still.
  - Save is always bottom-right. Every switch works with the keyboard (Tab, then Space).
  Safer
  - The old WinRing0 driver (flagged by Windows Defender) is gone; sensors use the signed PawnIO driver.
  - RigLab talks to OpenRGB with its own code, and the exe shows its version and publisher in Properties.

NEW IN 3.12.0
  Calmer and easier
  - The menu is now just Home, PC Health, Lighting, Tools and Settings. Tools is a grid of big tiles (tap one to
    open it, Back takes you to the grid). Themes and RigLab setup are tabs in Settings.
  - Search box at the top: type "fans", "speed test", "theme"... to jump straight there.
  - Home shows only the health dial, the main presets (the rest under "More presets"), a lights on/off switch and
    up to 4 pinned tools. Tap the star on any tool to pin it to Home.
  - Colour keys open from a small "?" button. Cards show less, with "Show details" for the rest.
  - The Undo button uses the usual curved-arrow icon, with "Undo last change" on hover.
  - Fixed the word "null" at the top left.
  New look for dials
  - One smooth dial everywhere (health score, internet speed, temperatures, usage): it fills smoothly, counts up,
    changes colour and glows softly. Settings > Display > Reduce animations turns the movement off.
  - Speed Test redesigned: a big speedometer with a GO button. Ping, then download, then upload, live.
  Lighting
  - Your lights are found by themselves after a restart, a full shutdown, waking from sleep, or plugging a device
    in - no more pressing Rescan. If another app (like G HUB, SteelSeries GG or iCUE) is holding a device, RigLab
    says which one and what to do. Settings > RigLab setup (Advanced view) has a start-up log.
  In-game overlay (rebuilt)
  - RigLab now draws the overlay itself in a truly see-through window - no white box. Clicks always go through to
    the game. Tools > Overlay: show/hide, Edit position, shrink to a dot, corners, hotkey, and a live preview of
    how it looks (presets: Minimal, Standard, Full) before you press Apply.

NEW IN 3.11.0
  In-game overlay (fixed)
  - Why it kept disappearing: the FPS-only counter hid itself whenever the window in front wasn't the one
    drawing frames (launchers, anti-cheat, Store games); borderless games could cover it because RigLab never
    put it back on top; a Windows setting could make the click-through window invisible; and sizes were
    mixed up at 125% / 150% display scaling. All fixed. It now stays on top (checked every 2 seconds), uses
    the busiest game if the front window isn't drawing, and sizes itself correctly at any scaling.
  - Clicks go straight through it to your game. To move it, hold Ctrl+Alt (changeable) and drag, or press
    "Edit position" in Settings > In-game overlay. You see an outline and a drag bar; it locks again after.
  - Exclusive fullscreen games: RigLab tells you once, in plain words, to switch the game to Borderless or
    Windowed fullscreen (Windows doesn't let anything draw over exclusive fullscreen).
  - The status line in Settings shows if it's hidden by the show/hide key or if the key is taken.
  Lighting after a restart
  - The first time RigLab starts after Windows boots, it looks for your lighting devices again (for up to
    about a minute) and reapplies your last effect. If a device is missing you get a quiet notice.
  - RigLab now starts with Windows (minimised, no admin pop-up). Turn it off in Settings > Start-up.
  New
  - Internet speed (Tools): download, upload, ping, jitter, packet loss, server, internet provider, public
    IP (hidden until you press Show), cable or Wi-Fi with signal and band, a plain summary and past results.
    Uses Cloudflare's speed test servers. A test uses some data (up to about 300 MB on fast internet).
  - Undo button in the top bar: undoes your last change. The arrow lists recent changes. Covers presets,
    tweaks, fans, power plans, start-up apps, Fix it, lights, overlay, settings and themes.
  - Themes have their own page (RigLab > Themes).
  - More tools / All tools: every feature in one list. Advanced features show a card in Simple view that
    takes you straight there.
  - Smoother health dial: a scanning glow while checking, then it fills, counts up and changes colour.
    Settings > Display > Reduce animations (RigLab also follows Windows' animation setting).
  Changed
  - "My PC Explained" is now "PC Info". The "One-click for gamers" card is gone (use the Gaming preset on
    Home or "Put games first"). "How hard should my PC work" is now at the top of Performance Tweaks.

NEW IN 3.10.0
  Help
  - A short walkthrough the first time RigLab opens (skip it, or replay it from Settings).
  - A tip at the top of each page, with "Got it" and "Don't show again".
  - "Start here" on Home: My PC is slow / My games stutter / Check if my PC is healthy / Clean up space.
  PC health
  - Quick check and Full check. The full check adds a Windows Defender virus scan, sfc and DISM checks,
    driver ages and Windows updates. Every check also looks at Device Manager, and at keyboard, mouse,
    screens, sound, network and USB. Progress, time left, Cancel, "skipped, no internet" when offline,
    a score-over-time chart, and Save report (text, or PDF with Microsoft Print to PDF).
  - Fix it buttons: repair Windows files (sfc), repair the Windows store (DISM, needs internet), test memory
    on the next restart, and shortcuts to Windows Update, Device Manager and Windows Security.
  - If you use another antivirus (e.g. Norton), RigLab says so instead of running a Defender scan.
  Extras
  - My PC explained: your hardware in plain English.
  - Free up space: drive space, temporary files, old Windows update files and your biggest files
    (moved to the Recycle Bin, never deleted outright).
  - Startup apps show a High / Medium / Low impact rating.
  - Optional weekly quick check (Sundays at 7 pm) with a notification. Off unless you turn it on.
  Look and feel
  - Themes: Dark, Light, Dracula, Nord, Catppuccin Mocha, Gruvbox, Solarized Dark, Tokyo Night, One Dark,
    High Contrast (credits in Settings > About). Text size: Small / Normal / Large / Extra Large (Aa button).
  In-game overlay
  - Pick exactly what it shows (FPS, 1% lows, frame time, CPU/GPU temps, usage, clocks, RAM, graph),
    side by side or stacked, size, background, text colour. Presets: Minimal, Standard, Full.
  - Unlock to drag it anywhere (it stays on screen, and can snap to corners), shrink it to a dot,
    lock it so clicks go to your game, and an optional show/hide key.

NEW IN 3.9.0
  - Simple / Advanced switch in the top bar of every page. It switches instantly and remembers your choice.
  - Home: a big health dial (0-100) in the centre. Click it to open PC Health. "Run a quick check" scores
    temperatures, memory, free space, fans, drive health and crashes in the last 30 days.
  - Home presets: Gaming, Balanced, Quiet, Power Saver, Streaming / Creating, Work / Focus. Clicking one
    shows exactly what will change first; nothing happens until you press Apply. One Undo puts it all back.
  - PC Health page (was "How my PC is doing"): the same dial with a report card underneath.
  - "What do the colours mean?" keys on every page that uses coloured dots or risk levels.
  - Renamed: "Make it better" -> Tools, "Speed-ups" -> Performance Tweaks.
  - New Windows switch: pop-up notifications on/off (used by the Gaming, Streaming and Work presets).
  - Clearer wording throughout Simple view.

NEW IN 3.8.0 - Simple by default
  - Simple view (the new default): plain words everywhere, and green / yellow / red lights for every
    reading. Settings -> "How much detail?" switches to Advanced, which shows everything as before.
    Nothing is removed in Simple view - risky settings and technical pages are only hidden.
  - Every action has an (i) button: what it does, what you'll notice, how risky it is, and if it can be undone.
  - Medium and High risk changes ask "Are you sure?" and make sure there's a Windows restore point first.
    A restore point from the last 24 hours counts. High risk changes are blocked without one; Medium risk
    changes let you choose. If restore points are switched off, a "Turn on restore points" button appears.
  - Change history (new page): every change RigLab makes, including Fix it buttons and undos, with a
    one-click Undo where possible. Kept in %APPDATA%\RigLab\changes.json.
  - "Make games run smoother" button and one-click fan settings (Quiet / Balanced / Cool).
  - "Health check" is now called "RigLab setup" (it checks RigLab's own helpers) and lives in Advanced view.

NEW IN 3.7.0
  In-game overlay (Settings -> In-game overlay):
  - Show FPS: FPS, 1% low and frame time for the game in front (off by default, fully offline)
  - Styles: full stats, or an FPS counter (number only, + 1% low, + frame time, detailed, + graph)
  - Move overlay: drag it anywhere on any screen (also in the tray menu); or snap to a corner
  - Text size, FPS colour and background transparency (0% = text only)

INSTALL
  1. Go to https://github.com/edenmichaels/riglab/releases/latest
  2. Under "Assets", click RigLab-Setup-3.13.0.exe to download it.
  3. Double-click it: RigLab installs to Program Files with Start-menu and desktop shortcuts.

UPDATE
  Download and run the newest RigLab-Setup exe the same way. It updates RigLab in place. Your settings,
  LED counts, fan curves and benchmark results are kept (they live in %APPDATA%\RigLab).

UNINSTALL
  Windows Settings -> Apps -> RigLab -> Uninstall.

WHAT'S IN THIS FOLDER (for developers - you don't need any of this to use RigLab)
  installer\                   build script + installer definition (GitHub builds the installer by itself)
  riglab\                      RigLab itself (Python + the interface)
  main.py, requirements.txt    start file and the packages RigLab uses


