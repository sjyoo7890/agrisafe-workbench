import uuid
from datetime import datetime
import enum

from sqlalchemy import BigInteger, Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ── Enums ───────────────────────────────────────────────

class FileType(str, enum.Enum):
    CSV = "csv"
    JSON = "json"
    PARQUET = "parquet"
    IMAGE = "image"
    VIDEO = "video"


class DatasetStatus(str, enum.Enum):
    UPLOADING = "uploading"
    VALIDATING = "validating"
    READY = "ready"
    PROCESSING = "processing"
    SPLITTING = "splitting"
    ERROR = "error"


class SplitStrategy(str, enum.Enum):
    RANDOM = "random"
    STRATIFIED = "stratified"
    TEMPORAL = "temporal"


# ── Dataset ─────────────────────────────────────────────

class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_type: Mapped[FileType] = mapped_column(Enum(FileType))
    storage_path: Mapped[str] = mapped_column(String(500))
    original_filename: Mapped[str] = mapped_column(String(255))
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    row_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    column_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_count: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 폴더 업로드 시

    # 자동 추론 결과
    schema_info: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    statistics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    preview_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 상위 N행

    status: Mapped[DatasetStatus] = mapped_column(Enum(DatasetStatus), default=DatasetStatus.UPLOADING)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))

    # chunked upload tracking
    upload_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    total_chunks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uploaded_chunks: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # current version pointer
    current_version: Mapped[int] = mapped_column(Integer, default=1)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    versions: Mapped[list["DatasetVersion"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", order_by="DatasetVersion.version.desc()"
    )
    preprocessing_pipelines: Mapped[list["PreprocessingPipeline"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )
    labeling_jobs: Mapped[list["LabelingJob"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )


# ── Dataset Version ─────────────────────────────────────

class DatasetVersion(Base):
    __tablename__ = "dataset_versions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dataset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("datasets.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(Integer)
    storage_path: Mapped[str] = mapped_column(String(500))
    parent_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    change_type: Mapped[str] = mapped_column(String(50), default="initial")  # initial, preprocess, split, label
    change_description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # snapshot metrics
    row_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    column_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    schema_info: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    statistics: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # split info (if change_type == "split")
    split_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    split_indices: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # {"train": [...], "val": [...], "test": [...]}

    # pipeline reference (if change_type == "preprocess")
    pipeline_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    pipeline_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    dataset: Mapped["Dataset"] = relationship(back_populates="versions")


# ── Preprocessing Pipeline ──────────────────────────────

class PipelineStatus(str, enum.Enum):
    DRAFT = "draft"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class PreprocessingPipeline(Base):
    __tablename__ = "preprocessing_pipelines"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dataset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("datasets.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_category: Mapped[str] = mapped_column(String(50))  # sensor, image
    steps: Mapped[list[dict]] = mapped_column(JSON)  # 직렬화된 파이프라인 단계
    status: Mapped[PipelineStatus] = mapped_column(Enum(PipelineStatus), default=PipelineStatus.DRAFT)
    celery_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    result_version_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    dataset: Mapped["Dataset"] = relationship(back_populates="preprocessing_pipelines")


# ── Labeling ────────────────────────────────────────────

class AccidentType(str, enum.Enum):
    FALL = "fall"                   # 추락·넘어짐
    ENTANGLEMENT = "entanglement"   # 끼임·감김
    HEAT_ILLNESS = "heat_illness"   # 온열질환
    SUFFOCATION = "suffocation"     # 질식
    ELECTRICAL_FIRE = "electrical_fire"  # 전기 화재
    ROLLOVER = "rollover"           # 차량 전복
    COLLISION = "collision"         # 충돌


class LabelingStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class LabelingJob(Base):
    __tablename__ = "labeling_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dataset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("datasets.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(255))
    target_accident_types: Mapped[list[str]] = mapped_column(JSON)
    threshold_config: Mapped[dict] = mapped_column(JSON)  # 적용된 임계치 스냅샷
    status: Mapped[LabelingStatus] = mapped_column(Enum(LabelingStatus), default=LabelingStatus.QUEUED)
    celery_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    progress: Mapped[float] = mapped_column(Float, default=0.0)

    # results
    total_samples: Mapped[int] = mapped_column(Integer, default=0)
    labeled_count: Mapped[int] = mapped_column(Integer, default=0)
    label_distribution: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    result_storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    result_version_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    dataset: Mapped["Dataset"] = relationship(back_populates="labeling_jobs")
