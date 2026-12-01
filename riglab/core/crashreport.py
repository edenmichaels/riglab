"""Crash reports and diagnostic info. Sending crash reports is OFF by default and only happens if the user turns
it on. Every report is scrubbed: the Windows user name, the PC name and email addresses are replaced, and no
files, serial numbers or settings are included."""
from __future__ import annotations

import json
import os
import platform
import re
import sys
import threading
import time
import traceback
from pathlib import Path

from .config import APP_VERSION, app_dir

MAX_KEEP = 20


def scrub(text: str) -> str:
    out = str(text)
    for name in {os.environ.get("USERNAME"), os.environ.get("USER"), os.environ.get("COMPUTERNAME"), platform.node()}:
        if name and len(name) > 1:
            out = re.sub(re.escape(name), "<user>" if name != os.environ.get("COMPUTERNAME") else "<pc>", out, flags=re.I)
    out = re.sub(r"([A-Za-z]:\\Users\\)[^\\\s\"']+", r"\1<user>", out)
    out = re.sub(r"(/home/|/Users/)[^/\s\"']+", r"\1<user>", out)
    out = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<email>", out)
    return out


def folder() -> Path:
    d = app_dir() / "crash-reports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def build(exc_type, exc, tb, where: str = "") -> dict:
    return {"app": APP_VERSION, "time": int(time.time()), "os": scrub(platform.platform()), "python": sys.version.split()[0],
            "frozen": bool(getattr(sys, "frozen", False)), "where": where, "error": exc_type.__name__ if exc_type else "",
            "trace": scrub("".join(traceback.format_exception(exc_type, exc, tb))[-6000:])}


def save(report: dict) -> Path:
    p = folder() / f"crash-{report['time']}.json"
    p.write_text(json.dumps(report, indent=1), encoding="utf-8")
    old = sorted(folder().glob("crash-*.json"))[:-MAX_KEEP]
    for o in old:
        try:
            o.unlink()
        except OSError:
            pass
    return p


def install(enabled_fn, send_fn=None):
    """Keep a scrubbed local copy of every crash; send it only when enabled_fn() says the user opted in."""
    def handle(t, e, tb, where):
        try:
            r = build(t, e, tb, where)
            save(r)
            if send_fn and enabled_fn():
                threading.Thread(target=lambda: _try(send_fn, r), daemon=True).start()
        except Exception:  # noqa: BLE001 - never crash while reporting a crash
            pass
    old = sys.excepthook
    sys.excepthook = lambda t, e, tb: (handle(t, e, tb, "main"), old(t, e, tb))
    threading.excepthook = lambda a: handle(a.exc_type, a.exc_value, a.exc_traceback, f"thread {a.thread.name if a.thread else ''}")


def _try(fn, *a):
    try:
        fn(*a)
    except Exception:  # noqa: BLE001
        pass


def diagnostic_text(info: dict) -> str:
    """'Copy diagnostic info': what support needs, nothing personal."""
    lines = [f"RigLab {APP_VERSION}", f"Windows: {platform.platform()}", f"Admin: {info.get('admin')}", ""]
    for k, v in (info.get("status") or {}).items():
        lines.append(f"{k}: {v}")
    for k in ("cpu", "gpu", "board", "ram"):
        if info.get(k):
            lines.append(f"{k.upper()}: {info[k]}")
    lines += [str(x) for x in (info.get("extra") or [])]
    crashes = sorted(folder().glob("crash-*.json"))[-3:]
    if crashes:
        lines += ["", "Recent RigLab errors:"]
        for c in crashes:
            try:
                d = json.loads(c.read_text(encoding="utf-8"))
                lines.append(f"  {time.strftime('%Y-%m-%d %H:%M', time.localtime(d['time']))} {d.get('error')} ({d.get('where')})")
            except (OSError, ValueError, KeyError):
                pass
    return scrub("\n".join(lines))
