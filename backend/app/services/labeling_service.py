"""룰베이스 자동 라벨링 서비스 — 사고 유형별 임계치 기반 판별."""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dataset import AccidentType, Dataset, LabelingJob, LabelingStatus
from app.schemas.labeling import LabelingJobCreate, ThresholdConfig
from app.services.dataset_service import get_dataset
from app.utils.exceptions import BadRequestError, NotFoundError
from app.utils.pagination import paginate

# ── 기본 임계치 설정 로드 ────────────────────────────────

_DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "configs" / "labeling_thresholds.yaml"


def load_threshold_config(overrides: dict[str, float] | None = None) -> dict[str, float]:
    """YAML 설정 파일에서 임계치를 로드하고, 사용자 오버라이드를 적용합니다."""
    defaults = ThresholdConfig()
    config = defaults.model_dump()

    # YAML 파일이 있으면 덮어쓰기
    if _DEFAULT_CONFIG_PATH.exists():
        with open(_DEFAULT_CONFIG_PATH) as f:
            yaml_config = yaml.safe_load(f) or {}
        config.update(yaml_config)

    # 사용자 오버라이드
    if overrides:
        config.update(overrides)

    return config


def get_current_thresholds() -> dict[str, float]:
    """현재 적용 중인 임계치를 반환합니다."""
    return load_threshold_config()


def save_thresholds_to_yaml(config: dict[str, float]) -> None:
    """임계치를 YAML 파일에 저장합니다."""
    _DEFAULT_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(_DEFAULT_CONFIG_PATH, "w") as f:
        yaml.dump(config, f, default_flow_style=False, allow_unicode=True)


# ═══════════════════════════════════════════════════════════
#  라벨링 Job CRUD
# ═══════════════════════════════════════════════════════════

async def create_labeling_job(
    db: AsyncSession,
    dataset_id: uuid.UUID,
    *,
    data: LabelingJobCreate,
    owner_id: uuid.UUID,
) -> LabelingJob:
    dataset = await get_dataset(db, dataset_id)

    version = data.dataset_version or dataset.current_version
    threshold_config = load_threshold_config(data.threshold_overrides)

    job = LabelingJob(
        dataset_id=dataset_id,
        version=version,
        name=data.name,
        target_accident_types=[t.value for t in data.target_accident_types],
        threshold_config=threshold_config,
        status=LabelingStatus.QUEUED,
        owner_id=owner_id,
    )
    db.add(job)
    await db.flush()
    return job


async def get_labeling_job(db: AsyncSession, job_id: uuid.UUID) -> LabelingJob:
    result = await db.execute(select(LabelingJob).where(LabelingJob.id == job_id))
    job = result.scalar_one_or_none()
    if job is None:
        raise NotFoundError("라벨링 작업")
    return job


async def list_labeling_jobs(
    db: AsyncSession,
    dataset_id: uuid.UUID,
    *,
    page: int = 1,
    size: int = 20,
) -> dict:
    await get_dataset(db, dataset_id)
    query = (
        select(LabelingJob)
        .where(LabelingJob.dataset_id == dataset_id)
        .order_by(LabelingJob.created_at.desc())
    )
    return await paginate(db, query, page, size)


# ═══════════════════════════════════════════════════════════
#  룰베이스 라벨링 엔진 (Celery 태스크에서 호출)
# ═══════════════════════════════════════════════════════════

def label_sensor_data(
    data_bytes: bytes,
    target_types: list[str],
    config: dict[str, float],
    delimiter: str = ",",
) -> dict[str, Any]:
    """
    센서 데이터(CSV)에 룰베이스 라벨링을 수행합니다.

    Returns:
        {
            "labels": [{"row_index": int, "accident_type": str, "confidence": float, "details": dict}, ...],
            "total_samples": int,
            "labeled_count": int,
            "label_distribution": {"fall": N, "normal": N, ...},
        }
    """
    import csv

    text = data_bytes.decode("utf-8", errors="replace")
    lines = text.strip().split("\n")
    reader = csv.reader(lines, delimiter=delimiter)
    rows = list(reader)

    if len(rows) < 2:
        return {"labels": [], "total_samples": 0, "labeled_count": 0, "label_distribution": {}}

    headers = [h.strip().lower() for h in rows[0]]
    data_rows = rows[1:]
    total = len(data_rows)

    # 컬럼 인덱스 매핑
    col_idx = {h: i for i, h in enumerate(headers)}

    labels: list[dict[str, Any]] = []
    distribution: dict[str, int] = {"normal": 0}

    for row_i, row in enumerate(data_rows):
        detected = _evaluate_all_rules(row, col_idx, target_types, config)
        if detected:
            for det in detected:
                labels.append({
                    "row_index": row_i,
                    "accident_type": det["type"],
                    "confidence": det["confidence"],
                    "details": det["details"],
                })
                distribution[det["type"]] = distribution.get(det["type"], 0) + 1
        else:
            distribution["normal"] += 1

    return {
        "labels": labels,
        "total_samples": total,
        "labeled_count": len(labels),
        "label_distribution": distribution,
    }


def _get_float(row: list[str], col_idx: dict, name: str, default: float = 0.0) -> float:
    idx = col_idx.get(name)
    if idx is None or idx >= len(row):
        return default
    try:
        return float(row[idx])
    except (ValueError, TypeError):
        return default


def _evaluate_all_rules(
    row: list[str],
    col_idx: dict,
    target_types: list[str],
    cfg: dict,
) -> list[dict]:
    """모든 대상 사고 유형에 대해 규칙을 평가합니다."""
    results = []

    for atype in target_types:
        result = _evaluate_rule(atype, row, col_idx, cfg)
        if result:
            results.append(result)

    return results


def _evaluate_rule(atype: str, row: list[str], ci: dict, cfg: dict) -> dict | None:
    """개별 사고 유형 규칙 평가."""

    # ── 추락·넘어짐 ─────────────────────────────────
    if atype == AccidentType.FALL.value:
        accel = _get_float(row, ci, "acceleration_magnitude")
        angle_change = _get_float(row, ci, "angle_change")
        no_motion = _get_float(row, ci, "no_motion_duration")

        conditions = [
            accel > cfg.get("fall_accel_threshold_g", 3.0),
            angle_change > cfg.get("fall_angle_change_deg", 60.0),
            no_motion > cfg.get("fall_no_motion_sec", 5.0),
        ]
        score = sum(conditions) / len(conditions)
        if score >= 0.66:  # 2/3 이상 충족
            return {
                "type": atype,
                "confidence": round(score, 2),
                "details": {
                    "acceleration": accel,
                    "angle_change": angle_change,
                    "no_motion_duration": no_motion,
                },
            }

    # ── 끼임·감김 ───────────────────────────────────
    elif atype == AccidentType.ENTANGLEMENT.value:
        uwb_dist = _get_float(row, ci, "uwb_distance")
        rotation = _get_float(row, ci, "rotation_rate")
        no_motion = _get_float(row, ci, "no_motion_duration")

        conditions = [
            uwb_dist < cfg.get("entangle_uwb_distance_m", 0.1),
            rotation > cfg.get("entangle_rotation_dps", 500.0),
            no_motion > cfg.get("entangle_no_motion_sec", 3.0),
        ]
        score = sum(conditions) / len(conditions)
        if score >= 0.66:
            return {
                "type": atype,
                "confidence": round(score, 2),
                "details": {"uwb_distance": uwb_dist, "rotation_rate": rotation, "no_motion": no_motion},
            }

    # ── 온열질환 ────────────────────────────────────
    elif atype == AccidentType.HEAT_ILLNESS.value:
        temperature = _get_float(row, ci, "temperature")
        humidity = _get_float(row, ci, "humidity")
        wind_speed = _get_float(row, ci, "wind_speed")
        heart_rate = _get_float(row, ci, "heart_rate")
        body_temp = _get_float(row, ci, "body_temperature")

        # WBGT 간이 산출: 0.7*Twb + 0.2*Tg + 0.1*Ta
        # 간소화: WBGT ≈ 0.567*T + 0.393*e + 3.94 (e = humidity 기반 수증기압)
        e = (humidity / 100) * 6.105 * (2.718 ** (17.27 * temperature / (237.7 + temperature)))
        wbgt = 0.567 * temperature + 0.393 * e + 3.94

        conditions = [
            wbgt > cfg.get("heat_wbgt_threshold", 28.0),
            heart_rate > cfg.get("heat_heart_rate_bpm", 150.0),
            body_temp > cfg.get("heat_body_temp_c", 38.5),
        ]
        score = sum(conditions) / len(conditions)
        if score >= 0.66:
            return {
                "type": atype,
                "confidence": round(score, 2),
                "details": {"wbgt": round(wbgt, 2), "heart_rate": heart_rate, "body_temp": body_temp},
            }

    # ── 질식 ────────────────────────────────────────
    elif atype == AccidentType.SUFFOCATION.value:
        o2 = _get_float(row, ci, "o2_concentration", default=20.9)
        h2s = _get_float(row, ci, "h2s_ppm")
        nh3 = _get_float(row, ci, "nh3_ppm")

        conditions = [
            o2 < cfg.get("suffoc_o2_min_pct", 19.5),
            h2s > cfg.get("suffoc_h2s_max_ppm", 10.0),
            nh3 > cfg.get("suffoc_nh3_max_ppm", 25.0),
        ]
        score = sum(conditions) / len(conditions)
        if score >= 0.33:  # 질식은 하나만 충족해도 위험
            return {
                "type": atype,
                "confidence": round(min(score * 1.5, 1.0), 2),
                "details": {"o2_pct": o2, "h2s_ppm": h2s, "nh3_ppm": nh3},
            }

    # ── 전기 화재 ───────────────────────────────────
    elif atype == AccidentType.ELECTRICAL_FIRE.value:
        current_ratio = _get_float(row, ci, "current_ratio", default=1.0)
        temp_rise = _get_float(row, ci, "temperature_rise_rate")
        arc_noise = _get_float(row, ci, "arc_noise_db")

        conditions = [
            current_ratio > cfg.get("fire_overcurrent_ratio", 1.5),
            temp_rise > cfg.get("fire_temp_rise_c_per_sec", 2.0),
            arc_noise > cfg.get("fire_arc_noise_db", 80.0),
        ]
        score = sum(conditions) / len(conditions)
        if score >= 0.66:
            return {
                "type": atype,
                "confidence": round(score, 2),
                "details": {"current_ratio": current_ratio, "temp_rise": temp_rise, "arc_noise": arc_noise},
            }

    # ── 차량 전복 ───────────────────────────────────
    elif atype == AccidentType.ROLLOVER.value:
        roll = abs(_get_float(row, ci, "roll_angle"))
        pitch = abs(_get_float(row, ci, "pitch_angle"))
        angular_vel = abs(_get_float(row, ci, "angular_velocity"))

        conditions = [
            roll > cfg.get("rollover_roll_deg", 45.0),
            pitch > cfg.get("rollover_pitch_deg", 45.0),
            angular_vel > cfg.get("rollover_angular_vel_dps", 200.0),
        ]
        score = sum(conditions) / len(conditions)
        if score >= 0.66:
            return {
                "type": atype,
                "confidence": round(score, 2),
                "details": {"roll": roll, "pitch": pitch, "angular_velocity": angular_vel},
            }

    # ── 충돌 ────────────────────────────────────────
    elif atype == AccidentType.COLLISION.value:
        ttc = _get_float(row, ci, "ttc", default=999.0)
        distance = _get_float(row, ci, "distance", default=999.0)

        conditions = [
            ttc < cfg.get("collision_ttc_sec", 2.0),
            distance < cfg.get("collision_distance_m", 3.0),
        ]
        score = sum(conditions) / len(conditions)
        if score >= 0.5:
            return {
                "type": atype,
                "confidence": round(score, 2),
                "details": {"ttc": ttc, "distance": distance},
            }

    return None
