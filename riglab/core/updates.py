"""Signed auto-updates. Off by default; nothing is downloaded unless the user turns it on or clicks Check now.

The release workflow publishes update.json next to the installer:
    {"version": "3.13.0", "notes": "plain-English notes", "url": "https://github.com/.../RigLab-Setup-3.13.0.exe",
     "sha256": "...", "size": 123, "published": "2026-11-29", "sig": "<base64 Ed25519 signature>"}
The signature covers the JSON of every other field (sorted keys, no spaces), with UPDATE_KEYS built into the app,
so a changed manifest or installer is refused. The installer itself is also code-signed once a certificate is set
up (docs/CODE-SIGNING.md). Offline? Nothing happens and RigLab works as normal.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

from .config import APP_VERSION

MANIFEST_URL = "https://github.com/edenmichaels/riglab/releases/latest/download/update.json"
UPDATE_KEYS: list[str] = []          # public key(s), from tools/gen_license_keypair.py (a separate pair is best)
SNOOZE_DAYS = 7


def parse_version(v: str) -> tuple:
    try:
        return tuple(int(x) for x in str(v).lstrip("v").split("-")[0].split("."))
    except ValueError:
        return (0,)


def canonical(d: dict) -> bytes:
    return json.dumps({k: v for k, v in d.items() if k != "sig"}, sort_keys=True, separators=(",", ":")).encode()


def verify(manifest: dict, keys: list[str] | None = None) -> bool:
    keys = UPDATE_KEYS if keys is None else keys
    if not keys or not isinstance(manifest, dict) or not manifest.get("sig"):
        return False
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        sig = base64.b64decode(manifest["sig"])
    except Exception:  # noqa: BLE001
        return False
    for k in keys:
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(k)).verify(sig, canonical(manifest))
            return True
        except Exception:  # noqa: BLE001
            continue
    return False


def newer(manifest: dict, current: str = APP_VERSION) -> bool:
    return parse_version(manifest.get("version", "0")) > parse_version(current)


class Updater:
    def __init__(self, state: dict | None = None, fetch=None):
        self.state = state if state is not None else {}
        self.fetch = fetch or self._fetch
        self.found: dict | None = None
        self.busy = False
        self.msg = ""
        self.progress = 0.0
        self.file = None

    @staticmethod
    def _fetch(url: str) -> dict:
        req = urllib.request.Request(url, headers={"User-Agent": "RigLab/" + APP_VERSION})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read(200_000))

    def check(self, manual: bool = False) -> dict:
        """Returns {"available": bool, "version", "notes", "msg"}. Never raises."""
        try:
            m = self.fetch(MANIFEST_URL)
        except Exception:  # noqa: BLE001
            return {"available": False, "msg": "Couldn't check for updates - you may be offline. RigLab works as normal."}
        self.state["last_check"] = time.time()
        if not verify(m):
            return {"available": False, "msg": "The update information wasn't signed correctly, so RigLab ignored it."}
        if not newer(m):
            return {"available": False, "msg": f"You have the latest version ({APP_VERSION})."}
        if not manual and self.state.get("snooze_version") == m["version"] and time.time() < self.state.get("snooze_until", 0):
            return {"available": False, "snoozed": True, "msg": ""}
        self.found = m
        return {"available": True, "version": m["version"], "notes": m.get("notes", ""), "size": m.get("size"),
                "msg": f"RigLab {m['version']} is ready to download."}

    def later(self):
        if self.found:
            self.state.update(snooze_version=self.found["version"], snooze_until=time.time() + SNOOZE_DAYS * 86400)

    def download(self):
        if not self.found or self.busy:
            return
        self.busy, self.progress, self.msg = True, 0.0, "Downloading…"
        threading.Thread(target=self._download, daemon=True).start()

    def _download(self):
        m = self.found
        try:
            path = os.path.join(tempfile.gettempdir(), f"RigLab-Setup-{m['version']}.exe")
            h = hashlib.sha256()
            req = urllib.request.Request(m["url"], headers={"User-Agent": "RigLab/" + APP_VERSION})
            with urllib.request.urlopen(req, timeout=30) as r, open(path, "wb") as f:
                total = int(r.headers.get("Content-Length") or m.get("size") or 0)
                got = 0
                while chunk := r.read(1 << 16):
                    f.write(chunk)
                    h.update(chunk)
                    got += len(chunk)
                    self.progress = got / total if total else 0
            if h.hexdigest() != m.get("sha256"):
                os.remove(path)
                raise ValueError("the download didn't match the signed update - it was deleted")
            self.file, self.msg = path, "Ready to install. RigLab will close, update, and open again."
        except Exception as e:  # noqa: BLE001
            self.msg = f"Download failed: {e}. Nothing was changed."
        finally:
            self.busy = False

    def install(self) -> bool:
        """Runs the verified installer (it closes RigLab, updates in place and keeps settings)."""
        if not self.file or sys.platform != "win32":
            return False
        subprocess.Popen([self.file, "/SILENT", "/NORESTART", "/SUPPRESSMSGBOXES"], close_fds=True)
        return True
