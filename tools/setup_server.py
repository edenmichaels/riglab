"""One-click Cloudflare setup for the RigLab server (licences + RigLab Assistant). Run by the
"Set up server" GitHub workflow - not by hand.

It only needs CLOUDFLARE_API_TOKEN. It is safe to run again: anything that already exists is kept.
  1. finds your Cloudflare account
  2. makes the database (riglab-licences) and your free workers.dev address, if they don't exist yet
  3. writes the account id and database id into server/wrangler.toml (neither is secret)
  4. makes the licence signing keys, ONLY if the server doesn't have them yet:
       private key -> written to a temporary file the workflow puts straight into Cloudflare as a secret
                      (never printed, never committed, never stored on GitHub)
       public key  -> riglab/core/license.py PUBLIC_KEYS (safe to publish) and a Cloudflare secret
  5. writes the server address into riglab/core/licclient.py SERVER
Outputs for the workflow go to $GITHUB_OUTPUT.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.cloudflare.com/client/v4"
TOML = ROOT / "server" / "wrangler.toml"
LICENSE = ROOT / "riglab" / "core" / "license.py"
CLIENT = ROOT / "riglab" / "core" / "licclient.py"


def cf(method, path, token, body=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:                         # noqa: S310
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(e.read())
        except ValueError:
            d = {}
        return {"success": False, "status": e.code, "errors": d.get("errors") or [{"message": str(e)}]}


def fail(msg):
    print("::error::" + msg)
    sys.exit(1)


def out(k, v):
    p = os.environ.get("GITHUB_OUTPUT")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"{k}={v}\n")
    print(f"{k} = {v}")


def toml_set(text, key, value, after):
    line = f'{key} = "{value}"'
    if re.search(rf"^{key}\s*=", text, re.M):
        return re.sub(rf"^{key}\s*=.*$", line, text, count=1, flags=re.M)
    return re.sub(rf"^({after}\s*=.*)$", rf"\1\n{line}", text, count=1, flags=re.M)


def main():
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not token:
        fail("The CLOUDFLARE_API_TOKEN secret is missing. Add it in GitHub → Settings → Secrets and variables → Actions.")
    toml = TOML.read_text(encoding="utf-8")
    worker = re.search(r'^name\s*=\s*"([^"]+)"', toml, re.M).group(1)
    db_name = re.search(r'^database_name\s*=\s*"([^"]+)"', toml, re.M).group(1)

    # 1. the account
    accs = cf("GET", "/accounts", token)
    if not accs.get("success") or not accs.get("result"):
        fail("Cloudflare didn't accept the token, or it can't see your account. Make the token again with the permissions "
             "in docs/ai/SETUP-FOR-EDEN.md (Account Settings: Read, Workers Scripts: Edit, D1: Edit).")
    want = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    tv = cf("GET", "/user/tokens/verify", token)
    print("Token check:", (tv.get("result") or {}).get("status") or tv.get("errors"))
    print(f"The token can see {len(accs['result'])} account(s)")
    for a in accs["result"]:
        av = cf("GET", f"/accounts/{a['id']}/tokens/verify", token)
        print("Account token check:", (av.get("result") or {}).get("status") or av.get("errors"))
        w = cf("GET", f"/accounts/{a['id']}/workers/scripts", token)
        print("  Workers access:", "OK" if w.get("success") else w.get("errors"))
    # use the account the token can actually make databases in (an invited / shared account can show up too)
    order = sorted(accs["result"], key=lambda a: a["id"] != want)
    acc, dbs = order[0], None
    for a in order:
        r = cf("GET", f"/accounts/{a['id']}/d1/database?name={db_name}", token)
        print(f"  account ending ...{a['id'][-4:]}: databases {'OK' if r.get('success') else r.get('errors')}")
        if r.get("success"):
            acc, dbs = a, r
            break
    acc_id = acc["id"]
    out("account_id", acc_id)

    # 2. the database
    dbs = dbs or {"success": False, "errors": r.get("errors")}
    if not dbs.get("success"):
        fail(f"Couldn't look at your databases (Cloudflare said: {dbs.get('errors')}). The token needs the "
             "D1: Edit permission - edit the token in Cloudflare (My Profile → API Tokens → ... → Edit), add it, save.")
    db = next((d for d in dbs.get("result") or [] if d.get("name") == db_name), None)
    if not db:
        made = cf("POST", f"/accounts/{acc_id}/d1/database", token, {"name": db_name})
        if not made.get("success"):
            fail(f"Couldn't make the database: {made.get('errors')}")
        db = made["result"]
        print("Made the database", db_name)
    db_id = db.get("uuid") or db.get("id")
    out("database_id", db_id)

    # ... and the free workers.dev address
    sub = cf("GET", f"/accounts/{acc_id}/workers/subdomain", token)
    name = ((sub.get("result") or {}).get("subdomain")) if sub.get("success") else None
    if not name:
        name = "riglab-" + hashlib.sha256(acc_id.encode()).hexdigest()[:6]
        made = cf("PUT", f"/accounts/{acc_id}/workers/subdomain", token, {"subdomain": name})
        if not made.get("success"):
            fail(f"Couldn't set up your free workers.dev address: {made.get('errors')}")
        print("Made the workers.dev address", name)
    server = f"https://{worker}.{name}.workers.dev"
    out("server", server)

    # 3. wrangler.toml (ids aren't secret)
    toml = toml_set(toml, "account_id", acc_id, "compatibility_date")
    toml = re.sub(r'^database_id\s*=.*$', f'database_id = "{db_id}"', toml, count=1, flags=re.M)
    TOML.write_text(toml, encoding="utf-8", newline="\n")

    # 4. licence signing keys - only if the server doesn't have them yet
    secrets = cf("GET", f"/accounts/{acc_id}/workers/scripts/{worker}/secrets", token)
    have = {s.get("name") for s in (secrets.get("result") or [])} if secrets.get("success") else set()
    lic = LICENSE.read_text(encoding="utf-8")
    current = re.search(r"^PUBLIC_KEYS: list\[str\] = \[(.*?)\]", lic, re.M | re.S)
    committed = re.findall(r'"([A-Za-z0-9+/=]{40,})"', current.group(1)) if current else []
    tmp = Path(os.environ.get("RUNNER_TEMP", "/tmp"))
    if "LICENSE_SIGNING_KEY" in have and committed:
        print("The server already has its licence signing key - keeping it.")
        out("new_keys", "false")
    else:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        k = Ed25519PrivateKey.generate()
        raw = serialization.Encoding.Raw
        priv = base64.b64encode(k.private_bytes(raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())).decode()
        pub = base64.b64encode(k.public_key().public_bytes(raw, serialization.PublicFormat.Raw)).decode()
        print("::add-mask::" + priv)
        (tmp / "license_private").write_text(priv, encoding="utf-8")
        (tmp / "license_public").write_text(pub, encoding="utf-8")
        lic = re.sub(r"^PUBLIC_KEYS: list\[str\] = \[.*?\]", f'PUBLIC_KEYS: list[str] = ["{pub}"]', lic, count=1, flags=re.M | re.S)
        LICENSE.write_text(lic, encoding="utf-8", newline="\n")
        out("new_keys", "true")
        print("Made new licence signing keys. The private key goes straight into Cloudflare and is not kept anywhere else.")
    if committed and "LICENSE_SIGNING_KEY" in have:
        (tmp / "license_public").write_text(committed[0], encoding="utf-8")

    # 5. the address RigLab talks to
    cl = CLIENT.read_text(encoding="utf-8")
    cl = re.sub(r'^SERVER = ".*"', f'SERVER = "{server}"', cl, count=1, flags=re.M)
    CLIENT.write_text(cl, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
