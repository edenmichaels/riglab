// node --test server/test   (Node 20+; also run by tests/test_launch.py to check Python accepts these tokens)
import assert from "node:assert/strict";
import { test } from "node:test";
import { canonical, importSigningKey, makeKey, signToken, tokenPayload, verifyStripe, b64 } from "../src/lib.js";

test("keys look right and avoid look-alike letters", () => {
  const k = makeKey();
  assert.match(k, /^RIGL-[2-9A-HJKMNP-Z]{4}(-[2-9A-HJKMNP-Z]{4}){3}$/);
});

test("subscription tokens last a week with 21 days offline grace; lifetime never expires", () => {
  const t = 1_800_000_000;
  const sub = tokenPayload({ id: "K", plan: "subscription", expires_at: t + 30 * 86400 }, "M", t);
  assert.equal(sub.expires_at, t + 7 * 86400);
  assert.equal(sub.offline_grace_until, sub.expires_at + 21 * 86400);
  const ending = tokenPayload({ id: "K", plan: "subscription", expires_at: t + 86400 }, "M", t);
  assert.equal(ending.expires_at, t + 86400);
  assert.equal(tokenPayload({ id: "K", plan: "lifetime" }, "M", t).expires_at, null);
});

test("stripe signatures: good passes, edited body / old timestamp fail", async () => {
  const secret = "whsec_test", body = '{"id":"evt_1"}', t = 1_800_000_000;
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(`${t}.${body}`)));
  const hdr = `t=${t},v1=` + [...mac].map((b) => b.toString(16).padStart(2, "0")).join("");
  assert.equal(await verifyStripe(body, hdr, secret, t), true);
  assert.equal(await verifyStripe(body + " ", hdr, secret, t), false);
  assert.equal(await verifyStripe(body, hdr, secret, t + 3600), false);
  assert.equal(await verifyStripe(body, "", secret, t), false);
});

test("canonical JSON matches Python's sort_keys + compact separators", () => {
  assert.equal(canonical({ b: 1, a: "x", sig: "zz" }), '{"a":"x","b":1}');
});

test("signs a token (printed for the Python cross-check)", async () => {
  const raw = new Uint8Array(32).fill(7);
  const k = await importSigningKey(b64(raw));
  const tok = await signToken({ v: 1, license_id: "RIGL-TEST", plan: "lifetime", machine_id: "abc", issued_at: 1_800_000_000, expires_at: null }, k);
  assert.ok(tok.split(".").length === 2);
  if (process.env.PRINT_TOKEN) console.log("TOKEN=" + tok);
});
