import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.deployment import Deployment, DeploymentStatus
from app.schemas.deployment import DeploymentCreate
from app.utils.exceptions import BadRequestError, NotFoundError
from app.utils.pagination import paginate


async def create_deployment(db: AsyncSession, *, data: DeploymentCreate, owner_id: uuid.UUID) -> Deployment:
    deployment = Deployment(
        name=data.name,
        description=data.description,
        model_id=data.model_id,
        model_version_id=data.model_version_id,
        replicas=data.replicas,
        status=DeploymentStatus.DEPLOYING,
        endpoint_url=f"/api/v1/serve/{data.name}",
        owner_id=owner_id,
    )
    db.add(deployment)
    await db.flush()
    return deployment


async def list_deployments(db: AsyncSession, *, page: int = 1, size: int = 20) -> dict:
    query = select(Deployment).order_by(Deployment.created_at.desc())
    return await paginate(db, query, page, size)


async def get_deployment(db: AsyncSession, deployment_id: uuid.UUID) -> Deployment:
    result = await db.execute(select(Deployment).where(Deployment.id == deployment_id))
    dep = result.scalar_one_or_none()
    if dep is None:
        raise NotFoundError("배포")
    return dep


async def delete_deployment(db: AsyncSession, deployment_id: uuid.UUID) -> None:
    dep = await get_deployment(db, deployment_id)
    if dep.status == DeploymentStatus.ACTIVE:
        dep.status = DeploymentStatus.STOPPED
    await db.delete(dep)
    await db.flush()
