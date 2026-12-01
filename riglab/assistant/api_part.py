"""The Api methods behind the tool registry, the offline Health Check rules and RigLab Assistant (3.17).

Mixed into riglab.api.Api so the screens (and pywebview) see them like every other Api method. Everything here
reads; the only things that change anything are the registry's action tools, which run through tool_run() after
the person clicked Do it.
"""
from __future__ import annotations

import html
import json
import logging
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from ..health import engine
from ..tools import catalog
from ..tools.registry import ToolError
from . import facts, snapshot

log = logging.getLogger(__name__)
IS_WIN = sys.platform == "win32"


class AssistantApiPart:
    """Needs self._hub, self._cfg, self._hist (assistant.history.History) and the usual Api methods."""

    # ---------------------------------------------------------------- small readers the tools use
    def is_windows(self):
        return IS_WIN

    def history_summary(self):
        h = getattr(self, "_hist", None)
        return h.summary(30) if h else {}

    def sensor_history(self, minutes=30, every_seconds=60):
        h = getattr(self, "_hist", None)
        if not h:
            return {"summary": {}, "samples": []}
        m = max(1.0, min(30.0, float(minutes)))
        return {"summary": h.summary(m), "samples": h.window(m, max(10.0, float(every_seconds)))[-60:]}

    def top_processes(self, n=12):
        import psutil
        cache = getattr(self, "_procs_cache", None)
        if cache and time.time() - cache[0] < 5:
            return cache[1]
        procs = list(psutil.process_iter(["name", "memory_info"]))
        for p in procs:
            try:
                p.cpu_percent(None)
            except (psutil.Error, OSError):
                pass
        time.sleep(0.5)
        cores = psutil.cpu_count() or 1
        out = []
        for p in procs:
            try:
                name = p.info.get("name") or "?"
                if name.lower() in ("system idle process", "idle"):
                    continue
                out.append({"name": name, "cpu_pct": round(p.cpu_percent(None) / cores, 1),
                            "mem_mb": round((p.info.get("memory_info").rss if p.info.get("memory_info") else 0) / 2**20)})
            except (psutil.Error, OSError):
                continue
        merged = {}
        for o in out:                                     # one line per app (Chrome has dozens of processes)
            m = merged.setdefault(o["name"], {"name": o["name"], "cpu_pct": 0.0, "mem_mb": 0, "processes": 0})
            m["cpu_pct"] = round(m["cpu_pct"] + o["cpu_pct"], 1)
            m["mem_mb"] += o["mem_mb"]
            m["processes"] += 1
        top = sorted(merged.values(), key=lambda x: (x["cpu_pct"], x["mem_mb"]), reverse=True)[:int(n)]
        self._procs_cache = (time.time(), top)
        return top

    def restore_points(self):
        from ..core import explain, tweaks
        st = tweaks.restore_status()
        latest = st.get("latest") or None
        t = explain.parse_wmi_time(latest.get("time")) if latest else None
        days = round((datetime.now(timezone.utc) - t).total_seconds() / 86400, 1) if t else None
        return {"enabled": st.get("enabled"), "switched_off_by_admin": st.get("policy_off"),
                "latest": {"when": explain.fmt_when(t), "what": latest.get("desc")} if t else None, "days_since_last": days}

    def windows_update_info(self):
        c = getattr(self, "_wu_cache", None)
        if c and time.time() - c[0] < 6 * 3600:
            return c[1]
        out = {"days_since_last": None, "last": None}
        if IS_WIN:
            try:
                r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                    "(Get-HotFix | Where-Object InstalledOn | Sort-Object InstalledOn | Select-Object -Last 1)."
                                    "InstalledOn.ToString('yyyy-MM-dd')"], capture_output=True, text=True, timeout=60,
                                   creationflags=0x08000000)
                d = (r.stdout or "").strip()
                if d:
                    t = datetime.fromisoformat(d).replace(tzinfo=timezone.utc)
                    out = {"days_since_last": (datetime.now(timezone.utc) - t).days, "last": d}
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
        self._wu_cache = (time.time(), out)
        return out

    def open_windows_setting(self, page):
        target = catalog.SETTINGS_PAGES.get(page)
        if not target:
            return {"ok": False, "msg": "Unknown settings page"}
        try:
            if IS_WIN:
                if target.endswith(".msc"):
                    subprocess.Popen(["mmc", target], creationflags=0x08000000)
                else:
                    os.startfile(target)                          # noqa: S606 - a fixed, known Windows settings link
        except OSError as e:
            return {"ok": False, "msg": f"Couldn't open it: {e}"}
        return {"ok": True, "msg": "Opened"}

    # ---------------------------------------------------------------- offline Health Check rules
    def health_rules(self, fresh=False):
        """Findings from riglab/health/rules.yaml on the current facts (cached for 20 s)."""
        c = getattr(self, "_rules_cache", None)
        if c and not fresh and time.time() - c[0] < 20:
            return c[1]
        try:
            res = engine.run(facts.all_facts(self))
        except Exception:  # noqa: BLE001 - the Health Check must never break because of one rule
            log.exception("health rules")
            res = []
        self._rules_cache = (time.time(), res)
        return res

    def health_rule_items(self):
        """The rule findings as report-card items for the existing Health Check report."""
        items = []
        for f in self.health_rules(fresh=True):
            tool = catalog.REGISTRY.get(f["tool"]) if f.get("tool") else None
            items.append({"id": f["id"], "title": f["title"], "state": {"bad": "bad", "warn": "warn"}.get(f["state"], "good"),
                          "severity": f["severity"], "say": f["say"], "details": f["details"], "page": f.get("page"),
                          "fix": "Open" if f.get("page") and not tool else None,
                          "tool": tool.name if tool else None, "tool_args": f.get("args") or {},
                          "tool_label": tool.title_simple if tool else None, "ask": f"About my Health Check: {f['title']}. {f['say']}"})
        return items

    # ---------------------------------------------------------------- the registry, for the screens (action cards)
    def tool_list(self, view="simple"):
        reg = catalog.REGISTRY
        out = []
        for t in reg.all():
            ok, why = reg.available(self, t)
            out.append({"name": t.name, "title": t.title_simple, "kind": t.kind, "risk": t.risk, "tier": t.tier,
                        "available": ok, "why": why, "reversible": t.reversible, "undo": t.undo, "simple": t.simple_view})
        return out

    def tool_preview(self, name, args=None):
        """What the action card shows before the person decides: plain words, risk, undo, restore-point status."""
        t = catalog.REGISTRY.get(name)
        if not t:
            return {"ok": False, "error": "Unknown tool"}
        bad = catalog.REGISTRY.check_args(t, args or {})
        ok, why = catalog.REGISTRY.available(self, t)
        rp = None
        if t.kind == "action" and t.needs_restore_point:
            try:
                rp = self.restore_points()
            except Exception:  # noqa: BLE001
                rp = None
        return {"ok": not bad and ok, "name": t.name, "title": t.title_simple, "kind": t.kind, "risk": t.risk,
                "reversible": t.reversible, "undo": t.undo, "needs_restore_point": t.needs_restore_point,
                "restore": rp, "blocked": ("RigLab blocked this because " + "; ".join(bad) + ".") if bad else (why or None),
                "tier": t.tier, "long_running": t.long_running}

    def tool_run(self, name, args=None, confirmed=False, source="you"):
        """Run a registered tool from a button or an action card. Actions need confirmed=True (the click)."""
        try:
            res = catalog.REGISTRY.run(self, name, args or {}, source=source, confirmed=bool(confirmed))
            if isinstance(res, dict):
                return {"ok": res.get("ok", True), **res}
            return {"ok": True, "result": res}
        except ToolError as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:  # noqa: BLE001
            log.exception("tool %s", name)
            return {"ok": False, "error": f"Something went wrong: {e}"}

    # ---------------------------------------------------------------- Game Doctor: watch while the person plays
    def game_session_start(self, minutes=3, game=""):
        g = getattr(self, "_game", None)
        if g and g.get("running"):
            return {"ok": False, "msg": "A game check is already running."}
        minutes = max(1, min(10, int(minutes)))
        self._game = g = {"running": True, "game": game, "minutes": minutes, "start": time.time(), "samples": [], "result": None}

        def job():
            hub = self._hub
            end = time.time() + minutes * 60
            while time.time() < end and g["running"]:
                try:
                    v = lambda s: s.value if s is not None and s.value is not None else None  # noqa: E731
                    gc = next((s.value for s in hub.latest.sensors.values() if s.kind == "Clock" and (s.hw_type or "").startswith("Gpu")
                               and "core" in s.name.lower() and s.value is not None), None)
                    g["samples"].append({"t": time.time(), "cpu_temp": v(hub.cpu_temp()), "gpu_temp": v(hub.gpu_temp()),
                                         "cpu_load": v(hub.cpu_load()), "gpu_load": v(hub.gpu_load()), "cpu_clock": hub.cpu_clock(),
                                         "gpu_clock": gc, "ram_load": v(hub.ram_load())})
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(1)
            g["result"] = game_summary(g["samples"], self.top_processes(6), facts.tweaks(self).get("power_plan"))
            g["running"] = False
        threading.Thread(target=job, daemon=True, name="GameDoctor").start()
        return {"ok": True, "msg": f"Watching for {minutes} minute{'s' if minutes > 1 else ''}. Play as normal - RigLab changes nothing."}

    def game_session_status(self):
        g = getattr(self, "_game", None)
        if not g:
            return {"state": "none", "msg": "No game check has been run yet."}
        if g["running"]:
            left = int(g["start"] + g["minutes"] * 60 - time.time())
            return {"state": "running", "seconds_left": max(0, left), "samples": len(g["samples"])}
        return {"state": "done", "game": g["game"], **(g["result"] or {})}

    def game_session_stop(self):
        g = getattr(self, "_game", None)
        if g:
            g["running"] = False
        return True

    # ---------------------------------------------------------------- shareable report (names removed)
    def assistant_report(self):
        hw = facts.overview(self)
        data = snapshot.redact({"Parts": hw, "Health": self.health_rules(fresh=True), "Crashes (30 days)": facts.crashes(self, 30),
                                "Drives": facts.disks(self), "What RigLab changed": facts.changes(self, 30)})
        path = write_report_html(data)
        try:
            if IS_WIN:
                os.startfile(str(path))                           # noqa: S606
        except OSError:
            pass
        return {"ok": True, "msg": "Report saved in Documents\\RigLab reports and opened.", "file": path.name}


def game_summary(samples: list[dict], procs: list[dict], plan: str | None) -> dict:
    """What a game session shows, in facts the assistant (and the person) can check."""
    def col(k):
        return [s[k] for s in samples if isinstance(s.get(k), (int, float))]

    def stat(k):
        v = col(k)
        return {"min": round(min(v)), "avg": round(sum(v) / len(v)), "max": round(max(v))} if v else None
    out = {"seconds_watched": round(samples[-1]["t"] - samples[0]["t"]) if len(samples) > 1 else 0,
           "cpu_temp": stat("cpu_temp"), "gpu_temp": stat("gpu_temp"), "cpu_load": stat("cpu_load"), "gpu_load": stat("gpu_load"),
           "cpu_clock_mhz": stat("cpu_clock"), "gpu_clock_mhz": stat("gpu_clock"), "ram_load": stat("ram_load"),
           "power_plan": plan, "background_apps": [p for p in procs if p.get("cpu_pct", 0) >= 3][:5]}
    # throttling: hot AND the clock fell well below its own high point
    thr = []
    for key, temp, lim in (("cpu_clock", "cpu_temp", 90), ("gpu_clock", "gpu_temp", 83)):
        clocks = col(key)
        if clocks:
            peak = max(clocks)
            hot_slow = [s for s in samples if (s.get(temp) or 0) >= lim and isinstance(s.get(key), (int, float)) and s[key] < peak * 0.85]
            if len(hot_slow) >= 5:
                thr.append("processor" if key == "cpu_clock" else "graphics card")
    out["throttling"] = thr
    gl, cl = out["gpu_load"], out["cpu_load"]
    if gl and gl["avg"] >= 90:
        out["limited_by"] = "graphics card (it's working flat out - normal for demanding games)"
    elif cl and cl["max"] >= 85 and (not gl or gl["avg"] < 75):
        out["limited_by"] = "processor (the graphics card is waiting for it)"
    else:
        out["limited_by"] = "nothing obvious (neither part was maxed out)"
    return out


def write_report_html(data: dict) -> Path:
    folder = Path(os.path.expanduser("~")) / "Documents" / "RigLab reports"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"RigLab PC report {datetime.now():%Y-%m-%d %H%M}.html"

    def block(v, depth=0):
        if isinstance(v, dict):
            return "<table>" + "".join(f"<tr><th>{html.escape(str(k))}</th><td>{block(x, depth + 1)}</td></tr>" for k, x in v.items()
                                       if x not in (None, "", [], {})) + "</table>"
        if isinstance(v, list):
            return "<ul>" + "".join(f"<li>{block(x, depth + 1)}</li>" for x in v) + "</ul>" if v else "-"
        return html.escape(str(v))
    body = "".join(f"<h2>{html.escape(k)}</h2>{block(v)}" for k, v in data.items())
    path.write_text("<!doctype html><meta charset='utf-8'><title>RigLab PC report</title><style>body{font:14px/1.5 Segoe UI,Arial;"
                    "margin:32px;color:#111}th{text-align:left;vertical-align:top;padding:4px 10px 4px 0;color:#555;font-weight:600}"
                    "td{padding:4px 0}table{border-collapse:collapse}h2{margin-top:28px}</style>"
                    f"<h1>PC report</h1><p>Made by RigLab on {datetime.now():%d %b %Y}. Names, serial numbers and network "
                    f"addresses have been removed.</p>{body}", encoding="utf-8")
    return path


class AssistantChatPart:
    """RigLab Assistant's chat, for the screens. Needs self._assistant (session.Assistant)."""

    def _conv(self, cid):
        return self._assistant.convs.get(cid)

    def assistant_status(self):
        from . import session
        a = self._assistant
        s = a.settings()
        p = getattr(self, "_proactive", None)
        return {"enabled": s["enabled"], "consent": s["consent"], "proactive": s["proactive"], "keep_history": s["keep_history"],
                "set_up": bool(session.server_url()), "plan": a.plan(), "view": a.view(),
                "suggestion": p if p and time.time() - p.get("time", 0) < 3600 else None}

    def assistant_settings(self, values):
        s = self._assistant.settings()
        for k in ("enabled", "consent", "proactive", "keep_history"):
            if isinstance((values or {}).get(k), bool):
                s[k] = values[k]
        if values.get("keep_history") is False:
            self._assistant.clear_history()
        self._cfg.save()
        return self.assistant_status()

    def assistant_start(self, screen=None, topic=None):
        from .session import Conversation
        s = self._assistant.settings()
        if not s["enabled"]:
            return {"ok": False, "code": "off", "msg": "RigLab Assistant is switched off (Settings → RigLab Assistant)."}
        if not s["consent"]:
            return {"ok": False, "code": "consent", "msg": "Please read what RigLab Assistant sends first."}
        c = Conversation(self._assistant, screen=str(screen or "")[:40] or None, topic=str(topic or "")[:20] or None)
        self._assistant.convs[c.id] = c
        if len(self._assistant.convs) > 20:                        # keep memory small
            for old in sorted(self._assistant.convs.values(), key=lambda x: x.started)[:-20]:
                self._assistant.convs.pop(old.id, None)
        self._proactive = None
        return {"ok": True, "id": c.id}

    def assistant_send(self, cid, text, deeper=False):
        c = self._conv(cid)
        return c.send(text, deeper) if c else {"ok": False, "msg": "That chat has ended. Start a new one."}

    def assistant_poll(self, cid, since=0):
        c = self._conv(cid)
        if not c:
            return {"events": [], "busy": False, "gone": True}
        return {"events": c.since(int(since or 0)), "busy": c.busy}

    def assistant_decide(self, cid, card_id, decision, accept_no_restore_point=True):
        c = self._conv(cid)
        return c.decide(card_id, decision, accept_no_restore_point) if c else {"ok": False}

    def assistant_keep(self, cid, card_id, keep=True):
        c = self._conv(cid)
        return c.keep(card_id, keep) if c else {"ok": False}

    def assistant_stop(self, cid):
        c = self._conv(cid)
        return c.halt() if c else {"ok": False}

    def assistant_last_sent(self):
        b = self._assistant.last_sent
        if not b:
            return {"text": "Nothing has been sent yet."}
        shown = {k: v for k, v in b.items() if k not in ("token", "tools")}
        shown["token"] = "(your signed licence token, so the server knows your plan)" if b.get("token") else None
        shown["machine_id"] = "(a one-way code for this PC - not its name or serial number)"
        shown["tools"] = [t["name"] for t in b.get("tools") or []]
        return {"text": json.dumps(shown, indent=2, ensure_ascii=False, default=str)}

    def assistant_history(self):
        return self._assistant.load_history()[::-1]

    def assistant_history_clear(self):
        return self._assistant.clear_history()

    def assistant_quota(self):
        from . import session
        url = session.server_url()
        if not url:
            return {"set_up": False}
        import urllib.request
        try:
            req = urllib.request.Request(url + "/v1/assistant/quota", data=json.dumps(self._assistant.identity()).encode(), method="POST",
                                         headers={"Content-Type": "application/json", "User-Agent": "RigLab"})
            with urllib.request.urlopen(req, timeout=8) as r:                              # noqa: S310
                return {"set_up": True, **json.loads(r.read() or b"{}")}
        except Exception:  # noqa: BLE001
            return {"set_up": True, "offline": True}
