from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_permission
from app.db.session import get_db
from app.models import CampBlock, CateringPoint, Department, LightVehicle, MessBooking, MessRoom, Site, User
from app.schemas.common import PaginatedResponse, paginate
from app.schemas.masters import (
    CampBlockCreate,
    CampBlockOut,
    CateringPointCreate,
    CateringPointOut,
    DepartmentCreate,
    DepartmentOut,
    LightVehicleCreate,
    LightVehicleOut,
    LightVehicleUpdate,
    MessRoomCreate,
    MessRoomOut,
    MessRoomUpdate,
    SiteCreate,
    SiteOut,
)

router = APIRouter()


def _room_occupancy_map(db: Session, ref_date: Optional[date] = None) -> dict[str, int]:
    """Count currently occupied beds per room (CHECKED_IN or APPROVED overlapping ref_date)."""
    d = ref_date or date.today()
    rows = (
        db.query(MessBooking.room_id, func.count(MessBooking.id))
        .filter(
            MessBooking.room_id.is_not(None),
            or_(
                MessBooking.status == "CHECKED_IN",
                (
                    (MessBooking.status == "APPROVED")
                    & (MessBooking.arrival_date <= d)
                    & (MessBooking.checkout_date >= d)
                ),
            ),
        )
        .group_by(MessBooking.room_id)
        .all()
    )
    return {room_id: int(cnt) for room_id, cnt in rows}


def _serialize_room(room: MessRoom, occ_map: dict[str, int]) -> dict:
    occupied = occ_map.get(room.id, 0)
    avail = max(0, room.bed_capacity - occupied) if room.status == "AVAILABLE" and room.is_active else 0
    return {
        "id": room.id,
        "room_number": room.room_number,
        "block_id": room.block_id,
        "block_code": room.block.code if room.block else None,
        "block_name": room.block.name if room.block else None,
        "site_id": room.block.site_id if room.block else None,
        "site_name": room.block.site.name if room.block and room.block.site else None,
        "room_type": room.room_type,
        "bed_capacity": room.bed_capacity,
        "occupied_beds": occupied,
        "available_beds": avail,
        "floor": room.floor,
        "status": room.status,
        "facilities": room.facilities,
        "is_active": room.is_active,
    }


def _serialize_vehicle(v: LightVehicle) -> dict:
    return {
        "id": v.id,
        "unit_code": v.unit_code,
        "plate_number": v.plate_number,
        "brand_model": v.brand_model,
        "vehicle_type": v.vehicle_type,
        "seat_capacity": v.seat_capacity,
        "site_id": v.site_id,
        "site_name": v.site.name if v.site else None,
        "current_odometer": v.current_odometer,
        "fuel_level_pct": v.fuel_level_pct,
        "status": v.status,
        "notes": v.notes,
        "is_active": v.is_active,
    }


# ─── SITES ───────────────────────────────────────────────────────────────────

@router.get("/sites", response_model=PaginatedResponse[SiteOut])
def list_sites(
    search: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Site)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(Site.code.ilike(like), Site.name.ilike(like)))
    total = q.count()
    items = q.order_by(Site.name.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return paginate(items, total, page, page_size)


@router.post("/sites", response_model=SiteOut, status_code=201)
def create_site(
    payload: SiteCreate,
    _: User = Depends(require_permission("master:manage")),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.query(Site).filter(Site.code == code).first():
        raise HTTPException(status_code=409, detail=f"Site code '{code}' already exists.")
    obj = Site(code=code, name=payload.name.strip(), region=payload.region)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


# ─── DEPARTMENTS ─────────────────────────────────────────────────────────────

@router.get("/departments", response_model=PaginatedResponse[DepartmentOut])
def list_departments(
    search: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Department)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(Department.code.ilike(like), Department.name.ilike(like)))
    total = q.count()
    items = q.order_by(Department.name.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return paginate(items, total, page, page_size)


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(
    payload: DepartmentCreate,
    _: User = Depends(require_permission("master:manage")),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.query(Department).filter(Department.code == code).first():
        raise HTTPException(status_code=409, detail=f"Department code '{code}' already exists.")
    obj = Department(code=code, name=payload.name.strip())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


# ─── CAMP BLOCKS ─────────────────────────────────────────────────────────────

@router.get("/blocks", response_model=PaginatedResponse[CampBlockOut])
def list_blocks(
    search: Optional[str] = None,
    site_id: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(CampBlock).options(joinedload(CampBlock.site), joinedload(CampBlock.rooms))
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(CampBlock.code.ilike(like), CampBlock.name.ilike(like)))
    if site_id:
        q = q.filter(CampBlock.site_id == site_id)
    total = q.count()
    rows = q.order_by(CampBlock.code.asc()).offset((page - 1) * page_size).limit(page_size).all()
    occ_map = _room_occupancy_map(db)
    serialized = []
    for b in rows:
        active_rooms = [r for r in b.rooms if r.is_active]
        total_beds = sum(r.bed_capacity for r in active_rooms)
        occ_beds = sum(occ_map.get(r.id, 0) for r in active_rooms)
        serialized.append(
            {
                "id": b.id,
                "code": b.code,
                "name": b.name,
                "site_id": b.site_id,
                "site_name": b.site.name if b.site else None,
                "occupancy_group": b.occupancy_group,
                "description": b.description,
                "room_count": len(active_rooms),
                "total_beds": total_beds,
                "occupied_beds": occ_beds,
                "is_active": b.is_active,
            }
        )
    return paginate(serialized, total, page, page_size)


@router.post("/blocks", response_model=CampBlockOut, status_code=201)
def create_block(
    payload: CampBlockCreate,
    _: User = Depends(require_permission("master:manage", "mess:manage")),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.query(CampBlock).filter(CampBlock.code == code).first():
        raise HTTPException(status_code=409, detail=f"Camp block code '{code}' already exists.")
    site = db.query(Site).filter(Site.id == payload.site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Selected site does not exist.")
    obj = CampBlock(
        code=code,
        name=payload.name.strip(),
        site_id=payload.site_id,
        occupancy_group=payload.occupancy_group.strip().upper(),
        description=payload.description,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return {
        "id": obj.id,
        "code": obj.code,
        "name": obj.name,
        "site_id": obj.site_id,
        "site_name": site.name,
        "occupancy_group": obj.occupancy_group,
        "description": obj.description,
        "room_count": 0,
        "total_beds": 0,
        "occupied_beds": 0,
        "is_active": obj.is_active,
    }


# ─── MESS ROOMS ──────────────────────────────────────────────────────────────

@router.get("/rooms", response_model=PaginatedResponse[MessRoomOut])
def list_rooms(
    search: Optional[str] = None,
    block_id: Optional[str] = None,
    room_type: Optional[str] = None,
    available_only: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(MessRoom).options(joinedload(MessRoom.block).joinedload(CampBlock.site))
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(MessRoom.room_number.ilike(like), MessRoom.facilities.ilike(like)))
    if block_id:
        q = q.filter(MessRoom.block_id == block_id)
    if room_type:
        q = q.filter(MessRoom.room_type == room_type)

    rows = q.order_by(MessRoom.room_number.asc()).all()
    occ_map = _room_occupancy_map(db)
    serialized = [_serialize_room(r, occ_map) for r in rows]
    if available_only:
        serialized = [r for r in serialized if r["available_beds"] > 0 and r["status"] == "AVAILABLE"]

    total = len(serialized)
    start = (page - 1) * page_size
    return paginate(serialized[start : start + page_size], total, page, page_size)


@router.post("/rooms", response_model=MessRoomOut, status_code=201)
def create_room(
    payload: MessRoomCreate,
    _: User = Depends(require_permission("master:manage", "mess:manage")),
    db: Session = Depends(get_db),
):
    block = (
        db.query(CampBlock)
        .options(joinedload(CampBlock.site))
        .filter(CampBlock.id == payload.block_id)
        .first()
    )
    if not block:
        raise HTTPException(status_code=404, detail="Selected camp block does not exist.")
    room_no = payload.room_number.strip().upper()
    exists = (
        db.query(MessRoom)
        .filter(MessRoom.block_id == payload.block_id, MessRoom.room_number == room_no)
        .first()
    )
    if exists:
        raise HTTPException(status_code=409, detail=f"Room '{room_no}' already exists in block {block.code}.")
    room = MessRoom(
        room_number=room_no,
        block_id=payload.block_id,
        room_type=payload.room_type,
        bed_capacity=payload.bed_capacity,
        floor=payload.floor,
        status=payload.status,
        facilities=payload.facilities,
    )
    db.add(room)
    db.commit()
    room = (
        db.query(MessRoom)
        .options(joinedload(MessRoom.block).joinedload(CampBlock.site))
        .filter(MessRoom.id == room.id)
        .first()
    )
    return _serialize_room(room, _room_occupancy_map(db))


@router.patch("/rooms/{room_id}", response_model=MessRoomOut)
def update_room(
    room_id: str,
    payload: MessRoomUpdate,
    _: User = Depends(require_permission("master:manage", "mess:manage")),
    db: Session = Depends(get_db),
):
    room = (
        db.query(MessRoom)
        .options(joinedload(MessRoom.block).joinedload(CampBlock.site))
        .filter(MessRoom.id == room_id)
        .first()
    )
    if not room:
        raise HTTPException(status_code=404, detail="Mess room not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(room, k, v)
    db.commit()
    db.refresh(room)
    return _serialize_room(room, _room_occupancy_map(db))


# ─── CATERING DROP POINTS ────────────────────────────────────────────────────

@router.get("/catering-points", response_model=PaginatedResponse[CateringPointOut])
def list_catering_points(
    search: Optional[str] = None,
    site_id: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(CateringPoint).options(joinedload(CateringPoint.site))
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(CateringPoint.code.ilike(like), CateringPoint.name.ilike(like)))
    if site_id:
        q = q.filter(CateringPoint.site_id == site_id)
    total = q.count()
    rows = q.order_by(CateringPoint.name.asc()).offset((page - 1) * page_size).limit(page_size).all()
    items = [
        {
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "site_id": p.site_id,
            "site_name": p.site.name if p.site else None,
            "description": p.description,
            "is_active": p.is_active,
        }
        for p in rows
    ]
    return paginate(items, total, page, page_size)


@router.post("/catering-points", response_model=CateringPointOut, status_code=201)
def create_catering_point(
    payload: CateringPointCreate,
    _: User = Depends(require_permission("master:manage", "catering:manage")),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.query(CateringPoint).filter(CateringPoint.code == code).first():
        raise HTTPException(status_code=409, detail=f"Catering point code '{code}' already exists.")
    site = db.query(Site).filter(Site.id == payload.site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Selected site does not exist.")
    obj = CateringPoint(
        code=code,
        name=payload.name.strip(),
        site_id=payload.site_id,
        description=payload.description,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return {
        "id": obj.id,
        "code": obj.code,
        "name": obj.name,
        "site_id": obj.site_id,
        "site_name": site.name,
        "description": obj.description,
        "is_active": obj.is_active,
    }


# ─── LIGHT VEHICLES (LV) ─────────────────────────────────────────────────────

@router.get("/vehicles", response_model=PaginatedResponse[LightVehicleOut])
def list_vehicles(
    search: Optional[str] = None,
    site_id: Optional[str] = None,
    status: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(LightVehicle).options(joinedload(LightVehicle.site))
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                LightVehicle.unit_code.ilike(like),
                LightVehicle.plate_number.ilike(like),
                LightVehicle.brand_model.ilike(like),
            )
        )
    if site_id:
        q = q.filter(LightVehicle.site_id == site_id)
    if status:
        q = q.filter(LightVehicle.status == status)
    total = q.count()
    rows = q.order_by(LightVehicle.unit_code.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return paginate([_serialize_vehicle(v) for v in rows], total, page, page_size)


@router.post("/vehicles", response_model=LightVehicleOut, status_code=201)
def create_vehicle(
    payload: LightVehicleCreate,
    _: User = Depends(require_permission("master:manage", "vehicle:manage")),
    db: Session = Depends(get_db),
):
    unit_code = payload.unit_code.strip().upper()
    plate = payload.plate_number.strip().upper()
    if (
        db.query(LightVehicle)
        .filter(or_(LightVehicle.unit_code == unit_code, LightVehicle.plate_number == plate))
        .first()
    ):
        raise HTTPException(status_code=409, detail="Vehicle unit code or plate number already exists.")
    site = db.query(Site).filter(Site.id == payload.site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Selected site does not exist.")
    obj = LightVehicle(
        unit_code=unit_code,
        plate_number=plate,
        brand_model=payload.brand_model.strip(),
        vehicle_type=payload.vehicle_type,
        seat_capacity=payload.seat_capacity,
        site_id=payload.site_id,
        current_odometer=payload.current_odometer,
        fuel_level_pct=payload.fuel_level_pct,
        status=payload.status,
        notes=payload.notes,
    )
    db.add(obj)
    db.commit()
    obj = db.query(LightVehicle).options(joinedload(LightVehicle.site)).filter(LightVehicle.id == obj.id).first()
    return _serialize_vehicle(obj)


@router.patch("/vehicles/{vehicle_id}", response_model=LightVehicleOut)
def update_vehicle(
    vehicle_id: str,
    payload: LightVehicleUpdate,
    _: User = Depends(require_permission("master:manage", "vehicle:manage")),
    db: Session = Depends(get_db),
):
    v = db.query(LightVehicle).options(joinedload(LightVehicle.site)).filter(LightVehicle.id == vehicle_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Light vehicle not found.")
    for k, val in payload.model_dump(exclude_unset=True).items():
        setattr(v, k, val)
    db.commit()
    db.refresh(v)
    return _serialize_vehicle(v)
