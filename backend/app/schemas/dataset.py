import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.dataset import DatasetStatus, FileType


# ── Dataset ──────────────────────────────────────────────

class DatasetResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    file_type: FileType
    original_filename: str
    size_bytes: int
    row_count: int | None
    column_count: int | None
    file_count: int | None
    schema_info: dict[str, Any] | None
    statistics: dict[str, Any] | None
    preview_data: dict[str, Any] | None
    status: DatasetStatus
    error_message: str | None
    current_version: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DatasetListResponse(BaseModel):
    items: list[DatasetResponse]
    total: int
    page: int
    size: int
    total_pages: int


# ── Chunked Upload ───────────────────────────────────────

class ChunkedUploadInit(BaseModel):
    filename: str
    total_size: int
    total_chunks: int
    name: str
    description: str | None = None


class ChunkedUploadInitResponse(BaseModel):
    dataset_id: uuid.UUID
    upload_id: str
    object_name: str


class ChunkedUploadComplete(BaseModel):
    dataset_id: uuid.UUID
    upload_id: str


# ── Version ──────────────────────────────────────────────

class DatasetVersionResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    version: int
    parent_version: int | None
    change_type: str
    change_description: str | None
    row_count: int | None
    column_count: int | None
    file_count: int | None
    size_bytes: int | None
    schema_info: dict[str, Any] | None
    statistics: dict[str, Any] | None
    split_config: dict[str, Any] | None
    pipeline_config: dict[str, Any] | None
    created_at: datetime

    model_config = {"from_attributes": True}


class VersionDiffResponse(BaseModel):
    version_a: int
    version_b: int
    diff: dict[str, Any]


# ── Split ────────────────────────────────────────────────

class SplitRequest(BaseModel):
    train_ratio: float = Field(0.8, ge=0.0, le=1.0)
    val_ratio: float = Field(0.1, ge=0.0, le=1.0)
    test_ratio: float = Field(0.1, ge=0.0, le=1.0)
    strategy: str = "random"  # random, stratified, temporal
    stratify_column: str | None = None
    random_seed: int = 42


class SplitResponse(BaseModel):
    dataset_id: uuid.UUID
    version: int
    split_config: dict[str, Any]
    counts: dict[str, int]  # {"train": N, "val": N, "test": N}
