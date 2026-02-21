"""실험 관리 서비스."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.experiment import Experiment, ExperimentRun, ExperimentStatus, RunStatus
from app.models.training_job import JobStatus, TrainingJob
from app.schemas.experiment import ExperimentCreate, RunCreate
from app.services import mlflow_service
from app.utils.exceptions import BadRequestError, NotFoundError
from app.utils.pagination import paginate


async def create_experiment(db: AsyncSession, *, data: ExperimentCreate, owner_id: uuid.UUID) -> Experiment:
    # MLflow 실험 생성
    mlflow_experiment_id = None
    try:
        mlflow_experiment_id = mlflow_service.get_or_create_experiment(
            name=data.name,
            tags=data.tags if hasattr(data, "tags") else None,
        )
    except Exception:
        pass

    experiment = Experiment(
        name=data.name,
        description=data.description,
        dataset_id=data.dataset_id,
        model_id=data.model_id,
        owner_id=owner_id,
        mlflow_experiment_id=mlflow_experiment_id,
        tags=data.tags if hasattr(data, "tags") else None,
    )
    db.add(experiment)
    await db.flush()
    return experiment


async def get_experiment(db: AsyncSession, experiment_id: uuid.UUID) -> Experiment:
    result = await db.execute(select(Experiment).where(Experiment.id == experiment_id))
    exp = result.scalar_one_or_none()
    if exp is None:
        raise NotFoundError("실험")
    return exp


async def list_experiments(db: AsyncSession, *, page: int = 1, size: int = 20, search: str | None = None) -> dict:
    query = select(Experiment).order_by(Experiment.created_at.desc())
    if search:
        query = query.where(Experiment.name.ilike(f"%{search}%"))
    return await paginate(db, query, page, size)


async def delete_experiment(db: AsyncSession, experiment_id: uuid.UUID) -> None:
    experiment = await get_experiment(db, experiment_id)
    await db.delete(experiment)
    await db.flush()


async def create_run(db: AsyncSession, experiment_id: uuid.UUID, data: RunCreate) -> ExperimentRun:
    experiment = await get_experiment(db, experiment_id)

    # next run number
    count_result = await db.execute(
        select(func.count()).where(ExperimentRun.experiment_id == experiment_id)
    )
    next_num = (count_result.scalar() or 0) + 1

    # MLflow run 시작
    mlflow_run_id = None
    tags = data.tags if hasattr(data, "tags") else {}
    tags["experiment_id"] = str(experiment_id)
    if hasattr(data, "memo") and data.memo:
        tags["memo"] = data.memo

    try:
        mlflow_run_id = mlflow_service.start_run(
            experiment_name=experiment.name,
            run_name=f"run-{next_num}",
            tags=tags,
        )
        mlflow_service.log_params(data.hyperparameters, run_id=mlflow_run_id)
        mlflow_service.end_run()
    except Exception:
        pass

    run = ExperimentRun(
        experiment_id=experiment_id,
        run_number=next_num,
        hyperparameters=data.hyperparameters,
        status=RunStatus.QUEUED,
        mlflow_run_id=mlflow_run_id,
    )
    db.add(run)
    await db.flush()

    # create associated training job
    job = TrainingJob(
        experiment_run_id=run.id,
        status=JobStatus.QUEUED,
        total_epochs=data.hyperparameters.get("epochs", 10),
    )
    db.add(job)
    await db.flush()

    experiment.status = ExperimentStatus.RUNNING
    await db.flush()
    return run


async def list_runs(db: AsyncSession, experiment_id: uuid.UUID, *, page: int = 1, size: int = 20) -> dict:
    await get_experiment(db, experiment_id)
    query = (
        select(ExperimentRun)
        .where(ExperimentRun.experiment_id == experiment_id)
        .order_by(ExperimentRun.created_at.desc())
    )
    return await paginate(db, query, page, size)


async def get_run(db: AsyncSession, experiment_id: uuid.UUID, run_id: uuid.UUID) -> ExperimentRun:
    result = await db.execute(
        select(ExperimentRun).where(
            ExperimentRun.id == run_id,
            ExperimentRun.experiment_id == experiment_id,
        )
    )
    run = result.scalar_one_or_none()
    if run is None:
        raise NotFoundError("실험 실행")
    return run


async def get_run_metrics(db: AsyncSession, experiment_id: uuid.UUID, run_id: uuid.UUID) -> dict:
    run = await get_run(db, experiment_id, run_id)
    job_result = await db.execute(
        select(TrainingJob).where(TrainingJob.experiment_run_id == run_id)
    )
    job = job_result.scalar_one_or_none()
    return {
        "run_id": run.id,
        "metrics": run.metrics,
        "metrics_history": job.metrics_history if job else None,
    }


async def stop_run(db: AsyncSession, experiment_id: uuid.UUID, run_id: uuid.UUID) -> ExperimentRun:
    run = await get_run(db, experiment_id, run_id)
    if run.status not in (RunStatus.QUEUED, RunStatus.RUNNING):
        raise BadRequestError("중단할 수 없는 상태입니다")
    run.status = RunStatus.STOPPED
    run.completed_at = datetime.now(timezone.utc)

    job_result = await db.execute(
        select(TrainingJob).where(TrainingJob.experiment_run_id == run_id)
    )
    job = job_result.scalar_one_or_none()
    if job and job.status in (JobStatus.QUEUED, JobStatus.RUNNING):
        job.status = JobStatus.STOPPED
        job.completed_at = datetime.now(timezone.utc)

    await db.flush()
    return run


async def update_run_result(
    db: AsyncSession,
    run_id: uuid.UUID,
    *,
    metrics: dict | None = None,
    best_metric_value: float | None = None,
    status: RunStatus | None = None,
    mlflow_run_id: str | None = None,
    error_message: str | None = None,
) -> ExperimentRun:
    """학습 완료 후 run 결과를 업데이트합니다."""
    result = await db.execute(select(ExperimentRun).where(ExperimentRun.id == run_id))
    run = result.scalar_one_or_none()
    if run is None:
        raise NotFoundError("실험 실행")

    if metrics is not None:
        run.metrics = metrics
    if best_metric_value is not None:
        run.best_metric_value = best_metric_value
    if status is not None:
        run.status = status
    if mlflow_run_id is not None:
        run.mlflow_run_id = mlflow_run_id
    if error_message is not None:
        run.error_message = error_message

    await db.flush()
    return run


async def get_best_runs(
    db: AsyncSession,
    experiment_id: uuid.UUID,
    *,
    metric_key: str = "test_f1_macro",
    top_k: int = 5,
) -> list[ExperimentRun]:
    """실험의 최고 성능 run을 반환합니다."""
    await get_experiment(db, experiment_id)
    result = await db.execute(
        select(ExperimentRun)
        .where(
            ExperimentRun.experiment_id == experiment_id,
            ExperimentRun.status == RunStatus.COMPLETED,
        )
        .order_by(ExperimentRun.best_metric_value.desc().nulls_last())
        .limit(top_k)
    )
    return list(result.scalars().all())
