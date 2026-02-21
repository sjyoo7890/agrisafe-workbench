"""학습 관련 추가 라우터 — WebSocket 학습 진행률 전용."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.utils.auth import get_current_user

router = APIRouter(prefix="/training", tags=["학습"])


@router.get("/status/{celery_task_id}")
async def get_training_status(
    celery_task_id: str,
    user: User = Depends(get_current_user),
):
    """Celery 태스크의 현재 상태를 조회합니다."""
    from celery.result import AsyncResult
    from app.tasks import celery_app

    result = AsyncResult(celery_task_id, app=celery_app)
    response = {
        "task_id": celery_task_id,
        "status": result.status,
    }
    if result.status == "PROGRESS":
        response["meta"] = result.info
    elif result.status == "SUCCESS":
        response["result"] = result.result
    elif result.status == "FAILURE":
        response["error"] = str(result.info)

    return response


@router.get("/status/hpo/{celery_task_id}")
async def get_hpo_status(
    celery_task_id: str,
    user: User = Depends(get_current_user),
):
    """HPO Celery 태스크의 현재 상태를 조회합니다."""
    from celery.result import AsyncResult
    from app.tasks import celery_app

    result = AsyncResult(celery_task_id, app=celery_app)
    response = {
        "task_id": celery_task_id,
        "status": result.status,
    }
    if result.status == "PROGRESS":
        response["meta"] = result.info
    elif result.status == "SUCCESS":
        response["result"] = result.result
    elif result.status == "FAILURE":
        response["error"] = str(result.info)

    return response
