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
