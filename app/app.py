"""
Smart Healthcare Appointment Management Platform
National Community Healthcare Agency

Public patient portal. Staff pages are a separate app: see admin.py.
"""
import re
from datetime import datetime, date
from functools import partial

from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from psycopg2.extras import RealDictCursor

from database import db


# Unbuffered, so startup messages reach the systemd journal immediately.
print = partial(print, flush=True)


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

app = FastAPI(
    title="Healthcare Appointment Portal",
    docs_url=None,
    redoc_url=None,
)

templates = Jinja2Templates(directory="/opt/healthportal/templates")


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
