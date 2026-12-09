from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.base import UUIDTimestampMixin


class MessBooking(UUIDTimestampMixin, Base):
    __tablename__ = "mess_bookings"

    booking_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    employee_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    requested_by_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    site_id: Mapped[str] = mapped_column(String(36), ForeignKey("sites.id"), nullable=False, index=True)
    room_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("mess_rooms.id"), nullable=True, index=True)

    preferred_room_type: Mapped[str] = mapped_column(String(30), default="SHARED_2", nullable=False)
    purpose: Mapped[str] = mapped_column(String(40), default="ROSTER_ON", nullable=False)  # ROSTER_ON | SITE_VISIT | NEW_HIRE | TRAINING
    arrival_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    arrival_time: Mapped[str] = mapped_column(String(5), default="08:00", nullable=False)
    checkout_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    checkout_time: Mapped[str] = mapped_column(String(5), default="12:00", nullable=False)

    status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False, index=True)
    # PENDING | APPROVED | CHECKED_IN | CHECKED_OUT | REJECTED | CANCELLED
    approved_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    checked_in_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    checked_out_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    employee = relationship("User", foreign_keys=[employee_id])
    requested_by = relationship("User", foreign_keys=[requested_by_id])
    approved_by = relationship("User", foreign_keys=[approved_by_id])
    site = relationship("Site")
    room = relationship("MessRoom")


class MealBooking(UUIDTimestampMixin, Base):
    __tablename__ = "meal_bookings"

    order_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    employee_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    requested_by_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    site_id: Mapped[str] = mapped_column(String(36), ForeignKey("sites.id"), nullable=False, index=True)

    meal_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    booking_time: Mapped[str] = mapped_column(String(5), default="06:00", nullable=False)
    shift: Mapped[str] = mapped_column(String(20), default="SHIFT_1", nullable=False, index=True)  # SHIFT_1 | SHIFT_2
    meal_slot: Mapped[str] = mapped_column(String(20), default="LUNCH", nullable=False, index=True)  # BREAKFAST | LUNCH | DINNER | SUPPER
    menu_type: Mapped[str] = mapped_column(String(30), default="REGULAR", nullable=False)  # REGULAR | HALAL_SPECIAL | VEGETARIAN | LOW_SUGAR | EXTRA_PORTION
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    catering_point_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("catering_points.id"), nullable=True, index=True)
    delivery_location: Mapped[str] = mapped_column(String(180), nullable=False)

    status: Mapped[str] = mapped_column(String(20), default="BOOKED", nullable=False, index=True)
    # BOOKED | CONFIRMED | DELIVERED | CANCELLED
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    kitchen_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    employee = relationship("User", foreign_keys=[employee_id])
    requested_by = relationship("User", foreign_keys=[requested_by_id])
    site = relationship("Site")
    catering_point = relationship("CateringPoint")


class VehicleBooking(UUIDTimestampMixin, Base):
    __tablename__ = "vehicle_bookings"

    booking_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    requester_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    site_id: Mapped[str] = mapped_column(String(36), ForeignKey("sites.id"), nullable=False, index=True)
    vehicle_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("light_vehicles.id"), nullable=True, index=True)

    usage_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[str] = mapped_column(String(5), default="07:00", nullable=False)
    expected_return_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_return_time: Mapped[str] = mapped_column(String(5), default="17:00", nullable=False)

    destination: Mapped[str] = mapped_column(String(200), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    passenger_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    driver_name: Mapped[str] = mapped_column(String(120), nullable=False)

    status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False, index=True)
    # PENDING | APPROVED | DISPATCHED | RETURNED | REJECTED | CANCELLED
    approved_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)

    odometer_start: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    odometer_end: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    distance_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fuel_out_pct: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fuel_in_pct: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    dispatched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    returned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    return_condition: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)  # GOOD | NEEDS_CLEANING | MINOR_DAMAGE | MAINTENANCE_REQUIRED

    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dispatcher_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    requester = relationship("User", foreign_keys=[requester_id])
    approved_by = relationship("User", foreign_keys=[approved_by_id])
    site = relationship("Site")
    vehicle = relationship("LightVehicle")
