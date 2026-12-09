from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"


# ─── MESS BOOKINGS ───────────────────────────────────────────────────────────

class MessBookingCreate(BaseModel):
    employee_id: Optional[str] = None  # Defaults to current user unless admin books for someone else
    site_id: Optional[str] = None
    preferred_room_type: str = Field(default="SHARED_2", pattern="^(SINGLE|SHARED_2|SHARED_4|VIP)$")
    purpose: str = Field(default="ROSTER_ON", pattern="^(ROSTER_ON|SITE_VISIT|NEW_HIRE|TRAINING)$")
    arrival_date: date
    arrival_time: str = Field(default="08:00", pattern=TIME_PATTERN)
    checkout_date: date
    checkout_time: str = Field(default="12:00", pattern=TIME_PATTERN)
    notes: Optional[str] = None

    @field_validator("checkout_date")
    @classmethod
    def validate_dates(cls, v: date, info):
        arr = info.data.get("arrival_date")
        if arr and v < arr:
            raise ValueError("Check-out date cannot be earlier than arrival date.")
        return v


class MessApproveRequest(BaseModel):
    room_id: str
    admin_notes: Optional[str] = None


class MessActionRequest(BaseModel):
    admin_notes: Optional[str] = None


class MessBookingOut(BaseModel):
    id: str
    booking_number: str
    employee_id: str
    employee_code: str
    employee_name: str
    department_name: Optional[str] = None
    requested_by_name: str
    site_id: str
    site_name: str
    room_id: Optional[str] = None
    room_number: Optional[str] = None
    block_code: Optional[str] = None
    block_name: Optional[str] = None
    preferred_room_type: str
    purpose: str
    arrival_date: date
    arrival_time: str
    checkout_date: date
    checkout_time: str
    nights: int
    status: str
    approved_by_name: Optional[str] = None
    checked_in_at: Optional[datetime] = None
    checked_out_at: Optional[datetime] = None
    notes: Optional[str] = None
    admin_notes: Optional[str] = None
    created_at: datetime


# ─── MEAL BOX BOOKINGS ───────────────────────────────────────────────────────

class MealBookingCreate(BaseModel):
    employee_id: Optional[str] = None
    site_id: Optional[str] = None
    meal_date: date
    booking_time: str = Field(default="06:00", pattern=TIME_PATTERN)
    shift: str = Field(default="SHIFT_1", pattern="^(SHIFT_1|SHIFT_2)$")
    meal_slot: str = Field(default="LUNCH", pattern="^(BREAKFAST|LUNCH|DINNER|SUPPER)$")
    menu_type: str = Field(
        default="REGULAR",
        pattern="^(REGULAR|HALAL_SPECIAL|VEGETARIAN|LOW_SUGAR|EXTRA_PORTION)$",
    )
    quantity: int = Field(default=1, ge=1, le=200)
    catering_point_id: Optional[str] = None
    delivery_location: Optional[str] = Field(default=None, max_length=180)
    notes: Optional[str] = None


class MealStatusUpdate(BaseModel):
    status: str = Field(pattern="^(BOOKED|CONFIRMED|DELIVERED|CANCELLED)$")
    kitchen_notes: Optional[str] = None


class MealBookingOut(BaseModel):
    id: str
    order_number: str
    employee_id: str
    employee_code: str
    employee_name: str
    department_name: Optional[str] = None
    requested_by_name: str
    site_id: str
    site_name: str
    meal_date: date
    booking_time: str
    shift: str
    meal_slot: str
    menu_type: str
    quantity: int
    catering_point_id: Optional[str] = None
    catering_point_name: Optional[str] = None
    delivery_location: str
    status: str
    notes: Optional[str] = None
    kitchen_notes: Optional[str] = None
    created_at: datetime


# ─── LIGHT VEHICLE (LV) BOOKINGS ─────────────────────────────────────────────

class VehicleBookingCreate(BaseModel):
    site_id: Optional[str] = None
    vehicle_id: Optional[str] = None  # Optional preference; dispatcher confirms on approve
    usage_date: date
    start_time: str = Field(default="07:00", pattern=TIME_PATTERN)
    expected_return_date: date
    expected_return_time: str = Field(default="17:00", pattern=TIME_PATTERN)
    destination: str = Field(min_length=2, max_length=200)
    purpose: str = Field(min_length=3)
    passenger_count: int = Field(default=1, ge=1, le=30)
    driver_name: str = Field(min_length=2, max_length=120)
    notes: Optional[str] = None

    @field_validator("expected_return_date")
    @classmethod
    def validate_return_date(cls, v: date, info):
        u = info.data.get("usage_date")
        if u and v < u:
            raise ValueError("Expected return date cannot be earlier than usage date.")
        return v


class VehicleApproveRequest(BaseModel):
    vehicle_id: str
    dispatcher_notes: Optional[str] = None


class VehicleDispatchRequest(BaseModel):
    odometer_start: float = Field(ge=0)
    fuel_out_pct: int = Field(default=100, ge=0, le=100)
    driver_name: Optional[str] = None
    dispatcher_notes: Optional[str] = None


class VehicleReturnRequest(BaseModel):
    odometer_end: float = Field(ge=0)
    fuel_in_pct: int = Field(default=50, ge=0, le=100)
    return_condition: str = Field(
        default="GOOD",
        pattern="^(GOOD|NEEDS_CLEANING|MINOR_DAMAGE|MAINTENANCE_REQUIRED)$",
    )
    dispatcher_notes: Optional[str] = None


class VehicleActionRequest(BaseModel):
    dispatcher_notes: Optional[str] = None


class VehicleBookingOut(BaseModel):
    id: str
    booking_number: str
    requester_id: str
    requester_code: str
    requester_name: str
    department_name: Optional[str] = None
    site_id: str
    site_name: str
    vehicle_id: Optional[str] = None
    vehicle_code: Optional[str] = None
    vehicle_plate: Optional[str] = None
    vehicle_model: Optional[str] = None
    usage_date: date
    start_time: str
    expected_return_date: date
    expected_return_time: str
    destination: str
    purpose: str
    passenger_count: int
    driver_name: str
    status: str
    approved_by_name: Optional[str] = None
    odometer_start: Optional[float] = None
    odometer_end: Optional[float] = None
    distance_km: Optional[float] = None
    fuel_out_pct: Optional[int] = None
    fuel_in_pct: Optional[int] = None
    dispatched_at: Optional[datetime] = None
    returned_at: Optional[datetime] = None
    return_condition: Optional[str] = None
    notes: Optional[str] = None
    dispatcher_notes: Optional[str] = None
    created_at: datetime
