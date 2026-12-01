"""Copy RigLab Assistant's instructions and the list of RigLab's tool names into the server.

The server (server/src/assistant.js) sends the instructions to the AI itself, so the app can't change them, and it
only forwards RigLab's own tools. Run after editing riglab/assistant/system_prompt.md or adding a tool:

    python tools/export_assistant.py

tests/test_assistant.py fails if server/src/assistant_data.js is out of date.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PROMPT = ROOT / "riglab" / "assistant" / "system_prompt.md"
OUT = ROOT / "server" / "src" / "assistant_data.js"


def prompt_text() -> tuple[str, str]:
    raw = PROMPT.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*version:\s*([\w.-]+)\s*-->", raw)
    version = m.group(1) if m else "unversioned"
    text = re.sub(r"<!--.*?-->", "", raw, flags=re.S).strip()
    return version, text


def build() -> str:
    from riglab.tools.catalog import REGISTRY
    version, text = prompt_text()
    names = sorted(t.name for t in REGISTRY.all())
    return ("// Made by tools/export_assistant.py - don't edit by hand.\n"
            f"export const PROMPT_VERSION = {json.dumps(version)};\n"
            f"export const SYSTEM_PROMPT = {json.dumps(text, ensure_ascii=False)};\n"
            f"export const TOOL_NAMES = {json.dumps(names)};\n")


if __name__ == "__main__":
    OUT.write_text(build(), encoding="utf-8", newline="\n")
    print("wrote", OUT.relative_to(ROOT))
