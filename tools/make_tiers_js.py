"""Copy riglab/tiers.json into riglab/web/js/tiers.js for the browser demo (the real app reads tiers.json through
license_status). Run after editing tiers.json:  python tools/make_tiers_js.py   (a test checks they match)."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
t = json.loads((root / "riglab" / "tiers.json").read_text(encoding="utf-8"))
(root / "riglab" / "web" / "js" / "tiers.js").write_text(
    "/* generated from riglab/tiers.json by tools/make_tiers_js.py - edit tiers.json, not this file */\n"
    "window.DEMO_TIERS = " + json.dumps(t, indent=1) + ";\n", encoding="utf-8")
