# RigLab lighting effects (3.19)

RigLab has 70 lighting effects, picked from the **Effects Hub** (Lighting → **Effects**, or **Effects…** on Home).
This page lists every effect and how it works, in plain words.

## They're all RigLab's own code

* **Every effect was written from scratch for RigLab** (clean-room). Each one started from a general idea (like "plasma", "fire" or "rain") and standard public maths: sine waves, value noise, smoothstep easing, soft Gaussian glows and colour blending.
* **Nothing came from anyone else's code.** No code, effect tables or palette tables were taken from WLED, FastLED, OpenRGB or any other project.
* **Effect names come from RigLab's own list**, not WLED's distinctive names.
* **No noise or maths library is used.** The noise is RigLab's own small value noise: a 32-bit integer hash with a smooth blend, both standard techniques. NumPy (BSD-3-Clause, already in the credits) does the array maths.
* **The palettes are RigLab's own colour picks** (listed below).
* **The upgrade table names the old effects on purpose.** `riglab/core/fxcat.py` lists them so saved settings carry over. It's names only, no code.

The old effect pack was removed in 3.18:

* `riglab/core/fx.py` and `riglab/web/js/fx.js` (effects described as "in the style of WLED / FastLED demos", with FastLED-style names like Twinklefox, Pacifica, Sinelon, Juggle and BPM)
* the old built-in list and player in `riglab/core/rgb.py`
* the "across your fans" effects in `riglab/core/ledmap.py`
* the preview copies on the Lighting page

`tests/test_effects.py::test_no_wled_or_fastled_code_or_names_left` keeps it that way.

## How it stays smooth

* **One clock for everything.** Effect time moves on by real seconds × speed. It looks the same at 30, 60 or 144 frames a second. Changing the speed never makes an effect jump. After a freeze, the clock moves at most 0.25 s.
* **One shared layout.** Every LED of every device has a place: your PC seen from its glass side (front on the right), fans as rings where they're mounted, the keyboard below the case, the mouse to its right and speakers to the left and right. Effects are drawn across that layout, so a wave really travels from one device to the next. The Lighting diagram is drawn from the same layout, and you can drag lights to new places under Lighting → **Layout** (Advanced view). Fans are given extra room inside the effect (2.5 × wider), so movement shows round each fan instead of the whole fan changing at once.
* **Each device at its safe speed, evenly paced.** Lighting hubs, strips and keyboards get 30 updates a second, mice and speakers 20, graphics cards and RAM 15, and wireless devices 10. Each rate divides RigLab's 60-a-second loop exactly, so frames arrive evenly spaced; if the PC is busy, RigLab skips ahead instead of queuing old frames. RigLab smooths the colours in between, so slow devices still glide.
* **What each device can really show.** Every device is labelled **Per-LED** (every LED on its own), **Zones** (a few areas, like the Apex 3's 10 zones or the G560's 4), **Whole device** (one colour) or **Not set up** (a fan hub channel or lighting header RigLab doesn't know the LED count of yet). Whole devices and channels that aren't set up are sent ONE colour (the average of the effect over them), so the label is always true.
* **The diagram shows what was sent.** The Lighting diagram, the LED map and the 3D PC draw only the colours RigLab really sent to each device, frame by frame - never their own copy of the effect.
* **Devices with only a few lights** (4 or fewer, like speakers or a one-zone keyboard) show the average of a small patch round their spot, smoothed over time, so they never flicker.
* **Colour correction with a soft toe.** Gamma correction is on by default for addressable fans and strips. Below 2 % brightness it's a straight line, so dim fades don't step. You can change it per device under Devices & setup → Colour correction.
* **Switching effects crossfades** over 0.6 s.
* **No random flicker.** Sparkles and drops come from a fixed number scrambler, not true randomness, so the same moment always looks the same. A test checks that no light changes brightness by more than 30 % between frames at normal speed, or 50 % at top speed. At higher speeds, moving lights get slightly wider (motion blur) so they still glide.
* **Two effects flash on purpose:** Lightning Storm and Glitch. They carry a "Flashing" badge and ask before they start. The assistant can't turn them on for you.

## The effects


### Smooth & Ambient

| Effect | What it does | How it works | Settings |
|---|---|---|---|
| **Plasma** | Soft blobs of colour flowing into each other | Four sine waves running across the case at different angles are added together. Where they agree you get bright blobs, and they drift as the waves move. | speed, brightness, palette (default Neon), pattern size * |
| **Noise** | Gentle cloudy patches of colour drifting about | Smooth random 'cloud' values (value noise) are worked out across the space and slowly shifted, then turned into palette colours. | speed, brightness, palette (default Aurora), pattern size *, detail * |
| **Palette Flow** | Your palette flowing slowly across everything | The palette slides along the chosen direction, with a little noise added so the flow bends gently. | speed, brightness, palette (default Ocean), direction (default Left to right), pattern size *, swirl * |
| **Aurora** | Northern-lights ribbons drifting slowly | One to four soft bands of light, each at a height that wanders with slow noise, glowing brighter in patches. | speed, brightness, palette (default Aurora), ribbons *, ribbon height * |
| **Lava Lamp** | Soft blobs rising, merging and splitting | Up to eight invisible blobs move up and down on slow sine paths. Where they get close their glow adds up, so they look like they merge and split. | speed, brightness, palette (default Lava), blobs *, pattern size * |
| **Ocean Tide** | Rolling waves with gentle foam highlights | A wave travels towards you; where the wave is highest, a soft white 'foam' highlight is added. | speed, brightness, palette (default Ocean), direction (default Towards you), pattern size *, foam * |
| **Nebula** | Slow cosmic clouds in two or three colours | Noise is bent by more noise ('domain warping'), which makes slow, cloudy, space-like shapes in two or three colours. | speed, brightness, palette (default Galaxy), pattern size *, contrast * |
| **Smoke** | Wispy, curling colour | Noise that rises slowly and sways sideways, shown only where it's dense enough, so it looks like wisps. | speed, brightness, palette (default Mono White), pattern size *, rise * |
| **Ink in Water** | Colours bleeding and swirling into each other | Like Nebula, but the bend is stronger, so colours swirl into each other. | speed, brightness, palette (default Royal), pattern size *, swirl * |
| **Liquid Metal** | Shiny highlights sliding over a dark base | A dark base with bright highlights on the 'ridges' of slowly moving noise, like light sliding on chrome. | speed, brightness, palette (default Mono White), pattern size *, shine * |
| **Silk** | Slow folding gradients | Gentle sine folds that bend sideways and move slowly, with matching light and shade. | speed, brightness, palette (default Rose Gold), folds * |
| **Caustics** | Underwater light rippling | Three wobbly sine waves crossing; the thin bright lines where they meet look like light at the bottom of a pool. | speed, brightness, palette (default Ocean), pattern size *, sharpness * |
| **Mist** | Very soft, low-contrast drifting fog | Very soft, large noise at low brightness and low contrast. | speed, brightness, palette (default Ice), pattern size *, density * |
| **Colour Drift** | The whole palette slowly turning | Every light shows the palette, slowly turning, with a small spread from left to right. | speed, brightness, palette (default Rainbow), spread * |
| **Twilight** | A sunset gradient that slowly shifts | A sunset gradient from bottom to top that drifts very slowly. | speed, brightness, palette (default Sunset), direction (default Bottom to top) |
| **Pastel Dream** | Soft pastel colours gently blending | Large soft noise in pastel colours, gently blending. | speed, brightness, palette (default Pastel), pattern size * |
| **Glacier** | Icy blues and whites slowly shifting | Icy colours from slow noise, with an occasional soft glint that fades in and out. | speed, brightness, palette (default Ice), pattern size *, glints * |

### Motion & Flow

| Effect | What it does | How it works | Settings |
|---|---|---|---|
| **Rainbow Wave** | A rainbow travelling across every device | The palette (a rainbow by default) travels across every device in the chosen direction. | speed, brightness, palette (default Rainbow), direction (default Left to right), wave size * |
| **Gradient Sweep** | A smooth gradient travelling across all devices | A smooth gradient travels across all devices. | speed, brightness, palette (default Synthwave), direction (default Left to right), wave size * |
| **Colour Wipe** | Colours wiping across, one after another, with soft edges | A new colour wipes across with a soft edge, then the next one, and so on. | speed, brightness, palette (default Candy), direction (default Left to right), edge softness * |
| **Comet** | A bright head with a fading tail | A soft head travels across everything with a tail that fades behind it. | speed, brightness, palette (default Cyberpunk), direction (default Left to right), tail length *, head size * |
| **Scanner** | A light sweeping back and forth | One soft light eases back and forth (it slows down at each end instead of bouncing hard). | speed, brightness, palette (default Lava), direction (default Left to right), width * |
| **Dual Scanner** | Two scanners crossing each other | Two scanners in different colours crossing in the middle. | speed, brightness, palette (default Cyberpunk), direction (default Left to right), width * |
| **Pulse Ripple** | Rings spreading out from the middle of the PC | Rings grow outward from the CPU area and fade as they spread. | speed, brightness, palette (default Neon), rings *, ring width * |
| **Ripple Rain** | Drops landing and making rings | Drops land at spots worked out from the time (so it's the same at any frame rate) and send out a fading ring. | speed, brightness, palette (default Ocean), drops *, ring width * |
| **Spiral** | Colour spiralling across all your fans | Colour goes round each fan, with each fan shifted a little, so a spiral runs across them. | speed, brightness, palette (default Rainbow), twist * |
| **Vortex** | Every fan spinning in colour | Arms of colour spin round each fan; neighbouring fans spin opposite ways. | speed, brightness, palette (default Neon), arms * |
| **Orbit** | Dots circling each fan at different speeds | A few soft dots circle each fan at different speeds. | speed, brightness, palette (default Candy), dots per fan *, dot size * |
| **Pendulum Wave** | Lights swinging in and out of step | Each position swings at a slightly different speed, so the lights drift in and out of step, like a row of pendulums. | speed, brightness, palette (default Aurora), direction (default Left to right), pendulums * |
| **Bouncing Balls** | Glowing balls bouncing smoothly | Soft balls follow a falling-and-bouncing curve (a parabola) up and down your setup. | speed, brightness, palette (default Candy), direction (default Bottom to top), balls *, ball size * |
| **Chase** | Soft dots chasing each other along | Soft dots travelling along together, like old marquee lights but without hard on/off. | speed, brightness, palette (default Neon), direction (default Left to right), dots *, dot size * |
| **Wave Interference** | Two waves overlapping into patterns | Two circular waves start at the left and right; where they overlap they make moving patterns. | speed, brightness, palette (default Aurora), pattern size * |
| **Heartbeat** | A double pulse like a heartbeat | Two soft pulses close together, then a pause, at the beats per minute you pick. The pulse reaches outer devices a moment later. | speed, brightness, colour, beats a minute * |

### Nature & Elements

| Effect | What it does | How it works | Settings |
|---|---|---|---|
| **Fire** | Smooth rolling flames, no harsh flicker | Rising noise makes 'heat': hottest at the bottom, cooler higher up. Heat is turned into flame colours. It rolls smoothly instead of flickering. | speed, brightness, palette (default Fire), flame height *, pattern size * |
| **Candle** | A gentle, calm candle glow | One warm colour whose brightness wobbles gently with slow noise. | speed, brightness, colour, flicker * |
| **Embers** | Glowing coals slowly brightening and fading | Patches of slow noise glow brighter and dimmer like coals. | speed, brightness, palette (default Lava), glow * |
| **Starfield** | Stars softly fading in and out | Some lights are 'stars'. Each fades in and out on its own slow rhythm. Stars never blink on or off suddenly. | speed, brightness, palette (default Ice), stars * |
| **Fireflies** | Small lights drifting and glowing | A few soft lights glow up on a light somewhere in your setup (a fan, a keyboard zone, a speaker), drift a little, fade out and appear somewhere else. | speed, brightness, palette (default Toxic), fireflies * |
| **Rain** | Drops falling down the case | Drops slide down the case in columns, each with a short fading tail. | speed, brightness, palette (default Ocean), drops *, tail * |
| **Snowfall** | Snowflakes drifting gently down | Slow white flakes drift down with a little sideways sway. | speed, brightness, palette (default Ice), snow * |
| **Lightning Storm (⚠ Flashing)** | Dark clouds with now-and-then soft flashes | Dark, slowly moving clouds. Every few seconds there may be a double flash in one area. This one FLASHES and shows a warning first. | speed, brightness, palette (default Ice), flashes * |
| **Forest Canopy** | Dappled green light through leaves | Green light with brighter dapples that sway as if leaves are moving in the wind. | speed, brightness, palette (default Forest), wind * |
| **Sunrise / Sunset** | A sky that follows the real time of day | Uses your PC's clock: a horizon colour at the bottom and a sky colour at the top, changing through the day. | speed, brightness |
| **Galaxy Spin** | A slow spiral galaxy across the fans | Spiral arms spread over your whole setup turn very slowly, with a soft bright core in the middle. | speed, brightness, palette (default Galaxy), arms *, twist * |
| **Meteor Shower** | Shooting stars streaking past | Streaks with fading tails cross diagonally all the way down to the desk, fading in and out at the ends. | speed, brightness, palette (default Ice), meteors *, tail * |
| **Bioluminescence** | Glowing blues and greens pulsing like sea life | Dark blue water with spots that pulse green and blue. | speed, brightness, palette (default Aurora), glows * |

### Energy & Sci-Fi

| Effect | What it does | How it works | Settings |
|---|---|---|---|
| **Neon Pulse** | Neon colours pulsing to a beat | Neon colours pulse to a beat (beats per minute you choose). The colour changes when the pulse is at its dimmest, so you never see a jump. | speed, brightness, palette (default Neon), beats a minute * |
| **Cyber Grid** | Grid lines scanning across your devices | Faint grid lines across the space, with a bright scan line sweeping over them. | speed, brightness, palette (default Cyberpunk), direction (default Left to right), grid size * |
| **Data Stream** | Falling streams of light, like digital rain | Columns of falling light with bright heads and long tails, like digital rain. | speed, brightness, palette (default Toxic), streams *, tail * |
| **Reactor Core** | A glowing core pulsing outwards from the CPU | A glowing core round the CPU that breathes, with rings pushing outward. | speed, brightness, palette (default Neon), core size * |
| **Hyperspace** | Streaks rushing past | Streaks rush outward from the middle of the case at different speeds. | speed, brightness, palette (default Ice), streaks * |
| **Holo Shimmer** | Shifting holographic colours | Shifting, pale, iridescent colours from slow noise. | speed, brightness, palette (default Pastel), pattern size * |
| **Synthwave** | Purple, pink and teal retro gradients | A retro horizon: purple-pink sky above, glowing grid lines below moving towards you. | speed, brightness, palette (default Synthwave), horizon height * |
| **Energy Shield** | A ripple whenever something happens on your PC | A faint shimmer, plus a ripple from the CPU outward whenever something happens in RigLab (a change, a check finishing). | speed, brightness, palette (default Cyberpunk), ripple width * |
| **Glitch (⚠ Flashing)** | Sharp digital glitches | Your palette with sudden blocks of the wrong colour and rare white flashes. This one FLASHES and shows a warning first. | speed, brightness, palette (default Cyberpunk), glitches * |

### Reactive

| Effect | What it does | How it works | Settings |
|---|---|---|---|
| **Audio Spectrum (Reacts to music)** | Bars reacting to the music's bass, middle and treble | Listens to what your PC plays (bass on the left, treble on the right) and lights each place by how loud its part of the music is. | speed, brightness, palette (default Neon), direction (default Left to right), sensitivity |
| **Audio Pulse (Reacts to music)** | Your whole rig breathing to the beat | The whole rig gets brighter with the music's loudness. | speed, brightness, palette (default Synthwave), sensitivity |
| **Audio Wave (Reacts to music)** | Colour waves moving with the music | The last two seconds of loudness travel outward from the PC as waves. | speed, brightness, palette (default Ocean), sensitivity |
| **Bass Glow (Reacts to music)** | Glows on bass hits only | Lights up only on bass hits, in one colour. | speed, brightness, colour, sensitivity |
| **Temperature Colour** | Blue when cool, through to red when hot | Blue when your CPU (or graphics card) is cool, through green and yellow to red when hot. You choose the cool and hot temperatures. | speed, brightness, follow, cool at *, hot at * |
| **Load Meter** | Lights fill up as your PC works harder | Lights fill up from the bottom as the CPU (or graphics card) works harder: green, then yellow, then red. | speed, brightness, follow |
| **Health Glow** | Matches your PC Health colour | Breathes gently in your PC Health dial's colour: green, yellow or red. | speed, brightness |
| **Screen Ambient (Uses screen)** | Matches the colours on your screen | About 10 times a second, Windows shrinks your screen to 16x9 pixels and each light shows the matching part. It pauses on protected video. | speed, brightness, colour boost * |
| **Time of Day** | Colours change through the day | One colour that follows the clock: deep blue at night, warm in the morning, bright at midday, orange at sunset. | speed, brightness |

### Simple

| Effect | What it does | How it works | Settings |
|---|---|---|---|
| **Static Colour** | One solid colour | One solid colour. | brightness, colour |
| **Static Gradient** | A still gradient across every device | A still gradient across every device. | brightness, palette (default Sunset), direction (default Left to right) |
| **Breathing** | One colour gently fading in and out | One colour fading gently in and out. | speed, brightness, colour, depth * |
| **Colour Cycle** | Every light slowly changing colour together | Every light changes colour together, slowly going round the palette. | speed, brightness, palette (default Rainbow) |
| **Two-Tone Split** | Half one colour, half another | Half your setup is one colour, half the other, with a soft blend in the middle. | brightness, direction (default Left to right), colour 1, colour 2, blend * |
| **Dim Night Mode** | Very low, warm light for night time | A very low, warm light that never animates. | brightness, colour, level * |

\* Advanced view only. Simple view shows speed, brightness, palette, direction, colours and the main choices.


Two more choices aren't in the Hub's grid: **Custom Paint** (your own LED-by-LED design, from LED map & paint) and **Off**.


## Palettes

20 palettes, all RigLab's own colour picks. Each palette loops with no seam.


**Your colours** uses colour 1 and colour 2. **Custom** is the palette builder (2 to 5 colours).

| Palette | Colours |
|---|---|
| Sunset | `#2b0f3a` `#7a1f5c` `#d9415a` `#ff8a3d` `#ffc65c` `#ff6f61` |
| Ocean | `#021a3a` `#0a4d8c` `#1b8fd1` `#42d3e8` `#a8f0f0` `#0d6aa8` |
| Forest | `#0b2a12` `#1f5e2a` `#3f8f3a` `#8cc152` `#2e7d4f` `#164a2b` |
| Lava | `#1a0200` `#5c0a00` `#b3200a` `#ff5a1f` `#ffb347` `#8a1300` |
| Ice | `#e8f7ff` `#9ad9ff` `#3fa7f0` `#1b5fb8` `#bfe9ff` `#ffffff` |
| Aurora | `#052b2a` `#19c48b` `#3ee6c4` `#2a7de1` `#7b4be0` `#0f8f6f` |
| Neon | `#ff2bd6` `#7a2cff` `#00e5ff` `#39ff88` `#fff23a` `#ff5b2b` |
| Synthwave | `#1a0b3d` `#6b2fd6` `#ff3ea5` `#ff9e4f` `#2de2e6` `#3b1a8f` |
| Pastel | `#ffb5c8` `#ffd8a8` `#fff3a8` `#bff2c4` `#b8e1ff` `#d9c2ff` |
| Mono White | `#ffffff` `#c8ccd4` `#ffffff` `#8a909c` |
| Warm White | `#ffd9a0` `#ffe8c4` `#ffc27a` `#fff1dc` |
| Galaxy | `#0a0820` `#2b1661` `#6a2bb8` `#d65cff` `#ffd1f5` `#3a1f8f` `#1b2b80` |
| Candy | `#ff5fa2` `#ffd166` `#5ee6c4` `#7c8cff` `#ff8fd8` `#b5ff6b` |
| Fire | `#120000` `#6e0b00` `#d1300a` `#ff7b00` `#ffd04d` `#fff4c2` |
| Toxic | `#0a1f00` `#3aff00` `#b6ff3b` `#00ffa2` `#1c6b00` `#e6ff00` |
| Royal | `#1a0f4d` `#3d2ab8` `#7d5cff` `#d4af37` `#f7e7a1` `#5a1a8f` |
| Rose Gold | `#b76e79` `#e8b4a0` `#f7d6c9` `#c9897a` `#ffe3d8` |
| Cyberpunk | `#fdf500` `#ff2a6d` `#05d9e8` `#d1f7ff` `#b026ff` `#01012b` |
| Earth | `#3b2a1a` `#7a5230` `#b08d57` `#6b8e23` `#2f4f2f` `#c2a878` |
| Rainbow | `#ff2a2a` `#ffa31a` `#fff23a` `#3dff5a` `#22d3ff` `#3b5bff` `#b03bff` |

## Old effects → new effects

Saved settings from RigLab 3.17 and earlier load automatically:

* **Old effects move to the closest new one.** Your colours are kept: old effects that used your colours get the **Your colours** palette, or the new effect's colour pickers. Your brightness and speed are kept too (speeds above 3× become 3×).
* **You're told once.** RigLab shows *"Your old effect 'X' has been upgraded to 'Y'."* if the name changed.
* **Strobe and random flicker are gone.** Effects built on fast random flicker or strobing were dropped and moved to smooth ones.

| Old effect | New effect |
|---|---|
| Static | Static Colour |
| Breathing | Breathing |
| Spectrum cycle | Colour Cycle |
| Rainbow wave | Rainbow Wave |
| Colour wave | Gradient Sweep |
| Gradient | Static Gradient |
| Twinkle | Starfield |
| Strobe | Neon Pulse |
| Temperature reactive | Temperature Colour |
| Load reactive | Load Meter |
| Off | Off |
| Spin | Vortex |
| Comet | Comet |
| Rainbow sweep | Rainbow Wave |
| Colour sweep | Gradient Sweep |
| Fan cycle | Spiral |
| Breathing wave | Pulse Ripple |
| Custom paint | Custom Paint |
| Palette flow | Palette Flow |
| Running lights | Chase |
| Theater chase | Chase |
| Larson scanner | Scanner |
| Sinelon | Scanner |
| Juggle | Orbit |
| BPM | Neon Pulse |
| Meteor | Meteor Shower |
| Fire | Fire |
| Candle | Candle |
| Confetti | Fireflies |
| Glitter | Holo Shimmer |
| Twinklefox | Starfield |
| Fireworks | Ripple Rain |
| Lightning | Lightning Storm |
| Police | Dual Scanner |
| Heartbeat | Heartbeat |
| Dissolve | Ink in Water |
| Bouncing balls | Bouncing Balls |
| Rain | Data Stream |
| Plasma | Plasma |
| Noise | Noise |
| Aurora | Aurora |
| Pacifica | Ocean Tide |
| Ripple | Ripple Rain |
| Colour waves | Gradient Sweep |

Old palettes: Party → Candy, Heat → Fire. The others kept their names, with new colours.


## Where the code is

| File | What's in it |
|---|---|
| `riglab/core/fxcat.py` | The list: names, categories, descriptions, search words, badges, controls, the upgrade table |
| `riglab/core/fxpal.py` | Palettes |
| `riglab/core/fxspace.py` | The shared layout (where each LED sits) and what each device can show |
| `riglab/core/fxlib.py` | The 70 effects (NumPy) |
| `riglab/core/fxengine.py` | Clock, crossfade, few-LED smoothing, device rates, colour correction, preview, upgrade of old settings |
| `riglab/core/audiocap.py` | Listening to your PC's sound (Windows loopback) and turning it into bands, level and bass |
| `riglab/core/screencap.py` | Screen colours for Screen Ambient |
| `riglab/web/js/fxlib.js` | The same effects in JavaScript for the Hub, the 3D PC and demo mode. A test checks it matches the Python to 6 decimal places |
| `riglab/web/js/effects_hub.js` | The Effects Hub, effect settings and the Layout editor |
| `riglab/web/js/lightdiagram.js` | The labelled Lighting diagram, drawn from the frames really sent |
| `tools/export_fx.py` | Writes `fx_meta.js` from the Python list |
