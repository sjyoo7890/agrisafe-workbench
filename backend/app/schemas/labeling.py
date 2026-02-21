import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.dataset import AccidentType, LabelingStatus


class ThresholdConfig(BaseModel):
    """사고 유형별 임계치 설정."""
    # 추락·넘어짐
    fall_accel_threshold_g: float = 3.0
    fall_angle_change_deg: float = 60.0
    fall_no_motion_sec: float = 5.0

    # 끼임·감김
    entangle_uwb_distance_m: float = 0.1
    entangle_rotation_dps: float = 500.0
    entangle_no_motion_sec: float = 3.0

    # 온열질환
    heat_wbgt_threshold: float = 28.0
    heat_heart_rate_bpm: float = 150.0
    heat_body_temp_c: float = 38.5

    # 질식
    suffoc_o2_min_pct: float = 19.5
    suffoc_h2s_max_ppm: float = 10.0
    suffoc_nh3_max_ppm: float = 25.0

    # 전기 화재
    fire_overcurrent_ratio: float = 1.5
    fire_temp_rise_c_per_sec: float = 2.0
    fire_arc_noise_db: float = 80.0

    # 차량 전복
    rollover_roll_deg: float = 45.0
    rollover_pitch_deg: float = 45.0
    rollover_angular_vel_dps: float = 200.0

    # 충돌
    collision_ttc_sec: float = 2.0
    collision_distance_m: float = 3.0


class LabelingJobCreate(BaseModel):
    name: str
    target_accident_types: list[AccidentType]
    threshold_overrides: dict[str, float] | None = None  # 기본 임계치 덮어쓰기
    dataset_version: int | None = None  # None이면 최신 버전


class LabelingJobResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    version: int
    name: str
    target_accident_types: list[str]
    threshold_config: dict[str, Any]
    status: LabelingStatus
    progress: float
    total_samples: int
    labeled_count: int
    label_distribution: dict[str, Any] | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class LabelingJobListResponse(BaseModel):
    items: list[LabelingJobResponse]
    total: int
    page: int
    size: int
    total_pages: int


class LabelingResultPreview(BaseModel):
    job_id: uuid.UUID
    total_samples: int
    labeled_count: int
    label_distribution: dict[str, int]
    sample_labels: list[dict[str, Any]]  # 상위 N건 미리보기
