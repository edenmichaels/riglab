"""Make Installer/update.json for RigLab's signed auto-updates (run by the release workflow).

    UPDATE_SIGNING_KEY=<base64 private key> python tools/make_update_manifest.py Installer/RigLab-Setup-3.13.0.exe

The notes are the "NEW IN <version>" section of README.txt, in plain English. The public half of the key goes in
UPDATE_KEYS in riglab/core/updates.py (make the pair with tools/gen_license_keypair.py - use a separate pair).
"""
import base64
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from riglab.core.config import APP_VERSION  # noqa: E402
from riglab.core.updates import canonical  # noqa: E402

exe = Path(sys.argv[1])
notes = ""
m = re.search(rf"NEW IN {re.escape(APP_VERSION)}\n(.*?)(?:\nNEW IN |\Z)", (ROOT / "README.txt").read_text(encoding="utf-8"), re.S)
if m:
    notes = "\n".join(line.strip() for line in m.group(1).strip().splitlines())[:4000]
man = {"version": APP_VERSION, "notes": notes, "published": time.strftime("%Y-%m-%d"), "size": exe.stat().st_size,
       "sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
       "url": f"https://github.com/edenmichaels/riglab/releases/download/v{APP_VERSION}/{exe.name}"}
key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(os.environ["UPDATE_SIGNING_KEY"]))
man["sig"] = base64.b64encode(key.sign(canonical(man))).decode()
out = exe.parent / "update.json"
out.write_text(json.dumps(man, indent=1), encoding="utf-8")
print("wrote", out)
