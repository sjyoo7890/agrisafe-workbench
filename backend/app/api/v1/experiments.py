"""실험 관리 API 라우터."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.schemas.experiment import (
    BestRunsRequest,
    CompareRunsRequest,
    CompareRunsResponse,
    ExperimentCreate,
    ExperimentListResponse,
    ExperimentResponse,
    MetricsResponse,
    MLflowRunDetailResponse,
    RunCreate,
    RunListResponse,
    RunResponse,
)
from app.schemas.hyperparameters import (
    ACCIDENT_PARAM_META,
    COMMON_PARAM_META,
    HPORequest,
    TrainingHyperparameters,
)
from app.services import experiment_service, hpo_service, mlflow_service
from app.tasks.hpo_task import run_hpo
from app.tasks.training_task import run_training
from app.utils.auth import get_current_user

router = APIRouter(prefix="/experiments", tags=["실험"])


# ── 5-1. 하이퍼파라미터 메타정보 ─────────────────────────────
# NOTE: 고정 경로 엔드포인트를 동적 경로보다 먼저 등록

@router.get("/config/hyperparameters", tags=["하이퍼파라미터"])
async def get_hyperparameter_config():
    """GUI에서 하이퍼파라미터 폼을 렌더링하기 위한 메타정보를 반환합니다."""
    return {
        "common": COMMON_PARAM_META,
        "accident_types": ACCIDENT_PARAM_META,
    }


@router.post("/config/hyperparameters/validate", tags=["하이퍼파라미터"])
async def validate_hyperparameters(body: TrainingHyperparameters):
    """하이퍼파라미터 유효성을 검증하고 flat dict를 반환합니다."""
    return {
        "valid": True,
        "flat_params": body.to_flat_dict(),
    }


# ── 실험 CRUD ────────────────────────────────────────────────

@router.post("", response_model=ExperimentResponse, status_code=status.HTTP_201_CREATED)
async def create_experiment(
    body: ExperimentCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await experiment_service.create_experiment(db, data=body, owner_id=user.id)


@router.get("", response_model=ExperimentListResponse)
async def list_experiments(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await experiment_service.list_experiments(db, page=page, size=size, search=search)


@router.get("/{experiment_id}", response_model=ExperimentResponse)
async def get_experiment(
    experiment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await experiment_service.get_experiment(db, experiment_id)


@router.delete("/{experiment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_experiment(
    experiment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await experiment_service.delete_experiment(db, experiment_id)


# ── 실험 실행 (Run) ──────────────────────────────────────────

@router.post(
    "/{experiment_id}/runs",
    response_model=RunResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_run(
    experiment_id: uuid.UUID,
    body: RunCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    run = await experiment_service.create_run(db, experiment_id, body)
    run_training.delay(str(run.id), body.hyperparameters)
    return run


@router.get("/{experiment_id}/runs", response_model=RunListResponse)
async def list_runs(
    experiment_id: uuid.UUID,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await experiment_service.list_runs(db, experiment_id, page=page, size=size)


@router.get("/{experiment_id}/runs/{run_id}", response_model=RunResponse)
async def get_run(
    experiment_id: uuid.UUID,
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await experiment_service.get_run(db, experiment_id, run_id)


@router.get("/{experiment_id}/runs/{run_id}/metrics", response_model=MetricsResponse)
async def get_run_metrics(
    experiment_id: uuid.UUID,
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await experiment_service.get_run_metrics(db, experiment_id, run_id)


@router.post("/{experiment_id}/runs/{run_id}/stop", response_model=RunResponse)
async def stop_run(
    experiment_id: uuid.UUID,
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await experiment_service.stop_run(db, experiment_id, run_id)


@router.get("/{experiment_id}/best-runs", response_model=list[RunResponse])
async def get_best_runs(
    experiment_id: uuid.UUID,
    top_k: int = Query(5, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await experiment_service.get_best_runs(db, experiment_id, top_k=top_k)


# ── 5-2. HPO (자동 하이퍼파라미터 탐색) ──────────────────────

@router.post("/{experiment_id}/hpo", status_code=status.HTTP_201_CREATED)
async def start_hpo(
    experiment_id: uuid.UUID,
    body: HPORequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """HPO 스터디를 시작합니다."""
    base_hp = body.base_hyperparameters.to_flat_dict()

    study = await hpo_service.create_hpo_study(
        db,
        experiment_id=experiment_id,
        hpo_config=body.hpo_config,
        base_hyperparameters=base_hp,
    )

    task = run_hpo.delay(
        str(study.id),
        str(experiment_id),
        base_hp,
        body.hpo_config.model_dump(),
    )

    study.celery_task_id = task.id
    study.status = "running"
    await db.flush()

    return {
        "study_id": str(study.id),
        "celery_task_id": task.id,
        "status": "running",
        "n_trials": body.hpo_config.n_trials,
        "search_strategy": body.hpo_config.search_strategy,
    }


@router.get("/{experiment_id}/hpo")
async def list_hpo_studies(
    experiment_id: uuid.UUID,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """HPO 스터디 목록을 조회합니다."""
    return await hpo_service.list_hpo_studies(db, experiment_id, page=page, size=size)


@router.get("/{experiment_id}/hpo/{study_id}")
async def get_hpo_study(
    experiment_id: uuid.UUID,
    study_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """HPO 스터디 상세 조회 (trial 결과 포함)."""
    study = await hpo_service.get_hpo_study(db, study_id)
    trials = await hpo_service.get_hpo_trials(db, study_id)

    trial_data = [
        {
            "trial_number": t.trial_number,
            "params": t.params,
            "value": t.value,
            "state": t.state,
            "duration_seconds": t.duration_seconds,
        }
        for t in trials
    ]

    return {
        "id": str(study.id),
        "experiment_id": str(study.experiment_id),
        "status": study.status.value if hasattr(study.status, "value") else study.status,
        "search_strategy": study.search_strategy,
        "n_trials": study.n_trials,
        "completed_trials": study.completed_trials,
        "best_params": study.best_params,
        "best_value": study.best_value,
        "importance": study.importance,
        "trials": trial_data,
        "created_at": study.created_at.isoformat() if study.created_at else None,
    }


@router.post("/{experiment_id}/hpo/{study_id}/stop")
async def stop_hpo_study(
    experiment_id: uuid.UUID,
    study_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """HPO 스터디를 중단합니다."""
    study = await hpo_service.stop_hpo_study(db, study_id)
    return {"study_id": str(study.id), "status": "stopped"}


# ── 5-3. MLflow 연동 — 실험 비교 ─────────────────────────────

@router.post("/{experiment_id}/compare", response_model=CompareRunsResponse)
async def compare_runs(
    experiment_id: uuid.UUID,
    body: CompareRunsRequest,
    user: User = Depends(get_current_user),
):
    """선택한 N개 실험 실행의 메트릭을 비교합니다."""
    return mlflow_service.compare_runs(body.run_ids)


@router.get("/{experiment_id}/mlflow/runs/{run_id}", response_model=MLflowRunDetailResponse)
async def get_mlflow_run_detail(
    experiment_id: uuid.UUID,
    run_id: str,
    user: User = Depends(get_current_user),
):
    """MLflow run의 상세 정보를 조회합니다."""
    return mlflow_service.get_run_detail(run_id)


@router.post("/{experiment_id}/mlflow/best-runs")
async def search_best_mlflow_runs(
    experiment_id: uuid.UUID,
    body: BestRunsRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """MLflow에서 최고 성능 run을 검색합니다."""
    experiment = await experiment_service.get_experiment(db, experiment_id)
    return mlflow_service.search_best_runs(
        experiment_name=experiment.name,
        metric=body.metric,
        top_k=body.top_k,
        ascending=body.ascending,
    )
