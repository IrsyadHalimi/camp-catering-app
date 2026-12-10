import logging
import secrets
import threading
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.event_bus import publish_event, start_event_subscriber
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Department, MealBooking, MessBooking, Role, Site, User, UserRole

log = logging.getLogger("camp.event_subscriber")


def _parse_date(val: Any, fallback: date) -> date:
    if isinstance(val, date):
        return val
    if isinstance(val, str) and val.strip():
        try:
            return date.fromisoformat(val.strip()[:10])
        except ValueError:
            pass
    return fallback


def _next_mess_booking_number(db: Session, arrival: date) -> str:
    prefix = f"MESS-{arrival.strftime('%Y%m')}-"
    existing = (
        db.query(MessBooking.booking_number)
        .filter(MessBooking.booking_number.like(f"{prefix}%"))
        .all()
    )
    max_seq = 0
    for (num,) in existing:
        try:
            max_seq = max(max_seq, int(num.split("-")[-1]))
        except ValueError:
            pass
    return f"{prefix}{max_seq + 1:04d}"


def _resolve_or_create_employee(
    db: Session,
    email: Optional[str],
    employee_code: Optional[str],
    full_name: str,
    phone: Optional[str] = None,
    site_code: Optional[str] = None,
    department_code: Optional[str] = None,
) -> User:
    email_clean = (email or "").strip().lower()
    code_clean = (employee_code or "").strip().upper()

    conds = []
    if email_clean:
        conds.append(User.email == email_clean)
    if code_clean:
        conds.append(User.employee_code == code_clean)
    if conds:
        existing = db.query(User).filter(or_(*conds)).first()
        if existing:
            return existing

    site = db.query(Site).filter(Site.code == site_code).first() if site_code else None
    if not site:
        site = db.query(Site).first()
    dept = db.query(Department).filter(Department.code == department_code).first() if department_code else None
    if not dept:
        dept = db.query(Department).first()

    gen_code = code_clean or f"NEW-{uuid.uuid4().hex[:5].upper()}"
    gen_email = email_clean or f"{gen_code.lower()}@mining.co.id"

    user = User(
        employee_code=gen_code,
        full_name=(full_name or gen_email).strip(),
        email=gen_email,
        phone=phone,
        password_hash=hash_password(secrets.token_urlsafe(24)),
        site_id=site.id if site else None,
        department_id=dept.id if dept else None,
        is_active=True,
    )
    db.add(user)
    db.flush()

    emp_role = db.query(Role).filter(Role.code == "EMPLOYEE").first()
    if emp_role:
        db.add(UserRole(user_id=user.id, role_id=emp_role.id))
    db.flush()
    return user


def _handle_candidate_hired(db: Session, payload: Dict[str, Any]) -> None:
    app_num = payload.get("application_number") or payload.get("candidate_id") or "NEW-HIRE"
    marker = f"[AUTO-PUBSUB:{app_num}]"

    # Idempotency check
    existing = db.query(MessBooking).filter(MessBooking.notes.ilike(f"%{marker}%")).first()
    if existing:
        log.info("Skipped duplicate NEW_HIRE MessBooking for %s (%s)", app_num, existing.booking_number)
        return

    emp = _resolve_or_create_employee(
        db,
        email=payload.get("email"),
        employee_code=payload.get("employee_code"),
        full_name=payload.get("full_name") or "New Hire Employee",
        phone=payload.get("phone"),
        site_code=payload.get("site_code"),
        department_code=payload.get("department_code"),
    )
    site = db.query(Site).filter(Site.code == payload.get("site_code")).first() if payload.get("site_code") else None
    if not site:
        site = db.query(Site).filter(Site.id == emp.site_id).first() if emp.site_id else db.query(Site).first()
    if not site:
        log.warning("No site configured in camp-catering-app; cannot auto-book mess.")
        return

    arrival = _parse_date(payload.get("join_date"), date.today() + timedelta(days=3))
    checkout = arrival + timedelta(days=42)  # Default 6-week mining roster cycle

    booking = MessBooking(
        booking_number=_next_mess_booking_number(db, arrival),
        employee_id=emp.id,
        requested_by_id=emp.id,
        site_id=site.id,
        preferred_room_type="SHARED_2",
        purpose="NEW_HIRE",
        arrival_date=arrival,
        arrival_time="08:00",
        checkout_date=checkout,
        checkout_time="12:00",
        status="PENDING",
        notes=(
            f"{marker} Auto-queued via Redis Pub/Sub from TalentFlow Recruitment. "
            f"Position: {payload.get('position_title', '-')}, MPR: {payload.get('mpr_number', '-')}, "
            f"Offer: {payload.get('offer_number') or '-'}."
        ),
    )
    db.add(booking)
    db.commit()
    log.info("Auto-created NEW_HIRE MessBooking %s for %s", booking.booking_number, emp.full_name)

    publish_event(
        "camp.mess.auto_queued",
        source="camp-catering-app",
        payload={
            "booking_number": booking.booking_number,
            "employee_name": emp.full_name,
            "employee_email": emp.email,
            "purpose": "NEW_HIRE",
            "arrival_date": arrival.isoformat(),
            "status": "PENDING",
            "trigger_ref": app_num,
        },
    )


def _handle_leave_approved(db: Session, payload: Dict[str, Any]) -> None:
    req_num = payload.get("request_number") or "LEAVE"
    email = (payload.get("employee_email") or "").strip().lower()
    emp_code = (payload.get("employee_code") or "").strip().upper()
    start_dt = _parse_date(payload.get("start_date"), date.today())
    end_dt = _parse_date(payload.get("end_date"), start_dt + timedelta(days=14))

    conds = []
    if email:
        conds.append(User.email == email)
    if emp_code:
        conds.append(User.employee_code == emp_code)
    if not conds:
        return

    emp = db.query(User).filter(or_(*conds)).first()
    if not emp:
        log.info("Leave approved for %s (%s) — no matching user in camp-catering-app.", emp_code, email)
        return

    now = datetime.now(timezone.utc)
    # 1. Auto-vacate any CHECKED_IN or APPROVED overlapping mess room bookings so the bed becomes available!
    active_bookings = (
        db.query(MessBooking)
        .filter(
            MessBooking.employee_id == emp.id,
            MessBooking.status.in_(["APPROVED", "CHECKED_IN"]),
            or_(
                MessBooking.status == "CHECKED_IN",
                (MessBooking.arrival_date <= end_dt) & (MessBooking.checkout_date >= start_dt),
            ),
        )
        .all()
    )

    vacated_numbers = []
    for b in active_bookings:
        b.status = "CHECKED_OUT"
        b.checked_out_at = now
        note_line = (
            f"[AUTO-PUBSUB:{req_num}] Room vacated automatically — Roster Leave approved "
            f"({start_dt.isoformat()} to {end_dt.isoformat()})."
        )
        b.admin_notes = f"{b.admin_notes} | {note_line}" if b.admin_notes else note_line
        vacated_numbers.append(b.booking_number)

    # 2. Cancel overlapping future meal box bookings so catering kitchen avoids food waste
    meals = (
        db.query(MealBooking)
        .filter(
            MealBooking.employee_id == emp.id,
            MealBooking.status.in_(["BOOKED", "CONFIRMED"]),
            MealBooking.meal_date >= start_dt,
            MealBooking.meal_date <= end_dt,
        )
        .all()
    )
    cancelled_meals = 0
    for m in meals:
        m.status = "CANCELLED"
        m.kitchen_notes = f"[AUTO-PUBSUB:{req_num}] Auto-cancelled due to approved leave ({start_dt} to {end_dt})."
        cancelled_meals += 1

    if vacated_numbers or cancelled_meals:
        db.commit()
        log.info(
            "Leave %s approved for %s -> vacated %d mess room(s) %s & cancelled %d meal order(s)",
            req_num, emp.full_name, len(vacated_numbers), vacated_numbers, cancelled_meals,
        )
        publish_event(
            "camp.mess.vacated_on_leave",
            source="camp-catering-app",
            payload={
                "leave_request_number": req_num,
                "employee_name": emp.full_name,
                "employee_code": emp.employee_code,
                "vacated_bookings": vacated_numbers,
                "cancelled_meals_count": cancelled_meals,
                "leave_period": f"{start_dt.isoformat()} to {end_dt.isoformat()}",
            },
        )


def _handle_leave_return_confirmed(db: Session, payload: Dict[str, Any]) -> None:
    req_num = payload.get("request_number") or "RETURN"
    marker = f"[AUTO-PUBSUB-RETURN:{req_num}]"

    existing = db.query(MessBooking).filter(MessBooking.notes.ilike(f"%{marker}%")).first()
    if existing:
        return

    emp = _resolve_or_create_employee(
        db,
        email=payload.get("employee_email"),
        employee_code=payload.get("employee_code"),
        full_name=payload.get("employee_name") or "Returning Employee",
        site_code=payload.get("site_code"),
    )
    site = db.query(Site).filter(Site.code == payload.get("site_code")).first() if payload.get("site_code") else None
    if not site:
        site = db.query(Site).filter(Site.id == emp.site_id).first() if emp.site_id else db.query(Site).first()
    if not site:
        return

    arrival = _parse_date(payload.get("return_date"), date.today())
    checkout = arrival + timedelta(days=42)

    booking = MessBooking(
        booking_number=_next_mess_booking_number(db, arrival),
        employee_id=emp.id,
        requested_by_id=emp.id,
        site_id=site.id,
        preferred_room_type="SHARED_2",
        purpose="ROSTER_ON",
        arrival_date=arrival,
        arrival_time="08:00",
        checkout_date=checkout,
        checkout_time="12:00",
        status="PENDING",
        notes=f"{marker} Employee returned to site from leave {req_num}. Awaiting room assignment.",
    )
    db.add(booking)
    db.commit()
    log.info("Auto-created ROSTER_ON MessBooking %s for returning employee %s", booking.booking_number, emp.full_name)


def handle_camp_event(event_type: str, envelope: Dict[str, Any]) -> None:
    payload = envelope.get("payload") or {}
    db = SessionLocal()
    try:
        if event_type == "recruitment.candidate.hired":
            _handle_candidate_hired(db, payload)
        elif event_type == "leave.request.approved":
            _handle_leave_approved(db, payload)
        elif event_type == "leave.return.confirmed":
            _handle_leave_return_confirmed(db, payload)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def start_camp_event_subscriber(stop_event: threading.Event) -> threading.Thread:
    return start_event_subscriber(
        event_types=[
            "recruitment.candidate.hired",
            "leave.request.approved",
            "leave.return.confirmed",
        ],
        handler=handle_camp_event,
        stop_event=stop_event,
        service_name="camp-catering-app",
    )
