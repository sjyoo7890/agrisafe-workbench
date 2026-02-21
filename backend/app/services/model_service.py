import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.model import MLModel, ModelStatus, ModelVersion
from app.schemas.model import ModelCreate, ModelStatusUpdate
from app.utils.exceptions import BadRequestError, NotFoundError
from app.utils.pagination import paginate

_VALID_TRANSITIONS = {
    ModelStatus.DRAFT: {ModelStatus.STAGING},
    ModelStatus.STAGING: {ModelStatus.PRODUCTION, ModelStatus.DRAFT},
    ModelStatus.PRODUCTION: {ModelStatus.ARCHIVED, ModelStatus.STAGING},
    ModelStatus.ARCHIVED: {ModelStatus.DRAFT},
}


async def create_model(db: AsyncSession, *, data: ModelCreate, owner_id: uuid.UUID) -> MLModel:
    model = MLModel(
        name=data.name,
        description=data.description,
        framework=data.framework,
        architecture=data.architecture,
        source_type=data.source_type,
        source_uri=data.source_uri,
        owner_id=owner_id,
    )
    db.add(model)
    await db.flush()
    return model


async def get_model(db: AsyncSession, model_id: uuid.UUID) -> MLModel:
    result = await db.execute(select(MLModel).where(MLModel.id == model_id))
    model = result.scalar_one_or_none()
    if model is None:
        raise NotFoundError("모델")
    return model


async def list_models(
    db: AsyncSession,
    *,
    page: int = 1,
    size: int = 20,
    status: ModelStatus | None = None,
    search: str | None = None,
) -> dict:
    query = select(MLModel).order_by(MLModel.created_at.desc())
    if status:
        query = query.where(MLModel.status == status)
    if search:
        query = query.where(MLModel.name.ilike(f"%{search}%"))
    return await paginate(db, query, page, size)


async def update_status(db: AsyncSession, model_id: uuid.UUID, data: ModelStatusUpdate) -> MLModel:
    model = await get_model(db, model_id)
    allowed = _VALID_TRANSITIONS.get(model.status, set())
    if data.status not in allowed:
        raise BadRequestError(f"상태 전환이 허용되지 않습니다: {model.status.value} → {data.status.value}")
    model.status = data.status
    await db.flush()
    return model


async def get_model_versions(db: AsyncSession, model_id: uuid.UUID) -> list[ModelVersion]:
    await get_model(db, model_id)
    result = await db.execute(
        select(ModelVersion)
        .where(ModelVersion.model_id == model_id)
        .order_by(ModelVersion.version.desc())
    )
    return list(result.scalars().all())
