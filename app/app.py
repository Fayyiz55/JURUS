"""
Smart Healthcare Appointment Management Platform
National Community Healthcare Agency
"""
import os
import re
import hmac
import time
import base64
import secrets
import hashlib
from datetime import datetime, date
from contextlib import contextmanager, asynccontextmanager
from functools import partial

from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv("/etc/healthportal/db.env")

# Unbuffered, so startup messages reach the systemd journal immediately.
print = partial(print, flush=True)

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": os.getenv("DB_PORT"),
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}

SESSION_COOKIE = "hp_session"
SESSION_TTL = 12 * 3600  # 12 hours

# === Allowed appointment slots — server-side validation ===
# Klinik Kesihatan standard hours: 8:00 AM – 5:00 PM, lunch 1:00–2:00 PM
# Morning session: 8:00 AM – 12:30 PM (10 slots)
# Afternoon session: 2:00 PM – 4:30 PM (6 slots, last slot is 4:30 PM)
# Total: 16 slots per weekday, none on weekends/public holidays
ALLOWED_TIMES = {
    # Morning session
    "08:00", "08:30", "09:00", "09:30", "10:00",
    "10:30", "11:00", "11:30", "12:00", "12:30",
    # Afternoon session (after lunch break)
    "14:00", "14:30", "15:00", "15:30", "16:00", "16:30",
}

ALLOWED_CLINICS = {
    "Klinik Kesihatan Klang",
    "Klinik Kesihatan Shah Alam",
    "Klinik Kesihatan Petaling Jaya",
}

ALLOWED_REQUEST_TYPES = {"medication", "home-visit", "referral", "other"}

# =========================================================================
#  Masking helpers — patient data is confidential
# =========================================================================
def mask_name(name: str) -> str:
    s = (name or "").strip()
    if not s:
        return ""
    if len(s) <= 2:
        return s[0] + "*"
    return s[0] + "*" * (len(s) - 1)


def mask_ic(ic: str) -> str:
    s = str(ic or "").strip()
    if not s:
        return ""
    if len(s) <= 6:
        return "*" * len(s)
    return s[:6] + "*" * (len(s) - 6)


def mask_phone(phone: str) -> str:
    s = str(phone or "").strip()
    if not s:
        return ""
    if len(s) <= 3:
        return "****"
    return "*" * (len(s) - 3) + s[-3:]


def mask_contact(value: str) -> str:
    s = str(value or "").strip()
    if not s:
        return ""
    if "@" in s:  # email address
        parts = s.split("@", 1)
        local, domain = parts[0], parts[1]
        if len(local) <= 1:
            masked_local = local + "***"
        else:
            masked_local = local[0] + "*" * (len(local) - 1)
        return masked_local + "@" + domain
    return mask_phone(s)


def redact_description() -> str:
    return "[Hidden — confidential]"


# =========================================================================
#  Session / credential helpers (stdlib only)
# =========================================================================
def _secret() -> bytes | None:
    """Session signing key, shared by every worker through the environment.

    There is no generated fallback: each worker would get a different key and
    reject the sessions signed by the others.
    """
    value = os.getenv("DASHBOARD_SECRET", "")
    return value.encode() if len(value) >= 32 else None


def make_token(username: str) -> str:
    payload = f"{username}.{int(time.time()) + SESSION_TTL}"
    sig = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode((payload + "." + sig).encode()).decode()


def verify_token(token: str | None) -> str | None:
    if not token or _secret() is None:
        return None
    try:
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        payload, sig = raw.rsplit(".", 1)
        username, exp = payload.split(".", 1)
        expected = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        if int(exp) < time.time():
            return None
        return username
    except (ValueError, TypeError):
        return None


def hash_password(password: str, *, salt: bytes | None = None, iterations: int = 100_000) -> str:
    if salt is None:
        salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _algo, iterations, salt_hex, hash_hex = stored.split("$")
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(dk.hex(), hash_hex)
    except (ValueError, TypeError):
        return False


DASHBOARD_USERS = (
    ("admin", "DASHBOARD_ADMIN_PASSWORD"),
    ("user1", "DASHBOARD_USER1_PASSWORD"),
)

DASHBOARD_STATE = {"table_ready": False, "has_accounts": False}


def ensure_dashboard_users() -> None:
    # 1) The table is created by an administrator (system/dashboard-users.sql).
    #    The app role is not allowed to create tables.
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT username FROM portal.dashboard_users")
        existing = {row[0] for row in cur.fetchall()}
    DASHBOARD_STATE["table_ready"] = True
    DASHBOARD_STATE["has_accounts"] = bool(existing)
    if _secret() is None:
        print("[dashboard] login disabled — set DASHBOARD_SECRET (32+ characters)")

    # 2) Seed each missing account. Missing password is just logged/warned,
    #    never fatal.
    for username, env_var in DASHBOARD_USERS:
        if username in existing:
            continue
        password = os.getenv(env_var)
        if not password:
            print(
                f"[dashboard] '{username}' not created — set {env_var} in "
                f"/etc/healthportal/db.env and restart."
            )
            continue
        with db() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO portal.dashboard_users (username, password_hash) VALUES (%s, %s) "
                "ON CONFLICT (username) DO NOTHING",  # another worker may be first
                (username, hash_password(password)),
            )
            created = cur.rowcount == 1
        DASHBOARD_STATE["has_accounts"] = True
        if created:
            print(f"[dashboard] created staff account '{username}'")


def login_ready() -> bool:
    return (
        DASHBOARD_STATE["table_ready"]
        and DASHBOARD_STATE["has_accounts"]
        and _secret() is not None
    )


def check_credentials(username: str, password: str) -> str | None:
    if not login_ready():
        return None
    try:
        with db() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT username, password_hash FROM portal.dashboard_users WHERE username = %s",
                (username,),
            )
            row = cur.fetchone()
    except psycopg2.errors.UndefinedTable:
        return None
    if not row:
        return None
    if not verify_password(password, row[1]):
        return None
    return row[0]


def current_user(request: Request) -> str | None:
    return verify_token(request.cookies.get(SESSION_COOKIE))


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        ensure_dashboard_users()
    except Exception as exc:
        DASHBOARD_STATE["table_ready"] = False
        print(f"[dashboard] initialisation failed: {exc}")
    yield


app = FastAPI(
    title="Healthcare Appointment Portal",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)

templates = Jinja2Templates(directory="/opt/healthportal/templates")


@contextmanager
def db():
    conn = psycopg2.connect(**DB_CONFIG)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    with db() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("SELECT title, content, published_at FROM portal.health_notices WHERE is_active = true ORDER BY published_at DESC LIMIT 5")
        notices = cur.fetchall()
        cur.execute("SELECT clinic, current_number, waiting, updated_at FROM portal.queue_status ORDER BY clinic")
        queues = cur.fetchall()
    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "notices": notices,
            "queues": queues,
            "now": datetime.now().strftime("%Y-%m-%d %H:%M"),
        },
    )


@app.get("/book", response_class=HTMLResponse)
def book_form(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="book.html",
        context={"today": date.today().isoformat()},
    )


@app.post("/book")
def book_submit(
    name: str = Form(...),
    ic_number: str = Form(...),
    phone: str = Form(...),
    appointment_date: str = Form(...),
    appointment_time: str = Form(...),
    clinic: str = Form(...),
):
    # === Server-side validation (defense in depth) ===
    if appointment_time not in ALLOWED_TIMES:
        raise HTTPException(status_code=400, detail="Invalid appointment time slot")
    if clinic not in ALLOWED_CLINICS:
        raise HTTPException(status_code=400, detail="Invalid clinic selection")
    if not re.fullmatch(r"[0-9]{10,11}", phone):
        raise HTTPException(status_code=400, detail="Invalid phone number")
    try:
        appt_date = date.fromisoformat(appointment_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format")
    if appt_date < date.today():
        raise HTTPException(status_code=400, detail="Appointment date must be today or later")
    # Reject weekend appointments — clinic closed Sat/Sun
    if appt_date.weekday() >= 5:  # 5=Saturday, 6=Sunday
        raise HTTPException(status_code=400, detail="Clinic closed on weekends. Please select a weekday (Mon–Fri).")

    with db() as conn, conn.cursor() as cur:
        cur.execute("""
            INSERT INTO portal.patients (name, ic_number, phone)
            VALUES (%s, %s, %s)
            ON CONFLICT (ic_number) DO NOTHING
            RETURNING id
        """, (name, ic_number, phone))
        row = cur.fetchone()
        notes = None
        if row:
            patient_id = row[0]
        else:
            # Existing patient. This form is public, so it must never change a
            # patient record; keep a different number on the booking for staff.
            cur.execute("SELECT id, phone FROM portal.patients WHERE ic_number = %s", (ic_number,))
            patient_id, phone_on_record = cur.fetchone()
            if phone != phone_on_record:
                notes = f"Unverified phone given at booking: {phone}"
        cur.execute("""
            INSERT INTO portal.appointments (patient_id, appointment_date, appointment_time, clinic, notes)
            VALUES (%s, %s, %s, %s, %s)
        """, (patient_id, appointment_date, appointment_time, clinic, notes))
    return RedirectResponse(url="/?booked=1", status_code=303)


@app.get("/assistance", response_class=HTMLResponse)
def assistance_form(request: Request):
    return templates.TemplateResponse(request=request, name="assistance.html", context={})


@app.post("/assistance")
def assistance_submit(
    patient_name: str = Form(...),
    contact: str = Form(...),
    request_type: str = Form(...),
    description: str = Form(...),
):
    if request_type not in ALLOWED_REQUEST_TYPES:
        raise HTTPException(status_code=400, detail="Invalid request type")
    with db() as conn, conn.cursor() as cur:
        cur.execute("""
            INSERT INTO portal.assistance_requests (patient_name, contact, request_type, description)
            VALUES (%s, %s, %s, %s)
        """, (patient_name, contact, request_type, description))
    return RedirectResponse(url="/?assistance=1", status_code=303)


# =========================================================================
#  Staff dashboard (admin / user1 only)
# =========================================================================
@app.get("/admin/login", response_class=HTMLResponse)
def login_page(request: Request):
    if current_user(request):
        return RedirectResponse(url="/admin/dashboard", status_code=303)
    setup_notice = None
    if not login_ready():
        # Details go to the service log, not to a public page.
        setup_notice = "Staff login is not set up yet. Please contact the administrator."
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"error": request.query_params.get("error"), "setup_notice": setup_notice},
    )


@app.post("/admin/login")
def login_submit(request: Request, username: str = Form(...), password: str = Form(...)):
    user = check_credentials(username, password)
    if not user:
        time.sleep(0.5)  # slow down brute-force attempts
        return RedirectResponse(url="/admin/login?error=1", status_code=303)
    response = RedirectResponse(url="/admin/dashboard", status_code=303)
    response.set_cookie(
        SESSION_COOKIE,
        make_token(user),
        httponly=True,
        samesite="strict",
        max_age=SESSION_TTL,
        secure=(request.url.scheme == "https"),
    )
    return response


@app.get("/admin/logout")
def logout():
    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie(SESSION_COOKIE)
    return response


@app.get("/admin/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    user = current_user(request)
    if user is None:
        return RedirectResponse(url="/admin/login?next=/admin/dashboard", status_code=303)

    with db() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT count(*) AS c FROM portal.appointments"
        )
        total_appointments = cur.fetchone()["c"]
        cur.execute(
            "SELECT count(*) AS c FROM portal.appointments WHERE appointment_date = CURRENT_DATE"
        )
        today_appointments = cur.fetchone()["c"]
        cur.execute("SELECT count(*) AS c FROM portal.assistance_requests")
        total_assistance = cur.fetchone()["c"]
        cur.execute(
            "SELECT count(*) AS c FROM portal.assistance_requests WHERE status = 'open'"
        )
        open_assistance = cur.fetchone()["c"]

        cur.execute("""
            SELECT a.id, a.appointment_date, a.appointment_time, a.clinic, a.status,
                   p.name, p.ic_number, p.phone, p.email
            FROM portal.appointments a
            JOIN portal.patients p ON p.id = a.patient_id
            ORDER BY a.appointment_date DESC, a.appointment_time DESC, a.id DESC
            LIMIT 200
        """)
        appointments = [
            {
                "id": row["id"],
                "date": row["appointment_date"].isoformat(),
                "time": row["appointment_time"].strftime("%H:%M") if row["appointment_time"] else "",
                "clinic": row["clinic"],
                "status": row["status"],
                "name_masked": mask_name(row["name"]),
                "ic_masked": mask_ic(row["ic_number"]),
                "phone_masked": mask_phone(row["phone"]),
                "email_masked": mask_contact(row["email"] or ""),
            }
            for row in cur.fetchall()
        ]

        cur.execute("""
            SELECT id, patient_name, contact, request_type, description, status, submitted_at
            FROM portal.assistance_requests
            ORDER BY submitted_at DESC, id DESC
            LIMIT 200
        """)
        assistance = [
            {
                "id": row["id"],
                "name_masked": mask_name(row["patient_name"]),
                "contact_masked": mask_contact(row["contact"]),
                "request_type": row["request_type"],
                "status": row["status"],
                "description_note": redact_description(),
                "submitted_at": row["submitted_at"].strftime("%Y-%m-%d %H:%M") if row["submitted_at"] else "",
            }
            for row in cur.fetchall()
        ]

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "user": user,
            "stats": {
                "total_appointments": total_appointments,
                "today_appointments": today_appointments,
                "total_assistance": total_assistance,
                "open_assistance": open_assistance,
            },
            "appointments": appointments,
            "assistance": assistance,
            "now": datetime.now().strftime("%Y-%m-%d %H:%M"),
        },
    )


@app.get("/health")
def health():
    try:
        with db() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        return {"status": "ok", "db": "connected"}
    except Exception as exc:
        # Details go to the service log, not to a public response.
        print(f"[health] database check failed: {exc}")
        return JSONResponse({"status": "error", "db": "unavailable"}, status_code=503)
