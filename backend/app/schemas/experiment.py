"""실험 관리 스키마."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.experiment import ExperimentStatus, RunStatus


class ExperimentCreate(BaseModel):
    name: str
    description: str | None = None
    dataset_id: uuid.UUID
    model_id: uuid.UUID
    tags: dict[str, str] = Field(default_factory=dict)


class ExperimentResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    dataset_id: uuid.UUID
    model_id: uuid.UUID
    status: ExperimentStatus
    mlflow_experiment_id: str | None
    tags: dict[str, str] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ExperimentListResponse(BaseModel):
    items: list[ExperimentResponse]
    total: int
    page: int
    size: int
    total_pages: int


class RunCreate(BaseModel):
    hyperparameters: dict[str, Any] = {}
    tags: dict[str, str] = Field(default_factory=dict)
    memo: str | None = None


class RunResponse(BaseModel):
    id: uuid.UUID
    experiment_id: uuid.UUID
    run_number: int
    hyperparameters: dict[str, Any]
    metrics: dict[str, Any] | None
    best_metric_value: float | None
    status: RunStatus
    mlflow_run_id: str | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class RunListResponse(BaseModel):
    items: list[RunResponse]
    total: int
    page: int
    size: int
    total_pages: int


class MetricsResponse(BaseModel):
    run_id: uuid.UUID
    metrics: dict[str, Any] | None
    metrics_history: list[dict[str, Any]] | None


# ── 실험 비교 ────────────────────────────────────────────────

class CompareRunsRequest(BaseModel):
    """실험 실행 비교 요청."""
    run_ids: list[str] = Field(..., min_length=2, max_length=10)


class CompareRunsResponse(BaseModel):
    """실험 비교 결과."""
    metrics_table: list[dict[str, Any]]
    params_diff: dict[str, dict[str, Any]]
    learning_curves: dict[str, dict[str, list[dict]]]
    best_run: dict[str, Any] | None


# ── MLflow 연동 ──────────────────────────────────────────────

class MLflowRunDetailResponse(BaseModel):
    """MLflow run 상세 정보."""
    run_id: str
    run_name: str | None
    status: str
    params: dict[str, Any]
    metrics: dict[str, Any]
    metric_history: dict[str, list[dict]]
    tags: dict[str, str]
    artifacts: list[dict[str, Any]]
    start_time: int | None
    end_time: int | None
    duration_ms: int | None


class BestRunsRequest(BaseModel):
    """최고 성능 run 검색 요청."""
    metric: str = Field("test_f1_macro", description="정렬 기준 메트릭")
    top_k: int = Field(5, ge=1, le=50, description="반환할 run 수")
    ascending: bool = Field(False, description="오름차순 정렬")
