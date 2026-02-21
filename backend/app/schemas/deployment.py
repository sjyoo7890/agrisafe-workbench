import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.deployment import DeploymentStatus


class DeploymentCreate(BaseModel):
    name: str
    description: str | None = None
    model_id: uuid.UUID
    model_version_id: uuid.UUID | None = None
    replicas: int = 1


class DeploymentResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    model_id: uuid.UUID
    model_version_id: uuid.UUID | None
    endpoint_url: str | None
    status: DeploymentStatus
    replicas: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DeploymentListResponse(BaseModel):
    items: list[DeploymentResponse]
    total: int
    page: int
    size: int
    total_pages: int
