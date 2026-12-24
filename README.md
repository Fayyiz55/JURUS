# Smart Healthcare Appointment Platform

A clinic appointment portal built to practise security hardening on a single Ubuntu server. Patients book appointments, ask for assistance, and see health notices and clinic queues. Staff view bookings and requests in a separate portal.

This is a proof of concept. Use made-up data only.

## How it works

| | Patient portal | Staff portal |
|---|---|---|
| Address | port 443 | port 8443, [Tailscale](https://tailscale.com) devices only |
| Code | `app/app.py` | `app/admin.py` |
| Service | `healthportal` | `healthportal-admin` |
| Linux user | `portalapp` | `portalstaff` |
| Database account | `portal_app` | `portal_staff` |
| Login | none | username and password |

Built with FastAPI, PostgreSQL 16, Nginx and systemd on Ubuntu 24.04.

## Security features

- **Separate portals:** the patient site has no staff pages, and the staff service has its own CPU and memory limits.
- **Least privilege:** neither database account can update or delete rows, or drop tables.
- **Staff login:** salted PBKDF2 password hashes, signed sessions, and limited login attempts.
- **Masked data:** the staff dashboard hides patient names, IC numbers and contact details.
- **Transport:** TLS 1.3 only, with HSTS and other security headers.
- **Server-side checks:** booking times, clinics, dates and phone numbers are validated on the server.
- **Sandboxing:** both services run under restricted systemd units.
- **Backups:** daily database dumps, encrypted with AES-256.

## Setup

For a fresh Ubuntu 24.04 server with Tailscale already connected. Run the commands from the repository folder.

**1. Install packages and create the users**

```bash
sudo apt install nginx postgresql python3-venv
sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin portalapp
sudo useradd --system --no-create-home --shell /usr/sbin/nologin --gid portalapp portalstaff
```

**2. Create the database**

```bash
sudo -u postgres createuser portal_app
sudo -u postgres createdb healthportal
sudo -u postgres psql -v ON_ERROR_STOP=1 -d healthportal < system/schema-healthportal.sql
sudo -u postgres psql -v ON_ERROR_STOP=1 -d healthportal < system/dashboard-users.sql
```

Set a different password for each account. `\password` keeps them out of your shell history:

```bash
sudo -u postgres psql -c '\password portal_app'
sudo -u postgres psql -c '\password portal_staff'
```

If you have restricted `pg_hba.conf`, allow both accounts to connect from localhost with `scram-sha-256`.

**3. Install the app**

```bash
sudo install -d -o portalapp -g portalapp -m 750 /opt/healthportal
sudo cp -r app/. /opt/healthportal/
sudo python3 -m venv /opt/healthportal/venv
sudo /opt/healthportal/venv/bin/pip install fastapi uvicorn jinja2 psycopg2-binary python-dotenv python-multipart
sudo chown -R portalapp:portalapp /opt/healthportal
```

**4. Add the settings**

```bash
sudo install -d -o root -g portalapp -m 750 /etc/healthportal
sudo install -o root -g portalapp -m 640 /dev/null /etc/healthportal/db.env
sudo install -o root -g root -m 600 /dev/null /etc/healthportal/admin.env
```

`/etc/healthportal/db.env`:

```ini
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=healthportal
DB_USER=portal_app
DB_PASSWORD=<portal_app password>
```

`/etc/healthportal/admin.env`:

```ini
DB_USER=portal_staff
DB_PASSWORD=<portal_staff password>
DASHBOARD_SECRET=<output of: openssl rand -hex 32>
DASHBOARD_ADMIN_PASSWORD=<password for admin>
DASHBOARD_USER1_PASSWORD=<password for user1>
```

**5. Create a certificate**

This one is self-signed, so browsers will show a warning. Use a trusted certificate in production.

```bash
sudo install -d -m 700 /etc/nginx/ssl
sudo openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj "/CN=healthportal.local" -keyout /etc/nginx/ssl/healthportal.key -out /etc/nginx/ssl/healthportal.crt
sudo openssl dhparam -out /etc/nginx/ssl/dhparam.pem 2048
```

**6. Start everything**

```bash
sudo cp system/healthportal.service system/healthportal-admin.service /etc/systemd/system/
sudo cp system/nginx-healthportal /etc/nginx/sites-available/healthportal
sudo cp system/nginx-healthportal-admin /etc/nginx/sites-available/healthportal-admin
sudo ln -s /etc/nginx/sites-available/healthportal /etc/nginx/sites-available/healthportal-admin /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo systemctl daemon-reload
sudo systemctl enable --now healthportal healthportal-admin
sudo nginx -t && sudo systemctl reload nginx
```

Open ports 80 and 443 in your firewall, but not 8443.

**7. Remove the staff passwords**

Once you can sign in to the staff portal, delete the two `DASHBOARD_..._PASSWORD` lines from `admin.env`. They are only needed to create the accounts.

## Backups

`system/healthportal-backup.sh` writes an encrypted dump to `/var/backups/healthportal`. Before using it, create that folder and set `PASSPHRASE_FILE` to a file only root can read.

After every restore, run this again. Backups don't include permissions, so staff login won't work without it:

```bash
sudo -u postgres psql -v ON_ERROR_STOP=1 -d healthportal < system/dashboard-users.sql
```

## Known limits

- Everything runs on one server, and backups are stored on that same server.
- The patient portal can still read IC and phone numbers, which it uses to recognise returning patients.
- Anyone who knows a patient's IC number can make a booking in their name.
