"""Measure RigLab against its performance budget (docs/PERFORMANCE.md). Run on Windows while testing:

    python tools/perf_probe.py            (RigLab must NOT be running - this starts it and times start-up)
    python tools/perf_probe.py --attach   (RigLab already running - just measure idle CPU / RAM)

Prints start-up time, idle CPU % (average over 60 s, window shown and minimised) and memory, with PASS/FAIL.
"""
import subprocess
import sys
import time
from pathlib import Path

import psutil

BUDGET = {"startup_s": 4.0, "idle_cpu_shown": 2.0, "idle_cpu_min": 0.5, "ram_mb": 350}
EXE = Path(r"C:\Program Files\RigLab\RigLab.exe")


def procs():
    return [p for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() in ("riglab.exe", "msedgewebview2.exe")]


def riglab_tree():
    main = [p for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == "riglab.exe"]
    out = []
    for m in main:
        out.append(m)
        out += m.children(recursive=True)
    return out


def sample(seconds=60):
    ps = riglab_tree()
    for p in ps:
        p.cpu_percent(None)
    time.sleep(seconds)
    cpu = sum(p.cpu_percent(None) for p in ps if p.is_running()) / psutil.cpu_count()
    ram = sum(p.memory_info().rss for p in ps if p.is_running()) / 2**20
    return cpu, ram


def main():
    if "--attach" not in sys.argv:
        t0 = time.time()
        subprocess.Popen([str(EXE)])
        while not any("msedgewebview2" in (p.info["name"] or "").lower() for p in psutil.process_iter(["name"])):
            time.sleep(0.1)
            if time.time() - t0 > 60:
                sys.exit("RigLab didn't open within 60 s")
        start = time.time() - t0
        print(f"start-up (window created): {start:.1f} s  {'PASS' if start <= BUDGET['startup_s'] else 'FAIL'} (budget {BUDGET['startup_s']} s)")
        time.sleep(20)
    input("Leave RigLab on its Home page, then press Enter (measures 60 s)...")
    cpu, ram = sample()
    print(f"idle CPU, window shown: {cpu:.2f} %  {'PASS' if cpu <= BUDGET['idle_cpu_shown'] else 'FAIL'}   RAM {ram:.0f} MB  "
          f"{'PASS' if ram <= BUDGET['ram_mb'] else 'FAIL'}")
    input("Now MINIMISE RigLab, then press Enter (measures 60 s)...")
    cpu, _ = sample()
    print(f"idle CPU, minimised: {cpu:.2f} %  {'PASS' if cpu <= BUDGET['idle_cpu_min'] else 'FAIL'}")
    print("Overlay impact: run a game benchmark twice (overlay off, then on) and compare average FPS - budget: under 1%.")


if __name__ == "__main__":
    main()
