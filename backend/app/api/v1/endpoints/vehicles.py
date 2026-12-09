from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_user_permissions, require_permission
from app.db.session import get_db
from app.models import LightVehicle, Site, User, VehicleBooking
from app.schemas.camp import (
    VehicleActionRequest,
    VehicleApproveRequest,
    VehicleBookingCreate,
    VehicleBookingOut,
    VehicleDispatchRequest,
    VehicleReturnRequest,
)
from app.schemas.common import PaginatedResponse, paginate

router = APIRouter()


def _next_booking_number(db: Session, usage_date: date) -> str:
    prefix = f"LV-{usage_date.strftime('%Y%m')}-"
    existing = (
        db.query(VehicleBooking.booking_number)
        .filter(VehicleBooking.booking_number.like(f"{prefix}%"))
        .all()
    )
    max_seq = 0
    for (num,) in existing:
        try:
            max_seq = max(max_seq, int(num.split("-")[-1]))
        except ValueError:
            pass
    return f"{prefix}{max_seq + 1:04d}"


def _serialize_booking(b: VehicleBooking) -> dict:
    return {
        "id": b.id,
        "booking_number": b.booking_number,
        "requester_id": b.requester_id,
        "requester_code": b.requester.employee_code if b.requester else "-",
        "requester_name": b.requester.full_name if b.requester else "-",
        "department_name": b.requester.department.name if b.requester and b.requester.department else None,
        "site_id": b.site_id,
        "site_name": b.site.name if b.site else "-",
        "vehicle_id": b.vehicle_id,
        "vehicle_code": b.vehicle.unit_code if b.vehicle else None,
        "vehicle_plate": b.vehicle.plate_number if b.vehicle else None,
        "vehicle_model": b.vehicle.brand_model if b.vehicle else None,
        "usage_date": b.usage_date,
        "start_time": b.start_time,
        "expected_return_date": b.expected_return_date,
        "expected_return_time": b.expected_return_time,
        "destination": b.destination,
        "purpose": b.purpose,
        "passenger_count": b.passenger_count,
        "driver_name": b.driver_name,
        "status": b.status,
        "approved_by_name": b.approved_by.full_name if b.approved_by else None,
        "odometer_start": b.odometer_start,
        "odometer_end": b.odometer_end,
        "distance_km": b.distance_km,
        "fuel_out_pct": b.fuel_out_pct,
        "fuel_in_pct": b.fuel_in_pct,
        "dispatched_at": b.dispatched_at,
        "returned_at": b.returned_at,
        "return_condition": b.return_condition,
        "notes": b.notes,
        "dispatcher_notes": b.dispatcher_notes,
        "created_at": b.created_at,
    }


def _load_booking(db: Session, booking_id: str) -> Optional[VehicleBooking]:
    return (
        db.query(VehicleBooking)
        .options(
            joinedload(VehicleBooking.requester).joinedload(User.department),
            joinedload(VehicleBooking.approved_by),
            joinedload(VehicleBooking.site),
            joinedload(VehicleBooking.vehicle),
        )
        .filter(VehicleBooking.id == booking_id)
        .first()
    )


@router.get("", response_model=PaginatedResponse[VehicleBookingOut])
def list_vehicle_bookings(
    scope: str = Query(default="all", pattern="^(all|mine)$"),
    search: Optional[str] = None,
    status: Optional[str] = None,
    vehicle_id: Optional[str] = None,
    site_id: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(db, current_user)
    can_view_all = "*" in perms or "vehicle:view_all" in perms or "vehicle:manage" in perms

    q = db.query(VehicleBooking).options(
        joinedload(VehicleBooking.requester).joinedload(User.department),
        joinedload(VehicleBooking.approved_by),
        joinedload(VehicleBooking.site),
        joinedload(VehicleBooking.vehicle),
    )

    if scope == "mine" or not can_view_all:
        q = q.filter(VehicleBooking.requester_id == current_user.id)

    if status:
        q = q.filter(VehicleBooking.status == status)
    if vehicle_id:
        q = q.filter(VehicleBooking.vehicle_id == vehicle_id)
    if site_id:
        q = q.filter(VehicleBooking.site_id == site_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.join(User, VehicleBooking.requester_id == User.id).filter(
            or_(
                VehicleBooking.booking_number.ilike(like),
                VehicleBooking.destination.ilike(like),
                VehicleBooking.driver_name.ilike(like),
                User.full_name.ilike(like),
            )
        )

    total = q.count()
    rows = (
        q.order_by(VehicleBooking.usage_date.desc(), VehicleBooking.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return paginate([_serialize_booking(b) for b in rows], total, page, page_size)


@router.post("", response_model=VehicleBookingOut, status_code=201)
def create_vehicle_booking(
    payload: VehicleBookingCreate,
    current_user: User = Depends(require_permission("vehicle:book", "vehicle:manage")),
    db: Session = Depends(get_db),
):
    site_id = payload.site_id or current_user.site_id
    if not site_id:
        first_site = db.query(Site).first()
        if not first_site:
            raise HTTPException(status_code=400, detail="No mining site configured.")
        site_id = first_site.id

    vehicle_id = None
    if payload.vehicle_id:
        veh = db.query(LightVehicle).filter(LightVehicle.id == payload.vehicle_id).first()
        if not veh:
            raise HTTPException(status_code=404, detail="Requested light vehicle not found.")
        if payload.passenger_count > veh.seat_capacity:
            raise HTTPException(
                status_code=400,
                detail=f"Passenger count ({payload.passenger_count}) exceeds {veh.unit_code} seat capacity ({veh.seat_capacity}).",
            )
        vehicle_id = veh.id

    booking = VehicleBooking(
        booking_number=_next_booking_number(db, payload.usage_date),
        requester_id=current_user.id,
        site_id=site_id,
        vehicle_id=vehicle_id,
        usage_date=payload.usage_date,
        start_time=payload.start_time,
        expected_return_date=payload.expected_return_date,
        expected_return_time=payload.expected_return_time,
        destination=payload.destination.strip(),
        purpose=payload.purpose.strip(),
        passenger_count=payload.passenger_count,
        driver_name=payload.driver_name.strip(),
        status="PENDING",
        notes=payload.notes,
    )
    db.add(booking)
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


@router.post("/{booking_id}/approve", response_model=VehicleBookingOut)
def approve_vehicle_booking(
    booking_id: str,
    payload: VehicleApproveRequest,
    current_user: User = Depends(require_permission("vehicle:manage")),
    db: Session = Depends(get_db),
):
    booking = _load_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Light vehicle booking not found.")
    if booking.status not in ("PENDING", "APPROVED"):
        raise HTTPException(status_code=400, detail=f"Cannot approve booking in status {booking.status}.")

    veh = db.query(LightVehicle).filter(LightVehicle.id == payload.vehicle_id).first()
    if not veh or not veh.is_active:
        raise HTTPException(status_code=404, detail="Selected light vehicle not found or inactive.")
    if veh.status == "MAINTENANCE":
        raise HTTPException(status_code=400, detail=f"Vehicle {veh.unit_code} is currently in MAINTENANCE.")
    if booking.passenger_count > veh.seat_capacity:
        raise HTTPException(
            status_code=400,
            detail=f"Passenger count ({booking.passenger_count}) exceeds {veh.unit_code} seat capacity ({veh.seat_capacity}).",
        )

    # Check overlapping approved/dispatched bookings for the same vehicle
    conflict = (
        db.query(VehicleBooking)
        .filter(
            VehicleBooking.vehicle_id == veh.id,
            VehicleBooking.id != booking.id,
            VehicleBooking.status.in_(["APPROVED", "DISPATCHED"]),
            VehicleBooking.usage_date <= booking.expected_return_date,
            VehicleBooking.expected_return_date >= booking.usage_date,
        )
        .first()
    )
    if conflict:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Vehicle {veh.unit_code} is already reserved by {conflict.booking_number} "
                f"from {conflict.usage_date} to {conflict.expected_return_date}."
            ),
        )

    booking.vehicle_id = veh.id
    booking.status = "APPROVED"
    booking.approved_by_id = current_user.id
    if payload.dispatcher_notes is not None:
        booking.dispatcher_notes = payload.dispatcher_notes
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


@router.post("/{booking_id}/dispatch", response_model=VehicleBookingOut)
def dispatch_vehicle_booking(
    booking_id: str,
    payload: VehicleDispatchRequest,
    _: User = Depends(require_permission("vehicle:manage")),
    db: Session = Depends(get_db),
):
    booking = _load_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Light vehicle booking not found.")
    if booking.status != "APPROVED" or not booking.vehicle_id:
        raise HTTPException(
            status_code=400,
            detail="Only APPROVED bookings with an assigned vehicle can be dispatched.",
        )

    veh = db.query(LightVehicle).filter(LightVehicle.id == booking.vehicle_id).first()
    if not veh or veh.status != "AVAILABLE":
        raise HTTPException(
            status_code=409,
            detail=f"Vehicle {veh.unit_code if veh else ''} is currently {veh.status if veh else 'unavailable'}.",
        )
    if payload.odometer_start < veh.current_odometer:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Starting odometer ({payload.odometer_start:,.1f} KM) cannot be lower than "
                f"the vehicle's last recorded odometer ({veh.current_odometer:,.1f} KM)."
            ),
        )

    booking.odometer_start = payload.odometer_start
    booking.fuel_out_pct = payload.fuel_out_pct
    if payload.driver_name:
        booking.driver_name = payload.driver_name.strip()
    if payload.dispatcher_notes:
        booking.dispatcher_notes = payload.dispatcher_notes
    booking.dispatched_at = datetime.now(timezone.utc)
    booking.status = "DISPATCHED"

    veh.current_odometer = payload.odometer_start
    veh.fuel_level_pct = payload.fuel_out_pct
    veh.status = "IN_USE"

    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


@router.post("/{booking_id}/return", response_model=VehicleBookingOut)
def return_vehicle_booking(
    booking_id: str,
    payload: VehicleReturnRequest,
    _: User = Depends(require_permission("vehicle:manage")),
    db: Session = Depends(get_db),
):
    booking = _load_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Light vehicle booking not found.")
    if booking.status != "DISPATCHED" or not booking.vehicle_id:
        raise HTTPException(status_code=400, detail="Only DISPATCHED vehicles can be returned.")

    start_odo = booking.odometer_start or 0.0
    if payload.odometer_end < start_odo:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Return odometer ({payload.odometer_end:,.1f} KM) cannot be lower than "
                f"starting odometer ({start_odo:,.1f} KM)."
            ),
        )

    distance = round(payload.odometer_end - start_odo, 2)
    booking.odometer_end = payload.odometer_end
    booking.distance_km = distance
    booking.fuel_in_pct = payload.fuel_in_pct
    booking.return_condition = payload.return_condition
    booking.returned_at = datetime.now(timezone.utc)
    booking.status = "RETURNED"
    if payload.dispatcher_notes:
        booking.dispatcher_notes = payload.dispatcher_notes

    veh = db.query(LightVehicle).filter(LightVehicle.id == booking.vehicle_id).first()
    if veh:
        veh.current_odometer = payload.odometer_end
        veh.fuel_level_pct = payload.fuel_in_pct
        veh.status = "MAINTENANCE" if payload.return_condition == "MAINTENANCE_REQUIRED" else "AVAILABLE"

    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


@router.post("/{booking_id}/reject", response_model=VehicleBookingOut)
def reject_vehicle_booking(
    booking_id: str,
    payload: VehicleActionRequest = VehicleActionRequest(),
    current_user: User = Depends(require_permission("vehicle:manage")),
    db: Session = Depends(get_db),
):
    booking = _load_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Light vehicle booking not found.")
    if booking.status not in ("PENDING", "APPROVED"):
        raise HTTPException(status_code=400, detail=f"Cannot reject booking in status {booking.status}.")
    booking.status = "REJECTED"
    booking.approved_by_id = current_user.id
    if payload.dispatcher_notes:
        booking.dispatcher_notes = payload.dispatcher_notes
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


@router.post("/{booking_id}/cancel", response_model=VehicleBookingOut)
def cancel_vehicle_booking(
    booking_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = _load_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Light vehicle booking not found.")
    perms = get_user_permissions(db, current_user)
    can_manage = "*" in perms or "vehicle:manage" in perms
    if not can_manage and booking.requester_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only cancel your own vehicle booking.")
    if booking.status not in ("PENDING", "APPROVED"):
        raise HTTPException(status_code=400, detail=f"Cannot cancel booking in status {booking.status}.")
    booking.status = "CANCELLED"
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))
