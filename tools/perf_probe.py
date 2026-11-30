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


def gpu_percent(pids, seconds=10) -> float | None:
    """Windows' own GPU counters (Task Manager uses the same ones): 3D engine use by RigLab's processes."""
    import subprocess
    want = "|".join(f"pid_{p}_" for p in pids)
    ps = ("$s = Get-Counter '\\GPU Engine(*engtype_3D)\\Utilization Percentage' -SampleInterval 1 -MaxSamples "
          f"{seconds}; $s.CounterSamples | Where-Object {{ $_.InstanceName -match '{want}' }} | "
          "Measure-Object -Property CookedValue -Sum | ForEach-Object { $_.Sum }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=seconds + 30).stdout
        return round(float(out.strip() or 0) / seconds, 2)
    except Exception:  # noqa: BLE001
        return None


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
    input("Leave RigLab on its Home page (3D lighting preview showing), then press Enter (measures 60 s)...")
    pids = [p.pid for p in riglab_tree()]
    cpu, ram = sample()
    print(f"GPU use with Home open (3D preview): {gpu_percent(pids)} %  (budget: under 3 %)")
    print(f"idle CPU, window shown: {cpu:.2f} %  {'PASS' if cpu <= BUDGET['idle_cpu_shown'] else 'FAIL'}   RAM {ram:.0f} MB  "
          f"{'PASS' if ram <= BUDGET['ram_mb'] else 'FAIL'}")
    input("Now MINIMISE RigLab, then press Enter (measures 60 s)...")
    cpu, _ = sample()
    print(f"idle CPU, minimised: {cpu:.2f} %  {'PASS' if cpu <= BUDGET['idle_cpu_min'] else 'FAIL'}   "
          f"GPU: {gpu_percent([p.pid for p in riglab_tree()])} %  (budget: 0)")
    print("Overlay impact: run a game benchmark twice (overlay off, then on) and compare average FPS - budget: under 1%.")


if __name__ == "__main__":
    main()
