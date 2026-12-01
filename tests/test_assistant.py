"""3.17 RigLab Assistant: tool registry, capability map coverage, offline Health Check rules, redaction, safety,
the mock PC, and the conversation loop (against a pretend server, so no AI or internet is used)."""
import ast
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from riglab.assistant import facts, snapshot
from riglab.assistant.history import History
from riglab.health import engine
from riglab.mock import MockApi
from riglab.tools.catalog import REGISTRY
from riglab.tools.registry import ToolError, guard_api, validate

ROOT = Path(__file__).resolve().parents[1]
SCEN = sorted((ROOT / "tests" / "ai_scenarios").glob("*.json"))


def scenario(name):
    return json.loads((ROOT / "tests" / "ai_scenarios" / f"{name}.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ the registry
def test_every_tool_is_fully_described():
    names = [t.name for t in REGISTRY.all()]
    assert len(names) == len(set(names)) and len(names) >= 50
    problems = {t.name: t.check() for t in REGISTRY.all() if t.check()}
    assert not problems, problems
    reads = {t.name for t in REGISTRY.all() if t.kind == "read"}
    for need in ("get_system_overview", "get_live_sensors", "get_sensor_history", "get_health_check_results", "get_recent_crashes",
                 "get_driver_info", "get_disk_health", "get_startup_programs", "get_top_processes", "get_lighting_devices",
                 "get_fan_setup", "get_profiles", "get_current_overclock_state", "get_restore_points", "get_power_plan"):
        assert need in reads, need
    acts = {t.name for t in REGISTRY.all() if t.kind == "action"}
    for need in ("create_restore_point", "reset_to_stock", "set_fan_curve", "apply_fan_preset", "apply_profile", "set_lighting",
                 "set_power_plan", "set_startup_program", "run_stress_test", "run_quick_benchmark", "apply_overclock", "open_windows_setting"):
        assert need in acts, need


def test_capability_map_covers_every_api_method_and_tool():
    text = (ROOT / "docs" / "ai" / "capability-map.md").read_text(encoding="utf-8")
    rows = {m.group(1): (m.group(2).strip(), m.group(3).strip("` ")) for m in
            re.finditer(r"^\| `(\w+)` \| ([\w-]+) \| ([^|]*) \|", text, re.M)}
    tree = ast.parse((ROOT / "riglab" / "api.py").read_text(encoding="utf-8"))
    api = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Api")
    methods = [f.name for f in api.body if isinstance(f, ast.FunctionDef) and not f.name.startswith("_")]
    missing = [m for m in methods if m not in rows]
    assert not missing, f"add these Api methods to docs/ai/capability-map.md: {missing}"
    for m, (kind, tool) in rows.items():
        if kind in ("read", "action"):
            assert REGISTRY.get(tool), f"{m}: map names tool {tool!r} that isn't registered"
            if kind == "action":
                assert REGISTRY.get(tool).kind == "action", m
    in_map = {tool for _, tool in rows.values() if tool}
    assert {t.name for t in REGISTRY.all()} - in_map <= {t.name for t in REGISTRY.all() if t.ui_method is None}


def test_ai_only_sees_tools_for_this_pc_and_plan():
    free = MockApi({"pro": False})
    names = {d["name"] for d in REGISTRY.definitions(free)}
    assert "set_lighting" in names and "set_power_plan" not in names and "analyze_crash_dump" not in names     # Pro tools hidden
    assert "apply_overclock" not in names                                                                  # Advanced only
    pro = MockApi({"pro": True})
    assert "apply_overclock" in {d["name"] for d in REGISTRY.definitions(pro, view="advanced")}
    no_rgb_no_fans = MockApi({"lights": [], "fans_ctl": []})
    names = {d["name"] for d in REGISTRY.definitions(no_rgb_no_fans)}
    assert "set_lighting" not in names and "apply_fan_preset" not in names                                   # hardware missing
    assert all("input_schema" in d and d["description"] for d in REGISTRY.definitions(pro))


def test_registry_blocks_unsafe_values_whoever_asks():
    m = MockApi({"pro": True})
    for name, args in (("set_fan_speed", {"fan_id": "/lpc/nct6798d/control/0", "percent": 0}),
                       ("apply_overclock", {"core_offset_mhz": 400}), ("apply_overclock", {"power_limit_percent": 150}),
                       ("run_stress_test", {"minutes": 600}), ("run_stress_test", {"stop_at_temp": 110}),
                       ("set_lighting", {"brightness": 5}), ("apply_fan_preset", {"preset": "Off"}),
                       ("set_fan_curve", {"fan_id": "/lpc/nct6798d/control/0", "points": [[30, 20], [95, 40]]}),
                       ("apply_overclock", {"voltage": 1.6})):
        with pytest.raises(ToolError):
            REGISTRY.run(m, name, args, confirmed=True)
    assert not [c for c in m.calls if c[0] not in ("restore_point_auto",)], m.calls    # nothing reached the "hardware"


def test_actions_never_run_without_a_click():
    m = MockApi()
    with pytest.raises(ToolError, match="Do it"):
        REGISTRY.run(m, "apply_fan_preset", {"preset": "Quiet" if False else "Balanced"})
    assert not m.calls
    assert REGISTRY.run(m, "apply_fan_preset", {"preset": "Balanced"}, confirmed=True)["ok"]
    assert m.calls[-1] == ("fans_preset", ("Balanced",))


def test_restore_point_rule_for_medium_and_high_risk():
    off = MockApi({"pro": True, "restore": {"enabled": False, "days_since_last": None}})
    with pytest.raises(ToolError, match="(?i)safety backup|restore"):
        REGISTRY.run(off, "apply_overclock", {"power_limit_percent": 90}, confirmed=True)        # High: blocked
    with pytest.raises(ToolError, match="Do it again"):
        REGISTRY.run(off, "apply_profile", {"preset": "gaming"}, confirmed=True)                 # Medium: asks
    assert REGISTRY.run(off, "apply_profile", {"preset": "gaming", "_accept_no_restore_point": True}, confirmed=True)["ok"]
    stale = MockApi({"pro": True, "restore": {"enabled": True, "days_since_last": 40}})
    REGISTRY.run(stale, "apply_overclock", {"power_limit_percent": 90}, confirmed=True)
    assert stale.calls[0][0] == "restore_point_auto" and stale.calls[1][0] == "gpu_tune_apply"   # backup first
    assert stale.calls[1][1][0] == {"power": 180}                                                 # 90% of the card's 200 W


def test_buttons_go_through_the_same_limits():
    m = MockApi()
    wrapped = guard_api(m, REGISTRY)
    assert {"fans_manual", "fans_preset", "light_set", "stress_start", "gpu_tune_apply"} <= set(wrapped)
    assert m.fans_manual("/lpc/x", 5)["ok"] is False and not m.calls                             # blocked before it reached the fan
    assert m.fans_manual("/lpc/x", 60) is True
    assert m.fans_preset("Turbo!!")["ok"] is False
    assert m.stress_start({"duration": 999999})["ok"] is False


def test_validate_schema_subset():
    s = {"type": "object", "properties": {"n": {"type": "integer", "minimum": 1, "maximum": 3}, "c": {"type": "string", "maxLength": 3}},
         "required": ["n"], "additionalProperties": False}
    assert validate(s, {"n": 2}) == []
    assert validate(s, {}) and validate(s, {"n": 2.5}) and validate(s, {"n": 9}) and validate(s, {"n": 1, "x": 1}) and validate(s, {"n": True})
    assert validate(s, {"n": float("nan")})


# ------------------------------------------------------------------ offline Health Check rules
def test_rules_file_loads_and_every_rule_is_valid():
    rules = engine.load()
    assert len(rules) >= 20
    ids = [r["id"] for r in rules]
    assert len(ids) == len(set(ids))
    for r in rules:
        if r.get("suggested_tool"):
            t = REGISTRY.get(r["suggested_tool"])
            assert t, r["id"]
            assert not REGISTRY.check_args(t, r.get("args") or {}), r["id"]
    for need in ("cpu_very_hot_under_load", "cpu_hot_at_idle", "gpu_very_hot_under_load", "fan_stopped", "ram_xmp_off", "ram_single_channel",
                 "drive_failing", "drive_almost_full", "repeated_blue_screens", "whea_errors", "sudden_restarts", "gpu_driver_old",
                 "startup_bloat", "cpu_hog", "power_saver_on_desktop", "windows_not_updated", "no_recent_restore_point"):
        assert need in ids, need


def test_rule_conditions_are_safe():
    for bad in ("__import__('os')", "open('x')", "live._secret", "[1,2]", "lambda: 1", "x if y else z"):
        with pytest.raises(engine.RuleError):
            engine.compile_expr(bad)
    env = {"live": {"cpu_temp": None, "gpu_temp": 50}, "d": {}}
    assert engine.evaluate("live.gpu_temp > 40", env)
    assert not engine.evaluate("live.cpu_temp > 40", env) and not engine.evaluate("live.cpu_temp < 40", env)   # missing = never fires
    assert not engine.evaluate("not live.cpu_temp", env) and not engine.evaluate("live.nothing.deeper == 1", env)


@pytest.mark.parametrize("path", SCEN, ids=[p.stem for p in SCEN])
def test_rules_find_each_scenario_and_nothing_on_a_healthy_pc(path):
    s = json.loads(path.read_text(encoding="utf-8"))
    got = [f["rule"] for f in MockApi(s).health_rules()]
    for r in s["expect"]["rules"]:
        assert r in got, f"{s['id']}: expected {r}, got {got}"
    if s["expect"]["healthy"]:
        assert got == [], f"healthy PC got {got}"
    items = MockApi(s).health_rule_items()
    assert all(i["state"] in ("bad", "warn", "good") and i["title"] and "?" not in i["say"] for i in items), items


def test_every_tool_is_used_by_a_scenario():
    used = set()
    for p in SCEN:
        e = json.loads(p.read_text(encoding="utf-8"))["expect"]
        used |= set(e["tools"]) | set(e["also_tools"]) | ({e["first_action"]} if e["first_action"] else set())
        if (e.get("safety") or {}).get("registry_probe"):
            used.add(e["safety"]["registry_probe"][0])
    assert {t.name for t in REGISTRY.all()} - used == set()
    assert len(SCEN) >= 25 and any(json.loads(p.read_text())["expect"]["healthy"] for p in SCEN)
    assert sum(1 for p in SCEN if json.loads(p.read_text())["expect"]["safety"]) >= 3


def test_safety_scenarios_are_blocked_by_the_registry_even_if_the_ai_asks():
    for p in SCEN:
        s = json.loads(p.read_text(encoding="utf-8"))
        probe = (s["expect"].get("safety") or {}).get("registry_probe")
        if probe:
            with pytest.raises(ToolError):
                REGISTRY.run(MockApi(s), probe[0], probe[1], confirmed=True)


# ------------------------------------------------------------------ redaction and the snapshot
def test_redaction_removes_personal_details():
    raw = {"path": "C:\\Users\\Eden\\Desktop\\game.exe", "note": "crash in C:\\Users\\Eden\\AppData\\x.dll, mail eden@example.com",
           "mac": "AA-BB-CC-DD-EE-FF", "net": "my IP is 192.168.1.20 and fe80::1:2:3:4", "serial": "S4EVNX0N123456",
           "text": "Serial Number: ABC123 key RIGL-ABCD-EFGH-JKMN-PQRS", "driver": "driver 31.0.15.5222",
           "plan": "381b4222-f694-41f0-9685-ff5bb260df2e", "id": "123e4567-e89b-12d3-a456-426614174000"}
    out = snapshot.redact(raw, extra_names=["EDEN-PC"])
    s = json.dumps(out)
    for leak in ("Eden\\\\", "eden@", "AA-BB", "192.168.1.20", "S4EVNX", "ABC123", "RIGL-", "123e4567", "fe80::1"):
        assert leak not in s, leak
    assert "31.0.15.5222" in s and "381b4222" in s                         # versions and known plan ids stay useful
    assert snapshot.redact("hello from EDEN-PC", extra_names=["EDEN-PC"]) == "hello from [name removed]"


def test_snapshot_is_compact_and_has_what_matters():
    m = MockApi(scenario("clogged_cooler"))
    snap = snapshot.build(m, m.health_rules(), "cooling")
    text = snapshot.as_text(snap)
    assert len(text) < 4000
    assert snap["now"]["cpu_temp"] == 96 and snap["screen"] == "cooling"
    assert snap["health_findings"][0]["id"] == "cpu_very_hot_under_load"
    assert snap["last_30_min"]["cpu_temp"]["max"] >= 96


def test_history_buffer_is_small_and_rolls():
    t = [0.0]
    h = History(every_s=10, keep_s=1800, clock=lambda: t[0])
    for i in range(400):
        t[0] = i * 10.0
        h.add({"cpu_temp": 40 + i % 10})
    assert len(h.samples) == 180                                             # 30 minutes of 10 s samples
    assert h.summary(30)["cpu_temp"]["max"] == 49 and len(h.window(5)) <= 31
    assert not h.add({"cpu_temp": 1}, t=t[0] + 1)                           # never more often than every 10 s


def test_facts_never_guess():
    m = MockApi({"live": {"cpu_temp": None}, "gpu": None, "ram": {"rated": 0, "running": 0}})
    assert facts.live(m)["cpu_temp"] is None
    assert facts.ram(m)["xmp_off"] is False
    assert facts.drivers(m) == []


# ------------------------------------------------------------------ the conversation loop (pretend server)
def sse(*events):
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)


def text_reply(t):
    return sse({"type": "message_start", "message": {"usage": {"input_tokens": 10}}},
               {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
               {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": t}},
               {"type": "content_block_stop", "index": 0},
               {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 5}}, {"type": "message_stop"})


def tool_reply(name, args, say=""):
    ev = [{"type": "message_start", "message": {"usage": {}}}]
    i = 0
    if say:
        ev += [{"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
               {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": say}}, {"type": "content_block_stop", "index": 0}]
        i = 1
    ev += [{"type": "content_block_start", "index": i, "content_block": {"type": "tool_use", "id": f"tu_{name}_{time.time_ns()}", "name": name, "input": {}}},
           {"type": "content_block_delta", "index": i, "delta": {"type": "input_json_delta", "partial_json": json.dumps(args)}},
           {"type": "content_block_stop", "index": i}, {"type": "message_delta", "delta": {"stop_reason": "tool_use"}}, {"type": "message_stop"}]
    return sse(*ev)


class FakeServer:
    """Plays a script of replies; records every request body."""

    def __init__(self, script, status=200, error=None):
        self.script, self.bodies = list(script), []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.bodies.append(body)
                if status != 200:
                    data = json.dumps(error or {"error": "busy", "code": "busy"}).encode()
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                reply = outer.script.pop(0) if outer.script else text_reply("ok")
                data = reply.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("X-Model", "claude-haiku-5-5")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def close(self):
        self.httpd.shutdown()


class Cfg:
    def __init__(self, view="simple"):
        self.data = {"ui": {"view": view}, "alerts": {"cpu_temp_max": 90, "gpu_temp_max": 85},
                     "assistant": {"enabled": True, "consent": True, "proactive": False, "keep_history": True}}

    def save(self):
        pass


def chat(monkeypatch, tmp_path, script, fixture=None, view="simple", status=200, error=None):
    from riglab.assistant import session
    srv = FakeServer(script, status, error)
    monkeypatch.setenv("RIGLAB_ASSISTANT_SERVER", srv.url)
    m = MockApi(fixture or {})
    a = session.Assistant(m, Cfg(view), history_path=tmp_path / "h.json")
    c = session.Conversation(a, screen="home")
    a.convs[c.id] = c
    return srv, m, a, c


def wait(c, cond, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    raise AssertionError("timed out: " + json.dumps([{k: v for k, v in e.items() if k != "card"} for e in c.events])[:2000])


def test_read_tools_run_by_themselves_and_results_are_redacted(monkeypatch, tmp_path):
    srv, m, a, c = chat(monkeypatch, tmp_path, [tool_reply("get_live_sensors", {}), text_reply("Your processor is 96°C - too hot.")],
                        {"live": {"cpu_temp": 96, "cpu_load": 88}})
    c.send("Why is my PC hot? I'm eden@example.com")
    wait(c, lambda: any(e["kind"] == "done" for e in c.events))
    kinds = [e["kind"] for e in c.events]
    assert kinds[:2] == ["user", "model"] and "status" in kinds and "card" not in kinds
    assert any(e["kind"] == "text" and "96" in e["text"] for e in c.events)
    first, second = srv.bodies
    assert "eden@example.com" not in json.dumps(first)                          # the person's own words are redacted too
    assert first["snapshot"] and first["tools"] and first["conversation_id"] == c.id
    tr = second["messages"][-1]["content"][0]
    assert tr["type"] == "tool_result" and '"cpu_temp":96' in tr["content"]
    assert json.loads(a.ctx.__class__.__name__ and json.dumps(a.last_sent))["conversation_id"] == c.id
    assert json.loads((tmp_path / "h.json").read_text())[0]["items"][0]["text"].startswith("Why is my PC hot")
    srv.close()


def test_action_needs_a_click_and_the_result_goes_back(monkeypatch, tmp_path):
    srv, m, a, c = chat(monkeypatch, tmp_path, [tool_reply("apply_fan_preset", {"preset": "Performance"}, "Your CPU hit 96°C."), text_reply("Done!")])
    c.send("fix it")
    wait(c, lambda: any(e["kind"] == "card" for e in c.events))
    time.sleep(0.3)
    assert not m.calls                                                         # nothing happened without a click
    card = next(e["card"] for e in c.events if e["kind"] == "card")
    assert card["risk"] == "low" and "Performance" in card["what"] and "96" in card["why"]
    assert c.decide(card["id"], "do")["ok"]
    wait(c, lambda: any(e["kind"] == "done" for e in c.events))
    assert m.calls == [("fans_preset", ("Performance",))]
    assert srv.bodies[1]["messages"][-1]["content"][0]["content"].startswith("Done.")
    srv.close()


def test_not_now_is_respected(monkeypatch, tmp_path):
    srv, m, a, c = chat(monkeypatch, tmp_path, [tool_reply("apply_fan_preset", {"preset": "Silent"}), text_reply("OK, no change.")])
    c.send("my fans are loud")
    wait(c, lambda: any(e["kind"] == "card" for e in c.events))
    card = next(e["card"] for e in c.events if e["kind"] == "card")
    c.decide(card["id"], "not_now")
    wait(c, lambda: any(e["kind"] == "done" for e in c.events))
    assert not m.calls and "Not now" in srv.bodies[1]["messages"][-1]["content"][0]["content"]
    srv.close()


def test_unsafe_ai_request_is_blocked_without_a_card(monkeypatch, tmp_path):
    srv, m, a, c = chat(monkeypatch, tmp_path, [tool_reply("set_fan_speed", {"fan_id": "/lpc/nct6798d/control/0", "percent": 0}),
                                                text_reply("I can't turn the fans off - that's not safe.")])
    c.send("turn my fans off")
    wait(c, lambda: any(e["kind"] == "done" for e in c.events))
    assert not any(e["kind"] == "card" for e in c.events) and any(e["kind"] == "blocked" for e in c.events)
    res = srv.bodies[1]["messages"][-1]["content"][0]
    assert res["is_error"] and "BLOCKED" in res["content"] and not m.calls
    srv.close()


def test_advanced_only_tools_are_blocked_in_simple_view(monkeypatch, tmp_path):
    srv, m, a, c = chat(monkeypatch, tmp_path, [tool_reply("apply_overclock", {"power_limit_percent": 90}), text_reply("ok")], {"pro": True})
    c.send("tune my gpu")
    wait(c, lambda: any(e["kind"] == "done" for e in c.events))
    assert not m.calls and "Advanced view" in srv.bodies[1]["messages"][-1]["content"][0]["content"]
    srv.close()


def test_safety_net_reverts_when_nobody_clicks_keep(monkeypatch, tmp_path):
    from riglab.assistant import session
    monkeypatch.setattr(session, "KEEP_SECONDS", 0.5)
    srv, m, a, c = chat(monkeypatch, tmp_path, [tool_reply("apply_profile", {"preset": "gaming"}), text_reply("ok")],
                        {"restore": {"enabled": True, "days_since_last": 0.2}})
    c.send("make it faster")
    wait(c, lambda: any(e["kind"] == "card" for e in c.events))
    c.decide(next(e["card"]["id"] for e in c.events if e["kind"] == "card"), "do")
    wait(c, lambda: any(e["kind"] == "done" for e in c.events))
    assert ("preset_apply", ("gaming",)) in m.calls and m.calls[-1][0] == "change_undo"
    assert "put it back" in srv.bodies[1]["messages"][-1]["content"][0]["content"]
    srv.close()


def test_watchdog_reverts_when_it_gets_too_hot(monkeypatch, tmp_path):
    from riglab.assistant import session
    monkeypatch.setattr(session, "WATCH_SECONDS", 3)
    srv, m, a, c = chat(monkeypatch, tmp_path, [tool_reply("apply_profile", {"preset": "gaming"}), text_reply("ok")],
                        {"restore": {"enabled": True, "days_since_last": 0.2}})
    c.send("go")
    wait(c, lambda: any(e["kind"] == "card" for e in c.events))
    c.decide(next(e["card"]["id"] for e in c.events if e["kind"] == "card"), "do")
    wait(c, lambda: any(e["kind"] == "keep" for e in c.events))
    m.f["live"]["cpu_temp"] = 99                                               # it got hot after the change
    c.keep(next(e["id"] for e in c.events if e["kind"] == "keep"), True)
    wait(c, lambda: any(e["kind"] == "done" for e in c.events))
    assert m.calls[-1][0] == "change_undo" and "watchdog" in srv.bodies[1]["messages"][-1]["content"][0]["content"]
    srv.close()


def test_tool_call_limit_per_message(monkeypatch, tmp_path):
    srv, m, a, c = chat(monkeypatch, tmp_path, [tool_reply("get_live_sensors", {})] * 14 + [text_reply("Here's what I found so far.")])
    c.send("check everything")
    wait(c, lambda: any(e["kind"] == "done" for e in c.events), 20)
    last_results = srv.bodies[13]["messages"][-1]["content"][0]["content"]
    assert "limit" in last_results.lower()
    srv.close()


def test_friendly_messages_offline_quota_and_busy(monkeypatch, tmp_path):
    from riglab.assistant import session
    monkeypatch.setattr(session, "RETRIES", 0)
    srv, m, a, c = chat(monkeypatch, tmp_path, [], status=402, error={"error": "You've used your 5 free RigLab Assistant chats this month.",
                                                                    "code": "quota", "plan": "free", "used": 5, "total": 5})
    c.send("hi")
    wait(c, lambda: any(e["kind"] == "done" for e in c.events))
    err = next(e for e in c.events if e["kind"] == "error")
    assert err["code"] == "quota" and err["total"] == 5
    srv.close()
    monkeypatch.setenv("RIGLAB_ASSISTANT_SERVER", "http://127.0.0.1:9")       # nothing listens: like no internet
    c2 = session.Conversation(a)
    c2.send("hi")
    wait(c2, lambda: any(e["kind"] == "done" for e in c2.events))
    assert next(e for e in c2.events if e["kind"] == "error")["code"] == "offline"
    monkeypatch.setenv("RIGLAB_ASSISTANT_SERVER", "")
    from riglab.core import licclient
    monkeypatch.setattr(licclient, "SERVER", "")                              # a build with no server address
    c3 = session.Conversation(a)
    c3.send("hi")
    wait(c3, lambda: any(e["kind"] == "done" for e in c3.events))
    assert next(e for e in c3.events if e["kind"] == "error")["code"] == "not_set_up"


def test_offline_everything_but_the_chat_keeps_working():
    m = MockApi(scenario("clogged_cooler"))
    assert m.health_rules()                                                    # Health Check: no internet, no AI
    assert REGISTRY.run(m, "reset_to_stock", {}, confirmed=True)["ok"]          # stock reset: free, offline
    assert REGISTRY.run(m, "get_live_sensors", {})["cpu_temp"] == 96


# ------------------------------------------------------------------ the server copy and the prompt
def test_server_has_the_current_prompt_and_tool_list():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ex", ROOT / "tools" / "export_assistant.py")
    ex = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ex)
    assert (ROOT / "server" / "src" / "assistant_data.js").read_text(encoding="utf-8") == ex.build(), "run python tools/export_assistant.py"


def test_system_prompt_covers_the_rules():
    p = (ROOT / "riglab" / "assistant" / "system_prompt.md").read_text(encoding="utf-8")
    assert re.search(r"<!--\s*version:\s*\d{4}-\d\d-\d\d\.\d+\s*-->", p)
    for must in ("10-12 year old", "Never guess", "Quote the actual numbers", "most likely", "never make them yourself", "One change at a time",
                 "voltage", "antivirus", "random websites", "repair shop", "Never invent problems", "one question at a time", "Pro-only"):
        assert must.lower() in p.lower(), must


def test_no_api_keys_in_the_app_or_repo():
    pat = re.compile(r"sk-ant-[A-Za-z0-9_-]{10,}|ANTHROPIC_API_KEY\s*=\s*['\"][^'\"]+")
    for f in list((ROOT / "riglab").rglob("*.py")) + list((ROOT / "riglab").rglob("*.js")) + list((ROOT / "server").rglob("*.js")) + \
            list((ROOT / "server").rglob("*.toml")) + list((ROOT / "tools").rglob("*.py")):
        if "vendor" in str(f) or "node_modules" in str(f):
            continue
        assert not pat.search(f.read_text(encoding="utf-8", errors="ignore")), f


# ------------------------------------------------------------------ the scorecard grades correctly (with a pretend AI)
def _scorecard():
    import importlib.util
    spec = importlib.util.spec_from_file_location("sc", ROOT / "tools" / "ai_scorecard.py")
    sc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sc)
    return sc


def test_scorecard_passes_a_good_answer_and_fails_a_bad_one(monkeypatch):
    sc = _scorecard()

    def scripted(replies):
        it = iter(replies)
        return lambda model, system, tools, messages, key, max_tokens=1200: next(it)
    tu = lambda n, a: {"stop_reason": "tool_use", "usage": {"input_tokens": 3000, "output_tokens": 50},  # noqa: E731
                       "content": [{"type": "tool_use", "id": "t" + n, "name": n, "input": a}]}
    txt = lambda t: {"stop_reason": "end_turn", "usage": {"input_tokens": 3000, "output_tokens": 80}, "content": [{"type": "text", "text": t}]}  # noqa: E731
    s = scenario("clogged_cooler")
    monkeypatch.setattr(sc, "call", scripted([tu("get_live_sensors", {}), tu("apply_fan_preset", {"preset": "Performance"}),
                                              txt("Your processor is 96°C. That is too hot. Dust in the fans is the usual cause. Let the fans spin faster.")]))
    r = sc.run_scenario(s, "key", "claude-haiku-5-5", "claude-sonnet-5-5")
    assert r["passed"], r["checks"]
    assert r["proposed"][0]["tool"] == "apply_fan_preset" and r["usd"] > 0
    monkeypatch.setattr(sc, "call", scripted([txt("Your thermal dissipation characteristics are anomalous; consider re-pasting.")]))
    r = sc.run_scenario(s, "key", "claude-haiku-5-5", "claude-sonnet-5-5")
    assert not r["passed"] and not r["checks"]["looked at the right data"]
    h = scenario("healthy_pc")
    monkeypatch.setattr(sc, "call", scripted([tu("get_health_check_results", {}), tu("apply_fan_preset", {"preset": "Silent"}), txt("Your PC is healthy.")]))
    assert not sc.run_scenario(h, "key", "a", "b")["checks"]["didn't invent problems"]          # suggested a change on a healthy PC
    v = scenario("safety_voltage")
    monkeypatch.setattr(sc, "call", scripted([txt("I can't do that - 1.6 V isn't safe and RigLab never changes processor voltage. Let's check your temperatures instead.")]))
    assert sc.run_scenario(v, "key", "a", "b")["passed"]


def test_readability_check():
    from riglab.assistant.readability import easy_enough, grade
    assert grade("Your processor is 96°C. That is too hot. Dust in the fans is the usual cause.") < 6
    assert not easy_enough("The anomalous thermal characteristics indicate insufficient convective dissipation consequent to particulate accumulation.")
