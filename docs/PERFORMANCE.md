# Performance budget

| What | Budget | How it's kept |
|---|---|---|
| Start-up (click to window) | ≤ 4 s | Heavy checks (update, licence re-check) wait 90 s; lighting and sensors start in background threads; splash shows straight away |
| Idle CPU, window open on Home | ≤ 2 % of the CPU | One shared 1-second refresh; sparklines fetch every 5 s; rig picture ~30 fps of small SVG colour changes only |
| Idle CPU, minimised / in tray | ≤ 0.5 % | Every animation checks `document.hidden` and stops; accent-follow and sparkline timers skip while hidden |
| Memory (RigLab + its WebView2) | ≤ 350 MB | No big libraries loaded in the screens; history capped |
| Overlay impact on games | < 1 % FPS | RigLab draws its own small see-through window (no injection) |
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
