-- RigLab licence server database (Cloudflare D1). Create with:
--   npx wrangler d1 execute riglab-licences --remote --file=schema.sql
CREATE TABLE IF NOT EXISTS licences (
  id TEXT PRIMARY KEY,                -- the licence key RIGL-XXXX-...
  email TEXT NOT NULL,
  plan TEXT NOT NULL,                 -- subscription | lifetime | trial
  status TEXT NOT NULL,               -- active | past_due | canceled | refunded
  stripe_customer TEXT,
  stripe_subscription TEXT,
  expires_at INTEGER,                 -- unix time; NULL for lifetime
  created INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS licences_email ON licences(email);
CREATE INDEX IF NOT EXISTS licences_sub ON licences(stripe_subscription);
CREATE INDEX IF NOT EXISTS licences_customer ON licences(stripe_customer);
CREATE TABLE IF NOT EXISTS activations (
  licence_id TEXT NOT NULL, machine_id TEXT NOT NULL, machine_name TEXT, last_seen INTEGER,
  PRIMARY KEY (licence_id, machine_id)
);
CREATE TABLE IF NOT EXISTS trials (email TEXT NOT NULL, machine_id TEXT NOT NULL, started INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS trials_email ON trials(email);
CREATE INDEX IF NOT EXISTS trials_machine ON trials(machine_id);
CREATE TABLE IF NOT EXISTS stripe_events (id TEXT PRIMARY KEY, type TEXT, received INTEGER);
CREATE TABLE IF NOT EXISTS reports (kind TEXT, app TEXT, body TEXT, received INTEGER);
-- RigLab Assistant (3.17): monthly allowance, rate limits, spend, and a log of counts/timings only (no message text)
CREATE TABLE IF NOT EXISTS usage (who TEXT NOT NULL, month TEXT NOT NULL, conversations INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (who, month));
CREATE TABLE IF NOT EXISTS conversations (id TEXT NOT NULL, who TEXT NOT NULL, month TEXT NOT NULL, calls INTEGER NOT NULL DEFAULT 0, started INTEGER, PRIMARY KEY (id, who));
CREATE TABLE IF NOT EXISTS rate (key TEXT NOT NULL, window INTEGER NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (key, window));
CREATE TABLE IF NOT EXISTS spend (month TEXT PRIMARY KEY, usd REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS ai_log (t INTEGER, model TEXT, why TEXT, status INTEGER, ms INTEGER, usd REAL, input_tokens INTEGER,
  output_tokens INTEGER, cache_read INTEGER, cache_write INTEGER);
