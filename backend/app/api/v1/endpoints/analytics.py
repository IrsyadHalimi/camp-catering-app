from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_permission
from app.api.v1.endpoints.masters import _room_occupancy_map
from app.db.session import get_db
from app.models import CampBlock, LightVehicle, MealBooking, MessBooking, MessRoom, User, VehicleBooking

router = APIRouter()


@router.get("/analytics/overview")
def get_analytics_overview(
    site_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    _: User = Depends(require_permission("dashboard:view")),
    db: Session = Depends(get_db),
):
    today = date.today()

    # 1. Mess Occupancy by Block
    blocks_q = db.query(CampBlock).options(joinedload(CampBlock.rooms), joinedload(CampBlock.site))
    if site_id:
        blocks_q = blocks_q.filter(CampBlock.site_id == site_id)
    blocks = blocks_q.filter(CampBlock.is_active.is_(True)).order_by(CampBlock.code.asc()).all()
    occ_map = _room_occupancy_map(db, today)

    total_beds = 0
    occupied_beds = 0
    occupancy_by_block = []
    for b in blocks:
        active_rooms = [r for r in b.rooms if r.is_active]
        b_beds = sum(r.bed_capacity for r in active_rooms)
        b_occ = sum(occ_map.get(r.id, 0) for r in active_rooms)
        total_beds += b_beds
        occupied_beds += b_occ
        occupancy_by_block.append(
            {
                "block_id": b.id,
                "block_code": b.code,
                "block_name": b.name,
                "site_name": b.site.name if b.site else "-",
                "room_count": len(active_rooms),
                "total_beds": b_beds,
                "occupied_beds": b_occ,
                "available_beds": max(0, b_beds - b_occ),
                "occupancy_pct": round((b_occ / b_beds) * 100) if b_beds > 0 else 0,
            }
        )

    mess_pending_q = db.query(func.count(MessBooking.id)).filter(MessBooking.status == "PENDING")
    if site_id:
        mess_pending_q = mess_pending_q.filter(MessBooking.site_id == site_id)
    pending_mess = mess_pending_q.scalar() or 0

    # Upcoming mess arrivals
    arrivals_q = (
        db.query(MessBooking)
        .options(joinedload(MessBooking.employee), joinedload(MessBooking.room).joinedload(MessRoom.block))
        .filter(MessBooking.status.in_(["PENDING", "APPROVED", "CHECKED_IN"]))
    )
    if site_id:
        arrivals_q = arrivals_q.filter(MessBooking.site_id == site_id)
    upcoming_arrivals = [
        {
            "id": b.id,
            "booking_number": b.booking_number,
            "employee_name": b.employee.full_name if b.employee else "-",
            "arrival_date": b.arrival_date.isoformat(),
            "arrival_time": b.arrival_time,
            "checkout_date": b.checkout_date.isoformat(),
            "room_number": b.room.room_number if b.room else "Unassigned",
            "block_code": b.room.block.code if b.room and b.room.block else "-",
            "status": b.status,
            "purpose": b.purpose,
        }
        for b in arrivals_q.order_by(MessBooking.arrival_date.asc()).limit(6).all()
    ]

    # 2. Meal Box Catering Stats
    meals_q = db.query(MealBooking).filter(MealBooking.status != "CANCELLED")
    if site_id:
        meals_q = meals_q.filter(MealBooking.site_id == site_id)
    if start_date:
        meals_q = meals_q.filter(MealBooking.meal_date >= start_date)
    if end_date:
        meals_q = meals_q.filter(MealBooking.meal_date <= end_date)
    meals = meals_q.all()

    total_meal_boxes = sum(m.quantity for m in meals)
    today_meal_boxes = sum(m.quantity for m in meals if m.meal_date == today)
    shift1_boxes = sum(m.quantity for m in meals if m.shift == "SHIFT_1")
    shift2_boxes = sum(m.quantity for m in meals if m.shift == "SHIFT_2")
    pending_meals = sum(1 for m in meals if m.status == "BOOKED")

    slot_totals: dict[str, int] = {"BREAKFAST": 0, "LUNCH": 0, "DINNER": 0, "SUPPER": 0}
    loc_totals: dict[str, int] = {}
    for m in meals:
        slot_totals[m.meal_slot] = slot_totals.get(m.meal_slot, 0) + m.quantity
        loc_totals[m.delivery_location] = loc_totals.get(m.delivery_location, 0) + m.quantity

    meals_by_slot = [{"slot": k, "boxes": v} for k, v in slot_totals.items()]
    meals_by_location = [
        {"location": k, "boxes": v}
        for k, v in sorted(loc_totals.items(), key=lambda x: -x[1])[:6]
    ]

    # 3. Light Vehicle Fleet & Trips
    veh_q = db.query(LightVehicle).options(joinedload(LightVehicle.site)).filter(LightVehicle.is_active.is_(True))
    if site_id:
        veh_q = veh_q.filter(LightVehicle.site_id == site_id)
    vehicles = veh_q.order_by(LightVehicle.unit_code.asc()).all()

    lv_total = len(vehicles)
    lv_available = sum(1 for v in vehicles if v.status == "AVAILABLE")
    lv_in_use = sum(1 for v in vehicles if v.status == "IN_USE")
    lv_maintenance = sum(1 for v in vehicles if v.status == "MAINTENANCE")

    vb_q = db.query(VehicleBooking).options(joinedload(VehicleBooking.requester), joinedload(VehicleBooking.vehicle))
    if site_id:
        vb_q = vb_q.filter(VehicleBooking.site_id == site_id)
    if start_date:
        vb_q = vb_q.filter(VehicleBooking.usage_date >= start_date)
    if end_date:
        vb_q = vb_q.filter(VehicleBooking.usage_date <= end_date)
    all_trips = vb_q.all()

    pending_lv = sum(1 for t in all_trips if t.status == "PENDING")
    total_distance_km = round(sum(t.distance_km or 0.0 for t in all_trips), 1)
    active_trips = [
        {
            "id": t.id,
            "booking_number": t.booking_number,
            "requester_name": t.requester.full_name if t.requester else "-",
            "vehicle_code": t.vehicle.unit_code if t.vehicle else "Unassigned",
            "destination": t.destination,
            "usage_date": t.usage_date.isoformat(),
            "start_time": t.start_time,
            "status": t.status,
            "driver_name": t.driver_name,
        }
        for t in sorted(
            [x for x in all_trips if x.status in ("PENDING", "APPROVED", "DISPATCHED")],
            key=lambda x: (x.usage_date, x.start_time),
        )[:6]
    ]

    fleet_status = [
        {
            "id": v.id,
            "unit_code": v.unit_code,
            "plate_number": v.plate_number,
            "brand_model": v.brand_model,
            "vehicle_type": v.vehicle_type,
            "seat_capacity": v.seat_capacity,
            "current_odometer": v.current_odometer,
            "fuel_level_pct": v.fuel_level_pct,
            "status": v.status,
            "site_name": v.site.name if v.site else "-",
        }
        for v in vehicles
    ]

    # Daily 7-day meal trend
    daily_meals = []
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        s1 = sum(m.quantity for m in meals if m.meal_date == d and m.shift == "SHIFT_1")
        s2 = sum(m.quantity for m in meals if m.meal_date == d and m.shift == "SHIFT_2")
        daily_meals.append({"date": d.isoformat(), "shift_1": s1, "shift_2": s2, "total": s1 + s2})

    return {
        "kpis": {
            "total_beds": total_beds,
            "occupied_beds": occupied_beds,
            "available_beds": max(0, total_beds - occupied_beds),
            "occupancy_pct": round((occupied_beds / total_beds) * 100) if total_beds > 0 else 0,
            "total_meal_boxes": total_meal_boxes,
            "today_meal_boxes": today_meal_boxes,
            "shift1_boxes": shift1_boxes,
            "shift2_boxes": shift2_boxes,
            "lv_total": lv_total,
            "lv_available": lv_available,
            "lv_in_use": lv_in_use,
            "lv_maintenance": lv_maintenance,
            "total_distance_km": total_distance_km,
            "pending_mess": pending_mess,
            "pending_meals": pending_meals,
            "pending_lv": pending_lv,
            "total_pending": pending_mess + pending_lv,
        },
        "occupancy_by_block": occupancy_by_block,
        "meals_by_slot": meals_by_slot,
        "meals_by_location": meals_by_location,
        "daily_meals": daily_meals,
        "fleet_status": fleet_status,
        "upcoming_arrivals": upcoming_arrivals,
        "active_trips": active_trips,
    }


@router.get("/search")
def global_search(
    q: str = Query(min_length=1),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    like = f"%{q.strip()}%"
    results = []

    for b in (
        db.query(MessBooking)
        .options(joinedload(MessBooking.employee))
        .filter(or_(MessBooking.booking_number.ilike(like), MessBooking.notes.ilike(like)))
        .limit(4)
        .all()
    ):
        results.append(
            {
                "type": "MESS",
                "target_tab": "mess",
                "title": b.booking_number,
                "subtitle": f"{b.employee.full_name if b.employee else '-'} • {b.status}",
                "term": b.booking_number,
            }
        )

    for m in (
        db.query(MealBooking)
        .options(joinedload(MealBooking.employee))
        .filter(or_(MealBooking.order_number.ilike(like), MealBooking.delivery_location.ilike(like)))
        .limit(4)
        .all()
    ):
        results.append(
            {
                "type": "MEAL",
                "target_tab": "catering",
                "title": m.order_number,
                "subtitle": f"{m.meal_date} • {m.shift} {m.meal_slot} ({m.quantity} box)",
                "term": m.order_number,
            }
        )

    for v in (
        db.query(VehicleBooking)
        .options(joinedload(VehicleBooking.requester))
        .filter(or_(VehicleBooking.booking_number.ilike(like), VehicleBooking.destination.ilike(like)))
        .limit(4)
        .all()
    ):
        results.append(
            {
                "type": "VEHICLE",
                "target_tab": "vehicles",
                "title": v.booking_number,
                "subtitle": f"{v.destination} • {v.status}",
                "term": v.booking_number,
            }
        )

    for lv in (
        db.query(LightVehicle)
        .filter(or_(LightVehicle.unit_code.ilike(like), LightVehicle.plate_number.ilike(like)))
        .limit(3)
        .all()
    ):
        results.append(
            {
                "type": "LV FLEET",
                "target_tab": "masters",
                "title": f"{lv.unit_code} ({lv.plate_number})",
                "subtitle": f"{lv.brand_model} • {lv.status}",
                "term": lv.unit_code,
            }
        )

    return {"items": results[:12]}
