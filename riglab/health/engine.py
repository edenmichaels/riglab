"""The offline Health Check rules engine (3.17): rules.yaml + PC facts -> findings. No AI, no internet, free.

Conditions are small expressions (comparisons, and/or/not, + - * /, numbers, text, true/false/null) over the facts.
They're read with a tiny safe evaluator - never Python's eval - so a rules file can't run code. A missing fact
(None) makes any comparison False, so a rule never fires on a guess.
"""
from __future__ import annotations

import ast
import logging
import re
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)
RULES_FILE = Path(__file__).with_name("rules.yaml")
SEVERITIES = ("urgent", "warning", "info")
STATE = {"urgent": "bad", "warning": "warn", "info": "info"}


class RuleError(ValueError):
    pass


# ------------------------------------------------------------------ loading
@lru_cache(maxsize=4)
def load(path: str | None = None) -> tuple:
    import yaml                                   # PyYAML (requirements.txt); only needed here
    p = Path(path) if path else RULES_FILE
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or []
    rules = []
    for r in data:
        check(r)
        rules.append(r)
    return tuple(rules)


def check(r: dict):
    for k in ("id", "when", "severity", "title_simple", "explain_simple", "details_advanced"):
        if not r.get(k):
            raise RuleError(f"rule {r.get('id', '?')}: missing {k}")
    if r["severity"] not in SEVERITIES:
        raise RuleError(f"rule {r['id']}: severity must be one of {SEVERITIES}")
    compile_expr(r["when"])                       # fails loudly on a typo


# ------------------------------------------------------------------ a tiny, safe expression evaluator
_OK_NODES = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub, ast.Compare, ast.Eq, ast.NotEq,
             ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Name, ast.Attribute,
             ast.Load, ast.Constant, ast.In, ast.NotIn)
_CONST = {"true": True, "false": False, "null": None, "none": None}


@lru_cache(maxsize=256)
def compile_expr(text: str) -> ast.Expression:
    try:
        tree = ast.parse(str(text), mode="eval")
    except SyntaxError as e:
        raise RuleError(f"can't read condition {text!r}: {e.msg}") from None
    for node in ast.walk(tree):
        if not isinstance(node, _OK_NODES):
            raise RuleError(f"condition {text!r} uses something rules can't use ({type(node).__name__})")
        if isinstance(node, ast.Name) and node.id.startswith("_"):
            raise RuleError("names can't start with _")
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise RuleError("names can't start with _")
    return tree


class _Missing:
    """A missing fact: every comparison with it is False, so rules don't fire on guesses."""
    def __bool__(self):
        return False


MISSING = _Missing()


def _get(base, name):
    if base is MISSING or base is None:
        return MISSING
    if isinstance(base, dict):
        v = base.get(name, MISSING)
        return MISSING if v is None else v
    return MISSING


def _eval(node, env):
    if isinstance(node, ast.Expression):
        return _eval(node.body, env)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id.lower() in _CONST:
            return _CONST[node.id.lower()]
        return _get(env, node.id)
    if isinstance(node, ast.Attribute):
        return _get(_eval(node.value, env), node.attr)
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            for v in node.values:
                if not _truthy(_eval(v, env)):
                    return False
            return True
        return any(_truthy(_eval(v, env)) for v in node.values)
    if isinstance(node, ast.UnaryOp):
        v = _eval(node.operand, env)
        if isinstance(node.op, ast.Not):
            return False if v is MISSING else not _truthy(v)     # "not <missing>" is still unknown -> False
        return MISSING if not isinstance(v, (int, float)) or isinstance(v, bool) else -v
    if isinstance(node, ast.BinOp):
        a, b = _eval(node.left, env), _eval(node.right, env)
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (a, b)):
            return MISSING
        op = node.op
        if isinstance(op, ast.Div):
            return MISSING if b == 0 else a / b
        return a + b if isinstance(op, ast.Add) else a - b if isinstance(op, ast.Sub) else a * b
    if isinstance(node, ast.Compare):
        left = _eval(node.left, env)
        for op, right_node in zip(node.ops, node.comparators):
            right = _eval(right_node, env)
            if not _cmp(op, left, right):
                return False
            left = right
        return True
    raise RuleError(f"unsupported {type(node).__name__}")


def _truthy(v):
    return False if v is MISSING else bool(v)


def _cmp(op, a, b):
    if isinstance(op, (ast.Eq, ast.NotEq)):
        if a is MISSING or (b is MISSING):
            # comparing against an explicit null/false still works: "restore.enabled != false" with a missing value
            # is unknown -> False; "x == null" is true only when x was given as None, which facts never do
            return False
        return (a == b) if isinstance(op, ast.Eq) else (a != b)
    if isinstance(op, (ast.In, ast.NotIn)):
        if a is MISSING or b is MISSING or not isinstance(b, (str, list, tuple, dict)):
            return False
        return (a in b) if isinstance(op, ast.In) else (a not in b)
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (a, b)):
        return False
    return {ast.Lt: a < b, ast.LtE: a <= b, ast.Gt: a > b, ast.GtE: a >= b}[type(op)]


def evaluate(text: str, env: dict) -> bool:
    return _truthy(_eval(compile_expr(text), env))


# ------------------------------------------------------------------ facts -> rule environment
def derived(f: dict) -> dict:
    """Numbers worked out for the rules (the 'd.' names)."""
    live, hist = f.get("live") or {}, f.get("history") or {}
    fans = [x for x in live.get("fans") or [] if isinstance(x.get("rpm"), (int, float))]
    drives = (f.get("disk") or {}).get("drives") or []
    procs = f.get("procs") or []
    gpus = ((f.get("hw") or {}).get("gpus") or [])
    ages = [(g.get("driver") or {}) for g in gpus if (g.get("driver") or {}).get("age_days") is not None]
    newest = min(ages, key=lambda d: d["age_days"]) if ages else {}
    crash = (f.get("crash") or {}).get("recent") or []
    bsod = next((c for c in crash if c.get("type") == "bsod"), None)
    plan = str((f.get("tweaks") or {}).get("power_plan") or "")
    top = max(procs, key=lambda p: p.get("cpu_pct") or 0) if procs else {}
    topm = max(procs, key=lambda p: p.get("mem_mb") or 0) if procs else {}
    restore = f.get("restore") or {}
    peak = lambda k: max([v for v in ((live.get(k)), ((hist.get(k) or {}).get("max"))) if isinstance(v, (int, float))], default=None)  # noqa: E731
    return {"fans_at_zero": sum(1 for x in fans if x["rpm"] == 0), "fans_total": len(fans),
            "drives_bad": sum(1 for d in drives if d.get("verdict") == "Bad"),
            "drives_caution": sum(1 for d in drives if d.get("verdict") == "Caution"),
            "gpu_driver_age_days": newest.get("age_days"), "gpu_driver_date": newest.get("date"),
            "last_bsod": (f"{bsod.get('bugcheck') or 'a blue screen'} {_ago(bsod.get('days_ago'))}" if bsod else None),
            "power_saver": ("saver" in plan.lower() or "economy" in plan.lower()) if plan else None,
            "top_cpu_pct": top.get("cpu_pct"), "top_cpu_name": top.get("name"),
            "top_mem_name": topm.get("name"), "top_mem_mb": topm.get("mem_mb"),
            "no_restore_point": (restore.get("enabled") is not False and restore.get("latest") is None) if restore else None,
            "cpu_peak": peak("cpu_temp"), "gpu_peak": peak("gpu_temp")}


def _ago(days):
    if days is None:
        return ""
    return "today" if days < 1 else "yesterday" if days < 2 else f"{int(days)} days ago"


def env_for(f: dict) -> dict:
    return {"hw": f.get("hw") or {}, "live": f.get("live") or {}, "disk": f.get("disk") or {}, "crash": f.get("crash") or {},
            "fans": f.get("fans") or {}, "tweaks": f.get("tweaks") or {}, "restore": f.get("restore") or {},
            "update": f.get("update") or {}, "hist": f.get("history") or {}, "d": derived(f)}


_FILL = re.compile(r"\{([a-z_]+(?:\.[a-z_0-9]+)*)\}")


def fill(text: str, env: dict) -> str:
    def one(m):
        v = env
        for part in m.group(1).split("."):
            v = v.get(part) if isinstance(v, dict) else None
        if isinstance(v, float):
            v = round(v) if abs(v) >= 10 else round(v, 1)
        return "?" if v is None else str(v)
    return _FILL.sub(one, str(text))


def run(f: dict, rules=None) -> list[dict]:
    """Findings, most serious first. Each: id, severity, state, title, say, details, tool, args, page."""
    env = env_for(f)
    out = []
    for r in rules if rules is not None else load():
        try:
            hit = evaluate(r["when"], env)
        except RuleError:
            log.exception("rule %s", r.get("id"))
            continue
        if not hit:
            continue
        out.append({"id": "rule." + r["id"], "rule": r["id"], "severity": r["severity"], "state": STATE[r["severity"]],
                    "title": fill(r["title_simple"], env), "say": fill(r["explain_simple"], env),
                    "details": fill(r["details_advanced"], env), "tool": r.get("suggested_tool"),
                    "args": r.get("args") or {}, "page": r.get("page")})
    order = {s: i for i, s in enumerate(SEVERITIES)}
    out.sort(key=lambda x: order[x["severity"]])
    return out
