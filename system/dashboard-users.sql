-- Staff accounts for the dashboard. Run once as the postgres superuser:
--   sudo -u postgres psql -v ON_ERROR_STOP=1 -d healthportal < system/dashboard-users.sql
-- The app role can read accounts and add missing ones, but cannot change or
-- delete them. Safe to run again, e.g. after a restore.
BEGIN;

CREATE TABLE IF NOT EXISTS portal.dashboard_users (
    id            SERIAL PRIMARY KEY,
    username      VARCHAR(50)  UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Default privileges in this schema also grant UPDATE, so reset first.
REVOKE ALL ON portal.dashboard_users FROM portal_app;
GRANT SELECT, INSERT ON portal.dashboard_users TO portal_app;
GRANT USAGE ON SEQUENCE portal.dashboard_users_id_seq TO portal_app;

COMMIT;
