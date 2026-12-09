from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_user_permissions, require_permission
from app.db.session import get_db
from app.models import CampBlock, MessBooking, MessRoom, Site, User
from app.schemas.camp import MessActionRequest, MessApproveRequest, MessBookingCreate, MessBookingOut
from app.schemas.common import PaginatedResponse, paginate

router = APIRouter()


def _next_booking_number(db: Session, arrival: date) -> str:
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


def _serialize_booking(b: MessBooking) -> dict:
    nights = max(1, (b.checkout_date - b.arrival_date).days or 1)
    return {
        "id": b.id,
        "booking_number": b.booking_number,
        "employee_id": b.employee_id,
        "employee_code": b.employee.employee_code if b.employee else "-",
        "employee_name": b.employee.full_name if b.employee else "-",
        "department_name": b.employee.department.name if b.employee and b.employee.department else None,
        "requested_by_name": b.requested_by.full_name if b.requested_by else "-",
        "site_id": b.site_id,
        "site_name": b.site.name if b.site else "-",
        "room_id": b.room_id,
        "room_number": b.room.room_number if b.room else None,
        "block_code": b.room.block.code if b.room and b.room.block else None,
        "block_name": b.room.block.name if b.room and b.room.block else None,
        "preferred_room_type": b.preferred_room_type,
        "purpose": b.purpose,
        "arrival_date": b.arrival_date,
        "arrival_time": b.arrival_time,
        "checkout_date": b.checkout_date,
        "checkout_time": b.checkout_time,
        "nights": nights,
        "status": b.status,
        "approved_by_name": b.approved_by.full_name if b.approved_by else None,
        "checked_in_at": b.checked_in_at,
        "checked_out_at": b.checked_out_at,
        "notes": b.notes,
        "admin_notes": b.admin_notes,
        "created_at": b.created_at,
    }


def _load_booking(db: Session, booking_id: str) -> Optional[MessBooking]:
    return (
        db.query(MessBooking)
        .options(
            joinedload(MessBooking.employee).joinedload(User.department),
            joinedload(MessBooking.requested_by),
            joinedload(MessBooking.approved_by),
            joinedload(MessBooking.site),
            joinedload(MessBooking.room).joinedload(MessRoom.block),
        )
        .filter(MessBooking.id == booking_id)
        .first()
    )


def _check_room_capacity(
    db: Session,
    room: MessRoom,
    arrival_date: date,
    checkout_date: date,
    exclude_booking_id: Optional[str] = None,
) -> None:
    if not room.is_active or room.status != "AVAILABLE":
        raise HTTPException(
            status_code=400,
            detail=f"Room {room.room_number} is currently under maintenance or inactive.",
        )
    q = db.query(func.count(MessBooking.id)).filter(
        MessBooking.room_id == room.id,
        MessBooking.status.in_(["APPROVED", "CHECKED_IN"]),
        MessBooking.arrival_date <= checkout_date,
        MessBooking.checkout_date >= arrival_date,
    )
    if exclude_booking_id:
        q = q.filter(MessBooking.id != exclude_booking_id)
    overlapping = q.scalar() or 0
    if overlapping >= room.bed_capacity:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Room {room.room_number} is at full capacity ({overlapping}/{room.bed_capacity} beds) "
                f"for the selected stay period ({arrival_date} to {checkout_date})."
            ),
        )


@router.get("", response_model=PaginatedResponse[MessBookingOut])
def list_mess_bookings(
    scope: str = Query(default="all", pattern="^(all|mine)$"),
    search: Optional[str] = None,
    status: Optional[str] = None,
    site_id: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(db, current_user)
    can_view_all = "*" in perms or "mess:view_all" in perms or "mess:manage" in perms

    q = db.query(MessBooking).options(
        joinedload(MessBooking.employee).joinedload(User.department),
        joinedload(MessBooking.requested_by),
        joinedload(MessBooking.approved_by),
        joinedload(MessBooking.site),
        joinedload(MessBooking.room).joinedload(MessRoom.block),
    )

    if scope == "mine" or not can_view_all:
        q = q.filter(
            or_(
                MessBooking.employee_id == current_user.id,
                MessBooking.requested_by_id == current_user.id,
            )
        )

    if status:
        q = q.filter(MessBooking.status == status)
    if site_id:
        q = q.filter(MessBooking.site_id == site_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.join(User, MessBooking.employee_id == User.id).filter(
            or_(
                MessBooking.booking_number.ilike(like),
                MessBooking.notes.ilike(like),
                User.full_name.ilike(like),
                User.employee_code.ilike(like),
            )
        )

    total = q.count()
    rows = (
        q.order_by(MessBooking.arrival_date.desc(), MessBooking.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return paginate([_serialize_booking(b) for b in rows], total, page, page_size)


@router.post("", response_model=MessBookingOut, status_code=201)
def create_mess_booking(
    payload: MessBookingCreate,
    current_user: User = Depends(require_permission("mess:book", "mess:manage")),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(db, current_user)
    can_manage = "*" in perms or "mess:manage" in perms

    target_emp_id = payload.employee_id if (can_manage and payload.employee_id) else current_user.id
    emp = db.query(User).filter(User.id == target_emp_id, User.is_active.is_(True)).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Target employee not found or inactive.")

    site_id = payload.site_id or emp.site_id or current_user.site_id
    if not site_id:
        first_site = db.query(Site).first()
        if not first_site:
            raise HTTPException(status_code=400, detail="No mining site configured.")
        site_id = first_site.id

    booking = MessBooking(
        booking_number=_next_booking_number(db, payload.arrival_date),
        employee_id=emp.id,
        requested_by_id=current_user.id,
        site_id=site_id,
        preferred_room_type=payload.preferred_room_type,
        purpose=payload.purpose,
        arrival_date=payload.arrival_date,
        arrival_time=payload.arrival_time,
        checkout_date=payload.checkout_date,
        checkout_time=payload.checkout_time,
        status="PENDING",
        notes=payload.notes,
    )
    db.add(booking)
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


@router.post("/{booking_id}/approve", response_model=MessBookingOut)
def approve_mess_booking(
    booking_id: str,
    payload: MessApproveRequest,
    current_user: User = Depends(require_permission("mess:manage")),
    db: Session = Depends(get_db),
):
    booking = _load_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Mess booking not found.")
    if booking.status not in ("PENDING", "APPROVED"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot approve or reassign room while booking status is {booking.status}.",
        )

    room = (
        db.query(MessRoom)
        .options(joinedload(MessRoom.block))
        .filter(MessRoom.id == payload.room_id)
        .first()
    )
    if not room:
        raise HTTPException(status_code=404, detail="Selected mess room not found.")

    _check_room_capacity(db, room, booking.arrival_date, booking.checkout_date, exclude_booking_id=booking.id)

    booking.room_id = room.id
    booking.status = "APPROVED"
    booking.approved_by_id = current_user.id
    if payload.admin_notes is not None:
        booking.admin_notes = payload.admin_notes
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


@router.post("/{booking_id}/check-in", response_model=MessBookingOut)
def checkin_mess_booking(
    booking_id: str,
    payload: MessActionRequest = MessActionRequest(),
    _: User = Depends(require_permission("mess:manage")),
    db: Session = Depends(get_db),
):
    booking = _load_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Mess booking not found.")
    if booking.status != "APPROVED" or not booking.room_id:
        raise HTTPException(
            status_code=400,
            detail="Only APPROVED bookings with an assigned room can be checked in.",
        )

    booking.status = "CHECKED_IN"
    booking.checked_in_at = datetime.now(timezone.utc)
    if payload.admin_notes:
        booking.admin_notes = payload.admin_notes
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


@router.post("/{booking_id}/check-out", response_model=MessBookingOut)
def checkout_mess_booking(
    booking_id: str,
    payload: MessActionRequest = MessActionRequest(),
    _: User = Depends(require_permission("mess:manage")),
    db: Session = Depends(get_db),
):
    booking = _load_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Mess booking not found.")
    if booking.status != "CHECKED_IN":
        raise HTTPException(status_code=400, detail="Only CHECKED_IN guests can be checked out.")

    booking.status = "CHECKED_OUT"
    booking.checked_out_at = datetime.now(timezone.utc)
    if payload.admin_notes:
        booking.admin_notes = payload.admin_notes
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


@router.post("/{booking_id}/reject", response_model=MessBookingOut)
def reject_mess_booking(
    booking_id: str,
    payload: MessActionRequest = MessActionRequest(),
    current_user: User = Depends(require_permission("mess:manage")),
    db: Session = Depends(get_db),
):
    booking = _load_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Mess booking not found.")
    if booking.status not in ("PENDING", "APPROVED"):
        raise HTTPException(status_code=400, detail=f"Cannot reject booking in status {booking.status}.")

    booking.status = "REJECTED"
    booking.approved_by_id = current_user.id
    booking.room_id = None
    if payload.admin_notes:
        booking.admin_notes = payload.admin_notes
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


@router.post("/{booking_id}/cancel", response_model=MessBookingOut)
def cancel_mess_booking(
    booking_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = _load_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Mess booking not found.")
    perms = get_user_permissions(db, current_user)
    can_manage = "*" in perms or "mess:manage" in perms
    if not can_manage and booking.employee_id != current_user.id and booking.requested_by_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only cancel your own mess booking.")
    if booking.status not in ("PENDING", "APPROVED"):
        raise HTTPException(status_code=400, detail=f"Cannot cancel booking in status {booking.status}.")

    booking.status = "CANCELLED"
    booking.room_id = None
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))
