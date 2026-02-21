"""모델 레지스트리 서비스 — MLflow Model Registry 연동."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.model import MLModel, ModelStatus, ModelVersion
from app.utils.exceptions import BadRequestError, NotFoundError

logger = logging.getLogger(__name__)


# ── MLflow Model Registry 연동 ──────────────────────────────

def register_model_to_mlflow(
    run_id: str,
    model_name: str,
    model_type: str,
    artifact_path: str = "model",
) -> dict[str, Any]:
    """학습 완료된 모델을 MLflow Model Registry에 등록합니다."""
    import mlflow
    from mlflow.tracking import MlflowClient

    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    client = MlflowClient(settings.mlflow_tracking_uri)

    try:
        # 모델 URI
        model_uri = f"runs:/{run_id}/{artifact_path}"

        # Registry에 모델 등록 (이미 존재하면 새 버전 추가)
        result = mlflow.register_model(model_uri, model_name)

        # 태그 설정
        client.set_model_version_tag(model_name, result.version, "model_type", model_type)

        return {
            "name": result.name,
            "version": result.version,
            "source": result.source,
            "status": result.status,
            "creation_timestamp": result.creation_timestamp,
        }
    except Exception as e:
        logger.error(f"MLflow model registration failed: {e}")
        raise


def transition_model_stage(
    model_name: str,
    version: str,
    stage: str,
) -> dict[str, Any]:
    """MLflow Model Registry의 모델 스테이지를 전환합니다."""
    from mlflow.tracking import MlflowClient

    client = MlflowClient(settings.mlflow_tracking_uri)

    try:
        result = client.transition_model_version_stage(
            name=model_name,
            version=version,
            stage=stage,
            archive_existing_versions=(stage == "Production"),
        )
        return {
            "name": result.name,
            "version": result.version,
            "current_stage": result.current_stage,
            "status": result.status,
        }
    except Exception as e:
        logger.error(f"MLflow stage transition failed: {e}")
        raise


def get_model_versions_from_mlflow(model_name: str) -> list[dict]:
    """MLflow에서 모델 버전 목록을 가져옵니다."""
    from mlflow.tracking import MlflowClient

    client = MlflowClient(settings.mlflow_tracking_uri)

    try:
        versions = client.search_model_versions(f"name='{model_name}'")
        return [
            {
                "version": v.version,
                "run_id": v.run_id,
                "source": v.source,
                "status": v.status,
                "current_stage": v.current_stage,
                "creation_timestamp": v.creation_timestamp,
                "description": v.description,
                "tags": dict(v.tags) if v.tags else {},
            }
            for v in versions
        ]
    except Exception as e:
        logger.warning(f"MLflow get versions failed: {e}")
        return []


def get_production_model(model_name: str) -> dict | None:
    """Production 스테이지의 모델을 가져옵니다."""
    from mlflow.tracking import MlflowClient

    client = MlflowClient(settings.mlflow_tracking_uri)

    try:
        versions = client.get_latest_versions(model_name, stages=["Production"])
        if versions:
            v = versions[0]
            return {
                "version": v.version,
                "run_id": v.run_id,
                "source": v.source,
                "current_stage": v.current_stage,
            }
        return None
    except Exception as e:
        logger.warning(f"MLflow get production model failed: {e}")
        return None


# ── DB 모델 레지스트리 ────────────────────────────────────────

async def register_trained_model(
    db: AsyncSession,
    *,
    model_id: uuid.UUID,
    storage_path: str,
    metrics: dict | None = None,
    description: str | None = None,
    mlflow_run_id: str | None = None,
    model_type: str | None = None,
    config: dict | None = None,
) -> ModelVersion:
    """학습 완료된 모델을 DB에 버전으로 등록합니다."""
    # 다음 버전 번호
    count_result = await db.execute(
        select(func.coalesce(func.max(ModelVersion.version), 0))
        .where(ModelVersion.model_id == model_id)
    )
    next_version = count_result.scalar() + 1

    version = ModelVersion(
        model_id=model_id,
        version=next_version,
        storage_path=storage_path,
        metrics=metrics,
        description=description or f"v{next_version} - auto registered",
    )
    db.add(version)
    await db.flush()

    # MLflow Registry에도 등록
    if mlflow_run_id and model_type:
        try:
            model = await db.execute(select(MLModel).where(MLModel.id == model_id))
            ml_model = model.scalar_one_or_none()
            if ml_model:
                mlflow_result = register_model_to_mlflow(
                    run_id=mlflow_run_id,
                    model_name=ml_model.name,
                    model_type=model_type,
                )
                logger.info(f"Model registered to MLflow: {mlflow_result}")
        except Exception as e:
            logger.warning(f"MLflow registration skipped: {e}")

    return version


async def compare_model_versions(
    db: AsyncSession,
    model_id: uuid.UUID,
    version_ids: list[uuid.UUID] | None = None,
) -> dict[str, Any]:
    """모델 버전 간 성능을 비교합니다."""
    query = select(ModelVersion).where(ModelVersion.model_id == model_id)
    if version_ids:
        query = query.where(ModelVersion.id.in_(version_ids))
    query = query.order_by(ModelVersion.version)

    result = await db.execute(query)
    versions = list(result.scalars().all())

    if not versions:
        raise NotFoundError("모델 버전")

    comparison = {
        "model_id": str(model_id),
        "versions": [],
        "metrics_summary": {},
        "best_version": None,
    }

    # 메트릭 키 수집
    all_metric_keys = set()
    for v in versions:
        if v.metrics:
            all_metric_keys.update(v.metrics.keys())

    best_score = -1
    best_version_id = None

    for v in versions:
        version_data = {
            "id": str(v.id),
            "version": v.version,
            "storage_path": v.storage_path,
            "description": v.description,
            "metrics": v.metrics or {},
            "created_at": v.created_at.isoformat() if v.created_at else None,
        }
        comparison["versions"].append(version_data)

        # Best version 찾기
        score = (v.metrics or {}).get("test_f1_macro", (v.metrics or {}).get("accuracy", 0))
        if score and score > best_score:
            best_score = score
            best_version_id = str(v.id)

    # 메트릭 요약
    for key in sorted(all_metric_keys):
        values = [v.metrics.get(key) for v in versions if v.metrics and key in v.metrics]
        if values:
            numeric_values = [v for v in values if isinstance(v, (int, float))]
            if numeric_values:
                comparison["metrics_summary"][key] = {
                    "min": min(numeric_values),
                    "max": max(numeric_values),
                    "mean": sum(numeric_values) / len(numeric_values),
                    "values": {str(v.id): v.metrics.get(key) for v in versions if v.metrics},
                }

    comparison["best_version"] = {
        "id": best_version_id,
        "score": best_score,
    } if best_version_id else None

    return comparison


async def promote_model(
    db: AsyncSession,
    model_id: uuid.UUID,
    target_status: ModelStatus,
) -> MLModel:
    """모델 상태를 승격/변경합니다."""
    result = await db.execute(select(MLModel).where(MLModel.id == model_id))
    model = result.scalar_one_or_none()
    if model is None:
        raise NotFoundError("모델")

    valid_transitions = {
        ModelStatus.DRAFT: {ModelStatus.STAGING},
        ModelStatus.STAGING: {ModelStatus.PRODUCTION, ModelStatus.DRAFT},
        ModelStatus.PRODUCTION: {ModelStatus.ARCHIVED, ModelStatus.STAGING},
        ModelStatus.ARCHIVED: {ModelStatus.DRAFT},
    }

    allowed = valid_transitions.get(model.status, set())
    if target_status not in allowed:
        raise BadRequestError(f"상태 전환이 허용되지 않습니다: {model.status.value} → {target_status.value}")

    model.status = target_status
    await db.flush()

    # MLflow Registry 스테이지도 동기화
    mlflow_stage_map = {
        ModelStatus.DRAFT: "None",
        ModelStatus.STAGING: "Staging",
        ModelStatus.PRODUCTION: "Production",
        ModelStatus.ARCHIVED: "Archived",
    }

    try:
        versions = get_model_versions_from_mlflow(model.name)
        if versions:
            latest = versions[0]
            transition_model_stage(
                model_name=model.name,
                version=str(latest["version"]),
                stage=mlflow_stage_map.get(target_status, "None"),
            )
    except Exception as e:
        logger.warning(f"MLflow stage sync skipped: {e}")

    return model


async def get_model_artifacts(
    db: AsyncSession,
    model_id: uuid.UUID,
    version_id: uuid.UUID,
) -> dict[str, Any]:
    """모델 아티팩트 정보를 가져옵니다."""
    result = await db.execute(
        select(ModelVersion).where(
            ModelVersion.id == version_id,
            ModelVersion.model_id == model_id,
        )
    )
    version = result.scalar_one_or_none()
    if version is None:
        raise NotFoundError("모델 버전")

    return {
        "version_id": str(version.id),
        "version": version.version,
        "storage_path": version.storage_path,
        "metrics": version.metrics,
        "description": version.description,
        "created_at": version.created_at.isoformat() if version.created_at else None,
    }
