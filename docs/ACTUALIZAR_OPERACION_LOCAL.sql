-- Aplicar una vez como propietario del esquema V9, después de respaldar la base.
BEGIN;

ALTER TABLE email_outbox ADD COLUMN IF NOT EXISTS next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now();
ALTER TABLE email_outbox ADD COLUMN IF NOT EXISTS claim_id UUID;
ALTER TABLE email_outbox ADD COLUMN IF NOT EXISTS claim_until TIMESTAMPTZ;
CREATE INDEX IF NOT EXISTS idx_email_outbox_pending ON email_outbox(next_attempt_at, created_at) WHERE status='pending';
CREATE INDEX IF NOT EXISTS idx_email_outbox_sending ON email_outbox(claim_until) WHERE status='sending';

CREATE TABLE IF NOT EXISTS local_accounts (
    uid TEXT PRIMARY KEY REFERENCES users(uid) ON DELETE CASCADE,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS local_sessions (
    token_hash TEXT PRIMARY KEY,
    uid TEXT NOT NULL REFERENCES local_accounts(uid) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_local_sessions_expiry ON local_sessions(expires_at);

COMMIT;
