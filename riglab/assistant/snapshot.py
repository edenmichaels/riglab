"""The compact "PC snapshot" the assistant starts every chat with, and the redaction everything passes through.

What can be sent: hardware model names, readings, error codes, findings. What never is: user names, the PC's
name, serial numbers, IP/MAC addresses, e-mail addresses, licence keys, and file paths that contain a name.
redact() runs on EVERYTHING that leaves the PC (snapshot, tool results, the person's own messages are left as
typed apart from these patterns), and "See what's sent" shows the exact redacted text.
"""
from __future__ import annotations

import getpass
import json
import os
import platform
import re
import socket

from . import facts

_IP4 = re.compile(r"\b(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}\b")
_IP6 = re.compile(r"\b(?:[0-9a-f]{1,4}:){3,7}[0-9a-f]{1,4}\b", re.I)
_MAC = re.compile(r"\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b", re.I)
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_LICENCE = re.compile(r"\bRIGL(?:-[A-Z0-9]{4}){3,6}\b", re.I)
_SERIAL = re.compile(r"(?i)\b(serial(?:\s*(?:number|no\.?))?|s/n|uuid|product\s*id|machine[_\s]?id)\b(\"?\s*[:=]\s*\"?)([^\s\",;}]+)")
_UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
_USERPATH = re.compile(r"(?i)([a-z]:\\\\?(?:users|documents and settings)\\\\?)([^\\\"/]+)")
_POSIXHOME = re.compile(r"(/(?:home|Users)/)([^/\s\"]+)")
# Windows power-plan GUIDs are public and useful ("381b4222-..." = Balanced); keep the known ones.
_KEEP_GUIDS = {"381b4222-f694-41f0-9685-ff5bb260df2e", "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c", "a1841308-3541-4fab-bc81-f71556f20b4a",
               "e9a42b02-d5df-448d-aa00-03f14749eb61"}


def _names() -> list[str]:
    out = set()
    for f in (getpass.getuser, socket.gethostname, platform.node, lambda: os.environ.get("USERNAME", ""),
              lambda: os.environ.get("COMPUTERNAME", ""), lambda: os.environ.get("USERDOMAIN", "")):
        try:
            v = (f() or "").strip()
        except Exception:  # noqa: BLE001
            v = ""
        if len(v) >= 3:
            out.add(v)
    return sorted(out, key=len, reverse=True)


def redact(obj, extra_names=()):
    """Return a copy of obj (dict/list/str/number) with personal details replaced by [removed]."""
    names = [n for n in list(extra_names) + _names() if n and len(n) >= 3]
    name_re = re.compile("|".join(re.escape(n) for n in names), re.I) if names else None

    def text(s: str) -> str:
        s = _USERPATH.sub(lambda m: m.group(1) + "[user]", s)
        s = _POSIXHOME.sub(lambda m: m.group(1) + "[user]", s)
        s = _EMAIL.sub("[email removed]", s)
        s = _LICENCE.sub("[licence key removed]", s)
        s = _MAC.sub("[MAC removed]", s)
        s = _SERIAL.sub(lambda m: m.group(1) + m.group(2) + "[removed]", s)
        s = _UUID.sub(lambda m: m.group(0) if m.group(0).lower() in _KEEP_GUIDS else "[id removed]", s)
        s = _IP4.sub(lambda m: m.group(0) if _version_like(s, m) else "[IP removed]", s)
        s = _IP6.sub("[IP removed]", s)
        if name_re:
            s = name_re.sub("[name removed]", s)
        return s

    def walk(o, key=""):
        if isinstance(o, dict):
            out = {}
            for k, v in o.items():
                kl = str(k).lower()
                if kl in ("serial", "serialnumber", "serial_number", "mac", "macaddress", "ip", "hostname", "computer_name",
                          "pc_name", "machine_name", "username", "user", "email", "licence_key", "licence", "license", "path", "exe", "cmd"):
                    out[k] = "[removed]" if v not in (None, "", [], {}) else v
                    continue
                out[k] = walk(v, kl)
            return out
        if isinstance(o, (list, tuple)):
            return [walk(x, key) for x in o]
        if isinstance(o, str):
            return text(o)
        return o
    return walk(obj)


def _version_like(s, m) -> bool:
    """'31.0.15.5222' (a driver version) looks like an IP; keep version numbers that follow 'driver'/'version'/'v'."""
    before = s[max(0, m.start() - 14):m.start()].lower()
    return any(w in before for w in ("driver", "version", "ver ", "v", "build", "firmware", "bios"))


# ------------------------------------------------------------------ the snapshot
def build(ctx, findings: list | None = None, screen: str | None = None) -> dict:
    """A compact summary (a few hundred tokens): parts, the readings that matter, health findings, recent problems.
    The assistant can call tools for more."""
    hw = facts.overview(ctx)
    live = facts.live(ctx)
    crash = facts.crashes(ctx, 30)
    disk = facts.disks(ctx)
    tw = facts.tweaks(ctx)
    hist = {}
    try:
        hist = ctx.history_summary() or {}
    except Exception:  # noqa: BLE001
        pass
    snap = {
        "pc": {"type": "laptop" if hw.get("laptop") else "desktop", "cpu": hw.get("cpu"), "gpus": [g.get("name") for g in hw.get("gpus") or []],
               "ram": hw.get("ram"), "motherboard": hw.get("motherboard"), "bios": hw.get("bios"), "windows": hw.get("windows"),
               "uptime": hw.get("uptime"), "storage": [f"{d.get('name')} {d.get('size')} {d.get('type')}" for d in hw.get("storage") or []]},
        "now": {k: v for k, v in live.items() if k != "fans"},
        "fans_rpm": [f.get("rpm") for f in live.get("fans") or []],
        "last_30_min": {k: v for k, v in hist.items() if isinstance(v, dict)} if hist else {},
        "windows_drive_free_pct": disk.get("windows_drive_free_pct"),
        "drives": [f"{d.get('name')}: {d.get('verdict')}" for d in disk.get("drives") or []],
        "crashes_30d": {k: crash[k] for k in ("blue_screens", "sudden_restarts", "hardware_errors_whea", "graphics_driver_resets", "app_crashes")},
        "power_plan": tw.get("power_plan"),
        "health_findings": [{"id": f["rule"], "severity": f["severity"], "title": f["title"], "say": f["say"]} for f in findings or []],
    }
    if screen:
        snap["screen"] = screen
    return redact(snap)


def as_text(snap: dict) -> str:
    return json.dumps(snap, ensure_ascii=False, separators=(",", ":"))
