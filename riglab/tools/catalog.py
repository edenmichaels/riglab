"""Every RigLab capability, registered once (see registry.py for what the fields mean).

Read tools LOOK and run straight away. Action tools CHANGE something and only run after the person clicks Do it.
Handlers call the same Api methods the buttons call, so the logic lives in one place. Limits below are the hard,
vendor-safe ones; the registry refuses anything outside them, whoever asks.
"""
from __future__ import annotations

import re

from ..assistant import facts
from .registry import Registry, Tool, ToolError

COLOR = {"type": "string", "minLength": 7, "maxLength": 7, "description": "A colour like #ff8800"}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
FAN_PRESETS = ("Silent", "Balanced", "Performance", "Full speed")
TWEAK_IDS = ("game_mode", "hags", "game_dvr", "mouse_accel", "notifications", "transparency", "net_throttle")
FIX_IDS = ("sfc_repair", "dism_repair", "memtest", "open_updates", "open_driver_updates", "open_devices", "open_security")
SETTINGS_PAGES = {
    "windows_update": "ms-settings:windowsupdate", "display": "ms-settings:display", "graphics": "ms-settings:display-advancedgraphics",
    "power": "ms-settings:powersleep", "storage": "ms-settings:storagesense", "startup_apps": "ms-settings:startupapps",
    "sound": "ms-settings:sound", "bluetooth": "ms-settings:bluetooth", "apps": "ms-settings:appsfeatures",
    "about": "ms-settings:about", "game_mode": "ms-settings:gaming-gamemode", "windows_security": "windowsdefender:",
    "device_manager": "devmgmt.msc", "optional_updates": "ms-settings:windowsupdate-optionalupdates",
}
# Fan curve safety floor: whatever curve is asked for, the fans must be at least this fast at these temperatures.
FAN_FLOOR = ((70, 50), (80, 70), (90, 100))
# GPU tuning the assistant may suggest: small, documented-safe steps only (the driver's own limits still apply).
GPU_AI = {"core_offset_mhz": (-200, 100), "memory_offset_mhz": (-500, 300), "power_limit_percent": (50, 100), "fan_percent": (30, 100)}


def obj(props: dict | None = None, required: tuple = ()) -> dict:
    return {"type": "object", "properties": props or {}, "required": list(required), "additionalProperties": False}


def num(lo, hi, desc="", integer=False):
    d = {"type": "integer" if integer else "number", "minimum": lo, "maximum": hi}
    if desc:
        d["description"] = desc
    return d


def enum(values, desc=""):
    d = {"type": "string", "enum": list(values)}
    if desc:
        d["description"] = desc
    return d


def _ok(res) -> dict:
    """Turn the many shapes Api methods return into {ok, message, ...} for the person and the AI."""
    if isinstance(res, dict):
        if res.get("locked"):
            raise ToolError(res.get("error") or "This is a RigLab Pro feature.")
        if res.get("error"):
            raise ToolError(str(res["error"]))
        if res.get("ok") is False:
            raise ToolError(res.get("msg") or "It didn't work.")
        return {"ok": True, **{k: v for k, v in res.items() if k in ("msg", "changed", "count", "state", "result")}}
    if res is False:
        raise ToolError("It didn't work.")
    if isinstance(res, str) and res not in ("ok", "started", "Started"):
        raise ToolError(res)
    return {"ok": True}


def _pro(ctx) -> bool:
    try:
        return bool(ctx._ent().has("lighting_fx"))
    except Exception:  # noqa: BLE001
        return bool(getattr(ctx, "pro", False))


def _has_fans(ctx):
    return bool((facts.fans(ctx).get("controllable")))


def _has_lights(ctx):
    return bool(facts.lighting(ctx).get("devices"))


def _has_gpu_tuning(ctx):
    return facts.overclock(ctx).get("gpu_backend") in ("nvml", "adlx")


def _windows(ctx):
    return bool(getattr(ctx, "is_windows", lambda: True)())


# ------------------------------------------------------------------ read handlers
def _sensor_history(ctx, a):
    return ctx.sensor_history(float(a.get("minutes", 30)), float(a.get("every_seconds", 60)))


def _health(ctx, a):
    return {"last_check": facts.health(ctx), "findings": ctx.health_rules()}


def _crashes(ctx, a):
    return facts.crashes(ctx, int(a.get("days", 30)))


def _startup(ctx, a):
    t = facts.tweaks(ctx)
    return {"startup": t["startup"], "heavy_and_on": t["startup_heavy_on"]}


def _power(ctx, a):
    t = facts.tweaks(ctx)
    return {"active": t["power_plan"], "plans": t["plans"], "laptop": facts.overview(ctx).get("laptop")}


def _procs(ctx, a):
    return facts.processes(ctx)[: int(a.get("count", 8))]


def _crash_analysis(ctx, a):
    c = ctx.crashes_scan(30)
    dumps = c.get("dumps") or []
    if not dumps:
        return {"state": "none", "msg": "There are no crash dump files to read."}
    newest = dumps[0]
    path = newest.get("path") if isinstance(newest, dict) else newest
    st = ctx.crash_analyze_status(path)
    if not st:
        st = _ok_or_raise(ctx.crash_analyze(path))
    res = st.get("result") or {}
    return {"state": st.get("state"), "error": st.get("error"), "cause": res.get("cause") if isinstance(res, dict) else None,
            "module": res.get("module") if isinstance(res, dict) else None,
            "bugcheck": res.get("bugcheck") if isinstance(res, dict) else None,
            "note": "Still reading the crash file - call again in about 30 seconds." if st.get("state") == "running" else ""}


def _ok_or_raise(res):
    if isinstance(res, dict) and (res.get("locked") or res.get("error")):
        raise ToolError(res.get("error") or "This is a RigLab Pro feature.")
    return res or {}


# ------------------------------------------------------------------ action handlers
def _reset_stock(ctx, a):
    done, failed = [], []
    try:
        r = ctx.gpu_tune_reset()
        (done if r.get("ok") else failed).append("graphics card back to its normal settings")
    except Exception as e:  # noqa: BLE001
        failed.append(f"graphics card ({e})")
    try:
        ctx.fans_enable(False)
        done.append("fans handed back to the motherboard")
    except Exception as e:  # noqa: BLE001
        failed.append(f"fans ({e})")
    if a.get("lights_off"):
        ctx.rgb_off()
        done.append("RGB lights off")
    return {"ok": not failed, "done": done, "failed": failed,
            "msg": "Back to normal: " + ", ".join(done) + ("" if not failed else ". Didn't work: " + ", ".join(failed))}


def _fan_curve(ctx, a):
    pts = sorted([list(p) for p in a["points"]], key=lambda p: p[0])
    for t, floor in FAN_FLOOR:
        at = _interp(pts, t)
        if at < floor:
            raise ToolError(f"RigLab blocked this curve: at {t}°C the fans would only run at {round(at)}%. "
                            f"They must be at least {floor}% there, to keep your PC from overheating.")
    f = facts.fans(ctx)
    ids = [c["id"] for c in f["controllable"]]
    if a["fan_id"] not in ids:
        raise ToolError("RigLab can't find that fan. Use get_fan_setup to see the fan ids.")
    src = a.get("temperature_source_id") or (ctx.fans_state().get("temps") or [{}])[0].get("id")
    return _ok(ctx.fans_set_curve(a["fan_id"], src, pts, False, None))


def _interp(pts, t):
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, p0), (t1, p1) in zip(pts, pts[1:]):
        if t0 <= t <= t1:
            return p0 + (p1 - p0) * (t - t0) / max(1e-6, t1 - t0)
    return pts[-1][1]


def _lighting(ctx, a):
    from ..core import fxcat
    want = a.get("effect", "Static Colour")
    eff, old = fxcat.resolve(want)
    if old and want not in fxcat.MIGRATION:            # not an effect name at all (old names are upgraded)
        raise ToolError(f"RigLab doesn't have an effect called {want!r}. Choose one from get_lighting_devices.")
    for k in ("color", "color2"):
        if a.get(k) is not None and not HEX.match(a[k]):
            raise ToolError(f"{k} must be a colour like #ff8800.")
    if eff not in ("Static Colour", "Off") and not _pro(ctx):
        raise ToolError("Animated lighting effects are a RigLab Pro feature. Solid colours work on the free plan.")
    if fxcat.BY_NAME[eff]["flashing"]:
        raise ToolError(f"{eff} has sudden flashes, so it needs the person to pick it themselves in the Effects Hub "
                        "(it shows a flashing-light warning first).")
    state = {"effect": eff}
    for k in ("color", "color2", "brightness", "speed"):
        if a.get(k) is not None:
            state[k] = a[k]
    return _ok(ctx.light_set(state))


def _device_lighting(ctx, a):
    keys = [d["key"] for d in facts.lighting(ctx).get("devices") or []]
    if a["device"] not in keys:
        raise ToolError("RigLab can't find that lighting device. Use get_lighting_devices to see their names.")
    s = {k: a[k] for k in ("enabled", "brightness") if k in a}
    return _ok(ctx.light_device(a["device"], s))


def _power_plan(ctx, a):
    plans = facts.tweaks(ctx)["plans"]
    want = a["plan"].lower()
    p = next((x for x in plans if x["name"].lower() == want or x["guid"].lower() == want), None)
    if not p:
        raise ToolError("That power plan isn't on this PC. Plans here: " + ", ".join(x["name"] for x in plans))
    return _ok(ctx.set_power_plan(p["guid"]))


def _startup_set(ctx, a):
    items = facts.tweaks(ctx)["startup"]
    it = next((s for s in items if s["index"] == a["index"]), None)
    if not it:
        raise ToolError("That startup app isn't in the list any more. Check get_startup_programs again.")
    return _ok(ctx.startup_set(a["index"], bool(a.get("enable", False))))


def _gpu_oc(ctx, a):
    st = ctx.gpu_tune_state()
    caps = st.get("caps") or {}
    vals = {}

    def cap(key):
        c = caps.get(key)
        return c if isinstance(c, dict) else None

    def within(key, value):
        c = cap(key)
        if c and c.get("min") is not None and c.get("max") is not None and not (c["min"] <= value <= c["max"]):
            raise ToolError(f"Your graphics card only allows {c['min']} to {c['max']} for this, so RigLab blocked {value}.")
        return value
    if "core_offset_mhz" in a:
        if cap("core_offset"):
            vals["core_offset"] = within("core_offset", int(a["core_offset_mhz"]))
        elif cap("core_max") and cap("core_max").get("default") is not None:
            vals["core_max"] = within("core_max", int(cap("core_max")["default"] + a["core_offset_mhz"]))
        else:
            raise ToolError("This graphics card's clock speed can't be changed from RigLab.")
    if "memory_offset_mhz" in a:
        if cap("mem_offset"):
            vals["mem_offset"] = within("mem_offset", int(a["memory_offset_mhz"]))
        elif cap("vram_max") and cap("vram_max").get("default") is not None:
            vals["vram_max"] = within("vram_max", int(cap("vram_max")["default"] + a["memory_offset_mhz"]))
        else:
            raise ToolError("This graphics card's memory speed can't be changed from RigLab.")
    if "power_limit_percent" in a:
        c = cap("power")
        if not c:
            raise ToolError("This graphics card's power limit can't be changed from RigLab.")
        if c.get("unit") == "%":                       # AMD: -x% .. +y% around stock
            vals["power"] = within("power", int(round(a["power_limit_percent"] - 100)))
        else:                                          # NVIDIA: watts; % of the card's default limit
            base = c.get("default") or c.get("max")
            vals["power"] = within("power", int(round(base * a["power_limit_percent"] / 100)))
    if "fan_percent" in a:
        vals["fan_manual"] = True
        vals["fan_speed"] = within("fan_speed", int(a["fan_percent"]))
    if not vals:
        raise ToolError("Nothing to change.")
    res = _ok_or_raise(ctx.gpu_tune_apply(vals))
    bad = {k: v for k, v in (res.get("result") or {}).items() if v != "ok"}
    if bad:
        raise ToolError("The graphics card didn't accept: " + ", ".join(f"{k} ({v})" for k, v in bad.items()))
    return {"ok": True, "applied": vals, "msg": "Graphics card settings applied. RigLab will put them back if it gets too hot."}


def _gpu_oc_undo(ctx, a, result):
    return ctx.gpu_tune_reset()


def _stress(ctx, a):
    mins = int(a.get("minutes", 5))
    if mins > 10:
        try:
            if not ctx._ent().has("stress_unlimited"):
                raise ToolError("Stress tests longer than 10 minutes are a RigLab Pro feature.")
        except AttributeError:
            pass
    what = a.get("what", "cpu")
    o = {"cpu": what in ("cpu", "all"), "mode": "heavy", "ram": 70 if what in ("ram", "all") else 0, "duration": mins * 60,
         "safety": float(a.get("stop_at_temp", 90)), "gpu": what in ("gpu", "all")}
    if not ctx.stress_start(o):
        raise ToolError("A stress test is already running.")
    return {"ok": True, "msg": f"Stress test started for {mins} minutes. It stops by itself at {o['safety']:.0f}°C."}


def _bench(ctx, a):
    o = {"cpu": a.get("cpu", True), "memory": a.get("memory", True), "disk": a.get("disk", False)}
    if not ctx.bench_start(o):
        raise ToolError("A benchmark is already running.")
    return {"ok": True, "msg": "Benchmark started. It takes about a minute."}


def _health_fix(ctx, a):
    return _ok(ctx.health_fix(a["fix"]))


def _open_setting(ctx, a):
    return _ok(ctx.open_windows_setting(a["page"]))


def _game_session(ctx, a):
    return _ok(ctx.game_session_start(int(a.get("minutes", 3)), a.get("game", "")[:60]))


def _report(ctx, a):
    return _ok(ctx.assistant_report())


# ------------------------------------------------------------------ the catalogue
def build() -> Registry:
    r = Registry()
    R = r.register
    # ---------------- read tools
    R(Tool("get_system_overview", "See what's in this PC", "The PC's parts: processor, graphics card(s) with driver version and "
           "date, memory (size, sticks, rated vs running speed, whether XMP/EXPO looks off, channels), motherboard, BIOS version, "
           "drives, Windows version, uptime, desktop or laptop. Use first when the question depends on the hardware.",
           obj(), "read", handler=lambda c, a: facts.overview(c), status_line="Looking at what's in your PC…", ui_method="inventory"))
    R(Tool("get_live_sensors", "Check temperatures and speeds right now", "Live readings right now: processor and graphics "
           "temperature (°C), load (%), clock (MHz), power (W), memory use (%), and every case fan's speed (RPM). "
           "Use before saying anything about heat, noise or speed. One moment only - use get_sensor_history for trends.",
           obj(), "read", handler=lambda c, a: facts.live(c), status_line="Checking your temperatures…", ui_method="snapshot"))
    R(Tool("get_sensor_history", "Look at the last half hour of readings", "Min/avg/max and samples of the key readings over "
           "the last 1-30 minutes (kept in memory only). Use to see what happened during a game or when it got loud.",
           obj({"minutes": num(1, 30, "How far back to look"), "every_seconds": num(10, 300, "One sample per this many seconds")}),
           "read", handler=_sensor_history, status_line="Looking at the last few minutes…", ui_method="series"))
    R(Tool("get_health_check_results", "See the Health Check results", "The last full Health Check (score and items) plus the "
           "offline health rules run on the current readings: each finding has a severity (info/warning/urgent), a plain "
           "explanation and, sometimes, a suggested fix tool. Start every diagnosis here.",
           obj(), "read", handler=_health, status_line="Reading your Health Check…", ui_method="health_last"))
    R(Tool("get_recent_crashes", "See recent crashes", "Blue screens (with the bug-check name and code), sudden restarts "
           "(Kernel-Power 41), WHEA hardware errors, graphics driver resets and app crashes in the last N days, each with "
           "RigLab's plain explanation and likely cause. Use for 'why did it crash'.",
           obj({"days": num(1, 90, "How many days back", integer=True)}), "read", handler=_crashes,
           status_line="Looking for recent crashes…", ui_method="crashes_scan", ui_hard={"days": num(1, 365, integer=True)}))
    R(Tool("analyze_crash_dump", "Read the newest crash file", "Reads the newest Windows crash dump with Microsoft's debugger to "
           "find the driver or module that crashed. Slow (call again while state is 'running'). Pro.",
           obj(), "read", handler=_crash_analysis, tier="pro", feature="crash_analyze", status_line="Reading the crash file…",
           ui_method="crash_analyze", hardware=_windows, hardware_note="Windows"))
    R(Tool("get_driver_info", "Check driver versions", "Graphics driver version, release date and age in days for each graphics "
           "card. Use when crashes or game problems might be a driver issue.",
           obj(), "read", handler=lambda c, a: facts.drivers(c), status_line="Checking your drivers…"))
    R(Tool("get_disk_health", "Check your drives", "Free space on the Windows drive, used % of every volume, and each drive's "
           "health (Windows' verdict, SSD wear %, uncorrected read/write errors, temperature).",
           obj(), "read", handler=lambda c, a: facts.disks(c), status_line="Checking your drives…", ui_method="storage_state"))
    R(Tool("get_startup_programs", "See what opens when Windows starts", "Apps that open with Windows, whether each is on, and "
           "an estimated impact (High/Medium/Low). Index numbers are used by set_startup_program.",
           obj(), "read", handler=_startup, status_line="Checking what starts with Windows…", ui_method="tweaks_state"))
    R(Tool("get_top_processes", "See what's busy right now", "The programs using the most processor and memory right now "
           "(name, CPU %, memory MB). Use for 'why is my PC slow right now'.",
           obj({"count": num(3, 15, integer=True)}), "read", handler=_procs, status_line="Seeing what's busy right now…"))
    R(Tool("get_lighting_devices", "See your RGB devices", "Lighting service status, the current effect and colours, every RGB "
           "device RigLab controls (key, name, type, LED count) and the effects available.",
           obj(), "read", handler=lambda c, a: facts.lighting(c), status_line="Looking at your lights…", ui_method="light_state"))
    R(Tool("get_fan_setup", "See your fans", "Fans RigLab can control (id, name, RPM, %), whether RigLab fan control is on, "
           "the fan presets and the temperature sources. Fan ids are used by set_fan_curve and set_fan_speed.",
           obj(), "read", handler=lambda c, a: facts.fans(c), status_line="Checking your fans…", ui_method="fans_state"))
    R(Tool("get_profiles", "See the presets", "RigLab's presets (Gaming, Balanced, Quiet, Power Saver...) with what each does, "
           "and which one is active now. Used by apply_profile.",
           obj(), "read", handler=lambda c, a: facts.presets(c), status_line="Checking your presets…", ui_method="preset_state"))
    R(Tool("get_current_overclock_state", "See overclock settings", "Graphics card tuning: card, whether it's at stock, current "
           "settings with the card's own min/max, and the CPU overclock guide progress and Windows boost settings.",
           obj(), "read", handler=lambda c, a: facts.overclock(c), status_line="Checking overclock settings…", ui_method="gpu_tune_state"))
    R(Tool("get_restore_points", "Check safety backups", "Whether Windows restore points are on and when the newest one was "
           "made (a restore point from the last 24 hours counts as a safety backup).",
           obj(), "read", handler=lambda c, a: facts.restore_points(c), status_line="Checking your safety backups…"))
    R(Tool("get_power_plan", "Check the power plan", "The active Windows power plan and the other plans on this PC, plus "
           "whether it's a laptop (Power saver is normal on battery, not on a desktop).",
           obj(), "read", handler=_power, status_line="Checking your power plan…"))
    R(Tool("get_change_history", "See what RigLab changed", "The latest changes RigLab made (what, when, risk, who, whether it "
           "can be undone). Use after a problem started 'recently' to see if a change caused it.",
           obj({"count": num(1, 30, integer=True)}), "read", handler=lambda c, a: facts.changes(c, int(a.get("count", 15))),
           status_line="Checking recent changes…", ui_method="changes_list"))
    R(Tool("get_windows_tweaks", "See Windows game settings", "On/off state of RigLab's Windows tweaks (Game Mode, background "
           "recording, GPU scheduling, mouse acceleration, notifications, transparency, network throttling).",
           obj(), "read", handler=lambda c, a: {"tweaks": facts.tweaks(c)["tweaks"]}, status_line="Checking Windows settings…"))
    R(Tool("get_benchmark_history", "See benchmark results", "Past RigLab benchmark results (score per test, date) to compare "
           "before and after a change.",
           obj(), "read", handler=lambda c, a: (c.bench_history() or [])[-10:], status_line="Looking at past benchmarks…",
           ui_method="bench_history"))
    R(Tool("get_windows_update_status", "Check Windows Update", "How many days since Windows last installed an update.",
           obj(), "read", handler=lambda c, a: facts.windows_update(c), status_line="Checking Windows Update…"))
    R(Tool("get_game_session", "See the game check results", "Results of the last game check (Game Doctor): what was watched, "
           "throttling, peak temperatures and clocks, busiest part, background apps, power plan. Call after run_game_check.",
           obj(), "read", handler=lambda c, a: c.game_session_status(), status_line="Reading the game check…"))

    # ---------------- action tools (a card + a click, always)
    R(Tool("create_restore_point", "Make a safety backup", "Makes a Windows restore point (a safety backup of Windows settings). "
           "Suggest before risky changes if get_restore_points shows none in the last 24 hours.",
           obj(), "action", "none", handler=lambda c, a: _ok(c.restore_point()), ui_method="restore_point", tags=("safe_action",),
           hardware=_windows, hardware_note="Windows"))
    R(Tool("reset_to_stock", "Put everything back to normal", "Puts the graphics card back to its normal settings and hands every "
           "fan back to the motherboard (optionally turns RGB off). Always free and works offline. Use when something RigLab "
           "changed might be causing trouble.",
           obj({"lights_off": {"type": "boolean"}}), "action", "none", handler=_reset_stock, ui_method="gpu_tune_reset", tags=("safe_action",)))
    R(Tool("apply_fan_preset", "Change how fast your fans spin", "Puts one fan preset on every fan RigLab controls: Silent, "
           "Balanced, Performance or Full speed (follows the processor temperature). Good first fix for hot or loud.",
           obj({"preset": enum(FAN_PRESETS)}, ("preset",)), "action", "low", handler=lambda c, a: _ok(c.fans_preset(a["preset"])),
           reversible=True, undo="Change history → Undo, or pick another preset.", ui_method="fans_preset",
           ui_hard={"name": enum(FAN_PRESETS)}, hardware=_has_fans, hardware_note="fans RigLab can control"))
    R(Tool("set_fan_curve", "Set a custom fan curve", "A custom curve for one fan: 2-8 points of [temperature °C, fan %]. RigLab "
           f"refuses curves that are too slow when hot (at least {FAN_FLOOR[0][1]}% at {FAN_FLOOR[0][0]}°C, {FAN_FLOOR[1][1]}% at "
           f"{FAN_FLOOR[1][0]}°C, 100% at {FAN_FLOOR[2][0]}°C). Prefer apply_fan_preset unless the person wants something specific.",
           obj({"fan_id": {"type": "string", "maxLength": 200}, "temperature_source_id": {"type": "string", "maxLength": 200},
                "points": {"type": "array", "minItems": 2, "maxItems": 8,
                           "items": {"type": "array", "minItems": 2, "maxItems": 2, "items": num(0, 100)}}}, ("fan_id", "points")),
           "action", "low", handler=_fan_curve, reversible=True, undo="Change history → Undo.", ui_method="fans_set_curve",
           hardware=_has_fans, hardware_note="fans RigLab can control"))
    R(Tool("set_fan_speed", "Hold a fan at one speed", "Holds one fan at a fixed % (30-100) instead of following temperature. "
           "Mostly for testing a noisy fan. Remember it won't speed up when hot.",
           obj({"fan_id": {"type": "string", "maxLength": 200}, "percent": num(30, 100)}, ("fan_id", "percent")), "action", "medium",
           handler=lambda c, a: _ok(c.fans_manual(a["fan_id"], a["percent"])), needs_restore_point=True, reversible=True,
           undo="Hand the fan back to the motherboard, or Change history → Undo.", ui_method="fans_manual",
           ui_hard={"pct": num(20, 100)}, hardware=_has_fans, hardware_note="fans RigLab can control"))
    R(Tool("hand_fans_back", "Let the motherboard control the fans", "Stops RigLab controlling the fans and hands them back to "
           "the motherboard's own settings. Safe.",
           obj(), "action", "none", handler=lambda c, a: (c.fans_enable(False), {"ok": True})[1], ui_method="fans_enable",
           tags=("safe_action",), hardware=_has_fans, hardware_note="fans RigLab can control"))
    R(Tool("apply_profile", "Use a preset", "Applies one of RigLab's presets (power plan, Windows game settings and fans together, "
           "one Undo puts it all back). Get the ids from get_profiles.",
           obj({"preset": {"type": "string", "maxLength": 40}}, ("preset",)), "action", "medium",
           handler=lambda c, a: _ok(c.preset_apply(a["preset"])), needs_restore_point=True, reversible=True,
           undo="Change history → Undo puts every part of the preset back.", ui_method="preset_apply"))
    R(Tool("set_lighting", "Change your lights", "Sets the lighting on every RGB device: effect (Static Colour for a solid colour, "
           "or one from get_lighting_devices, e.g. Aurora, Fire, Rainbow Wave), colour(s) like #ff8800, brightness 0-1, speed 0.1-3. "
           "For 'make it look like a sunset' pick an effect and colours yourself. Animated effects need Pro; solid colours are free. "
           "Flashing effects (Lightning Storm, Glitch) can't be set here.",
           obj({"effect": {"type": "string", "maxLength": 40}, "color": COLOR, "color2": COLOR, "brightness": num(0, 1),
                "speed": num(0.1, 3)}), "action", "low", handler=_lighting, reversible=True,
           undo="Change history → Undo puts the last lighting back.", ui_method="light_set",
           hardware=_has_lights, hardware_note="RGB devices RigLab can control"))
    R(Tool("set_device_lighting", "Change one device's lights", "Turns one RGB device's lights on or off, or sets its own "
           "brightness (0-1). Device keys come from get_lighting_devices.",
           obj({"device": {"type": "string", "maxLength": 200}, "enabled": {"type": "boolean"}, "brightness": num(0, 1)}, ("device",)),
           "action", "low", handler=_device_lighting, reversible=True, undo="Change history → Undo.", ui_method="light_device",
           hardware=_has_lights, hardware_note="RGB devices RigLab can control"))
    R(Tool("lights_off", "Turn the RGB lights off", "Turns every RGB light off. Safe and always free.",
           obj(), "action", "none", handler=lambda c, a: _ok(c.rgb_off()), ui_method="rgb_off", tags=("safe_action",),
           hardware=_has_lights, hardware_note="RGB devices RigLab can control"))
    R(Tool("set_power_plan", "Change the power plan", "Switches the Windows power plan by name (from get_power_plan), e.g. "
           "Balanced or High performance. Power saver on a desktop slows it down for no reason.",
           obj({"plan": {"type": "string", "maxLength": 80}}, ("plan",)), "action", "low", handler=_power_plan, reversible=True,
           undo="Change history → Undo.", tier="pro", feature="tweaks", ui_method="set_power_plan", hardware=_windows, hardware_note="Windows"))
    R(Tool("set_startup_program", "Stop an app opening with Windows", "Turns one startup app off (or back on) by its index from "
           "get_startup_programs. Never turn off security software, drivers' helpers or anything the person needs.",
           obj({"index": num(0, 500, integer=True), "enable": {"type": "boolean"}}, ("index",)), "action", "low",
           handler=_startup_set, reversible=True, undo="Change history → Undo, or turn it back on.", tier="pro", feature="tweaks",
           ui_method="startup_set", hardware=_windows, hardware_note="Windows"))
    R(Tool("set_windows_tweak", "Change a Windows game setting", "Turns one of RigLab's Windows tweaks on or off: "
           + ", ".join(TWEAK_IDS) + ".",
           obj({"tweak": enum(TWEAK_IDS), "on": {"type": "boolean"}}, ("tweak", "on")), "action", "low",
           handler=lambda c, a: _ok(c.tweak_set(a["tweak"], a["on"], "assistant")), reversible=True, undo="Change history → Undo.",
           tier="pro", feature="tweaks", ui_method="tweak_set", ui_hard={"tid": enum(TWEAK_IDS)}, hardware=_windows, hardware_note="Windows"))
    R(Tool("make_games_smoother", "Set Windows up for games", "Turns Game Mode on and background game recording off (only what "
           "isn't set yet).",
           obj(), "action", "low", handler=lambda c, a: _ok(c.tweaks_recommended()), reversible=True, undo="Change history → Undo.",
           tier="pro", feature="tweaks", ui_method="tweaks_recommended", hardware=_windows, hardware_note="Windows"))
    R(Tool("add_ultimate_power_plan", "Add the Ultimate Performance plan", "Adds Windows' hidden Ultimate Performance power plan "
           "(desktops only; uses more power).",
           obj(), "action", "low", handler=lambda c, a: _ok(c.add_ultimate()), tier="pro", feature="tweaks", ui_method="add_ultimate",
           hardware=_windows, hardware_note="Windows"))
    R(Tool("apply_overclock", "Tune the graphics card", "Small, documented-safe graphics card tuning: core clock offset "
           f"{GPU_AI['core_offset_mhz']} MHz, memory offset {GPU_AI['memory_offset_mhz']} MHz, power limit "
           f"{GPU_AI['power_limit_percent']}% of stock, fan {GPU_AI['fan_percent']}%. Never voltage. Lowering power is a good "
           "fix for heat/noise. RigLab reverts it if the card overheats. Only suggest in Advanced view.",
           obj({"core_offset_mhz": num(*GPU_AI["core_offset_mhz"], integer=True), "memory_offset_mhz": num(*GPU_AI["memory_offset_mhz"], integer=True),
                "power_limit_percent": num(*GPU_AI["power_limit_percent"], integer=True), "fan_percent": num(*GPU_AI["fan_percent"], integer=True)}),
           "action", "high", handler=_gpu_oc, needs_restore_point=True, reversible=True, undo="Reset to stock puts the card back.",
           undo_handler=_gpu_oc_undo, tier="pro", feature="gpu_tune", ui_method="gpu_tune_apply", simple_view=False,
           ui_hard={"values": {"type": "object", "properties": {"core_offset": num(-1000, 1000), "mem_offset": num(-3000, 3000),
                                                                 "fan_speed": num(20, 100), "power": num(-100, 1000)}}},
           hardware=_has_gpu_tuning, hardware_note="an NVIDIA or AMD graphics card RigLab can tune"))
    R(Tool("set_gpu_power_limit", "Change the graphics card's power limit", "Sets the NVIDIA card's power limit in watts within "
           "the card's own range. Prefer apply_overclock(power_limit_percent).",
           obj({"watts": num(30, 700)}, ("watts",)), "action", "medium", handler=lambda c, a: _ok(c.set_gpu_power(a["watts"])),
           needs_restore_point=True, reversible=True, undo="Change history → Undo.", tier="pro", feature="gpu_tune",
           ui_method="set_gpu_power", ui_hard={"watts": num(30, 700)}, simple_view=False,
           hardware=_has_gpu_tuning, hardware_note="an NVIDIA graphics card"))
    R(Tool("set_cpu_boost", "Change how hard the processor boosts", "Windows' processor boost mode and maximum processor state "
           "(50-100%). Lowering it cools a hot laptop. Advanced view only.",
           obj({"boost_mode": num(0, 4, integer=True), "max_state": num(50, 100, integer=True)}), "action", "medium",
           handler=lambda c, a: _ok(c.oc_windows_set(a.get("boost_mode"), a.get("max_state"))), needs_restore_point=True,
           reversible=True, undo="Change history → Undo.", ui_method="oc_windows_set", simple_view=False,
           ui_hard={"max_state": num(5, 100, integer=True), "boost_mode": num(0, 6, integer=True)}, hardware=_windows, hardware_note="Windows"))
    R(Tool("run_stress_test", "Run a stress test", "Works the processor/memory/graphics card hard for 1-30 minutes to check "
           "stability and cooling. Stops by itself at the safety temperature (80-95°C). Free plan: up to 10 minutes.",
           obj({"what": enum(("cpu", "ram", "gpu", "all")), "minutes": num(1, 30, integer=True), "stop_at_temp": num(80, 95)}),
           "action", "low", handler=_stress, ui_method="stress_start", long_running=True,
           ui_hard={"o": {"type": "object", "properties": {"duration": num(10, 86400), "safety": num(60, 100), "ram": num(0, 90)}}}))
    R(Tool("stop_stress_test", "Stop the stress test", "Stops a running stress test, benchmark load or validation run.",
           obj(), "action", "none", handler=lambda c, a: _ok(c.stress_stop()), ui_method="stress_stop", tags=("safe_action",)))
    R(Tool("run_quick_benchmark", "Run a quick speed test", "Measures processor, memory and (optionally) drive speed in about a "
           "minute. Use before/after a change to show the difference.",
           obj({"cpu": {"type": "boolean"}, "memory": {"type": "boolean"}, "disk": {"type": "boolean"}}), "action", "low",
           handler=_bench, ui_method="bench_start", long_running=True))
    R(Tool("run_health_check", "Check my PC", "Runs RigLab's Health Check (quick: about a minute; full: also scans Windows files). "
           "Free and offline.",
           obj({"kind": enum(("quick", "full"))}), "action", "none", handler=lambda c, a: _ok(c.health_start(a.get("kind", "quick"))),
           ui_method="health_start", tags=("safe_action",), long_running=True))
    R(Tool("run_health_fix", "Run a Health Check repair", "Runs one of the Health Check's repairs: sfc_repair (repair Windows "
           "files), dism_repair, memtest (test memory on next restart), or opens Windows Update / driver updates / Device Manager "
           "/ Windows Security.",
           obj({"fix": enum(FIX_IDS)}, ("fix",)), "action", "medium", handler=_health_fix, needs_restore_point=True,
           ui_method="health_fix", ui_hard={"fix_id": enum(FIX_IDS)}, hardware=_windows, hardware_note="Windows"))
    R(Tool("undo_change", "Undo a change", "Undoes one change from get_change_history by its id.",
           obj({"change_id": num(0, 10**9, integer=True)}, ("change_id",)), "action", "low",
           handler=lambda c, a: _ok(c.change_undo(a["change_id"])), ui_method="change_undo"))
    R(Tool("clean_temp_files", "Clear temporary files", "Deletes Windows' temporary files to free space (can't be undone, but "
           "nothing personal is removed).",
           obj(), "action", "low", handler=lambda c, a: {"ok": True, **c.junk(True)}, ui_method="junk", hardware=_windows, hardware_note="Windows"))
    R(Tool("clean_windows_update_files", "Clear old Windows Update files", "Removes leftover Windows Update download files to free "
           "space.",
           obj(), "action", "low", handler=lambda c, a: _ok(c.storage_clean_updates()), ui_method="storage_clean_updates",
           hardware=_windows, hardware_note="Windows"))
    R(Tool("open_windows_setting", "Open a Windows settings page", "Opens a Windows settings page for the person: "
           + ", ".join(SETTINGS_PAGES) + ". Use to take them straight to Windows Update, Display, etc.",
           obj({"page": enum(SETTINGS_PAGES)}, ("page",)), "action", "none", handler=_open_setting, tags=("safe_action",),
           hardware=_windows, hardware_note="Windows"))
    R(Tool("enable_restore_points", "Turn on restore points", "Turns on Windows restore points for the Windows drive so safety "
           "backups can be made.",
           obj(), "action", "low", handler=lambda c, a: _ok(c.restore_enable()), ui_method="restore_enable", hardware=_windows, hardware_note="Windows"))
    R(Tool("rescan_lighting", "Look for RGB devices again", "Restarts RigLab's lighting service and looks for RGB devices again "
           "(fixes 'my keyboard isn't showing up').",
           obj(), "action", "none", handler=lambda c, a: _ok(c.light_rescan()), ui_method="light_rescan", tags=("safe_action",)))
    R(Tool("install_sensor_driver", "Install the sensor driver", "Installs PawnIO, the signed driver RigLab needs to read processor "
           "and motherboard temperatures. Some anti-cheat systems (e.g. FaceIT) may flag it - tell the person.",
           obj(), "action", "medium", handler=lambda c, a: _ok(c.pawnio_install()), needs_restore_point=True, reversible=True,
           undo="Settings → RigLab setup → Remove the sensor driver.", ui_method="pawnio_install", hardware=_windows, hardware_note="Windows"))
    R(Tool("set_start_with_windows", "Start RigLab with Windows", "Turns starting RigLab with Windows on or off (needed for the "
           "after-boot lighting fix and background alerts).",
           obj({"on": {"type": "boolean"}}, ("on",)), "action", "low", handler=lambda c, a: _ok(c.autostart_set(a["on"], "assistant")),
           reversible=True, undo="Flip it back in Settings.", ui_method="autostart_set"))
    R(Tool("set_weekly_check", "Weekly Health Check", "Turns RigLab's quiet weekly Health Check on or off.",
           obj({"on": {"type": "boolean"}}, ("on",)), "action", "low", handler=lambda c, a: _ok(c.weekly_set(a["on"], "assistant")),
           reversible=True, undo="Flip it back in Settings.", ui_method="weekly_set"))
    R(Tool("set_overlay", "Turn the in-game overlay on or off", "Shows or hides RigLab's in-game overlay (temperatures and FPS "
           "on top of games). Pro.",
           obj({"enabled": {"type": "boolean"}}, ("enabled",)), "action", "low", handler=lambda c, a: (c.overlay_set({"enabled": a["enabled"]}), {"ok": True})[1],
           reversible=True, undo="Turn it off again, or Change history → Undo.", tier="pro", feature="overlay", ui_method="overlay_set"))
    R(Tool("run_speed_test", "Test the internet speed", "Measures download, upload and ping (about 20 seconds, uses some data).",
           obj(), "action", "none", handler=lambda c, a: _ok(c.netspeed_start()), ui_method="netspeed_start", tags=("safe_action",),
           long_running=True))
    R(Tool("run_game_check", "Watch while you play (Game Doctor)", "With permission, watches temperatures, clocks, usage, throttling "
           "and background apps for 1-10 minutes while the person plays, to find what causes stutter. Changes nothing. "
           "Then call get_game_session.",
           obj({"minutes": num(1, 10, integer=True), "game": {"type": "string", "maxLength": 60}}), "action", "none",
           handler=_game_session, tags=("safe_action",), long_running=True))
    R(Tool("make_pc_report", "Make a PC report to share", "Saves a clean report (parts, health, recent problems, what RigLab "
           "changed) as a web page in Documents\\RigLab reports, with names, serial numbers and addresses removed.",
           obj(), "action", "none", handler=_report, tags=("safe_action",), ui_method="export_report"))
    return r


REGISTRY = build()
