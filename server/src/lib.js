// Pure helpers for the RigLab licence server (no Cloudflare or Stripe calls here, so they can be tested in Node).

const enc = new TextEncoder();

export const b64 = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes)));
export const b64url = (bytes) => b64(bytes).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
export const unb64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

// Ed25519 private keys are stored as the raw 32 bytes (tools/gen_license_keypair.py prints them base64).
// Web Crypto only imports private keys as PKCS#8, so wrap the raw bytes in the fixed PKCS#8 header.
const PKCS8_ED25519 = [0x30, 0x2e, 0x02, 0x01, 0x00, 0x30, 0x05, 0x06, 0x03, 0x2b, 0x65, 0x70, 0x04, 0x22, 0x04, 0x20];
export async function importSigningKey(rawB64) {
  const raw = unb64(rawB64);
  if (raw.length !== 32) throw new Error("LICENSE_SIGNING_KEY must be 32 bytes (base64)");
  const der = new Uint8Array([...PKCS8_ED25519, ...raw]);
  return crypto.subtle.importKey("pkcs8", der, { name: "Ed25519" }, false, ["sign"]);
}

// Token format checked by riglab/core/license.py: base64url(payload JSON) + "." + base64url(signature of those bytes)
export async function signToken(payload, key) {
  const body = enc.encode(JSON.stringify(payload));
  const sig = await crypto.subtle.sign({ name: "Ed25519" }, key, body);
  return b64url(body) + "." + b64url(sig);
}

export const DAY = 86400;
export const TOKEN_DAYS = 7;          // a subscription token lasts a week; the app re-checks weekly
export const GRACE_DAYS = 21;         // then works offline for 21 more days (must match riglab/tiers.json grace_days)

export function tokenPayload(lic, machineId, now = Math.floor(Date.now() / 1000)) {
  const base = { v: 1, license_id: lic.id, plan: lic.plan, machine_id: machineId, issued_at: now };
  if (lic.plan === "lifetime") return { ...base, expires_at: null };
  const exp = Math.min(lic.expires_at, now + TOKEN_DAYS * DAY);
  return { ...base, expires_at: exp, offline_grace_until: exp + GRACE_DAYS * DAY };
}

// Licence keys: RIGL-XXXX-XXXX-XXXX-XXXX from an alphabet without look-alike characters (no 0/O, 1/I/L)
const ALPHA = "23456789ABCDEFGHJKMNPQRSTUVWXYZ";
export function makeKey(rand = crypto.getRandomValues(new Uint8Array(16))) {
  let s = "";
  for (let i = 0; i < 16; i++) s += ALPHA[rand[i] % ALPHA.length];
  return "RIGL-" + s.match(/.{4}/g).join("-");
}
export const normKey = (k) => String(k || "").trim().toUpperCase().replace(/\s+/g, "");

// Stripe webhook signature: header "t=...,v1=..." = HMAC-SHA256(secret, `${t}.${rawBody}`), max 5 minutes old
export async function verifyStripe(rawBody, header, secret, now = Math.floor(Date.now() / 1000), tolerance = 300) {
  const parts = Object.fromEntries(String(header || "").split(",").map((p) => p.split("=")).filter((p) => p.length === 2).map(([k, v]) => [k.trim(), v]));
  const sigs = String(header || "").split(",").filter((p) => p.startsWith("v1=")).map((p) => p.slice(3));
  const t = Number(parts.t);
  if (!t || !sigs.length || Math.abs(now - t) > tolerance) return false;
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = new Uint8Array(await crypto.subtle.sign("HMAC", key, enc.encode(`${t}.${rawBody}`)));
  const hex = [...mac].map((b) => b.toString(16).padStart(2, "0")).join("");
  return sigs.some((s) => s.length === hex.length && [...s].reduce((a, c, i) => a | (c.charCodeAt(0) ^ hex.charCodeAt(i)), 0) === 0);
}

// Update manifest signing (same scheme as riglab/core/updates.py: sorted keys, no spaces, without "sig")
export function canonical(obj) {
  const o = Object.fromEntries(Object.entries(obj).filter(([k]) => k !== "sig").sort(([a], [b]) => (a < b ? -1 : 1)));
  return JSON.stringify(o);
}

export const validEmail = (e) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(e || "")) && String(e).length < 200;
