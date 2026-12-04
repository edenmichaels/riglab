"""A pretend PC for testing RigLab safely (3.17). No real hardware is read or changed.

MockApi answers the same Api calls the tool registry and RigLab Assistant use, from a fixture (a dict or a JSON
file in tests/ai_scenarios/). Action calls only record what would have happened and update the pretend state,
so the whole assistant - tools, Health Check rules, action cards, undo - can be tested without risk to anyone's PC.

    from riglab.mock import MockApi, load_fixture
    ctx = MockApi(load_fixture("tests/ai_scenarios/clogged_cooler.json"))
"""
from __future__ import annotations

import copy
import json
import time
from pathlib import Path

from ..assistant.api_part import AssistantApiPart, game_summary
from ..assistant.history import History

HEALTHY = {
    "name": "Healthy gaming PC", "pro": False, "laptop": False, "windows": True,
    "cpu": "AMD Ryzen 7 5800X 8-Core Processor", "cores": "8 / 16", "board": ["ASUSTeK COMPUTER INC.", "ROG STRIX B550-F GAMING"],
    "bios": "American Megatrends Inc. 3607", "bios_date": "2025-11-10",
    "gpu": {"name": "NVIDIA GeForce RTX 4070", "driver": "32.0.15.6614", "driver_date": "2026-10-20"},
    "ram": {"total": "32.0 GB", "type": "DDR4", "rated": 3600, "running": 3600, "slots": ["DIMM_A2", "DIMM_B2"], "stick_gb": 16},
    "os": "Microsoft Windows 11 Home", "build": "10.0.26100 (64-bit)", "uptime": "1 day, 3 h",
    "storage": [{"Drive": "Samsung SSD 980 PRO 1TB", "Type": "SSD (NVMe)", "Size": "931.5 GB", "Health": "Healthy"}],
    "volumes": [{"Volume": "C:\\", "Used": "420.0 GB of 931.5 GB (45%)"}],
    "live": {"cpu_temp": 48, "cpu_load": 6, "cpu_clock": 3700, "cpu_power": 35, "gpu_temp": 41, "gpu_load": 3, "gpu_power": 18,
             "gpu_clock": 210, "ram_load": 31, "fans": [880, 760, 740]},
    "history": [],                                   # [{cpu_temp, gpu_temp, cpu_load, gpu_load, ...}, ...] oldest first, 10 s apart
    "disk": {"free_pct": 55.0, "free_gb": 511.0, "drives": [{"Name": "Samsung SSD 980 PRO 1TB", "Verdict": "Good", "Notes": "No problems found",
                                                                "Temp": 41, "Wear": 3, "ReadErrors": 0, "WriteErrors": 0, "Media": "SSD"}]},
    "crashes": [], "stability": 9.8,
    "power_plan": "Balanced", "plans": ["Balanced", "High performance", "Power saver"],
    "startup": [{"name": "Steam", "on": True, "impact": "Medium"}, {"name": "Discord", "on": True, "impact": "Medium"},
                {"name": "Windows Security notification icon", "on": True, "impact": "Low"}],
    "tweaks": {"game_mode": True, "hags": True, "game_dvr": False, "mouse_accel": False, "notifications": True, "transparency": True, "net_throttle": True},
    "procs": [{"name": "chrome.exe", "cpu_pct": 2.1, "mem_mb": 1200, "processes": 18}, {"name": "Discord.exe", "cpu_pct": 0.6, "mem_mb": 420, "processes": 5}],
    "restore": {"enabled": True, "days_since_last": 6, "latest": {"when": "Tue 24 Nov at 9:12 am", "what": "Windows Update"}},
    "update_days": 9,
    "lights": [{"key": "Corsair Lighting Node Pro", "name": "Corsair Lighting Node Pro", "type": "ledstrip", "leds": 96},
               {"key": "Gigabyte RX 7900 GRE", "name": "Graphics card logo", "type": "gpu", "leds": 1}],
    "light_effect": "Rainbow Wave",
    "fans_ctl": [{"id": "/lpc/nct6798d/control/0", "name": "CPU Fan", "rpm": 880, "pct": 35},
                 {"id": "/lpc/nct6798d/control/1", "name": "Chassis Fan #1", "rpm": 760, "pct": 30},
                 {"id": "/lpc/nct6798d/control/2", "name": "Chassis Fan #2", "rpm": 740, "pct": 30}],
    "gpu_tune": {"backend": "nvml", "at_factory": True,
                 "caps": {"power": {"value": 200, "min": 100, "max": 220, "default": 200, "unit": "W", "label": "Power limit"},
                          "core_offset": {"value": 0, "min": -500, "max": 500, "default": 0, "unit": "MHz", "label": "Core clock offset"},
                          "mem_offset": {"value": 0, "min": -1000, "max": 1500, "default": 0, "unit": "MHz", "label": "Memory clock offset"},
                          "fan_speed": {"value": 60, "min": 30, "max": 100, "default": None, "unit": "%", "label": "Fan speed"}}},
    "game": None,                                     # what a Game Doctor session would see: list of samples
    "bench": [],
    "changes": [],
}


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and not k.startswith("="):
            out[k] = deep_merge(out[k], v)
        else:
            out[k.lstrip("=")] = copy.deepcopy(v)
    return out


def load_fixture(path_or_dict) -> dict:
    d = path_or_dict
    if not isinstance(d, dict):
        d = json.loads(Path(path_or_dict).read_text(encoding="utf-8"))
    return deep_merge(HEALTHY, d.get("pc", d))


class _Ent:
    def __init__(self, pro):
        self.pro = pro

    def has(self, feature):
        from ..core import license as lic
        if feature in lic.TIERS.get("always_free", {}) or feature in lic.TIERS.get("free", {}):
            return True
        return self.pro


class MockApi(AssistantApiPart):
    """The Api calls RigLab Assistant uses, answered from a fixture. Every action is recorded in .calls."""

    def __init__(self, fixture: dict | None = None):
        self.f = load_fixture(fixture or {})
        self.calls: list[tuple] = []
        self._changes: list[dict] = list(self.f.get("changes") or [])
        self._hist = History(clock=lambda: self._now)
        self._now = time.time()
        rows = self.f.get("history") or []
        start = self._now - 10 * len(rows)
        for i, r in enumerate(rows):
            self._hist.add(r, t=start + i * 10)
        self.pro = bool(self.f.get("pro"))

    # ---------------------------------------------------------------- plumbing
    def _ent(self):
        return _Ent(self.pro)

    def is_windows(self):
        return bool(self.f.get("windows", True))

    def _did(self, name, *args, title=None, risk="Low", undo=True):
        self.calls.append((name, args))
        if title:
            self._changes.insert(0, {"id": len(self._changes) + 1, "time": time.time(), "title": title, "risk": risk, "source": "you",
                                     "undoable": undo, "kind": name})
        return True

    # ---------------------------------------------------------------- reads
    def inventory(self, refresh=False):
        f = self.f
        r = f["ram"]
        n = len(r["slots"])
        sections = {
            "Processor": [{"Model": f["cpu"], "Cores / Threads": f["cores"]}],
            "Motherboard": [{"Manufacturer": f["board"][0], "Model": f["board"][1]}, {"BIOS": f["bios"], "BIOS date": f["bios_date"]}],
            "Memory": [{"Total": r["total"], "Sticks": str(n), "Type": r["type"], "Rated speed": f"{r['rated']} MT/s", "Running speed": f"{r['running']} MT/s"}]
            + [{"Slot": s, "Size": f"{r['stick_gb']}.0 GB", "Speed": f"{r['running']} / {r['rated']} MT/s"} for s in r["slots"]],
            "Graphics": [{"Model": f["gpu"]["name"], "Driver": f"{f['gpu']['driver']} ({f['gpu']['driver_date']})"}] if f.get("gpu") else [],
            "Storage": list(f["storage"]) + list(f["volumes"]),
            "System": [{"OS": f["os"], "Build": f["build"], "Uptime": f["uptime"]}],
        }
        return {"sections": sections, "drives": f["disk"]["drives"]}

    def rig_hardware(self):
        return {"laptop": bool(self.f.get("laptop"))}

    def snapshot(self):
        lv = self.f["live"]
        sensors = [{"id": f"/lpc/fan/{i}", "hw": "Motherboard", "type": "Motherboard", "kind": "Fan", "name": f"Fan #{i + 1}", "value": v}
                   for i, v in enumerate(lv.get("fans") or [])]
        if lv.get("gpu_clock") is not None:
            sensors.append({"id": "/gpu/clock", "hw": "GPU", "type": "GpuNvidia", "kind": "Clock", "name": "GPU Core", "value": lv["gpu_clock"]})
        summary = {k: lv.get(k) for k in ("cpu_temp", "cpu_load", "cpu_power", "gpu_temp", "gpu_load", "gpu_power", "ram_load")}
        summary["cpu_clock"] = lv.get("cpu_clock")
        return {"t": self._now, "sensors": sensors, "summary": summary, "status": {}}

    def pc_status(self):
        d = self.f["disk"]
        return {"disk_free_pct": d["free_pct"], "disk_free": d["free_gb"] * 1e9, "crashes": None}

    def crashes_scan(self, days=30):
        now = self._now
        inc = []
        for c in self.f.get("crashes") or []:
            if c.get("days_ago", 0) > days:
                continue
            b = {"name": c.get("name"), "code": c.get("code")} if c.get("code") else None
            inc.append({"time": now - c.get("days_ago", 1) * 86400, "type": c["type"], "title": c.get("title", c["type"]),
                        "summary": c.get("summary", ""), "cause": c.get("cause", ""), "bugcheck": b, "whea_cores": c.get("whea_cores")})
        return {"incidents": inc, "stability": self.f.get("stability"), "dumps": [{"path": "C:\\Windows\\Minidump\\1.dmp"}] if inc else []}

    def crash_analyze(self, path):
        if not self.pro:
            return {"ok": False, "locked": "crash_analyze", "error": "This is a RigLab Pro feature"}
        return {"state": "done", "result": self.f.get("dump_result") or {"cause": "unknown"}, "error": None}

    def crash_analyze_status(self, path):
        return None

    def fans_state(self):
        return {"controls": [{"id": c["id"], "name": c["name"], "rpm": c.get("rpm"), "value": c.get("pct"), "pump": False, "curve": None}
                             for c in self.f.get("fans_ctl") or []],
                "temps": [{"id": "/amdcpu/0/temperature/2", "name": "AMD Ryzen 7 › Tctl/Tdie", "value": self.f["live"].get("cpu_temp")}],
                "enabled": False, "presets": {k: [] for k in ("Silent", "Balanced", "Performance", "Full speed")}}

    def light_state(self):
        lights = self.f.get("lights") or []
        return {"status": "running" if lights else "stopped", "state": {"effect": self.f.get("light_effect")},
                "devices": [{"key": d["key"], "name": d.get("name"), "type": d.get("type"), "zones": [{"leds": d.get("leds", 1)}]} for d in lights],
                "effects": ["Static Colour", "Breathing", "Rainbow Wave", "Colour Cycle", "Aurora", "Twilight", "Fire"]}

    def tweaks_state(self):
        f = self.f
        plans = [{"guid": f"{i:08d}-0000-0000-0000-000000000000", "name": n, "active": n == f["power_plan"]} for i, n in enumerate(f["plans"])]
        return {"plans": plans, "startup": [{"i": i, "name": s["name"], "on": s["on"], "impact": s["impact"]} for i, s in enumerate(f["startup"])],
                "tweaks": [{"id": k, "name": k, "on": v} for k, v in f["tweaks"].items()], "gpu": None, "admin": True}

    def preset_state(self):
        return {"active": None, "cards": [{"id": i, "name": n, "desc": d} for i, n, d in (
            ("gaming", "Gaming", "Fast power plan, Game Mode on, fans ready for heat"), ("balanced", "Balanced", "Windows' normal settings"),
            ("quiet", "Quiet", "Slower fans and a calmer power plan"), ("saver", "Power Saver", "Uses less power"))]}

    def health_last(self):
        return {"last": None, "history": []}

    def gpu_tune_state(self):
        g = self.f.get("gpu_tune") or {}
        return {"backend": g.get("backend", "none"), "gpu": {"name": (self.f.get("gpu") or {}).get("name")}, "caps": copy.deepcopy(g.get("caps") or {}),
                "at_factory": g.get("at_factory"), "pending": {}}

    def oc_state(self):
        return {"progress": {}, "windows": {"boost_mode": 2, "max_state": 100}}

    def changes_list(self):
        return list(self._changes)

    def bench_history(self):
        return list(self.f.get("bench") or [])

    def restore_points(self):
        return copy.deepcopy(self.f.get("restore") or {})

    def windows_update_info(self):
        return {"days_since_last": self.f.get("update_days")}

    def top_processes(self, n=12):
        return copy.deepcopy(self.f.get("procs") or [])[:n]

    def restore_prepare(self, risk="Medium"):
        r = self.f.get("restore") or {}
        if r.get("days_since_last") is not None and r["days_since_last"] <= 1:
            return {"go": "proceed", "msg": "covered"}
        if r.get("enabled") is False:
            return {"go": "block" if risk == "High" else "ask", "msg": "Restore points are switched off on this PC."}
        self._did("restore_point_auto")
        self.f["restore"] = {**r, "days_since_last": 0}
        return {"go": "proceed", "msg": "Safety backup made."}

    # ---------------------------------------------------------------- actions (recorded, pretend state updated)
    def fans_preset(self, name):
        return {"ok": self._did("fans_preset", name, title=f"Fans: {name}"), "msg": f"All fans set to {name}"}

    def fans_set_curve(self, cid, source, points, pump=False, label=None):
        return self._did("fans_set_curve", cid, points, title="New fan curve")

    def fans_manual(self, cid, pct=None):
        return self._did("fans_manual", cid, pct, title=f"Held fan at {pct}%", risk="Medium")

    def fans_enable(self, on):
        self._did("fans_enable", on)
        return bool(on)

    def preset_apply(self, pid):
        return {"ok": self._did("preset_apply", pid, title=f"Preset {pid}", risk="Medium"), "msg": f"{pid} preset applied"}

    def light_set(self, state):
        self.f["light_effect"] = state.get("effect")
        return self._did("light_set", state, title="Lights changed")

    def light_device(self, key, settings):
        self._did("light_device", key, settings, title="Device lights changed")
        return self.light_state()

    def rgb_off(self):
        self._did("rgb_off")
        return "ok"

    def set_power_plan(self, guid):
        name = next((p["name"] for p in self.tweaks_state()["plans"] if p["guid"] == guid), None)
        self.f["power_plan"] = name or self.f["power_plan"]
        return self._did("set_power_plan", name, title=f"Power plan: {name}")

    def startup_set(self, i, on):
        self.f["startup"][int(i)]["on"] = bool(on)
        self._did("startup_set", i, on, title="Startup app changed")
        return "ok"

    def tweak_set(self, tid, on, source="you"):
        if on and not self.pro:
            return {"ok": False, "locked": "tweaks", "error": "This is a RigLab Pro feature"}
        self.f["tweaks"][tid] = bool(on)
        self._did("tweak_set", tid, on, title=f"{tid} {on}")
        return "ok"

    def tweaks_recommended(self):
        self._did("tweaks_recommended", title="Games set up")
        return {"ok": True, "msg": "Done"}

    def add_ultimate(self):
        return self._did("add_ultimate")

    def gpu_tune_apply(self, values):
        if not self.pro:
            return {"ok": False, "locked": "gpu_tune", "error": "This is a RigLab Pro feature"}
        self._did("gpu_tune_apply", values, title="GPU tuning", risk="High")
        return {"result": {k: "ok" for k in values}, "state": self.gpu_tune_state()}

    def gpu_tune_reset(self):
        self._did("gpu_tune_reset")
        return {"ok": True}

    def set_gpu_power(self, watts):
        self._did("set_gpu_power", watts, title="GPU power", risk="Medium")
        return "ok"

    def oc_windows_set(self, boost_mode=None, max_state=None):
        self._did("oc_windows_set", boost_mode, max_state, title="CPU boost", risk="Medium")
        return {"ok": True}

    def stress_start(self, o):
        self._did("stress_start", o)
        return True

    def stress_stop(self):
        return self._did("stress_stop")

    def bench_start(self, opts):
        return self._did("bench_start", opts)

    def health_start(self, kind="quick"):
        self._did("health_start", kind)
        return {"running": True}

    def health_fix(self, fix_id):
        self._did("health_fix", fix_id)
        return {"ok": True, "msg": "Started"}

    def change_undo(self, cid):
        e = next((c for c in self._changes if c["id"] == cid), None)
        if not e or not e.get("undoable"):
            return {"ok": False, "msg": "This change can't be undone (or was already undone)"}
        e["undoable"] = False
        self._did("change_undo", cid)
        return {"ok": True, "msg": "Undone"}

    def junk(self, clean=False):
        self._did("junk", clean)
        return {"bytes": 1_200_000_000, "files": 4200}

    def storage_clean_updates(self):
        self._did("storage_clean_updates")
        return {"ok": True, "msg": "Cleaned"}

    def restore_point(self):
        self._did("restore_point")
        self.f["restore"] = {**(self.f.get("restore") or {}), "days_since_last": 0}
        return {"ok": True, "msg": "Made"}

    def restore_enable(self):
        self._did("restore_enable")
        self.f["restore"] = {**(self.f.get("restore") or {}), "enabled": True}
        return {"ok": True, "msg": "On"}

    def light_rescan(self):
        self._did("light_rescan")
        return self.light_state()

    def pawnio_install(self):
        self._did("pawnio_install")
        return {"ok": True, "msg": "Installed"}

    def autostart_set(self, on, source="you"):
        self._did("autostart_set", on)
        return {"ok": True}

    def weekly_set(self, on, source="you"):
        self._did("weekly_set", on)
        return {"ok": True}

    def overlay_set(self, values):
        self._did("overlay_set", values)
        return {"overlay": values}

    def netspeed_start(self):
        self._did("netspeed_start")
        return {"ok": True}

    def open_windows_setting(self, page):
        self._did("open_windows_setting", page)
        return {"ok": True, "msg": "Opened"}

    def game_session_start(self, minutes=3, game=""):
        self._did("game_session_start", minutes, game)
        return {"ok": True, "msg": "Watching"}

    def game_session_status(self):
        g = self.f.get("game")
        if not g:
            return {"state": "none", "msg": "No game check has been run yet."}
        t0 = self._now
        samples = [{"t": t0 + i, **s} for i, s in enumerate(g)]
        return {"state": "done", **game_summary(samples, self.top_processes(6), self.f.get("power_plan"))}

    def assistant_report(self):
        self._did("assistant_report")
        return {"ok": True, "msg": "Report saved"}
