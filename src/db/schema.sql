CREATE TABLE IF NOT EXISTS rpa_runs (
  id           TEXT PRIMARY KEY,
  bot          TEXT NOT NULL,
  status       TEXT NOT NULL CHECK (status IN ('ok','fail','running')),
  step_failed  TEXT,
  error_type   TEXT,
  error_msg    TEXT,
  started_at   TIMESTAMP NOT NULL,
  finished_at  TIMESTAMP,
  duration_s   REAL,
  artifacts_path TEXT,
  deal_id      TEXT,
  metadata     TEXT
);
CREATE INDEX IF NOT EXISTS ix_runs_bot_started ON rpa_runs(bot, started_at DESC);
CREATE INDEX IF NOT EXISTS ix_runs_status ON rpa_runs(status);

CREATE TABLE IF NOT EXISTS alerts_sent (
  rule_id    TEXT,
  fired_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  payload    TEXT
);
