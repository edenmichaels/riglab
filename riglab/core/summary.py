"""Monthly health summary (Home card): built only from what RigLab already keeps on this PC - health history,
Change history and clean-ups. Nothing is sent anywhere."""
from __future__ import annotations

import time

DAY = 86400
CLEAN_KINDS = ("junk", "update_cache", "recycle", "storage")


def _gb(b: float) -> str:
    return f"{b / 1e9:.1f} GB" if b >= 1e8 else f"{b / 1e6:.0f} MB"


def monthly(health_history: list[dict], changes: list[dict], now: float | None = None) -> dict:
    now = time.time() if now is None else now
    since = now - 30 * DAY
    checks = sorted((h for h in health_history if h.get("time", 0) >= since and isinstance(h.get("score"), (int, float))),
                    key=lambda h: h["time"])
    ch = [c for c in changes if c.get("time", 0) >= since]
    you = [c for c in ch if c.get("source") != "undo" and c.get("kind") not in CLEAN_KINDS]
    undone = sum(1 for c in ch if c.get("source") == "undo")
    freed = sum(float((c.get("after") or {}).get("bytes") or 0) for c in ch if c.get("kind") in CLEAN_KINDS and c.get("ok", True))
    first_seen = min([h["time"] for h in health_history if "time" in h] + [c["time"] for c in changes if "time" in c], default=now)
    out = {"days": 30, "checks": len(checks), "changes": len(you), "undone": undone, "freed_bytes": freed,
           "freed": _gb(freed) if freed else "", "enough": now - first_seen >= 3 * DAY and len(checks) >= 1}
    if checks:
        out.update(score=round(checks[-1]["score"]), score_change=round(checks[-1]["score"] - checks[0]["score"]),
                   points=[[h["time"], h["score"]] for h in checks])
    lines = []
    if checks:
        d = out["score_change"]
        lines.append(f"Health score {out['score']}/100" + ("" if len(checks) < 2 or not d else f" ({'up' if d > 0 else 'down'} {abs(d)})"))
    lines.append(f"{len(you)} change{'s' if len(you) != 1 else ''} made, {undone} undone" if you or undone else "No changes made")
    if freed:
        lines.append(f"{out['freed']} cleaned up")
    out["lines"] = lines
    out["state"] = "none" if not checks else ("good" if out["score"] >= 80 else "warn" if out["score"] >= 55 else "bad")
    return out
