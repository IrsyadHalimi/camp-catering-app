from typing import Optional

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.base import UUIDTimestampMixin


class Site(UUIDTimestampMixin, Base):
    __tablename__ = "sites"

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Department(UUIDTimestampMixin, Base):
    __tablename__ = "departments"

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CampBlock(UUIDTimestampMixin, Base):
    __tablename__ = "camp_blocks"

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    site_id: Mapped[str] = mapped_column(String(36), ForeignKey("sites.id"), nullable=False, index=True)
    occupancy_group: Mapped[str] = mapped_column(String(40), default="ALL", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    site = relationship("Site")
    rooms = relationship("MessRoom", back_populates="block")


class MessRoom(UUIDTimestampMixin, Base):
    __tablename__ = "mess_rooms"
    __table_args__ = (UniqueConstraint("block_id", "room_number", name="uq_block_room_number"),)

    room_number: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    block_id: Mapped[str] = mapped_column(String(36), ForeignKey("camp_blocks.id"), nullable=False, index=True)
    room_type: Mapped[str] = mapped_column(String(30), default="SHARED_2", nullable=False)  # SINGLE | SHARED_2 | SHARED_4 | VIP
    bed_capacity: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    floor: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="AVAILABLE", nullable=False)  # AVAILABLE | MAINTENANCE
    facilities: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    block = relationship("CampBlock", back_populates="rooms")


class CateringPoint(UUIDTimestampMixin, Base):
    __tablename__ = "catering_points"

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    site_id: Mapped[str] = mapped_column(String(36), ForeignKey("sites.id"), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    site = relationship("Site")


class LightVehicle(UUIDTimestampMixin, Base):
    __tablename__ = "light_vehicles"

    unit_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    plate_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    brand_model: Mapped[str] = mapped_column(String(120), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(30), default="DOUBLE_CABIN", nullable=False)  # DOUBLE_CABIN | SUV_4X4 | MINIBUS | MPV
    seat_capacity: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    site_id: Mapped[str] = mapped_column(String(36), ForeignKey("sites.id"), nullable=False, index=True)
    current_odometer: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fuel_level_pct: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="AVAILABLE", nullable=False)  # AVAILABLE | IN_USE | MAINTENANCE
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    site = relationship("Site")
