"""MLflow 연동 서비스 — 실험 추적, 메트릭 로깅, 비교, 아티팩트 관리."""

from __future__ import annotations

import io
import logging
from typing import Any

import mlflow
from mlflow.tracking import MlflowClient

from app.config import settings

logger = logging.getLogger(__name__)


def _get_client() -> MlflowClient:
    """MLflow 클라이언트를 반환합니다."""
    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    return MlflowClient(settings.mlflow_tracking_uri)


# ── 실험 관리 ────────────────────────────────────────────────

def get_or_create_experiment(name: str, tags: dict[str, str] | None = None) -> str:
    """MLflow 실험을 가져오거나 생성합니다."""
    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    experiment = mlflow.get_experiment_by_name(name)
    if experiment is None:
        experiment_id = mlflow.create_experiment(name, tags=tags or {})
    else:
        experiment_id = experiment.experiment_id
    return experiment_id


def start_run(
    experiment_name: str,
    run_name: str | None = None,
    tags: dict[str, str] | None = None,
) -> str:
    """MLflow run을 시작하고 run_id를 반환합니다."""
    experiment_id = get_or_create_experiment(experiment_name)
    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    run = mlflow.start_run(
        experiment_id=experiment_id,
        run_name=run_name,
        tags=tags or {},
    )
    return run.info.run_id


def end_run(status: str = "FINISHED"):
    """현재 MLflow run을 종료합니다."""
    try:
        mlflow.end_run(status=status)
    except Exception as e:
        logger.warning(f"MLflow end_run failed: {e}")


# ── 파라미터 로깅 ────────────────────────────────────────────

def log_params(params: dict[str, Any], run_id: str | None = None):
    """하이퍼파라미터를 로깅합니다."""
    try:
        client = _get_client()
        if run_id:
            # flat 파라미터로 변환
            flat = _flatten_dict(params)
            for key, value in flat.items():
                # MLflow 파라미터 값 길이 제한 (500자)
                str_val = str(value)[:500]
                client.log_param(run_id, key, str_val)
        else:
            mlflow.log_params({k: str(v)[:500] for k, v in _flatten_dict(params).items()})
    except Exception as e:
        logger.warning(f"MLflow log_params failed: {e}")


def log_dataset_info(run_id: str, dataset_version: str, dataset_path: str, split_info: dict | None = None):
    """데이터셋 정보를 파라미터로 로깅합니다."""
    try:
        client = _get_client()
        client.log_param(run_id, "dataset_version", dataset_version)
        client.log_param(run_id, "dataset_path", dataset_path)
        if split_info:
            for key, value in split_info.items():
                client.log_param(run_id, f"split_{key}", str(value))
    except Exception as e:
        logger.warning(f"MLflow dataset info logging failed: {e}")


def log_model_info(run_id: str, model_type: str, model_version: str | None = None, param_count: dict | None = None):
    """모델 정보를 파라미터로 로깅합니다."""
    try:
        client = _get_client()
        client.log_param(run_id, "model_type", model_type)
        if model_version:
            client.log_param(run_id, "model_version", model_version)
        if param_count:
            client.log_param(run_id, "total_params", str(param_count.get("total", 0)))
            client.log_param(run_id, "trainable_params", str(param_count.get("trainable", 0)))
    except Exception as e:
        logger.warning(f"MLflow model info logging failed: {e}")


# ── 메트릭 로깅 ─────────────────────────────────────────────

def log_metrics(metrics: dict[str, float], step: int | None = None, run_id: str | None = None):
    """메트릭을 로깅합니다."""
    try:
        if run_id:
            client = _get_client()
            for key, value in metrics.items():
                if isinstance(value, (int, float)):
                    client.log_metric(run_id, key, float(value), step=step or 0)
        else:
            mlflow.log_metrics(metrics, step=step)
    except Exception as e:
        logger.warning(f"MLflow log_metrics failed: {e}")


def log_epoch_metrics(run_id: str, epoch: int, train_metrics: dict, val_metrics: dict):
    """에포크별 학습/검증 메트릭을 로깅합니다."""
    try:
        client = _get_client()
        for key, value in train_metrics.items():
            if isinstance(value, (int, float)):
                client.log_metric(run_id, f"train_{key}", float(value), step=epoch)
        for key, value in val_metrics.items():
            if isinstance(value, (int, float)):
                client.log_metric(run_id, f"val_{key}", float(value), step=epoch)
    except Exception as e:
        logger.warning(f"MLflow epoch metrics logging failed: {e}")


# ── 아티팩트 로깅 ────────────────────────────────────────────

def log_artifact_file(run_id: str, local_path: str, artifact_path: str | None = None):
    """파일을 아티팩트로 로깅합니다."""
    try:
        client = _get_client()
        client.log_artifact(run_id, local_path, artifact_path)
    except Exception as e:
        logger.warning(f"MLflow log_artifact failed: {e}")


def log_artifact_bytes(run_id: str, data: bytes, filename: str, artifact_path: str | None = None):
    """바이트 데이터를 아티팩트로 로깅합니다."""
    import tempfile
    import os

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=f"_{filename}") as f:
            f.write(data)
            temp_path = f.name

        client = _get_client()
        client.log_artifact(run_id, temp_path, artifact_path)
        os.unlink(temp_path)
    except Exception as e:
        logger.warning(f"MLflow log_artifact_bytes failed: {e}")


def log_figure(run_id: str, figure, filename: str, artifact_path: str = "plots"):
    """matplotlib figure를 아티팩트로 로깅합니다."""
    try:
        buf = io.BytesIO()
        figure.savefig(buf, format="png", dpi=150, bbox_inches="tight")
        buf.seek(0)
        log_artifact_bytes(run_id, buf.getvalue(), filename, artifact_path)
    except Exception as e:
        logger.warning(f"MLflow log_figure failed: {e}")


def log_tags(run_id: str, tags: dict[str, str]):
    """태그를 로깅합니다."""
    try:
        client = _get_client()
        for key, value in tags.items():
            client.set_tag(run_id, key, value)
    except Exception as e:
        logger.warning(f"MLflow log_tags failed: {e}")


# ── 실험 비교 ────────────────────────────────────────────────

def compare_runs(run_ids: list[str]) -> dict[str, Any]:
    """
    선택한 N개 실험 실행을 비교합니다.

    Returns:
        dict:
            - metrics_table: 각 run의 최종 메트릭 비교 테이블
            - params_diff: 파라미터 차이
            - learning_curves: epoch별 학습 곡선 데이터
            - best_run: 최고 성능 run
    """
    client = _get_client()

    runs_data = []
    for run_id in run_ids:
        try:
            run = client.get_run(run_id)
            runs_data.append({
                "run_id": run_id,
                "run_name": run.info.run_name or run_id[:8],
                "status": run.info.status,
                "params": dict(run.data.params),
                "metrics": {k: v for k, v in run.data.metrics.items()},
                "tags": dict(run.data.tags),
                "start_time": run.info.start_time,
                "end_time": run.info.end_time,
            })
        except Exception as e:
            logger.warning(f"Failed to get run {run_id}: {e}")

    if not runs_data:
        return {"metrics_table": [], "params_diff": {}, "learning_curves": {}, "best_run": None}

    # 1. 메트릭 비교 테이블
    all_metric_keys = set()
    for rd in runs_data:
        all_metric_keys.update(rd["metrics"].keys())

    metrics_table = []
    for rd in runs_data:
        row = {"run_id": rd["run_id"], "run_name": rd["run_name"]}
        for key in sorted(all_metric_keys):
            row[key] = rd["metrics"].get(key)
        metrics_table.append(row)

    # 2. 파라미터 diff
    all_param_keys = set()
    for rd in runs_data:
        all_param_keys.update(rd["params"].keys())

    params_diff = {}
    for key in sorted(all_param_keys):
        values = [rd["params"].get(key, "N/A") for rd in runs_data]
        if len(set(values)) > 1:  # 다른 값이 있는 것만
            params_diff[key] = {rd["run_id"]: rd["params"].get(key, "N/A") for rd in runs_data}

    # 3. 학습 곡선 데이터
    learning_curves = {}
    curve_metrics = ["train_loss", "val_loss", "train_accuracy", "val_accuracy", "val_f1_macro"]
    for run_id in run_ids:
        try:
            curves = {}
            for metric_name in curve_metrics:
                history = client.get_metric_history(run_id, metric_name)
                if history:
                    curves[metric_name] = [
                        {"step": m.step, "value": m.value, "timestamp": m.timestamp}
                        for m in sorted(history, key=lambda x: x.step)
                    ]
            if curves:
                learning_curves[run_id] = curves
        except Exception:
            pass

    # 4. Best run (test_accuracy 또는 val_f1_macro 기준)
    best_run = None
    best_score = -1
    for rd in runs_data:
        score = rd["metrics"].get("test_f1_macro", rd["metrics"].get("test_accuracy", rd["metrics"].get("val_f1_macro", 0)))
        if score is not None and score > best_score:
            best_score = score
            best_run = rd["run_id"]

    return {
        "metrics_table": metrics_table,
        "params_diff": params_diff,
        "learning_curves": learning_curves,
        "best_run": {"run_id": best_run, "score": best_score} if best_run else None,
    }


def get_run_detail(run_id: str) -> dict[str, Any]:
    """단일 run의 상세 정보를 가져옵니다."""
    client = _get_client()
    try:
        run = client.get_run(run_id)

        # 메트릭 히스토리
        metric_history = {}
        for key in run.data.metrics:
            history = client.get_metric_history(run_id, key)
            metric_history[key] = [
                {"step": m.step, "value": m.value}
                for m in sorted(history, key=lambda x: x.step)
            ]

        # 아티팩트 목록
        artifacts = []
        try:
            artifact_list = client.list_artifacts(run_id)
            artifacts = [{"path": a.path, "size": a.file_size, "is_dir": a.is_dir} for a in artifact_list]
        except Exception:
            pass

        return {
            "run_id": run_id,
            "run_name": run.info.run_name,
            "status": run.info.status,
            "params": dict(run.data.params),
            "metrics": dict(run.data.metrics),
            "metric_history": metric_history,
            "tags": dict(run.data.tags),
            "artifacts": artifacts,
            "start_time": run.info.start_time,
            "end_time": run.info.end_time,
            "duration_ms": (run.info.end_time or 0) - (run.info.start_time or 0),
        }
    except Exception as e:
        logger.error(f"Failed to get run detail {run_id}: {e}")
        raise


def list_experiment_runs(experiment_name: str, max_results: int = 100) -> list[dict]:
    """MLflow 실험의 모든 run을 가져옵니다."""
    client = _get_client()
    try:
        experiment = mlflow.get_experiment_by_name(experiment_name)
        if not experiment:
            return []

        runs = client.search_runs(
            experiment_ids=[experiment.experiment_id],
            max_results=max_results,
            order_by=["start_time DESC"],
        )

        return [
            {
                "run_id": r.info.run_id,
                "run_name": r.info.run_name,
                "status": r.info.status,
                "params": dict(r.data.params),
                "metrics": dict(r.data.metrics),
                "start_time": r.info.start_time,
                "end_time": r.info.end_time,
            }
            for r in runs
        ]
    except Exception as e:
        logger.error(f"Failed to list runs: {e}")
        return []


def search_best_runs(
    experiment_name: str,
    metric: str = "test_f1_macro",
    top_k: int = 5,
    ascending: bool = False,
) -> list[dict]:
    """최고 성능 run을 검색합니다."""
    client = _get_client()
    try:
        experiment = mlflow.get_experiment_by_name(experiment_name)
        if not experiment:
            return []

        order = f"metrics.{metric} {'ASC' if ascending else 'DESC'}"
        runs = client.search_runs(
            experiment_ids=[experiment.experiment_id],
            max_results=top_k,
            order_by=[order],
            filter_string="status = 'FINISHED'",
        )

        return [
            {
                "run_id": r.info.run_id,
                "run_name": r.info.run_name,
                "metric_value": r.data.metrics.get(metric),
                "params": dict(r.data.params),
                "metrics": dict(r.data.metrics),
            }
            for r in runs
        ]
    except Exception as e:
        logger.error(f"Failed to search best runs: {e}")
        return []


# ── 유틸리티 ─────────────────────────────────────────────────

def _flatten_dict(d: dict, parent_key: str = "", sep: str = ".") -> dict:
    """중첩 dict를 평탄화합니다."""
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(_flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)
