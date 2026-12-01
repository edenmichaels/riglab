"""A cheap rolling memory of the last ~30 minutes of the readings that matter (for "it spiked during my game").

The sensor hub already keeps a few minutes of every sensor. This keeps one small sample of the key readings every
10 seconds for 30 minutes (180 samples × ~10 numbers), in memory only. Nothing is written to disk or sent anywhere
unless the assistant asks for it with get_sensor_history.
"""
from __future__ import annotations

import threading
import time
from collections import deque

KEYS = ("cpu_temp", "cpu_load", "cpu_clock", "cpu_power", "gpu_temp", "gpu_load", "gpu_power", "ram_load")
EVERY_S = 10
KEEP_S = 30 * 60


class History:
    def __init__(self, every_s: float = EVERY_S, keep_s: float = KEEP_S, clock=time.time):
        self.every = every_s
        self.samples: deque = deque(maxlen=max(2, int(keep_s / every_s)))
        self._last = 0.0
        self._lock = threading.Lock()
        self._clock = clock

    def add(self, values: dict, t: float | None = None):
        t = self._clock() if t is None else t
        if t - self._last < self.every * 0.95:
            return False
        self._last = t
        row = {"t": round(t, 1)}
        for k in KEYS:
            v = values.get(k)
            row[k] = round(float(v), 1) if isinstance(v, (int, float)) else None
        if isinstance(values.get("fan_min_rpm"), (int, float)):
            row["fan_min_rpm"] = round(values["fan_min_rpm"])
        with self._lock:
            self.samples.append(row)
        return True

    def attach(self, hub):
        """Sample from the sensor hub's own updates (no extra thread, no extra sensor reads)."""
        def on_snapshot(_snap):
            try:
                v = {"cpu_temp": _val(hub.cpu_temp()), "cpu_load": _val(hub.cpu_load()), "cpu_clock": hub.cpu_clock(),
                     "cpu_power": _val(hub.cpu_power()), "gpu_temp": _val(hub.gpu_temp()), "gpu_load": _val(hub.gpu_load()),
                     "gpu_power": _val(hub.gpu_power()), "ram_load": _val(hub.ram_load())}
                rpms = [s.value for s in hub.latest.sensors.values() if s.kind == "Fan" and s.value is not None
                        and not (s.hw_type or "").startswith("Gpu")]
                if rpms:
                    v["fan_min_rpm"] = min(rpms)
                self.add(v)
            except Exception:  # noqa: BLE001 - never disturb the sensor thread
                pass
        hub.subscribe(on_snapshot)

    def window(self, minutes: float = 30, every_s: float | None = None) -> list[dict]:
        """Samples from the last `minutes`, thinned to about one every `every_s` seconds."""
        now = self._clock()
        with self._lock:
            rows = [r for r in self.samples if now - r["t"] <= minutes * 60]
        if every_s and every_s > self.every and rows:
            step = max(1, int(round(every_s / self.every)))
            rows = rows[::step]
        return [{**r, "seconds_ago": round(now - r["t"])} for r in rows]

    def summary(self, minutes: float = 30) -> dict:
        rows = self.window(minutes)
        out = {"minutes": round((rows[-1]["t"] - rows[0]["t"]) / 60, 1) if len(rows) > 1 else 0, "samples": len(rows)}
        for k in KEYS:
            vals = [r[k] for r in rows if r.get(k) is not None]
            if vals:
                out[k] = {"min": min(vals), "max": max(vals), "avg": round(sum(vals) / len(vals), 1), "now": vals[-1]}
        fm = [r["fan_min_rpm"] for r in rows if r.get("fan_min_rpm") is not None]
        if fm:
            out["fan_min_rpm"] = {"min": min(fm), "now": fm[-1]}
        return out


def _val(s):
    return s.value if s is not None and s.value is not None else None
