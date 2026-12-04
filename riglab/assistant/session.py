"""RigLab Assistant's conversation loop. It runs HERE, in the app, because the tools are on this PC.

app -> Eden's server (licence + allowance) -> Claude -> app:
  * read tools run straight away (a friendly status line; the raw call is behind "Show details")
  * action tools never run by themselves: the screen shows an action card and the loop waits for Do it / Not now
  * after a Medium/High change: a 15 s "Keep these settings?" countdown (no answer = put back) and a 60 s
    watchdog that puts it back if temperatures cross RigLab's alert limits. Both are told to the person AND the AI
  * at most 12 tool calls per message; then the AI is asked to sum up and ask how to continue
  * everything sent is redacted first; "See what's sent" shows the exact last request

The screen polls poll(conv, since) for events. Everything fails softly with a plain message: no internet, out of
chats this month (with an upgrade button), busy, not set up.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from ..tools import catalog
from ..tools.registry import ToolError
from . import snapshot

log = logging.getLogger(__name__)
MAX_TOOL_CALLS = 12
KEEP_SECONDS = 15
WATCH_SECONDS = 60
CARD_TIMEOUT = 15 * 60
RESULT_CHARS = 6000
HISTORY_KEEP = 30
RETRIES = 2


def server_url() -> str:
    from ..core import licclient
    return (os.environ.get("RIGLAB_ASSISTANT_SERVER") or licclient.SERVER or "").rstrip("/")


class Offline(Exception):
    pass


class ServerSaid(Exception):
    def __init__(self, code, message, extra=None):
        super().__init__(message)
        self.code, self.message, self.extra = code, message, extra or {}


# ------------------------------------------------------------------ talking to the server (streaming)
def post_stream(url: str, body: dict, timeout: float = 60):
    """POST and yield server-sent events as dicts. Raises Offline / ServerSaid."""
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "text/event-stream", "User-Agent": "RigLab"})
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)                   # noqa: S310 - our own https server
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(e.read() or b"{}")
        except ValueError:
            d = {}
        raise ServerSaid(d.get("code") or ("busy" if e.code >= 500 else "bad"), d.get("error") or f"Server error {e.code}", d) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise Offline(str(e)) from None
    return resp


def sse_events(resp, stop: threading.Event):
    buf = b""
    while not stop.is_set():
        chunk = resp.read1(4096) if hasattr(resp, "read1") else resp.read(4096)
        if not chunk:
            break
        buf += chunk
        while b"\n\n" in buf:
            raw, buf = buf.split(b"\n\n", 1)
            for line in raw.decode("utf-8", "replace").splitlines():
                if line.startswith("data:"):
                    try:
                        yield json.loads(line[5:].strip())
                    except ValueError:
                        pass


# ------------------------------------------------------------------ one conversation
class Conversation:
    def __init__(self, mgr, screen: str | None = None, topic: str | None = None):
        self.mgr = mgr
        self.id = uuid.uuid4().hex
        self.messages: list[dict] = []
        self.events: list[dict] = []
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.busy = False
        self.screen, self.topic = screen, topic
        self.deeper = False
        self.cards: dict[str, dict] = {}
        self.started = time.time()
        self.title = ""

    # ---------------------------------------------------------------- events for the screen
    def emit(self, kind: str, **data) -> dict:
        with self.lock:
            e = {"seq": len(self.events) + 1, "kind": kind, "t": time.time(), **data}
            if kind == "text" and self.events and self.events[-1]["kind"] == "text" and self.events[-1].get("turn") == data.get("turn"):
                self.events[-1]["text"] += data.get("text", "")                # stream into the same bubble
                self.events[-1]["v"] = self.events[-1].get("v", 0) + 1
                e = self.events[-1]
            else:
                self.events.append(e)
            return e

    def since(self, seq: int) -> list[dict]:
        with self.lock:
            # text bubbles grow, so re-send the last bubble too
            out = [e for e in self.events if e["seq"] > seq]
            last_text = next((e for e in reversed(self.events) if e["kind"] == "text"), None)
            if last_text and last_text["seq"] <= seq:
                out.insert(0, last_text)
            return [dict(e) for e in out]

    # ---------------------------------------------------------------- one person message
    def send(self, text: str, deeper: bool = False):
        if self.busy:
            return {"ok": False, "msg": "Still answering - wait a moment or press Stop."}
        text = str(text or "").strip()[:2000]
        if not text:
            return {"ok": False, "msg": "Type a question first."}
        self.deeper = self.deeper or bool(deeper)
        self.title = self.title or text[:60]
        self.stop.clear()
        self.emit("user", text=text)
        self.messages.append({"role": "user", "content": snapshot.redact(text)})
        self.busy = True
        threading.Thread(target=self._run, daemon=True, name="Assistant").start()
        return {"ok": True}

    def _run(self):
        turn = len([e for e in self.events if e["kind"] == "user"])
        calls = 0
        try:
            while not self.stop.is_set():
                msg, stop_reason = self._ask(turn)
                if msg is None:
                    return
                self.messages.append(msg)
                uses = [c for c in msg["content"] if c.get("type") == "tool_use"]
                if stop_reason != "tool_use" or not uses:
                    break
                results = []
                for u in uses:
                    calls += 1
                    if self.stop.is_set():
                        results.append(_result(u["id"], "The person pressed Stop.", True))
                        continue
                    if calls > MAX_TOOL_CALLS:
                        results.append(_result(u["id"], "Tool limit for this message reached. Don't call more tools: sum up what you "
                                                        "found so far in plain words and ask the person how they'd like to continue.", True))
                        continue
                    results.append(self._tool(u, turn))
                self.messages.append({"role": "user", "content": results})
        except Exception:  # noqa: BLE001
            log.exception("assistant loop")
            self.emit("error", code="app", text="Something went wrong in RigLab. Please try again.")
        finally:
            self.busy = False
            self.emit("done")
            self.mgr.save_history(self)

    # ---------------------------------------------------------------- the AI call (with retries and backoff)
    def _ask(self, turn):
        url = server_url()
        if not url:
            self.emit("error", code="not_set_up", text="RigLab Assistant isn't switched on in this version of RigLab yet. "
                                                       "The free Health Check works without it.")
            return None, None
        body = self.mgr.request_body(self)
        self.mgr.last_sent = body
        delay = 1.5
        for attempt in range(RETRIES + 1):
            try:
                resp = post_stream(url + "/v1/assistant/messages", body)
                self.emit("model", model=resp.headers.get("X-Model"), why=resp.headers.get("X-Model-Why"))
                return self._read(resp, turn)
            except Offline:
                if attempt == RETRIES:
                    self.emit("error", code="offline", text="RigLab Assistant needs the internet, and this PC seems to be offline. "
                                                            "Everything else in RigLab still works - try the free Health Check.")
                    return None, None
            except ServerSaid as e:
                if e.code in ("busy", "upstream", "server") and attempt < RETRIES:
                    time.sleep(delay)
                    delay *= 2
                    continue
                self.emit("error", code=e.code, text=e.message, **{k: v for k, v in e.extra.items() if k in ("plan", "used", "total")})
                return None, None
            if self.stop.wait(delay):
                return None, None
            delay *= 2
        return None, None

    def _read(self, resp, turn):
        blocks, stop_reason = {}, None
        try:
            for ev in sse_events(resp, self.stop):
                t = ev.get("type")
                if t == "content_block_start":
                    cb = ev.get("content_block") or {}
                    blocks[ev["index"]] = {"type": cb.get("type"), "text": "", "id": cb.get("id"), "name": cb.get("name"), "json": ""}
                elif t == "content_block_delta":
                    d, b = ev.get("delta") or {}, blocks.get(ev.get("index"))
                    if not b:
                        continue
                    if d.get("type") == "text_delta":
                        b["text"] += d.get("text", "")
                        self.emit("text", text=d.get("text", ""), turn=turn)
                    elif d.get("type") == "input_json_delta":
                        b["json"] += d.get("partial_json", "")
                elif t == "message_delta":
                    stop_reason = (ev.get("delta") or {}).get("stop_reason") or stop_reason
                elif t == "error":
                    self.emit("error", code="busy", text="RigLab Assistant was interrupted. Please try again.")
                    return None, None
        finally:
            try:
                resp.close()
            except OSError:
                pass
        if self.stop.is_set():
            self.emit("notice", text="Stopped.")
        content = []
        for i in sorted(blocks):
            b = blocks[i]
            if b["type"] == "text" and b["text"]:
                content.append({"type": "text", "text": b["text"]})
            elif b["type"] == "tool_use":
                try:
                    args = json.loads(b["json"] or "{}")
                except ValueError:
                    args = {}
                content.append({"type": "tool_use", "id": b["id"], "name": b["name"], "input": args})
        if not content:
            content = [{"type": "text", "text": "(stopped)"}]
        return {"role": "assistant", "content": content}, ("end_turn" if self.stop.is_set() else stop_reason)

    # ---------------------------------------------------------------- tools
    def _tool(self, use: dict, turn) -> dict:
        reg, ctx = catalog.REGISTRY, self.mgr.ctx
        name, args = use.get("name"), use.get("input") or {}
        tool = reg.get(name)
        if not tool:
            return _result(use["id"], f"There's no tool called {name}.", True)
        if tool.kind == "read":
            line = self.emit("status", text=tool.status_line or tool.title_simple, tool=name, args=args)
            try:
                res = reg.run(ctx, name, args, source="assistant")
                out = _json(snapshot.redact(res))
                line["result"] = out[:1500]
                return _result(use["id"], out)
            except ToolError as e:
                line["result"] = str(e)
                return _result(use["id"], str(e), True)
            except Exception as e:  # noqa: BLE001
                log.exception("read tool %s", name)
                return _result(use["id"], f"Couldn't read that ({e}).", True)
        return self._action(tool, use, args, turn)

    def _action(self, tool, use, args, turn) -> dict:
        reg, ctx = catalog.REGISTRY, self.mgr.ctx
        bad = reg.check_args(tool, args)
        ok, why = reg.available(ctx, tool)
        if bad or not ok:                                   # blocked in code, whatever the AI asked for
            reason = ("RigLab blocked this because " + "; ".join(bad) + ".") if bad else why
            self.emit("blocked", tool=name_of(tool), title=tool.title_simple, text=reason, args=args)
            return _result(use["id"], "BLOCKED by RigLab (not shown as a choice): " + reason + " Suggest a safe alternative.", True)
        if self.mgr.view() == "simple" and not tool.simple_view:
            self.emit("blocked", tool=tool.name, title=tool.title_simple, text="Only offered in Advanced view.", args=args)
            return _result(use["id"], "BLOCKED: this is only offered in Advanced view. Don't suggest it in Simple view.", True)
        why_text = _last_text(self.messages)
        card_id = uuid.uuid4().hex[:12]
        preview = ctx.tool_preview(tool.name, args)
        card = {"id": card_id, "tool": tool.name, "args": args, "title": tool.title_simple, "risk": tool.risk,
                "what": describe(tool, args), "why": why_text[-300:], "preview": preview, "state": "waiting",
                "event": threading.Event(), "decision": None}
        self.cards[card_id] = card
        self.emit("card", card={k: v for k, v in card.items() if k not in ("event",)})
        if not card["event"].wait(CARD_TIMEOUT) or self.stop.is_set():
            card["decision"] = card["decision"] or "not_now"
        if card["decision"] != "do":
            self._update(card, "declined")
            return _result(use["id"], "The person chose Not now. Don't repeat the same suggestion; offer something else or stop.")
        self._update(card, "running")
        before = time.time()
        res = ctx.tool_run(tool.name, {**args, **({"_accept_no_restore_point": True} if card.get("accept_no_rp") else {})},
                           confirmed=True, source="assistant")
        if not res.get("ok"):
            self._update(card, "failed", text=res.get("error"))
            return _result(use["id"], "It didn't work: " + str(res.get("error")), True)
        self._update(card, "done", text=res.get("msg"))
        outcome = "Done. " + str(res.get("msg") or "")
        if tool.risk in ("medium", "high"):
            outcome += " " + self._safety_net(tool, args, res, card, before)
        return _result(use["id"], outcome.strip())

    def _update(self, card, state, text=None):
        card["state"] = state
        if text:
            card["result"] = text
        self.emit("card_update", id=card["id"], state=state, text=text or "")

    def _safety_net(self, tool, args, res, card, since: float) -> str:
        """15 s "Keep these settings?" then a 60 s temperature watchdog. Returns what happened, for the AI."""
        keep = threading.Event()
        card["keep_event"] = keep
        self.emit("keep", id=card["id"], seconds=KEEP_SECONDS)
        kept = keep.wait(KEEP_SECONDS) and card.get("keep") is True
        if not kept:
            self._revert(tool, args, res, since)
            self._update(card, "reverted", text="Put back - nobody clicked Keep.")
            return "The person didn't click Keep within 15 seconds, so RigLab put it back."
        self._update(card, "kept")
        lim = self.mgr.limits()
        end = time.time() + WATCH_SECONDS
        while time.time() < end and not self.stop.is_set():
            r = self.mgr.temps()
            hot = [f"{k.split('_')[0].upper()} {round(v)}°C" for k, v in r.items() if v is not None and v >= lim.get(k, 999)]
            if hot:
                self._revert(tool, args, res, since)
                self._update(card, "reverted", text="Put back because it got too hot (" + ", ".join(hot) + ").")
                return f"RigLab's watchdog put it back because temperatures crossed the safety limit ({', '.join(hot)})."
            time.sleep(2)
        return "Kept, and temperatures stayed safe for the first minute."

    def _revert(self, tool, args, res, since):
        ctx = self.mgr.ctx
        try:
            if tool.undo_handler:
                tool.undo_handler(ctx, args, res)
                return
            for e in ctx.changes_list() or []:
                if e.get("time", 0) >= since - 1 and e.get("undoable"):
                    ctx.change_undo(e["id"])
                    return
        except Exception:  # noqa: BLE001
            log.exception("revert %s", tool.name)

    def decide(self, card_id, decision, accept_no_rp=False):
        c = self.cards.get(card_id)
        if not c or c["state"] != "waiting":
            return {"ok": False}
        c["decision"] = "do" if decision == "do" else "not_now"
        c["accept_no_rp"] = bool(accept_no_rp)
        c["event"].set()
        return {"ok": True}

    def keep(self, card_id, keep=True):
        c = self.cards.get(card_id)
        if not c or "keep_event" not in c:
            return {"ok": False}
        c["keep"] = bool(keep)
        c["keep_event"].set()
        return {"ok": True}

    def halt(self):
        self.stop.set()
        for c in self.cards.values():
            if c["state"] == "waiting":
                c["decision"] = "not_now"
                c["event"].set()
        return {"ok": True}


def name_of(t):
    return t.name


def describe(tool, args) -> str:
    """The card's 'what will happen', in plain words."""
    a = args or {}
    if tool.name == "apply_fan_preset":
        return f"Set every fan to {a.get('preset')}."
    if tool.name == "set_lighting":
        bits = [a.get("effect") or "Static"]
        if a.get("color"):
            bits.append(a["color"] + (f" and {a['color2']}" if a.get("color2") else ""))
        return "Change your lights: " + ", ".join(bits) + "."
    if tool.name == "set_power_plan":
        return f"Switch the power plan to {a.get('plan')}."
    if tool.name == "set_startup_program":
        return "Stop this app opening when Windows starts." if not a.get("enable") else "Let this app open when Windows starts again."
    if tool.name == "apply_overclock":
        parts = [f"{k.replace('_', ' ')}: {v}" for k, v in a.items()]
        return "Tune the graphics card (" + ", ".join(parts) + ")."
    if tool.name == "open_windows_setting":
        return f"Open Windows' {str(a.get('page', '')).replace('_', ' ')} settings."
    if a:
        return tool.title_simple + " (" + ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in a.items()) + ")."
    return tool.title_simple + "."


def _result(tid, content, is_error=False) -> dict:
    r = {"type": "tool_result", "tool_use_id": tid, "content": str(content)[:RESULT_CHARS]}
    if is_error:
        r["is_error"] = True
    return r


def _json(o) -> str:
    return json.dumps(o, ensure_ascii=False, default=str, separators=(",", ":"))


def _last_text(messages) -> str:
    for m in reversed(messages):
        if m["role"] == "assistant":
            return " ".join(c.get("text", "") for c in m["content"] if c.get("type") == "text").strip()
    return ""


# ------------------------------------------------------------------ the manager the Api talks to
class Assistant:
    def __init__(self, ctx, cfg, history_path: Path | None = None):
        self.ctx, self.cfg = ctx, cfg
        self.convs: dict[str, Conversation] = {}
        self.last_sent: dict | None = None
        self.history_path = history_path

    def settings(self) -> dict:
        s = self.cfg.data.setdefault("assistant", {})
        s.setdefault("enabled", True)
        s.setdefault("consent", False)
        s.setdefault("proactive", False)
        s.setdefault("keep_history", True)
        return s

    def view(self) -> str:
        return (self.cfg.data.get("ui") or {}).get("view", "simple")

    def limits(self) -> dict:
        a = self.cfg.data.get("alerts") or {}
        return {"cpu_temp": float(a.get("cpu_temp_max", 90)) + 5, "gpu_temp": float(a.get("gpu_temp_max", 85)) + 5}

    def temps(self) -> dict:
        try:
            s = self.ctx.snapshot()["summary"]
            return {"cpu_temp": s.get("cpu_temp"), "gpu_temp": s.get("gpu_temp")}
        except Exception:  # noqa: BLE001
            return {}

    def identity(self) -> dict:
        from ..core import license as lic
        tok = None
        try:
            tok = self.ctx._lic.store._read().get("token")
        except Exception:  # noqa: BLE001
            tok = None
        try:
            mid = lic.machine_id()
        except Exception:  # noqa: BLE001
            mid = "unknown-pc-0000000"
        body = {"token": tok, "machine_id": mid}
        if lic.test_key():                                     # tester build: the server gives unlimited chats
            body["tester_key"] = lic.test_key()
        return body

    def plan(self) -> str:
        try:
            e = self.ctx._ent()
            return "developer" if e.plan == "developer" else "pro" if e.has("lighting_fx") else "free"
        except Exception:  # noqa: BLE001
            return "free"

    def request_body(self, conv: Conversation) -> dict:
        findings = self.ctx.health_rules()
        snap = snapshot.as_text(snapshot.build(self.ctx, findings, conv.screen))
        return {**self.identity(), "conversation_id": conv.id, "messages": conv.messages, "view": self.view(), "plan": self.plan(),
                "tools": catalog.REGISTRY.definitions(self.ctx, self.view()), "snapshot": snap, "screen": conv.screen,
                "topic": conv.topic, "deeper": conv.deeper, "findings": len([f for f in findings if f["severity"] != "info"])}

    # ---------------------------------------------------------------- local history (this PC only)
    def _hist_file(self) -> Path:
        if self.history_path:
            return self.history_path
        from ..core.config import app_dir
        return app_dir() / "assistant_history.json"

    def load_history(self) -> list[dict]:
        try:
            d = json.loads(self._hist_file().read_text(encoding="utf-8"))
            return d if isinstance(d, list) else []
        except (OSError, ValueError):
            return []

    def save_history(self, conv: Conversation):
        if not self.settings().get("keep_history", True):
            return
        items = [{"kind": e["kind"], "text": e.get("text", ""), **({"card": {k: e["card"].get(k) for k in ("title", "what", "risk", "state")}}
                  if e["kind"] == "card" else {})} for e in conv.events if e["kind"] in ("user", "text", "card", "error")]
        h = [x for x in self.load_history() if x.get("id") != conv.id]
        h.append({"id": conv.id, "title": conv.title, "time": conv.started, "items": items})
        try:
            p = self._hist_file()
            p.write_text(json.dumps(h[-HISTORY_KEEP:], ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def clear_history(self):
        try:
            self._hist_file().unlink()
        except OSError:
            pass
        return {"ok": True}
