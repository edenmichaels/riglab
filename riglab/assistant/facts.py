"""Plain facts about this PC, worked out from what RigLab already reads (the Api, or the mock backend in tests).

Everything the assistant's read tools, the PC snapshot and the offline Health Check rules need comes through
here, so they always agree. Each function takes ctx (riglab.api.Api or riglab.mock.MockApi) and never raises:
a missing reading is None, never a guess.
"""
from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timezone

log = logging.getLogger(__name__)


def _safe(fn, default=None):
    try:
        v = fn()
        return default if v is None else v
    except Exception:  # noqa: BLE001 - one missing reading must never break the rest
        log.debug("fact failed", exc_info=True)
        return default


def _num(s, pat=r"(\d+(?:\.\d+)?)"):
    m = re.search(pat, str(s or ""))
    return float(m.group(1)) if m else None


def _gb(text):
    """'31.9 GB' / '512 MB' / '2 TB' -> GB (float)."""
    m = re.search(r"([\d.]+)\s*([KMGT])B", str(text or ""), re.I)
    if not m:
        return None
    return round(float(m.group(1)) * {"K": 1e-6, "M": 1e-3, "G": 1, "T": 1024}[m.group(2).upper()], 1)


def sections(ctx) -> dict:
    inv = _safe(lambda: ctx.inventory(), {}) or {}
    return inv.get("sections") or {}


def _first(sec, name) -> dict:
    rows = sec.get(name) or []
    return rows[0] if rows and isinstance(rows[0], dict) else {}


# ------------------------------------------------------------------ hardware
def overview(ctx) -> dict:
    s = sections(ctx)
    cpu, os_ = _first(s, "Processor"), _first(s, "System")
    board = [r for r in s.get("Motherboard", []) if isinstance(r, dict)]
    mb = next((r for r in board if "Model" in r), {})
    bios = next((r for r in board if "BIOS" in r), {})
    gpus = [g for g in s.get("Graphics", []) if isinstance(g, dict)]
    drives = [d for d in s.get("Storage", []) if isinstance(d, dict) and "Drive" in d]
    return {
        "cpu": cpu.get("Model"), "cores_threads": cpu.get("Cores / Threads"),
        "motherboard": " ".join(x for x in (mb.get("Manufacturer"), mb.get("Model")) if x) or None,
        "bios": bios.get("BIOS"), "bios_date": bios.get("BIOS date"),
        "ram": ram(ctx),
        "gpus": [{"name": g.get("Model"), "driver": driver_info_one(g)} for g in gpus],
        "storage": [{"name": d.get("Drive"), "type": d.get("Type"), "size": d.get("Size"), "health": d.get("Health")} for d in drives],
        "windows": os_.get("OS"), "windows_build": os_.get("Build"), "uptime": os_.get("Uptime"),
        "laptop": _safe(lambda: bool((ctx.rig_hardware() or {}).get("laptop")), False),
    }


def ram(ctx) -> dict:
    mem = sections(ctx).get("Memory") or []
    summ = mem[0] if mem and isinstance(mem[0], dict) else {}
    sticks = [m for m in mem[1:] if isinstance(m, dict)]
    rated, running = _num(summ.get("Rated speed")), _num(summ.get("Running speed"))
    slots = [str(m.get("Slot") or "") for m in sticks]
    # channels: DIMM labels like "DIMM_A1"/"DIMM_B1" or "ChannelA-DIMM0"/"ChannelB-DIMM0"; one stick = single channel
    chans = {c.upper() for x in slots for c in re.findall(r"(?:CHANNEL\s*|DIMM_?|CH)([A-D])", x.upper())}
    n = len(sticks) or _num(summ.get("Sticks"))
    channels = 1 if n == 1 else (len(chans) if chans else (2 if n and n >= 2 else None))
    return {"total_gb": _gb(summ.get("Total")), "sticks": int(n) if n else None, "type": summ.get("Type"),
            "rated_mts": rated, "running_mts": running,
            "xmp_off": bool(rated and running and running < rated * 0.8), "channels": channels}


def driver_info_one(g: dict) -> dict:
    d = str(g.get("Driver") or "")
    m = re.search(r"\((\d{4}-\d\d-\d\d|\d{8})", d)
    date = None
    if m:
        t = m.group(1)
        date = t if "-" in t else f"{t[:4]}-{t[4:6]}-{t[6:]}"
    age = None
    if date:
        try:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(date).replace(tzinfo=timezone.utc)).days
        except ValueError:
            age = None
    return {"version": d.split(" (")[0] or None, "date": date, "age_days": age}


def drivers(ctx) -> list[dict]:
    return [{"device": g.get("Model"), **driver_info_one(g)} for g in sections(ctx).get("Graphics", []) if isinstance(g, dict)]


# ------------------------------------------------------------------ live readings
def live(ctx) -> dict:
    snap = _safe(lambda: ctx.snapshot(), {}) or {}
    s = snap.get("summary") or {}
    sensors = snap.get("sensors") or []
    fans = [{"name": f"{x.get('hw')} {x.get('name')}".strip(), "rpm": x.get("value")}
            for x in sensors if x.get("kind") == "Fan" and x.get("value") is not None and not str(x.get("type") or "").startswith("Gpu")]
    gpu_clock = next((x.get("value") for x in sensors if x.get("kind") == "Clock" and str(x.get("type") or "").startswith("Gpu")
                      and "core" in str(x.get("name") or "").lower()), None)
    gpu_fan = next((x.get("value") for x in sensors if x.get("kind") == "Fan" and str(x.get("type") or "").startswith("Gpu")), None)
    return {"cpu_temp": s.get("cpu_temp"), "cpu_load": s.get("cpu_load"), "cpu_clock_mhz": s.get("cpu_clock"),
            "cpu_power_w": s.get("cpu_power"), "gpu_temp": s.get("gpu_temp"), "gpu_load": s.get("gpu_load"),
            "gpu_power_w": s.get("gpu_power"), "gpu_clock_mhz": gpu_clock, "gpu_fan_rpm": gpu_fan,
            "ram_load": s.get("ram_load"), "fans": fans}


def disks(ctx) -> dict:
    st = _safe(lambda: ctx.pc_status(), {}) or {}
    inv = _safe(lambda: ctx.inventory(), {}) or {}
    health = []
    for d in inv.get("drives") or []:
        health.append({"name": d.get("Name"), "verdict": d.get("Verdict"), "notes": d.get("Notes"), "temp_c": d.get("Temp"),
                       "wear_pct": d.get("Wear"), "read_errors": d.get("ReadErrors"), "write_errors": d.get("WriteErrors"),
                       "media": d.get("Media")})
    vols = []
    for v in sections(ctx).get("Storage", []):
        if isinstance(v, dict) and "Volume" in v:
            pct = _num(v.get("Used"), r"\((\d+(?:\.\d+)?)%\)")
            vols.append({"volume": v.get("Volume"), "used_pct": pct, "used": v.get("Used")})
    return {"windows_drive_free_pct": st.get("disk_free_pct"),
            "windows_drive_free_gb": round(st["disk_free"] / 1e9, 1) if st.get("disk_free") else None,
            "volumes": vols, "drives": health}


def crashes(ctx, days: int = 30) -> dict:
    c = _safe(lambda: ctx.crashes_scan(int(days)), {}) or {}
    inc = [i for i in c.get("incidents") or [] if isinstance(i, dict)]
    now = time.time()
    items = []
    for i in inc[:15]:
        b = i.get("bugcheck") or {}
        items.append({"type": i.get("type"), "title": i.get("title"), "days_ago": round((now - float(i.get("time") or now)) / 86400, 1),
                      "bugcheck": b.get("name") if isinstance(b, dict) else None,
                      "code": (hex(b["code"]) if isinstance(b, dict) and isinstance(b.get("code"), int) else None),
                      "what": i.get("summary"), "likely_cause": i.get("cause"), "whea_cores": i.get("whea_cores")})
    count = lambda t: sum(1 for i in inc if i.get("type") == t)  # noqa: E731
    return {"days": days, "blue_screens": count("bsod"), "sudden_restarts": count("reset"), "hardware_errors_whea": count("whea"),
            "graphics_driver_resets": count("gpu"), "app_crashes": count("app"), "stability_index": c.get("stability"), "recent": items}


def fans(ctx) -> dict:
    st = _safe(lambda: ctx.fans_state(), {}) or {}
    ctl = [{"id": c.get("id"), "name": c.get("name"), "rpm": c.get("rpm"), "percent": c.get("value"), "pump": c.get("pump"),
            "has_curve": bool(c.get("curve"))} for c in st.get("controls") or []]
    return {"riglab_fan_control_on": st.get("enabled"), "controllable": ctl, "presets": list((st.get("presets") or {}).keys()),
            "temperature_sources": [t.get("name") for t in (st.get("temps") or [])[:6]]}


def lighting(ctx) -> dict:
    st = _safe(lambda: ctx.light_state(), {}) or {}
    return {"status": st.get("status"), "effect": (st.get("state") or {}).get("effect"), "state": st.get("state"),
            "devices": [{"key": d.get("key"), "name": d.get("name") or d.get("key"), "type": d.get("type"),
                         "leds": sum(int(z.get("leds") or 0) for z in d.get("zones") or [])} for d in st.get("devices") or []],
            "effects": _effects_by_category(st.get("effects") or []), "message": st.get("msg") or st.get("error")}


def _effects_by_category(names) -> dict | list:
    """All 70 effects grouped the way the Effects Hub shows them (with 'flashing' marked), so the AI can pick well."""
    try:
        from ..core import fxcat
    except Exception:  # noqa: BLE001
        return list(names)
    out: dict = {}
    for n in names:
        e = fxcat.BY_NAME.get(n)
        cat = e["category"] if e else "Other"
        out.setdefault(cat, []).append(n + (" (flashing)" if e and e["flashing"] else ""))
    return out


def tweaks(ctx) -> dict:
    st = _safe(lambda: ctx.tweaks_state(), {}) or {}
    plans = st.get("plans") or []
    active = next((p for p in plans if p.get("active")), None)
    startup = [{"index": s.get("i"), "name": s.get("name"), "on": s.get("on"), "impact": s.get("impact")} for s in st.get("startup") or []]
    return {"power_plan": active.get("name") if active else None, "power_plan_guid": active.get("guid") if active else None,
            "plans": [{"name": p.get("name"), "guid": p.get("guid"), "active": p.get("active")} for p in plans],
            "startup": startup, "startup_heavy_on": sum(1 for s in startup if s["on"] and s["impact"] == "High"),
            "tweaks": [{"id": t.get("id"), "name": t.get("name"), "on": t.get("on")} for t in st.get("tweaks") or []],
            "gpu_power": st.get("gpu"), "admin": st.get("admin")}


def processes(ctx) -> list[dict]:
    return _safe(lambda: ctx.top_processes(), []) or []


def restore_points(ctx) -> dict:
    return _safe(lambda: ctx.restore_points(), {}) or {}


def windows_update(ctx) -> dict:
    return _safe(lambda: ctx.windows_update_info(), {}) or {}


def overclock(ctx) -> dict:
    g = _safe(lambda: ctx.gpu_tune_state(), {}) or {}
    caps = {k: {kk: v.get(kk) for kk in ("value", "min", "max", "default", "unit", "label")}
            for k, v in (g.get("caps") or {}).items() if isinstance(v, dict) and k != "voltage"}
    o = _safe(lambda: ctx.oc_state(), {}) or {}
    return {"gpu": (g.get("gpu") or {}).get("name"), "gpu_backend": g.get("backend"), "gpu_at_stock": g.get("at_factory"),
            "gpu_settings": caps, "gpu_pending": (g.get("pending") or {}).get("state"),
            "cpu_guide_progress": o.get("progress"), "cpu_boost": o.get("windows")}


def health(ctx) -> dict:
    h = _safe(lambda: ctx.health_last(), {}) or {}
    last = h.get("last") or {}
    items = [{"title": i.get("title"), "state": i.get("state"), "say": i.get("say")} for i in last.get("items") or [] if isinstance(i, dict)]
    return {"score": last.get("score"), "when": last.get("time"), "items": items}


def presets(ctx) -> dict:
    p = _safe(lambda: ctx.preset_state(), {}) or {}
    return {"active": p.get("active"), "presets": [{"id": c.get("id"), "name": c.get("name"), "what": c.get("desc")} for c in p.get("cards") or []]}


def changes(ctx, n: int = 15) -> list[dict]:
    lst = _safe(lambda: ctx.changes_list(), []) or []
    out = []
    for e in lst[:n] if isinstance(lst, list) else []:
        out.append({"id": e.get("id"), "what": e.get("title"), "when": e.get("time"), "risk": e.get("risk"),
                    "can_undo": bool(e.get("undoable")), "by": e.get("source")})
    return out


def all_facts(ctx) -> dict:
    """Everything the offline Health Check rules can look at (cheap parts only, plus cached slow ones)."""
    return {"hw": overview(ctx), "live": live(ctx), "disk": disks(ctx), "crash": crashes(ctx, 30), "fans": fans(ctx),
            "tweaks": tweaks(ctx), "procs": processes(ctx), "restore": restore_points(ctx), "update": windows_update(ctx),
            "history": _safe(lambda: ctx.history_summary(), {}) or {}}
