import csv
import io
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_user_permissions, require_permission
from app.db.session import get_db
from app.models import CateringPoint, MealBooking, Site, User
from app.schemas.camp import MealBookingCreate, MealBookingOut, MealStatusUpdate
from app.schemas.common import PaginatedResponse, paginate

router = APIRouter()


def _next_order_number(db: Session, meal_date: date) -> str:
    prefix = f"MEAL-{meal_date.strftime('%Y%m')}-"
    existing = (
        db.query(MealBooking.order_number)
        .filter(MealBooking.order_number.like(f"{prefix}%"))
        .all()
    )
    max_seq = 0
    for (num,) in existing:
        try:
            max_seq = max(max_seq, int(num.split("-")[-1]))
        except ValueError:
            pass
    return f"{prefix}{max_seq + 1:04d}"


def _serialize_meal(m: MealBooking) -> dict:
    return {
        "id": m.id,
        "order_number": m.order_number,
        "employee_id": m.employee_id,
        "employee_code": m.employee.employee_code if m.employee else "-",
        "employee_name": m.employee.full_name if m.employee else "-",
        "department_name": m.employee.department.name if m.employee and m.employee.department else None,
        "requested_by_name": m.requested_by.full_name if m.requested_by else "-",
        "site_id": m.site_id,
        "site_name": m.site.name if m.site else "-",
        "meal_date": m.meal_date,
        "booking_time": m.booking_time,
        "shift": m.shift,
        "meal_slot": m.meal_slot,
        "menu_type": m.menu_type,
        "quantity": m.quantity,
        "catering_point_id": m.catering_point_id,
        "catering_point_name": m.catering_point.name if m.catering_point else None,
        "delivery_location": m.delivery_location,
        "status": m.status,
        "notes": m.notes,
        "kitchen_notes": m.kitchen_notes,
        "created_at": m.created_at,
    }


def _load_meal(db: Session, meal_id: str) -> Optional[MealBooking]:
    return (
        db.query(MealBooking)
        .options(
            joinedload(MealBooking.employee).joinedload(User.department),
            joinedload(MealBooking.requested_by),
            joinedload(MealBooking.site),
            joinedload(MealBooking.catering_point),
        )
        .filter(MealBooking.id == meal_id)
        .first()
    )


@router.get("", response_model=PaginatedResponse[MealBookingOut])
def list_meal_bookings(
    scope: str = Query(default="all", pattern="^(all|mine)$"),
    search: Optional[str] = None,
    meal_date: Optional[date] = None,
    shift: Optional[str] = None,
    meal_slot: Optional[str] = None,
    status: Optional[str] = None,
    site_id: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(db, current_user)
    can_view_all = "*" in perms or "catering:view_all" in perms or "catering:manage" in perms

    q = db.query(MealBooking).options(
        joinedload(MealBooking.employee).joinedload(User.department),
        joinedload(MealBooking.requested_by),
        joinedload(MealBooking.site),
        joinedload(MealBooking.catering_point),
    )

    if scope == "mine" or not can_view_all:
        q = q.filter(
            or_(
                MealBooking.employee_id == current_user.id,
                MealBooking.requested_by_id == current_user.id,
            )
        )

    if meal_date:
        q = q.filter(MealBooking.meal_date == meal_date)
    if shift:
        q = q.filter(MealBooking.shift == shift)
    if meal_slot:
        q = q.filter(MealBooking.meal_slot == meal_slot)
    if status:
        q = q.filter(MealBooking.status == status)
    if site_id:
        q = q.filter(MealBooking.site_id == site_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.join(User, MealBooking.employee_id == User.id).filter(
            or_(
                MealBooking.order_number.ilike(like),
                MealBooking.delivery_location.ilike(like),
                User.full_name.ilike(like),
                User.employee_code.ilike(like),
            )
        )

    total = q.count()
    rows = (
        q.order_by(MealBooking.meal_date.desc(), MealBooking.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return paginate([_serialize_meal(m) for m in rows], total, page, page_size)


@router.get("/kitchen-summary")
def get_kitchen_summary(
    meal_date: Optional[date] = None,
    site_id: Optional[str] = None,
    _: User = Depends(require_permission("catering:view_all", "catering:manage", "dashboard:view")),
    db: Session = Depends(get_db),
):
    target_date = meal_date or date.today()
    q = db.query(MealBooking).filter(
        MealBooking.meal_date == target_date,
        MealBooking.status != "CANCELLED",
    )
    if site_id:
        q = q.filter(MealBooking.site_id == site_id)
    rows = q.all()

    total_boxes = sum(r.quantity for r in rows)
    total_orders = len(rows)
    by_shift: dict[str, int] = {}
    by_slot: dict[str, int] = {}
    by_menu: dict[str, int] = {}
    by_location: dict[str, int] = {}
    by_status: dict[str, int] = {}

    for r in rows:
        by_shift[r.shift] = by_shift.get(r.shift, 0) + r.quantity
        by_slot[r.meal_slot] = by_slot.get(r.meal_slot, 0) + r.quantity
        by_menu[r.menu_type] = by_menu.get(r.menu_type, 0) + r.quantity
        by_location[r.delivery_location] = by_location.get(r.delivery_location, 0) + r.quantity
        by_status[r.status] = by_status.get(r.status, 0) + r.quantity

    return {
        "meal_date": target_date.isoformat(),
        "total_orders": total_orders,
        "total_boxes": total_boxes,
        "by_shift": [{"shift": k, "boxes": v} for k, v in sorted(by_shift.items())],
        "by_slot": [{"meal_slot": k, "boxes": v} for k, v in sorted(by_slot.items())],
        "by_menu": [{"menu_type": k, "boxes": v} for k, v in sorted(by_menu.items(), key=lambda x: -x[1])],
        "by_location": [{"location": k, "boxes": v} for k, v in sorted(by_location.items(), key=lambda x: -x[1])],
        "by_status": by_status,
    }


@router.get("/export")
def export_kitchen_sheet_csv(
    meal_date: Optional[date] = None,
    shift: Optional[str] = None,
    status: Optional[str] = None,
    _: User = Depends(require_permission("catering:view_all", "catering:manage")),
    db: Session = Depends(get_db),
):
    q = db.query(MealBooking).options(
        joinedload(MealBooking.employee).joinedload(User.department),
        joinedload(MealBooking.site),
    )
    if meal_date:
        q = q.filter(MealBooking.meal_date == meal_date)
    if shift:
        q = q.filter(MealBooking.shift == shift)
    if status:
        q = q.filter(MealBooking.status == status)
    else:
        q = q.filter(MealBooking.status != "CANCELLED")

    rows = q.order_by(MealBooking.meal_date.desc(), MealBooking.shift.asc(), MealBooking.meal_slot.asc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Order Number",
            "Meal Date",
            "Booking Time",
            "Shift",
            "Meal Slot",
            "Employee ID",
            "Employee Name",
            "Department",
            "Menu Type",
            "Quantity (Boxes)",
            "Delivery Location",
            "Status",
            "Notes",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.order_number,
                r.meal_date.isoformat(),
                r.booking_time,
                r.shift,
                r.meal_slot,
                r.employee.employee_code if r.employee else "",
                r.employee.full_name if r.employee else "",
                r.employee.department.name if r.employee and r.employee.department else "",
                r.menu_type,
                r.quantity,
                r.delivery_location,
                r.status,
                r.notes or "",
            ]
        )

    buf.seek(0)
    filename = f"kitchen_meal_sheet_{meal_date.isoformat() if meal_date else 'all'}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("", response_model=MealBookingOut, status_code=201)
def create_meal_booking(
    payload: MealBookingCreate,
    current_user: User = Depends(require_permission("catering:book", "catering:manage")),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(db, current_user)
    can_manage = "*" in perms or "catering:manage" in perms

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

    # Prevent duplicate individual meal booking for the same employee, date, shift & slot
    if payload.quantity == 1:
        dup = (
            db.query(MealBooking)
            .filter(
                MealBooking.employee_id == emp.id,
                MealBooking.meal_date == payload.meal_date,
                MealBooking.shift == payload.shift,
                MealBooking.meal_slot == payload.meal_slot,
                MealBooking.status != "CANCELLED",
            )
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"A meal box for {emp.full_name} on {payload.meal_date} "
                    f"({payload.shift} - {payload.meal_slot}) is already booked ({dup.order_number})."
                ),
            )

    delivery_loc = (payload.delivery_location or "").strip()
    if payload.catering_point_id:
        cp = db.query(CateringPoint).filter(CateringPoint.id == payload.catering_point_id).first()
        if not cp:
            raise HTTPException(status_code=404, detail="Selected catering drop point does not exist.")
        if not delivery_loc:
            delivery_loc = cp.name
    if not delivery_loc:
        raise HTTPException(
            status_code=400,
            detail="Please select a Catering Drop Point or enter a Delivery Location.",
        )

    order = MealBooking(
        order_number=_next_order_number(db, payload.meal_date),
        employee_id=emp.id,
        requested_by_id=current_user.id,
        site_id=site_id,
        meal_date=payload.meal_date,
        booking_time=payload.booking_time,
        shift=payload.shift,
        meal_slot=payload.meal_slot,
        menu_type=payload.menu_type,
        quantity=payload.quantity,
        catering_point_id=payload.catering_point_id or None,
        delivery_location=delivery_loc,
        status="BOOKED",
        notes=payload.notes,
    )
    db.add(order)
    db.commit()
    return _serialize_meal(_load_meal(db, order.id))


@router.patch("/{order_id}/status", response_model=MealBookingOut)
def update_meal_status(
    order_id: str,
    payload: MealStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = _load_meal(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Meal booking not found.")

    perms = get_user_permissions(db, current_user)
    can_manage = "*" in perms or "catering:manage" in perms

    if payload.status == "CANCELLED":
        if not can_manage and order.employee_id != current_user.id and order.requested_by_id != current_user.id:
            raise HTTPException(status_code=403, detail="You can only cancel your own meal booking.")
        if order.status == "DELIVERED":
            raise HTTPException(status_code=400, detail="Cannot cancel a meal box that has already been delivered.")
    else:
        if not can_manage:
            raise HTTPException(status_code=403, detail="Only Camp/Catering staff can confirm or deliver meal orders.")

    order.status = payload.status
    if payload.kitchen_notes is not None:
        order.kitchen_notes = payload.kitchen_notes
    db.commit()
    return _serialize_meal(_load_meal(db, order.id))
