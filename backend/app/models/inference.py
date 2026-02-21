import uuid
from datetime import datetime
import enum

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class InferenceType(str, enum.Enum):
    SINGLE = "single"
    BATCH = "batch"


class InferenceStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class InferenceJob(Base):
    __tablename__ = "inference_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ml_models.id"))
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("model_versions.id"), nullable=True)
    inference_type: Mapped[InferenceType] = mapped_column(Enum(InferenceType))
    input_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    input_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[InferenceStatus] = mapped_column(Enum(InferenceStatus), default=InferenceStatus.QUEUED)
    celery_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    results: Mapped[list["InferenceResult"]] = relationship(back_populates="job", cascade="all, delete-orphan")


class InferenceResult(Base):
    __tablename__ = "inference_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inference_jobs.id", ondelete="CASCADE"))
    input_index: Mapped[int | None] = mapped_column(nullable=True)
    prediction: Mapped[dict] = mapped_column(JSON)
    confidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    xai_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    job: Mapped["InferenceJob"] = relationship(back_populates="results")
