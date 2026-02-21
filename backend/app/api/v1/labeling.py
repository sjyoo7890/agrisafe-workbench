"""룰베이스 자동 라벨링 API."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.schemas.labeling import (
    LabelingJobCreate,
    LabelingJobListResponse,
    LabelingJobResponse,
    LabelingResultPreview,
    ThresholdConfig,
)
from app.services import labeling_service
from app.services.dataset_service import get_dataset
from app.tasks.labeling_task import run_labeling
from app.utils.auth import get_current_user

router = APIRouter(prefix="/datasets/{dataset_id}/labeling", tags=["라벨링"])


@router.post("/jobs", response_model=LabelingJobResponse, status_code=status.HTTP_201_CREATED)
async def create_labeling_job(
    dataset_id: uuid.UUID,
    body: LabelingJobCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """자동 라벨링 작업을 생성하고 비동기 실행합니다."""
    job = await labeling_service.create_labeling_job(
        db, dataset_id, data=body, owner_id=user.id
    )

    dataset = await get_dataset(db, dataset_id)

    # Celery 태스크 큐잉
    task = run_labeling.delay(
        str(job.id),
        str(dataset_id),
        dataset.storage_path,
        [t for t in job.target_accident_types],
        job.threshold_config,
    )

    job.celery_task_id = task.id
    job.status = "running"
    await db.flush()

    return job


@router.get("/jobs", response_model=LabelingJobListResponse)
async def list_labeling_jobs(
    dataset_id: uuid.UUID,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """라벨링 작업 목록을 조회합니다."""
    return await labeling_service.list_labeling_jobs(db, dataset_id, page=page, size=size)


@router.get("/jobs/{job_id}", response_model=LabelingJobResponse)
async def get_labeling_job(
    dataset_id: uuid.UUID,
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """라벨링 작업 상세를 조회합니다."""
    return await labeling_service.get_labeling_job(db, job_id)


# ── 임계치 설정 API ─────────────────────────────────────

thresholds_router = APIRouter(prefix="/labeling/thresholds", tags=["라벨링 임계치"])


@thresholds_router.get("", response_model=dict)
async def get_thresholds(
    user: User = Depends(get_current_user),
):
    """현재 적용 중인 사고 유형별 임계치를 조회합니다."""
    return labeling_service.get_current_thresholds()


@thresholds_router.put("", response_model=dict)
async def update_thresholds(
    body: ThresholdConfig,
    user: User = Depends(get_current_user),
):
    """사고 유형별 임계치를 업데이트합니다."""
    config = body.model_dump()
    labeling_service.save_thresholds_to_yaml(config)
    return config
