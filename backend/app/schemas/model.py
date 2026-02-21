"""모델 관리 스키마."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.model import ModelSourceType, ModelStatus


class ModelCreate(BaseModel):
    name: str
    description: str | None = None
    framework: str = "pytorch"
    architecture: str | None = None
    source_type: ModelSourceType
    source_uri: str | None = None


class ModelResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    framework: str
    architecture: str | None
    source_type: ModelSourceType
    source_uri: str | None
    num_parameters: int | None
    status: ModelStatus
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ModelListResponse(BaseModel):
    items: list[ModelResponse]
    total: int
    page: int
    size: int
    total_pages: int


class ModelStatusUpdate(BaseModel):
    status: ModelStatus


class ModelVersionResponse(BaseModel):
    id: uuid.UUID
    model_id: uuid.UUID
    version: int
    storage_path: str
    metrics: dict[str, Any] | None
    description: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ── 모델 레지스트리 ──────────────────────────────────────────

class ModelVersionCompareRequest(BaseModel):
    """모델 버전 비교 요청."""
    version_ids: list[uuid.UUID] | None = Field(None, description="비교할 버전 ID (없으면 전체)")


class ModelVersionCompareResponse(BaseModel):
    """모델 버전 비교 결과."""
    model_id: str
    versions: list[dict[str, Any]]
    metrics_summary: dict[str, Any]
    best_version: dict[str, Any] | None


class ModelPromoteRequest(BaseModel):
    """모델 승격 요청."""
    target_status: ModelStatus


class ModelRegistryEntry(BaseModel):
    """MLflow Registry 모델 정보."""
    version: str
    run_id: str | None
    source: str | None
    status: str | None
    current_stage: str | None
    creation_timestamp: int | None
    description: str | None
    tags: dict[str, str] = {}


class ModelArtifactResponse(BaseModel):
    """모델 아티팩트 정보."""
    version_id: str
    version: int
    storage_path: str
    metrics: dict[str, Any] | None
    description: str | None
    created_at: str | None
