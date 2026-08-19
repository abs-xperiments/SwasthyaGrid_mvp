"""Canonical SwasthyaGrid data model.

Design note: only *observed* hospital state is stored (bed states, rosters,
resource counts). Effective capacity, Capacity Shadow and blocker attribution are
never persisted -- they are derived by the capacity engine so that the numbers on
screen can always be traced back to raw operational state.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class BedState(str, enum.Enum):
    """Physical/administrative state of a bed as recorded by ward staff."""

    AVAILABLE = "AVAILABLE"
    OCCUPIED = "OCCUPIED"
    CLEANING = "CLEANING"
    MAINTENANCE = "MAINTENANCE"
    RESERVED = "RESERVED"
    ISOLATION_RESERVED = "ISOLATION_RESERVED"


class BlockerType(str, enum.Enum):
    """Why a physically vacant bed is not usable right now.

    Derived by the capacity engine; each blocked bed is attributed to exactly one
    blocker so the decomposition reconciles against Capacity Shadow.
    """

    CLEANING = "CLEANING"
    MAINTENANCE = "MAINTENANCE"
    STAFFING = "STAFFING"
    OXYGEN = "OXYGEN"
    EQUIPMENT = "EQUIPMENT"
    ISOLATION_RESERVE = "ISOLATION_RESERVE"
    ADMIN_HOLD = "ADMIN_HOLD"


class RecommendationStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


class Role(str, enum.Enum):
    ADMINISTRATOR = "ADMINISTRATOR"
    BED_MANAGER = "BED_MANAGER"
    NURSING_LEAD = "NURSING_LEAD"
    EMERGENCY_COORDINATOR = "EMERGENCY_COORDINATOR"
    DISTRICT_OPERATOR = "DISTRICT_OPERATOR"
    VIEWER = "VIEWER"


class Hospital(Base):
    __tablename__ = "hospitals"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    district: Mapped[str] = mapped_column(String(80), nullable=False)
    facility_type: Mapped[str] = mapped_column(String(60), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    wards: Mapped[list[Ward]] = relationship(
        back_populates="hospital", cascade="all, delete-orphan"
    )


class Ward(Base):
    __tablename__ = "wards"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    hospital_id: Mapped[str] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    specialty: Mapped[str] = mapped_column(String(60), nullable=False)
    bed_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    oxygen_capable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    isolation_capable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Sanctioned nurse:bed ratio, expressed as beds covered per nurse on shift.
    beds_per_nurse: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    # Beds withheld from surge allocation to preserve emergency/critical readiness.
    protected_reserve: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    acuity_weight: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False)

    hospital: Mapped[Hospital] = relationship(back_populates="wards")
    beds: Mapped[list[Bed]] = relationship(back_populates="ward", cascade="all, delete-orphan")


class Bed(Base):
    __tablename__ = "beds"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    ward_id: Mapped[str] = mapped_column(
        ForeignKey("wards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    state: Mapped[BedState] = mapped_column(
        Enum(BedState, name="bed_state"), default=BedState.AVAILABLE, nullable=False
    )
    # Infrastructure: does this bed position have an oxygen outlet at all?
    oxygen_capable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    isolation_capable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Care standard: must an active oxygen point / cardiac monitor be allocated
    # before this bed can accept its next admission?
    requires_oxygen: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_monitor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    specialty_tags: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    maintenance_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hold_reason: Mapped[str | None] = mapped_column(String(160), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    ward: Mapped[Ward] = relationship(back_populates="beds")

    __table_args__ = (UniqueConstraint("ward_id", "code", name="uq_bed_ward_code"),)


class Resource(Base):
    """Countable operational resources: oxygen points, monitors, ventilators, pumps."""

    __tablename__ = "resources"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hospital_id: Mapped[str] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ward_id: Mapped[str | None] = mapped_column(
        ForeignKey("wards.id", ondelete="CASCADE"), nullable=True, index=True
    )
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    total_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    available_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    unit: Mapped[str] = mapped_column(String(24), default="unit", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="OK", nullable=False)


class StaffCapacity(Base):
    __tablename__ = "staff_capacity"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    ward_id: Mapped[str] = mapped_column(
        ForeignKey("wards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(40), nullable=False)
    shift: Mapped[str] = mapped_column(String(20), nullable=False)
    required_count: Mapped[int] = mapped_column(Integer, nullable=False)
    available_count: Mapped[int] = mapped_column(Integer, nullable=False)
    skill_tags: Mapped[str] = mapped_column(String(160), default="", nullable=False)


class Encounter(Base):
    """Synthetic, non-identifying inpatient episode. No names, IDs or clinical notes."""

    __tablename__ = "encounters"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    ward_id: Mapped[str] = mapped_column(
        ForeignKey("wards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bed_id: Mapped[str | None] = mapped_column(
        ForeignKey("beds.id", ondelete="SET NULL"), nullable=True
    )
    acuity_class: Mapped[str] = mapped_column(String(20), nullable=False)
    specialty: Mapped[str] = mapped_column(String(60), nullable=False)
    admission_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expected_discharge_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    oxygen_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    monitor_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    isolation_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class BedStateEvent(Base):
    __tablename__ = "bed_state_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bed_id: Mapped[str] = mapped_column(
        ForeignKey("beds.id", ondelete="CASCADE"), nullable=False, index=True
    )
    previous_state: Mapped[str] = mapped_column(String(30), nullable=False)
    new_state: Mapped[str] = mapped_column(String(30), nullable=False)
    reason: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    actor_type: Mapped[str] = mapped_column(String(30), default="SYSTEM", nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class DemandHistory(Base):
    """Hourly operational demand counts used by the forecast baseline."""

    __tablename__ = "demand_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hospital_id: Mapped[str] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    arrivals: Mapped[int] = mapped_column(Integer, nullable=False)
    admissions: Mapped[int] = mapped_column(Integer, nullable=False)
    discharges: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint("hospital_id", "timestamp", name="uq_demand_hosp_ts"),)


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hospital_id: Mapped[str] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario: Mapped[str] = mapped_column(String(40), default="BASELINE", nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    target_ward_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expected_gain_beds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    # Machine-readable reason object: constraints satisfied, binding limits,
    # alternatives rejected, solver status. Never free text alone.
    reason: Mapped[dict] = mapped_column(JSONB, nullable=False)
    confidence: Mapped[str] = mapped_column(String(20), default="MEDIUM", nullable=False)
    status: Mapped[RecommendationStatus] = mapped_column(
        Enum(RecommendationStatus, name="recommendation_status"),
        default=RecommendationStatus.PENDING,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recommendation_id: Mapped[str] = mapped_column(
        ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(40), nullable=False)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AuditEvent(Base):
    """Append-only at application level: no update/delete paths exist in the API."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hospital_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(40), nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(60), nullable=False)
    before_state: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    after_state: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[Role] = mapped_column(Enum(Role, name="user_role"), nullable=False)
    hospital_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
