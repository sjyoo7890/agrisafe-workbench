"""HPO (Hyperparameter Optimization) ORM 모델."""

import uuid
from datetime import datetime
import enum

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class HPOStatus(str, enum.Enum):
    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


class HPOStudy(Base):
    """Optuna Study에 대응하는 DB 모델."""

    __tablename__ = "hpo_studies"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    experiment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("experiments.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    search_strategy: Mapped[str] = mapped_column(String(50), default="bayesian")
    metric: Mapped[str] = mapped_column(String(100), default="val_f1_macro")
    direction: Mapped[str] = mapped_column(String(20), default="maximize")
    n_trials: Mapped[int] = mapped_column(Integer, default=20)
    n_parallel: Mapped[int] = mapped_column(Integer, default=1)
    completed_trials: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[HPOStatus] = mapped_column(Enum(HPOStatus), default=HPOStatus.CREATED)

    # 탐색 설정
    param_ranges: Mapped[dict] = mapped_column(JSON, default=dict)
    base_hyperparameters: Mapped[dict] = mapped_column(JSON, default=dict)
    pruner: Mapped[str] = mapped_column(String(50), default="median")
    timeout_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # 결과
    best_params: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    best_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    importance: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Celery
    celery_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    trials: Mapped[list["HPOTrial"]] = relationship(back_populates="study", cascade="all, delete-orphan")


class HPOTrial(Base):
    """Optuna Trial에 대응하는 DB 모델."""

    __tablename__ = "hpo_trials"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    study_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hpo_studies.id", ondelete="CASCADE")
    )
    trial_number: Mapped[int] = mapped_column(Integer)
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    state: Mapped[str] = mapped_column(String(50), default="running")
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)

    # 연결된 실험 실행
    experiment_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("experiment_runs.id"), nullable=True
    )
    intermediate_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    study: Mapped["HPOStudy"] = relationship(back_populates="trials")
