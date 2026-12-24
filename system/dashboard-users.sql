-- Staff accounts table and database permissions for both portals.
-- Run as the postgres superuser, and again after every restore:
--   sudo -u postgres psql -v ON_ERROR_STOP=1 -d healthportal < system/dashboard-users.sql
--
--   portal_app    patient portal: add bookings and requests, read public notices
--   portal_staff  staff portal:   read bookings, requests and staff accounts
--
-- Neither account can update or delete rows, or drop tables.
BEGIN;

CREATE TABLE IF NOT EXISTS portal.dashboard_users (
    id            SERIAL PRIMARY KEY,
    username      VARCHAR(50)  UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Cannot log in until update-live.sh sets its password
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'portal_staff') THEN
        CREATE ROLE portal_staff LOGIN;
    END IF;
END
$$;

-- Start clean, and give new tables no automatic permissions
REVOKE ALL ON ALL TABLES IN SCHEMA portal FROM portal_app, portal_staff;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA portal FROM portal_app, portal_staff;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA portal REVOKE ALL ON TABLES FROM portal_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA portal REVOKE ALL ON SEQUENCES FROM portal_app;
GRANT USAGE ON SCHEMA portal TO portal_app, portal_staff;

-- Patient portal
GRANT SELECT ON portal.health_notices, portal.queue_status TO portal_app;
GRANT INSERT ON portal.patients, portal.appointments, portal.assistance_requests TO portal_app;
GRANT SELECT (id, ic_number, phone) ON portal.patients TO portal_app;  -- find an existing patient
GRANT USAGE ON SEQUENCE portal.patients_id_seq, portal.appointments_id_seq,
    portal.assistance_requests_id_seq TO portal_app;

-- Staff portal
GRANT SELECT ON portal.patients, portal.appointments, portal.assistance_requests TO portal_staff;
GRANT SELECT, INSERT ON portal.dashboard_users TO portal_staff;
GRANT USAGE ON SEQUENCE portal.dashboard_users_id_seq TO portal_staff;

COMMIT;
