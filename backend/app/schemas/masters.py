from typing import Optional

from pydantic import BaseModel, Field


class SiteCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    region: Optional[str] = None


class SiteOut(BaseModel):
    id: str
    code: str
    name: str
    region: Optional[str] = None
    is_active: bool

    model_config = {"from_attributes": True}


class DepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)


class DepartmentOut(BaseModel):
    id: str
    code: str
    name: str
    is_active: bool

    model_config = {"from_attributes": True}


class CampBlockCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    site_id: str
    occupancy_group: str = Field(default="ALL", max_length=40)
    description: Optional[str] = None


class CampBlockOut(BaseModel):
    id: str
    code: str
    name: str
    site_id: str
    site_name: Optional[str] = None
    occupancy_group: str
    description: Optional[str] = None
    room_count: int = 0
    total_beds: int = 0
    occupied_beds: int = 0
    is_active: bool


class MessRoomCreate(BaseModel):
    room_number: str = Field(min_length=1, max_length=40)
    block_id: str
    room_type: str = Field(default="SHARED_2", pattern="^(SINGLE|SHARED_2|SHARED_4|VIP)$")
    bed_capacity: int = Field(default=2, ge=1, le=12)
    floor: Optional[str] = None
    status: str = Field(default="AVAILABLE", pattern="^(AVAILABLE|MAINTENANCE)$")
    facilities: Optional[str] = None


class MessRoomUpdate(BaseModel):
    room_type: Optional[str] = Field(default=None, pattern="^(SINGLE|SHARED_2|SHARED_4|VIP)$")
    bed_capacity: Optional[int] = Field(default=None, ge=1, le=12)
    floor: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(AVAILABLE|MAINTENANCE)$")
    facilities: Optional[str] = None
    is_active: Optional[bool] = None


class MessRoomOut(BaseModel):
    id: str
    room_number: str
    block_id: str
    block_code: Optional[str] = None
    block_name: Optional[str] = None
    site_id: Optional[str] = None
    site_name: Optional[str] = None
    room_type: str
    bed_capacity: int
    occupied_beds: int = 0
    available_beds: int = 0
    floor: Optional[str] = None
    status: str
    facilities: Optional[str] = None
    is_active: bool


class CateringPointCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=140)
    site_id: str
    description: Optional[str] = None


class CateringPointOut(BaseModel):
    id: str
    code: str
    name: str
    site_id: str
    site_name: Optional[str] = None
    description: Optional[str] = None
    is_active: bool


class LightVehicleCreate(BaseModel):
    unit_code: str = Field(min_length=2, max_length=40)
    plate_number: str = Field(min_length=3, max_length=40)
    brand_model: str = Field(min_length=2, max_length=120)
    vehicle_type: str = Field(default="DOUBLE_CABIN", pattern="^(DOUBLE_CABIN|SUV_4X4|MINIBUS|MPV)$")
    seat_capacity: int = Field(default=5, ge=1, le=30)
    site_id: str
    current_odometer: float = Field(default=0.0, ge=0)
    fuel_level_pct: int = Field(default=100, ge=0, le=100)
    status: str = Field(default="AVAILABLE", pattern="^(AVAILABLE|IN_USE|MAINTENANCE)$")
    notes: Optional[str] = None


class LightVehicleUpdate(BaseModel):
    brand_model: Optional[str] = None
    vehicle_type: Optional[str] = Field(default=None, pattern="^(DOUBLE_CABIN|SUV_4X4|MINIBUS|MPV)$")
    seat_capacity: Optional[int] = Field(default=None, ge=1, le=30)
    current_odometer: Optional[float] = Field(default=None, ge=0)
    fuel_level_pct: Optional[int] = Field(default=None, ge=0, le=100)
    status: Optional[str] = Field(default=None, pattern="^(AVAILABLE|IN_USE|MAINTENANCE)$")
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class LightVehicleOut(BaseModel):
    id: str
    unit_code: str
    plate_number: str
    brand_model: str
    vehicle_type: str
    seat_capacity: int
    site_id: str
    site_name: Optional[str] = None
    current_odometer: float
    fuel_level_pct: int
    status: str
    notes: Optional[str] = None
    is_active: bool
