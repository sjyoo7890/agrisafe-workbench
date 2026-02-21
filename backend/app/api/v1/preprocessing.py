"""전처리 파이프라인 API."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.schemas.preprocessing import PipelineCreate, PipelineListResponse, PipelineResponse
from app.services import preprocessing_service
from app.services.dataset_service import get_dataset
from app.tasks.preprocessing_task import run_preprocessing
from app.utils.auth import get_current_user

router = APIRouter(prefix="/datasets/{dataset_id}/preprocess", tags=["전처리"])


@router.post("/pipelines", response_model=PipelineResponse, status_code=status.HTTP_201_CREATED)
async def create_pipeline(
    dataset_id: uuid.UUID,
    body: PipelineCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """전처리 파이프라인을 생성합니다 (아직 실행하지 않음)."""
    return await preprocessing_service.create_pipeline(
        db, dataset_id, data=body, owner_id=user.id
    )


@router.get("/pipelines", response_model=PipelineListResponse)
async def list_pipelines(
    dataset_id: uuid.UUID,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """해당 데이터셋의 전처리 파이프라인 목록을 조회합니다."""
    return await preprocessing_service.list_pipelines(db, dataset_id, page=page, size=size)


@router.get("/pipelines/{pipeline_id}", response_model=PipelineResponse)
async def get_pipeline(
    dataset_id: uuid.UUID,
    pipeline_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """파이프라인 상세 정보를 조회합니다."""
    return await preprocessing_service.get_pipeline(db, pipeline_id)


@router.post("/pipelines/{pipeline_id}/execute", response_model=PipelineResponse)
async def execute_pipeline(
    dataset_id: uuid.UUID,
    pipeline_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """파이프라인을 실행합니다 (Celery 비동기 태스크)."""
    pipeline = await preprocessing_service.execute_pipeline(db, dataset_id, pipeline_id)
    dataset = await get_dataset(db, dataset_id)

    # Celery 태스크 큐잉
    task = run_preprocessing.delay(
        str(pipeline.id),
        str(dataset_id),
        dataset.storage_path,
        pipeline.data_category,
        pipeline.steps,
    )

    pipeline.celery_task_id = task.id
    await db.flush()

    return pipeline
