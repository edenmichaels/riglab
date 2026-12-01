# Performance budget

| What | Budget | How it's kept |
|---|---|---|
| Start-up (click to window) | ≤ 4 s | Heavy checks (update, licence re-check) wait 90 s; lighting and sensors start in background threads; splash shows straight away |
| Idle CPU, window open on Home | ≤ 2 % of the CPU | One shared 1-second refresh; sparklines fetch every 5 s; rig picture ~30 fps of small SVG colour changes only |
| Idle CPU, minimised / in tray | ≤ 0.5 % | Every animation checks `document.hidden` and stops; accent-follow and sparkline timers skip while hidden |
| Memory (RigLab + its WebView2) | ≤ 350 MB | No big libraries loaded in the screens; history capped |
| Overlay impact on games | < 1 % FPS | RigLab draws its own small see-through window (no injection) |
| Home 3D lighting preview | ≤ 30 fps; GPU under 3 %; nothing at all when minimised, off Home or during a fullscreen game | Frame cap, low-detail shapes, low-power GPU request, pixel ratio ≤ 1.5, stops on `document.hidden` / off-screen / `game_fullscreen()`; three.js is only loaded when 3D is shown; under 12 fps after 4 s → 2D picture |
| Reduce animations | 0 moving things | `html.reduce-motion` stops every animation and transition |

## How to measure

On the test PC (Windows, RigLab installed): `pip install psutil`, then `python tools/perf_probe.py`. It times
start-up, then asks you to leave RigLab on Home (60 s) and minimised (60 s), and prints PASS/FAIL against the
budget above. For the overlay, run a game's built-in benchmark with the overlay off, then on, and compare.

## Measured so far

These were measured in the preview (Chrome, simulated data) on the build server, because there is no Windows PC
with real sensors here. **Real numbers need your PC** - please run the probe and paste the result in the PR.

| What | Preview result (Chrome, 1366 x 768) |
|---|---|
| Page load to Home drawn | 1.0 s (includes the 0.7 s wait for pywebview that only happens in the browser preview) |
| Main-thread time per rig-picture frame | 0.07 ms (about 0.2 % of one core at 30 fps) |
| Long tasks (over 50 ms) in 10 s on Home | none |

## Home 3D preview (3.15) - measured on the build server

The build server has **no graphics card** (2 CPU cores, Chrome's software renderer), which is the worst case: the
CPU has to draw every pixel. Real numbers need your PC: run `python tools/perf_probe.py` (it now also reads Windows'
GPU counters).

| What (1366 x 820 window, Home open) | Result |
|---|---|
| 3D preview, frames per second | 29 (cap 30) |
| 3D preview, RigLab's own work per frame | 1.7 ms (≈5 % of one core at 30 fps) |
| 3D preview, whole browser CPU **with software drawing** | 47 % of 2 cores - this is why RigLab switches to 2D by itself when Windows has no real graphics driver |
| 2D picture | 8.8 % of 2 cores |
| Preview off | 0.9 % |
| Minimised (window hidden) | 0 frames drawn in 15 s; 0.8 % CPU (same as preview off) |
| Fullscreen game in front | 0 frames drawn |
| Left Home | 3D model destroyed, its memory freed |
