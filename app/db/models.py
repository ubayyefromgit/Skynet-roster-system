from datetime import datetime
from typing import List, Optional, Any
from uuid import UUID, uuid4

from sqlalchemy import String, ForeignKey, DateTime, Boolean, Float, Text, ARRAY, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship, DeclarativeBase
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector  # Ensure pgvector is installed

class Base(DeclarativeBase):
    pass

class Student(Base):
    __tablename__ = "students"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    external_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    rank: Mapped[str] = mapped_column(String(20), nullable=False)
    phase: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    total_flight_hours: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    assignments: Mapped[List["Assignment"]] = relationship(back_populates="student")
    availability_records: Mapped[List["StudentAvailability"]] = relationship(back_populates="student")

class Instructor(Base):
    __tablename__ = "instructors"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    external_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    qualifications: Mapped[List[str]] = mapped_column(ARRAY(String), nullable=False)
    rank: Mapped[str] = mapped_column(String(20), nullable=False)
    max_daily_duty_hours: Mapped[int] = mapped_column(default=12)
    simulator_qualified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    assignments: Mapped[List["Assignment"]] = relationship(back_populates="instructor")
    availability_records: Mapped[List["InstructorAvailability"]] = relationship(back_populates="instructor")

class Asset(Base):
    __tablename__ = "assets"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    external_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False) # AIRCRAFT or SIMULATOR
    model: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="AVAILABLE")
    maintenance_next_due: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    max_sessions_per_day: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    assignments: Mapped[List["Assignment"]] = relationship(back_populates="asset")
    availability_records: Mapped[List["AssetAvailability"]] = relationship(back_populates="asset")

class TimeSlot(Base):
    __tablename__ = "time_slots"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    slot_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)

class StudentAvailability(Base):
    __tablename__ = "student_availability"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    student_id: Mapped[UUID] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    available: Mapped[bool] = mapped_column(Boolean, default=True)
    reason: Mapped[Optional[str]] = mapped_column(String(255))
    
    student: Mapped["Student"] = relationship(back_populates="availability_records")

class InstructorAvailability(Base):
    __tablename__ = "instructor_availability"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    instructor_id: Mapped[UUID] = mapped_column(ForeignKey("instructors.id", ondelete="CASCADE"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    available: Mapped[bool] = mapped_column(Boolean, default=True)
    reason: Mapped[Optional[str]] = mapped_column(String(255))

    instructor: Mapped["Instructor"] = relationship(back_populates="availability_records")

class AssetAvailability(Base):
    __tablename__ = "asset_availability"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    asset_id: Mapped[UUID] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    available: Mapped[bool] = mapped_column(Boolean, default=True)
    reason: Mapped[Optional[str]] = mapped_column(String(255))

    asset: Mapped["Asset"] = relationship(back_populates="availability_records")

class WeatherCache(Base):
    __tablename__ = "weather_cache"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    icao: Mapped[str] = mapped_column(String(10), nullable=False)
    slot_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ceiling: Mapped[Optional[int]] = mapped_column(Integer)
    visibility: Mapped[Optional[int]] = mapped_column(Integer)
    wind_speed: Mapped[Optional[int]] = mapped_column(Integer)
    wind_direction: Mapped[Optional[int]] = mapped_column(Integer)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    raw_data: Mapped[Optional[Any]] = mapped_column(JSONB)

class RosterVersion(Base):
    __tablename__ = "roster_versions"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version_number: Mapped[int] = mapped_column(nullable=False)
    parent_version_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("roster_versions.id"))
    correlation_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    change_reason: Mapped[Optional[str]] = mapped_column(String(255))
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    diff_json: Mapped[Optional[Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    assignments: Mapped[List["Assignment"]] = relationship(back_populates="roster_version", cascade="all, delete-orphan")

class Assignment(Base):
    __tablename__ = "assignments"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    roster_version_id: Mapped[UUID] = mapped_column(ForeignKey("roster_versions.id"), nullable=False)
    student_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("students.id"))
    instructor_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("instructors.id"))
    asset_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("assets.id"))
    
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sortie_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="SCHEDULED")
    weather_decision: Mapped[Optional[str]] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    roster_version: Mapped["RosterVersion"] = relationship(back_populates="assignments")
    student: Mapped["Student"] = relationship(back_populates="assignments")
    instructor: Mapped["Instructor"] = relationship(back_populates="assignments")
    asset: Mapped["Asset"] = relationship(back_populates="assignments")

class IngestionRun(Base):
    __tablename__ = "ingestion_runs"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    run_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    items_processed: Mapped[int] = mapped_column(Integer, default=0)
    diff_json: Mapped[Optional[Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class RuleDocument(Base):
    __tablename__ = "rule_documents"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[Optional[Any]] = mapped_column(Vector(1536))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class AuditLog(Base):
    __tablename__ = "audit_log"
    
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    changes: Mapped[Any] = mapped_column(JSONB, nullable=False)
    performed_by: Mapped[Optional[str]] = mapped_column(String(50))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
