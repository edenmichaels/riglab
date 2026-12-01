"""Every function the screens call on App.api must exist in riglab/api.py (the real app), not just in demo.js.
(3.14 lost light_set and friends this way: preview mode kept working, the real Lighting page didn't.)"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "riglab" / "web" / "js"


def test_every_screen_call_exists_in_the_real_api():
    import inspect
    from riglab.api import Api
    api = {n for n, _ in inspect.getmembers(Api, inspect.isfunction) if not n.startswith("_")}
    missing = {}
    for f in WEB.glob("*.js"):
        if f.name == "demo.js":
            continue
        for name in re.findall(r"App\.api\.([a-z_]\w*)\s*\(", f.read_text(encoding="utf-8")):
            if name not in api:
                missing.setdefault(name, set()).add(f.name)
    assert not missing, f"screens call functions the real app doesn't have: {missing}"
