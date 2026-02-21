import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.inference import InferenceStatus, InferenceType


class SingleInferenceRequest(BaseModel):
    model_id: uuid.UUID
    model_version_id: uuid.UUID | None = None
    input_data: dict[str, Any]


class InferenceJobResponse(BaseModel):
    id: uuid.UUID
    model_id: uuid.UUID
    model_version_id: uuid.UUID | None
    inference_type: InferenceType
    status: InferenceStatus
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class InferenceResultResponse(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    input_index: int | None
    prediction: dict[str, Any]
    confidence: dict[str, Any] | None
    xai_data: dict[str, Any] | None
    created_at: datetime

    model_config = {"from_attributes": True}


class InferenceDetailResponse(BaseModel):
    job: InferenceJobResponse
    results: list[InferenceResultResponse]
