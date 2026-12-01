"""Talks to the RigLab licence server (server/ in this repo). Only used when the user clicks a licence button, or
for the quiet re-check of a subscription about once a week. Everything here fails softly: no internet just means
"try again later" - the signed licence file on disk keeps working through the offline grace period.

What is sent: the licence key or email the user typed, a one-way hash of this PC (license.machine_id - no serial
numbers) and the PC's name (so the user can tell their PCs apart when removing one). Nothing else.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from . import license as lic

# Set when the server is deployed (docs/LAUNCH-GUIDE.md step 5). Empty = online licence features say "not set up".
SERVER = "https://riglab-licences.riglab-da38ac.workers.dev"
RECHECK_DAYS = 7
TIMEOUT = 15


class ServerError(Exception):
    """A friendly message for the user."""


def _post(path: str, body: dict, server: str | None = None) -> dict:
    base = (SERVER if server is None else server).rstrip("/")
    if not base:
        raise ServerError("Online licences aren't set up in this build yet.")
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "RigLab"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read() or b"{}").get("error")
        except ValueError:
            msg = None
        raise ServerError(msg or f"The licence server said no ({e.code}).") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ServerError("Couldn't reach the licence server - check your internet and try again. "
                          "RigLab keeps working meanwhile.") from e


class Client:
    def __init__(self, store: lic.LicenseStore | None = None, server: str | None = None, post=None):
        self.store = store or lic.LicenseStore()
        self.server = server
        self._post = post or (lambda path, body: _post(path, body, self.server))

    def _me(self) -> dict:
        return {"machine_id": lic.machine_id(), "machine_name": lic.machine_name()}

    def _keep(self, r: dict) -> dict:
        tok = r.get("token")
        if tok:
            lic.verify_token(tok)            # never store something that doesn't check out
            self.store.save_token(tok)
            self.store.set_meta(last_check=time.time(), key=r.get("key") or self.store.meta().get("key"))
        return r

    def activate(self, key: str) -> dict:
        key = (key or "").strip().upper()
        if len(key) < 8:
            raise ServerError("That doesn't look like a licence key - it's in your purchase email.")
        return self._keep(self._post("/v1/activate", {"key": key, **self._me()}))

    def start_trial(self, email: str) -> dict:
        if "@" not in (email or ""):
            raise ServerError("Type your email so your trial can be found again later.")
        return self._keep(self._post("/v1/trial", {"email": email.strip(), **self._me()}))

    def restore(self, email: str) -> dict:
        """Emails the user their key(s). Same reply whether or not the email has a licence (privacy)."""
        if "@" not in (email or ""):
            raise ServerError("Type the email you bought RigLab with.")
        return self._post("/v1/restore", {"email": email.strip()})

    def refresh(self) -> dict:
        key = self.store.meta().get("key")
        if not key:
            return {}
        return self._keep(self._post("/v1/refresh", {"key": key, **self._me()}))

    def deactivate(self, machine_id: str | None = None) -> dict:
        key = self.store.meta().get("key")
        mine = machine_id in (None, lic.machine_id())
        r = self._post("/v1/deactivate", {"key": key, "machine_id": machine_id or lic.machine_id()}) if key else {}
        if mine:
            self.store.clear()
        return r

    def devices(self) -> list[dict]:
        key = self.store.meta().get("key")
        return self._post("/v1/devices", {"key": key, **self._me()}).get("devices", []) if key else []

    def checkout_url(self, plan: str, email: str = "") -> str:
        return self._post("/v1/checkout", {"plan": plan, "email": email, **self._me()})["url"]

    def portal_url(self) -> str:
        return self._post("/v1/portal", {"key": self.store.meta().get("key"), **self._me()})["url"]

    def due_for_recheck(self, now: float | None = None) -> bool:
        m = self.store.meta()
        now = time.time() if now is None else now
        return bool(m.get("key")) and now - float(m.get("last_check") or 0) > RECHECK_DAYS * lic.DAY
