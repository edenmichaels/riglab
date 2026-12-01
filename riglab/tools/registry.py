"""One tool registry for RigLab's buttons AND RigLab Assistant (3.17).

Every RigLab capability is registered here exactly once (the list itself is in catalog.py). A tool says what it
does in plain words, what the AI should know about it, which arguments it takes (a JSON Schema with limits on
every number), whether it only LOOKS (kind="read") or CHANGES something (kind="action"), how risky it is, whether
it needs a restore point, how to undo it, which plan it needs and which hardware.

Safety lives in code, not in the AI's instructions:
  * arguments are checked against the schema before anything runs - out-of-range values are refused with a plain
    reason (the assistant gets that reason back as the tool result)
  * the buttons go through the same checks: guard_api() wraps the Api methods the screens call, so a value the
    registry refuses can't sneak in through a button either ("hard" limits - the vendor-safe range)
  * action tools only run after the person clicks Do it (the assistant never calls run() for an action by itself;
    see assistant/session.py), and Medium/High risk follows RigLab's restore-point rule
"""
from __future__ import annotations

import functools
import inspect
import logging
import math
import types
from dataclasses import dataclass, field
from typing import Any, Callable

log = logging.getLogger(__name__)

KINDS = ("read", "action")
RISKS = ("none", "low", "medium", "high")
TIERS = ("free", "pro")


class ToolError(Exception):
    """A plain-language reason a tool can't run (goes back to the person and to the AI)."""


@dataclass
class Tool:
    name: str
    title_simple: str                       # what a person sees: "Change how fast your fans spin"
    description_for_ai: str                 # what it does, when to use it, when NOT to
    input_schema: dict
    kind: str                               # read | action
    risk: str = "none"                      # none | low | medium | high
    handler: Callable[[Any, dict], Any] | None = None
    needs_restore_point: bool = False
    reversible: bool = False
    undo: str = ""                          # plain words: how to put it back
    undo_handler: Callable[[Any, dict, Any], Any] | None = None
    tier: str = "free"                      # free | pro
    feature: str | None = None              # licence feature (riglab/tiers.json) when tier == "pro"
    hardware: Callable[[Any], bool] | None = None   # None = works everywhere; else ctx -> bool
    hardware_note: str = ""                 # plain words: what it needs ("an NVIDIA or AMD graphics card")
    status_line: str = ""                   # "Checking your temperatures…" shown while a read tool runs
    ui_method: str | None = None            # the Api method the buttons call (it goes through guard_api)
    ui_hard: dict | None = None             # hard limits for the button path, keyed by the Api method's argument names
    simple_view: bool = True                # False = never offered in Simple view (e.g. anything near voltages)
    long_running: bool = False              # starts something that runs for a while (stress test, benchmark)
    tags: tuple = field(default_factory=tuple)

    def check(self) -> list[str]:
        """Problems with the definition itself (the coverage test fails on any)."""
        bad = []
        if self.kind not in KINDS:
            bad.append("kind")
        if self.risk not in RISKS:
            bad.append("risk")
        if self.tier not in TIERS:
            bad.append("tier")
        if not self.title_simple or not self.description_for_ai or len(self.description_for_ai) < 40:
            bad.append("description")
        if not isinstance(self.input_schema, dict) or self.input_schema.get("type") != "object":
            bad.append("schema")
        for p, s in _walk_numbers(self.input_schema):
            if "minimum" not in s or "maximum" not in s:
                bad.append(f"no min/max on {p}")
        if self.kind == "action" and self.risk == "none" and not self.tags.count("safe_action"):
            bad.append("an action must have a risk level above none (or be tagged safe_action)")
        if self.kind == "action" and self.reversible and not self.undo:
            bad.append("reversible but no undo wording")
        if self.tier == "pro" and not self.feature:
            bad.append("pro tool without a licence feature")
        if self.handler is None:
            bad.append("handler")
        if self.risk in ("medium", "high") and not self.needs_restore_point:
            bad.append("medium/high risk must follow the restore-point rule")
        return bad


def _walk_numbers(schema, path="args"):
    if not isinstance(schema, dict):
        return
    t = schema.get("type")
    if t in ("number", "integer"):
        yield path, schema
    for k, s in (schema.get("properties") or {}).items():
        yield from _walk_numbers(s, f"{path}.{k}")
    if isinstance(schema.get("items"), dict):
        yield from _walk_numbers(schema["items"], path + "[]")


# ------------------------------------------------------------------ argument checking (a small JSON Schema subset)
def validate(schema: dict, value, path: str = "") -> list[str]:
    """Plain-English problems with `value` (empty = fine). Supports: type, properties, required,
    additionalProperties=false, minimum/maximum, enum, minLength/maxLength, pattern-free strings, items,
    minItems/maxItems. Unknown keywords are ignored (never loosen anything)."""
    errs: list[str] = []
    name = path or "the request"
    t = schema.get("type")
    if t == "object":
        if not isinstance(value, dict):
            return [f"{name} should be a set of named values"]
        props = schema.get("properties") or {}
        for r in schema.get("required") or []:
            if r not in value or value[r] is None:
                errs.append(f"'{r}' is missing")
        if schema.get("additionalProperties") is False:
            for k in value:
                if k not in props:
                    errs.append(f"'{k}' isn't something this tool takes")
        for k, s in props.items():
            if k in value and value[k] is not None:
                errs += validate(s, value[k], k if not path else f"{path}.{k}")
        return errs
    if t == "array":
        if not isinstance(value, list):
            return [f"{name} should be a list"]
        if "minItems" in schema and len(value) < schema["minItems"]:
            errs.append(f"{name} needs at least {schema['minItems']} items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errs.append(f"{name} can have at most {schema['maxItems']} items")
        if isinstance(schema.get("items"), dict):
            for i, v in enumerate(value):
                errs += validate(schema["items"], v, f"{name}[{i}]")
        return errs
    if t in ("number", "integer"):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or (isinstance(value, float) and not math.isfinite(value)):
            return [f"{name} should be a number"]
        if t == "integer" and float(value) != int(value):
            return [f"{name} should be a whole number"]
        if "minimum" in schema and value < schema["minimum"]:
            errs.append(f"{name} = {value} is below the safe minimum of {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errs.append(f"{name} = {value} is above the safe maximum of {schema['maximum']}")
    elif t == "string":
        if not isinstance(value, str):
            return [f"{name} should be text"]
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errs.append(f"{name} is too long")
        if "minLength" in schema and len(value) < schema["minLength"]:
            errs.append(f"{name} is too short")
    elif t == "boolean":
        if not isinstance(value, bool):
            return [f"{name} should be true or false"]
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{name} must be one of: " + ", ".join(map(str, schema["enum"])))
    return errs


# ------------------------------------------------------------------ the registry
class Registry:
    def __init__(self):
        self.tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> Tool:
        if tool.name in self.tools:
            raise ValueError(f"tool {tool.name} registered twice")
        self.tools[tool.name] = tool
        return tool

    def get(self, name: str) -> Tool | None:
        return self.tools.get(name)

    def all(self) -> list[Tool]:
        return list(self.tools.values())

    # -------------------------------------------------------------- what the AI may see
    def available(self, ctx, tool: Tool) -> tuple[bool, str]:
        """(usable here?, plain reason if not): hardware first, then plan."""
        if tool.hardware is not None:
            try:
                ok = bool(tool.hardware(ctx))
            except Exception:  # noqa: BLE001
                ok = False
            if not ok:
                return False, f"This PC doesn't have what it needs ({tool.hardware_note or 'hardware not found'})."
        if tool.tier == "pro" and not _has(ctx, tool.feature):
            return False, "This is a RigLab Pro feature."
        return True, ""

    def visible(self, ctx, view: str = "simple") -> list[Tool]:
        """Tools the assistant is offered: work on THIS PC's hardware, on THIS person's plan, in this view."""
        out = []
        for t in self.tools.values():
            if view == "simple" and not t.simple_view:
                continue
            if self.available(ctx, t)[0]:
                out.append(t)
        return out

    def definitions(self, ctx, view: str = "simple") -> list[dict]:
        """Claude tool definitions (name, description, input_schema) for this PC, plan and view."""
        return [{"name": t.name, "description": _ai_description(t), "input_schema": t.input_schema} for t in self.visible(ctx, view)]

    # -------------------------------------------------------------- running
    def check_args(self, tool: Tool, args: dict | None) -> list[str]:
        return validate(tool.input_schema, args if args is not None else {})

    def run(self, ctx, name: str, args: dict | None = None, *, source: str = "you", confirmed: bool = False):
        """Run a tool. Action tools need confirmed=True (the person clicked Do it); the assistant's loop never
        passes confirmed for an action on its own. Raises ToolError with a plain reason."""
        tool = self.tools.get(name)
        if tool is None:
            raise ToolError(f"There's no tool called {name!r}.")
        args = dict(args or {})
        accept_no_rp = bool(args.pop("_accept_no_restore_point", False))   # set by the card's own button, never by the AI
        bad = self.check_args(tool, args)
        if bad:
            raise ToolError("RigLab blocked this because " + "; ".join(bad) + ".")
        ok, why = self.available(ctx, tool)
        if not ok:
            raise ToolError(why)
        if tool.kind == "action" and not confirmed:
            raise ToolError("Changes only happen after you click Do it.")
        if tool.kind == "action" and tool.needs_restore_point:
            prep = getattr(ctx, "restore_prepare", None)
            d = prep(tool.risk.capitalize()) if prep else {"go": "proceed"}
            if d.get("go") == "block":
                raise ToolError(d.get("msg") or "No safety restore point, so this high-risk change was blocked.")
            if d.get("go") == "ask" and not accept_no_rp:
                raise ToolError((d.get("msg") or "There's no safety restore point.") + " Click Do it again if you still want to go ahead.")
        log.info("tool %s (%s) by %s", name, tool.kind, source)
        return tool.handler(ctx, args)


def _has(ctx, feature) -> bool:
    try:
        return bool(ctx._ent().has(feature))
    except Exception:  # noqa: BLE001 - no licence system (tests, mock) = Free
        return bool(getattr(ctx, "pro", False))


def _ai_description(t: Tool) -> str:
    bits = [t.description_for_ai.strip()]
    if t.kind == "action":
        bits.append(f"ACTION (risk: {t.risk}). Calling this does NOT change anything by itself: RigLab shows the "
                    "person a card and only runs it if they click Do it. Suggest one change at a time.")
        if t.reversible:
            bits.append("Undo: " + t.undo)
    else:
        bits.append("READ-ONLY: runs straight away, changes nothing.")
    return " ".join(bits)


# ------------------------------------------------------------------ the buttons go through the same checks
def guard_api(api, registry: Registry):
    """Wrap every Api method a tool names as its ui_method, so values from the screens are checked against the
    tool's hard limits before the real method runs. The real method stays the one place the logic lives."""
    wrapped = []
    for t in registry.all():
        if not t.ui_method or not hasattr(api, t.ui_method):
            continue
        fn = getattr(api, t.ui_method)
        if getattr(fn, "_registry_tool", None):
            continue
        orig = getattr(type(api), t.ui_method, None)
        if orig is None or not callable(orig):
            continue
        sig = inspect.signature(orig)
        hard = t.ui_hard

        def make(orig=orig, sig=sig, hard=hard, tool=t):
            def guarded(self_, *a, **kw):
                if hard:
                    try:
                        bound = sig.bind_partial(self_, *a, **kw).arguments
                    except TypeError:
                        bound = {}
                    bad = validate({"type": "object", "properties": hard}, {k: v for k, v in bound.items() if v is not None and k != "self"})
                    if bad:
                        log.warning("blocked %s: %s", tool.name, bad)
                        return {"ok": False, "error": "RigLab blocked this because " + "; ".join(bad) + "."}
                return orig(self_, *a, **kw)
            functools.update_wrapper(guarded, orig)       # same name, docstring and arguments for pywebview
            guarded._registry_tool = tool.name
            return types.MethodType(guarded, api)         # a real bound method, like the one it replaces
        setattr(api, t.ui_method, make())
        wrapped.append(t.ui_method)
    return wrapped
