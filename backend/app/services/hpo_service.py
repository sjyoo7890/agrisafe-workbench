"""HPO (Hyperparameter Optimization) 서비스 — Optuna 연동."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hpo import HPOStatus, HPOStudy, HPOTrial
from app.schemas.hyperparameters import HPOConfig, HPORequest, HPOTrialResult
from app.utils.exceptions import BadRequestError, NotFoundError
from app.utils.pagination import paginate

logger = logging.getLogger(__name__)


# ── CRUD ─────────────────────────────────────────────────────

async def create_hpo_study(
    db: AsyncSession,
    *,
    experiment_id: uuid.UUID,
    hpo_config: HPOConfig,
    base_hyperparameters: dict,
) -> HPOStudy:
    """HPO 스터디를 생성합니다."""
    study = HPOStudy(
        experiment_id=experiment_id,
        name=f"hpo-{experiment_id}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        search_strategy=hpo_config.search_strategy,
        metric=hpo_config.metric,
        direction=hpo_config.direction,
        n_trials=hpo_config.n_trials,
        n_parallel=hpo_config.n_parallel,
        param_ranges=[r.model_dump() for r in hpo_config.param_ranges],
        base_hyperparameters=base_hyperparameters,
        pruner=hpo_config.pruner,
        timeout_seconds=hpo_config.timeout_seconds,
    )
    db.add(study)
    await db.flush()
    return study


async def get_hpo_study(db: AsyncSession, study_id: uuid.UUID) -> HPOStudy:
    result = await db.execute(select(HPOStudy).where(HPOStudy.id == study_id))
    study = result.scalar_one_or_none()
    if study is None:
        raise NotFoundError("HPO 스터디")
    return study


async def list_hpo_studies(
    db: AsyncSession, experiment_id: uuid.UUID, *, page: int = 1, size: int = 20
) -> dict:
    query = (
        select(HPOStudy)
        .where(HPOStudy.experiment_id == experiment_id)
        .order_by(HPOStudy.created_at.desc())
    )
    return await paginate(db, query, page, size)


async def get_hpo_trials(db: AsyncSession, study_id: uuid.UUID) -> list[HPOTrial]:
    result = await db.execute(
        select(HPOTrial)
        .where(HPOTrial.study_id == study_id)
        .order_by(HPOTrial.trial_number)
    )
    return list(result.scalars().all())


async def stop_hpo_study(db: AsyncSession, study_id: uuid.UUID) -> HPOStudy:
    study = await get_hpo_study(db, study_id)
    if study.status not in (HPOStatus.CREATED, HPOStatus.RUNNING):
        raise BadRequestError("중단할 수 없는 상태입니다")
    study.status = HPOStatus.STOPPED
    study.completed_at = datetime.now(timezone.utc)
    await db.flush()
    return study


async def update_study_result(
    db: AsyncSession,
    study_id: uuid.UUID,
    *,
    best_params: dict | None = None,
    best_value: float | None = None,
    importance: dict | None = None,
    status: HPOStatus | None = None,
    completed_trials: int | None = None,
    error_message: str | None = None,
) -> HPOStudy:
    """HPO 스터디 결과를 업데이트합니다 (Celery 태스크에서 호출)."""
    study = await get_hpo_study(db, study_id)
    if best_params is not None:
        study.best_params = best_params
    if best_value is not None:
        study.best_value = best_value
    if importance is not None:
        study.importance = importance
    if status is not None:
        study.status = status
    if completed_trials is not None:
        study.completed_trials = completed_trials
    if error_message is not None:
        study.error_message = error_message
    await db.flush()
    return study


async def save_trial_result(
    db: AsyncSession,
    study_id: uuid.UUID,
    *,
    trial_number: int,
    params: dict,
    value: float | None = None,
    state: str = "complete",
    duration_seconds: float | None = None,
    experiment_run_id: uuid.UUID | None = None,
    intermediate_values: dict | None = None,
) -> HPOTrial:
    """HPO trial 결과를 저장합니다."""
    trial = HPOTrial(
        study_id=study_id,
        trial_number=trial_number,
        params=params,
        value=value,
        state=state,
        duration_seconds=duration_seconds,
        experiment_run_id=experiment_run_id,
        intermediate_values=intermediate_values,
    )
    db.add(trial)
    await db.flush()
    return trial


# ── Optuna 실행 (동기 — Celery 워커에서 호출) ──────────────────

def run_optuna_study(
    study_id: str,
    experiment_id: str,
    base_hyperparameters: dict,
    hpo_config_dict: dict,
    progress_callback=None,
):
    """
    Optuna 스터디를 실행합니다. Celery 워커에서 동기로 호출됩니다.

    Returns:
        dict: best_params, best_value, trials, importance
    """
    import time

    import optuna
    from optuna.pruners import HyperbandPruner, MedianPruner

    search_strategy = hpo_config_dict.get("search_strategy", "bayesian")
    n_trials = hpo_config_dict.get("n_trials", 20)
    direction = hpo_config_dict.get("direction", "maximize")
    metric = hpo_config_dict.get("metric", "val_f1_macro")
    timeout_seconds = hpo_config_dict.get("timeout_seconds")
    param_ranges = hpo_config_dict.get("param_ranges", [])
    pruner_type = hpo_config_dict.get("pruner", "median")

    # 프루너 설정
    if pruner_type == "median":
        pruner = MedianPruner(n_startup_trials=5, n_warmup_steps=5)
    elif pruner_type == "hyperband":
        pruner = HyperbandPruner(min_resource=3, max_resource=base_hyperparameters.get("epochs", 50))
    else:
        pruner = optuna.pruners.NopPruner()

    # 샘플러 설정
    if search_strategy == "bayesian":
        sampler = optuna.samplers.TPESampler(seed=base_hyperparameters.get("seed", 42))
    elif search_strategy == "random":
        sampler = optuna.samplers.RandomSampler(seed=base_hyperparameters.get("seed", 42))
    elif search_strategy == "grid":
        # Grid search: 각 파라미터의 search_space 구성
        search_space = {}
        for pr in param_ranges:
            name = pr["name"]
            if pr["type"] == "categorical":
                search_space[name] = pr.get("choices", [])
            elif pr["type"] == "int":
                low, high = int(pr.get("low", 0)), int(pr.get("high", 10))
                step = int(pr.get("step", 1))
                search_space[name] = list(range(low, high + 1, step))
            else:
                low, high = float(pr.get("low", 0)), float(pr.get("high", 1))
                step = float(pr.get("step", 0.1))
                search_space[name] = [round(low + i * step, 6) for i in range(int((high - low) / step) + 1)]
        sampler = optuna.samplers.GridSampler(search_space, seed=base_hyperparameters.get("seed", 42))
    else:
        sampler = optuna.samplers.TPESampler(seed=base_hyperparameters.get("seed", 42))

    study = optuna.create_study(
        study_name=f"hpo-{study_id}",
        direction=direction,
        sampler=sampler,
        pruner=pruner,
    )

    trial_results = []

    def objective(trial: optuna.Trial) -> float:
        """Optuna objective function."""
        # 파라미터 샘플링
        hp = dict(base_hyperparameters)

        for pr in param_ranges:
            name = pr["name"]
            if pr["type"] == "categorical":
                hp[name] = trial.suggest_categorical(name, pr.get("choices", []))
            elif pr["type"] == "int":
                hp[name] = trial.suggest_int(name, int(pr.get("low", 1)), int(pr.get("high", 100)), step=int(pr.get("step", 1)))
            elif pr["type"] == "float":
                if pr.get("log", False):
                    hp[name] = trial.suggest_float(name, float(pr.get("low", 1e-6)), float(pr.get("high", 1e-1)), log=True)
                else:
                    hp[name] = trial.suggest_float(name, float(pr.get("low", 0)), float(pr.get("high", 1)), step=pr.get("step"))

        start_time = time.time()

        # 실제 학습 실행
        from app.tasks.training_task import run_training_sync
        result = run_training_sync(
            experiment_run_id=f"hpo-{study_id}-trial-{trial.number}",
            hyperparameters=hp,
            trial=trial,
            metric_name=metric,
        )

        duration = time.time() - start_time
        metric_value = result.get("test_metrics", {}).get(metric, 0.0)

        trial_results.append({
            "trial_number": trial.number,
            "params": {pr["name"]: hp[pr["name"]] for pr in param_ranges},
            "value": metric_value,
            "state": "complete",
            "duration_seconds": round(duration, 2),
        })

        if progress_callback:
            progress_callback({
                "completed_trials": len(trial_results),
                "total_trials": n_trials,
                "current_trial": trial.number,
                "current_value": metric_value,
                "best_value": study.best_value if study.best_trial else None,
                "best_params": study.best_params if study.best_trial else None,
            })

        return metric_value

    # 스터디 실행
    study.optimize(
        objective,
        n_trials=n_trials,
        timeout=timeout_seconds,
        show_progress_bar=False,
    )

    # 파라미터 중요도 계산
    importance = None
    try:
        importance_result = optuna.importance.get_param_importances(study)
        importance = {k: round(float(v), 4) for k, v in importance_result.items()}
    except Exception:
        pass

    return {
        "best_params": study.best_params if study.best_trial else None,
        "best_value": float(study.best_value) if study.best_trial else None,
        "trials": trial_results,
        "importance": importance,
        "n_completed": len([t for t in trial_results if t["state"] == "complete"]),
    }


def get_visualization_data(study_id: str, hpo_result: dict) -> dict:
    """HPO 결과에서 시각화 데이터를 추출합니다."""
    trials = hpo_result.get("trials", [])

    # Parallel coordinate plot 데이터
    parallel_data = []
    for t in trials:
        if t["value"] is not None:
            row = dict(t["params"])
            row["_value"] = t["value"]
            row["_trial"] = t["trial_number"]
            parallel_data.append(row)

    # Optimization history 데이터
    history_data = []
    best_so_far = None
    direction = "maximize"  # default
    for t in sorted(trials, key=lambda x: x["trial_number"]):
        if t["value"] is not None:
            if best_so_far is None:
                best_so_far = t["value"]
            else:
                if direction == "maximize":
                    best_so_far = max(best_so_far, t["value"])
                else:
                    best_so_far = min(best_so_far, t["value"])
            history_data.append({
                "trial": t["trial_number"],
                "value": t["value"],
                "best": best_so_far,
            })

    # Parameter importance 데이터
    importance = hpo_result.get("importance", {})
    importance_data = [
        {"param": k, "importance": v}
        for k, v in sorted(importance.items(), key=lambda x: x[1], reverse=True)
    ] if importance else []

    return {
        "parallel_coordinate": parallel_data,
        "optimization_history": history_data,
        "parameter_importance": importance_data,
    }
