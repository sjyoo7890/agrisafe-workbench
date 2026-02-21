"""모델 관리 + 레지스트리 API 라우터."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.model import ModelStatus
from app.models.user import User
from app.schemas.model import (
    ModelArtifactResponse,
    ModelCreate,
    ModelListResponse,
    ModelPromoteRequest,
    ModelRegistryEntry,
    ModelResponse,
    ModelStatusUpdate,
    ModelVersionCompareRequest,
    ModelVersionCompareResponse,
    ModelVersionResponse,
)
from app.services import model_service, model_registry_service
from app.utils.auth import get_current_user

router = APIRouter(prefix="/models", tags=["모델"])


# ── 모델 CRUD ────────────────────────────────────────────────

@router.post("", response_model=ModelResponse, status_code=status.HTTP_201_CREATED)
async def create_model(
    body: ModelCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await model_service.create_model(db, data=body, owner_id=user.id)


@router.get("", response_model=ModelListResponse)
async def list_models(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    model_status: ModelStatus | None = Query(None, alias="status"),
    search: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await model_service.list_models(db, page=page, size=size, status=model_status, search=search)


@router.get("/{model_id}", response_model=ModelResponse)
async def get_model(
    model_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await model_service.get_model(db, model_id)


@router.put("/{model_id}/status", response_model=ModelResponse)
async def update_model_status(
    model_id: uuid.UUID,
    body: ModelStatusUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await model_service.update_status(db, model_id, body)


# ── 5-4. 모델 레지스트리 ─────────────────────────────────────

@router.get("/{model_id}/versions", response_model=list[ModelVersionResponse])
async def get_model_versions(
    model_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await model_service.get_model_versions(db, model_id)


@router.post("/{model_id}/versions/compare", response_model=ModelVersionCompareResponse)
async def compare_model_versions(
    model_id: uuid.UUID,
    body: ModelVersionCompareRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """모델 버전 간 성능을 비교합니다."""
    return await model_registry_service.compare_model_versions(
        db, model_id, version_ids=body.version_ids
    )


@router.get("/{model_id}/versions/{version_id}/artifacts", response_model=ModelArtifactResponse)
async def get_model_artifacts(
    model_id: uuid.UUID,
    version_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """모델 아티팩트 정보를 조회합니다."""
    return await model_registry_service.get_model_artifacts(db, model_id, version_id)


@router.post("/{model_id}/promote", response_model=ModelResponse)
async def promote_model(
    model_id: uuid.UUID,
    body: ModelPromoteRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """모델 상태를 승격합니다 (Draft → Staging → Production)."""
    return await model_registry_service.promote_model(db, model_id, body.target_status)


@router.get("/{model_id}/registry", response_model=list[ModelRegistryEntry])
async def get_mlflow_registry_versions(
    model_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """MLflow Model Registry에서 모델 버전을 조회합니다."""
    model = await model_service.get_model(db, model_id)
    versions = model_registry_service.get_model_versions_from_mlflow(model.name)
    return versions


@router.get("/{model_id}/registry/production")
async def get_production_model(
    model_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """현재 Production 스테이지의 모델을 조회합니다."""
    model = await model_service.get_model(db, model_id)
    result = model_registry_service.get_production_model(model.name)
    if result is None:
        return {"message": "Production 모델이 없습니다"}
    return result
