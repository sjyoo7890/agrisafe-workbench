"""하이퍼파라미터 스키마 — 공통 + 사고유형별 특화 파라미터."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field


# ── 공통 하이퍼파라미터 ──────────────────────────────────────

class CommonHyperparameters(BaseModel):
    """GUI에서 설정 가능한 공통 하이퍼파라미터."""

    learning_rate: float = Field(1e-3, ge=1e-6, le=1e-1, description="학습률 (log scale)")
    batch_size: int = Field(32, description="배치 크기")
    epochs: int = Field(50, ge=1, le=1000, description="에포크 수")
    optimizer: Literal["adam", "adamw", "sgd", "radam"] = Field("adamw", description="옵티마이저")
    scheduler: Literal["step", "cosine", "plateau", "none"] = Field("cosine", description="LR 스케줄러")
    weight_decay: float = Field(1e-4, ge=0, le=0.1, description="가중치 감쇠")
    early_stopping_patience: int = Field(10, ge=3, le=50, description="조기 종료 인내도")
    seed: int = Field(42, ge=0, description="랜덤 시드 (재현성)")

    # 학습 옵션
    use_amp: bool = Field(True, description="Mixed Precision 사용")
    gradient_accumulation_steps: int = Field(1, ge=1, le=32, description="그래디언트 누적 스텝")
    balanced_sampling: bool = Field(False, description="클래스 균형 샘플링")
    dropout: float = Field(0.1, ge=0, le=0.5, description="드롭아웃 비율")

    # 데이터 관련
    dataset_storage_path: str = Field("", description="데이터셋 MinIO 경로")
    file_type: str = Field("csv", description="파일 타입")
    label_column: str | None = Field(None, description="라벨 컬럼명")
    seq_length: int | None = Field(None, description="시퀀스 길이")


# ── 사고유형별 특화 파라미터 ──────────────────────────────────

class FallDetectionParams(BaseModel):
    """추락/넘어짐 특화 파라미터."""

    accident_type: Literal["fall"] = "fall"
    accel_threshold_g: float = Field(3.0, ge=0.5, le=10.0, description="가속도 임계치 (g)")
    angle_threshold_deg: float = Field(60.0, ge=10.0, le=90.0, description="자세각 임계치 (도)")
    no_movement_duration_s: float = Field(5.0, ge=1.0, le=30.0, description="무움직임 시간 (초)")
    window_size: int = Field(200, ge=50, le=500, description="윈도우 크기")
    model_type: str = Field("transformer_classifier", description="모델 타입")


class EntanglementParams(BaseModel):
    """끼임/감김 특화 파라미터."""

    accident_type: Literal["entanglement"] = "entanglement"
    reconstruction_error_threshold: float = Field(0.05, ge=0.001, le=1.0, description="복원 오차 임계치")
    latent_dim: int = Field(32, ge=8, le=128, description="잠재 차원")
    uwb_distance_threshold_m: float = Field(0.5, ge=0.1, le=5.0, description="UWB 거리 임계치 (m)")
    anomaly_percentile: float = Field(95.0, ge=80.0, le=99.9, description="이상치 백분위")
    model_type: str = Field("autoencoder_anomaly", description="모델 타입")


class HeatIllnessParams(BaseModel):
    """온열질환 특화 파라미터."""

    accident_type: Literal["heat_illness"] = "heat_illness"
    wbgt_warning_threshold: float = Field(28.0, ge=20.0, le=35.0, description="WBGT 경고 임계치")
    wbgt_danger_threshold: float = Field(31.0, ge=25.0, le=40.0, description="WBGT 위험 임계치")
    heart_rate_abnormal_bpm: int = Field(120, ge=80, le=200, description="심박 이상 기준 (bpm)")
    heat_acclimation_weight: float = Field(0.8, ge=0.0, le=1.0, description="열순응도 가중치")
    model_type: str = Field("lightgbm_predictor", description="모델 타입")


class ElectricalFireParams(BaseModel):
    """전기화재 특화 파라미터."""

    accident_type: Literal["electrical_fire"] = "electrical_fire"
    current_anomaly_threshold_a: float = Field(15.0, ge=1.0, le=100.0, description="전류 이상 임계치 (A)")
    temperature_rise_rate_threshold: float = Field(2.0, ge=0.1, le=10.0, description="온도상승률 임계치 (C/min)")
    confidence_threshold: float = Field(0.7, ge=0.1, le=0.99, description="신뢰도 임계치")
    arc_noise_threshold: float = Field(0.3, ge=0.01, le=1.0, description="아크 노이즈 임계치")
    model_type: str = Field("cnn_1d_classifier", description="모델 타입")


class VehicleRolloverParams(BaseModel):
    """차량전복 특화 파라미터."""

    accident_type: Literal["vehicle_rollover"] = "vehicle_rollover"
    roll_threshold_deg: float = Field(35.0, ge=10.0, le=90.0, description="Roll 임계각 (도)")
    pitch_threshold_deg: float = Field(30.0, ge=10.0, le=90.0, description="Pitch 임계각 (도)")
    angular_velocity_threshold: float = Field(50.0, ge=10.0, le=200.0, description="각속도 임계치 (deg/s)")
    slope_correction_factor: float = Field(1.0, ge=0.5, le=2.0, description="경사도 보정계수")
    model_type: str = Field("transformer_classifier", description="모델 타입")


class CollisionParams(BaseModel):
    """충돌 특화 파라미터."""

    accident_type: Literal["collision"] = "collision"
    ttc_threshold_s: float = Field(3.0, ge=0.5, le=10.0, description="TTC 임계치 (초)")
    safe_distance_m: float = Field(5.0, ge=1.0, le=30.0, description="안전거리 (m)")
    iou_threshold: float = Field(0.5, ge=0.1, le=0.9, description="IoU 임계치")
    relative_speed_threshold: float = Field(10.0, ge=1.0, le=50.0, description="상대속도 임계치 (km/h)")
    model_type: str = Field("cnn_1d_classifier", description="모델 타입")


# ── 통합 하이퍼파라미터 요청 ─────────────────────────────────

ACCIDENT_PARAM_MAP = {
    "fall": FallDetectionParams,
    "entanglement": EntanglementParams,
    "heat_illness": HeatIllnessParams,
    "electrical_fire": ElectricalFireParams,
    "vehicle_rollover": VehicleRolloverParams,
    "collision": CollisionParams,
}


class TrainingHyperparameters(BaseModel):
    """학습 실행 시 전달되는 전체 하이퍼파라미터."""

    common: CommonHyperparameters = Field(default_factory=CommonHyperparameters)
    accident_type: str | None = Field(None, description="사고 유형 코드")
    accident_params: dict[str, Any] = Field(default_factory=dict, description="사고유형별 특화 파라미터")

    # 모델 관련
    model_type: str = Field("transformer_classifier", description="모델 아키텍처")
    model_name: str = Field("agrisafe-model", description="모델 이름")
    task: str = Field("classification", description="태스크 유형")
    num_classes: int = Field(2, ge=2, description="클래스 수")
    input_dim: int | None = Field(None, description="입력 차원")
    image_size: int = Field(224, description="이미지 크기")
    pretrained: bool = Field(True, description="사전학습 모델 사용")
    backbone: str | None = Field(None, description="백본 모델명")
    freeze_backbone: bool = Field(False, description="백본 동결")
    backbone_lr_multiplier: float = Field(0.1, ge=0.0, le=1.0, description="백본 학습률 배수")

    # 실험 관련
    experiment_name: str | None = Field(None, description="MLflow 실험명")
    tags: dict[str, str] = Field(default_factory=dict, description="태그")
    memo: str | None = Field(None, description="메모")

    def to_flat_dict(self) -> dict[str, Any]:
        """Celery 태스크에 전달할 flat dict로 변환."""
        result = self.common.model_dump()
        result.update(self.accident_params)
        result.update({
            "model_type": self.model_type,
            "model_name": self.model_name,
            "task": self.task,
            "num_classes": self.num_classes,
            "input_dim": self.input_dim,
            "image_size": self.image_size,
            "pretrained": self.pretrained,
            "backbone": self.backbone,
            "freeze_backbone": self.freeze_backbone,
            "backbone_lr_multiplier": self.backbone_lr_multiplier,
            "experiment_name": self.experiment_name,
            "tags": self.tags,
            "memo": self.memo,
        })
        return result


# ── 하이퍼파라미터 범위 정의 (HPO용) ─────────────────────────

class ParamRange(BaseModel):
    """HPO 탐색 범위 정의."""

    name: str
    type: Literal["float", "int", "categorical"] = "float"
    low: float | None = None
    high: float | None = None
    step: float | None = None
    log: bool = False
    choices: list[Any] | None = None


class HPOConfig(BaseModel):
    """HPO 설정."""

    search_strategy: Literal["grid", "random", "bayesian"] = Field("bayesian", description="탐색 전략")
    n_trials: int = Field(20, ge=1, le=500, description="시행 횟수")
    n_parallel: int = Field(1, ge=1, le=8, description="동시 실행 수")
    metric: str = Field("val_f1_macro", description="최적화 메트릭")
    direction: Literal["minimize", "maximize"] = Field("maximize", description="최적화 방향")
    timeout_seconds: int | None = Field(None, ge=60, description="타임아웃 (초)")
    param_ranges: list[ParamRange] = Field(default_factory=list, description="탐색 범위")
    pruner: Literal["median", "hyperband", "none"] = Field("median", description="프루너")


class HPORequest(BaseModel):
    """HPO 실행 요청."""

    experiment_id: uuid.UUID
    base_hyperparameters: TrainingHyperparameters
    hpo_config: HPOConfig


class HPOTrialResult(BaseModel):
    """HPO 단일 시행 결과."""

    trial_number: int
    params: dict[str, Any]
    value: float | None
    state: str
    duration_seconds: float | None = None


class HPOResponse(BaseModel):
    """HPO 실행 결과."""

    id: uuid.UUID
    experiment_id: uuid.UUID
    status: str
    search_strategy: str
    n_trials: int
    completed_trials: int
    best_trial: HPOTrialResult | None
    best_params: dict[str, Any] | None
    trials: list[HPOTrialResult] = []
    importance: dict[str, float] | None = None
    created_at: Any = None

    model_config = {"from_attributes": True}


class HPOStudyResponse(BaseModel):
    """HPO 스터디 상태."""

    id: uuid.UUID
    status: str
    completed_trials: int
    total_trials: int
    best_value: float | None
    best_params: dict[str, Any] | None
    progress: float

    model_config = {"from_attributes": True}


# ── 하이퍼파라미터 메타정보 (프론트엔드 GUI 렌더링용) ──────────

COMMON_PARAM_META = [
    {"name": "learning_rate", "label": "학습률", "type": "float", "min": 1e-6, "max": 1e-1, "default": 1e-3, "log_scale": True},
    {"name": "batch_size", "label": "배치 크기", "type": "select", "options": [8, 16, 32, 64, 128, 256], "default": 32},
    {"name": "epochs", "label": "에포크", "type": "int", "min": 1, "max": 1000, "default": 50},
    {"name": "optimizer", "label": "옵티마이저", "type": "select", "options": ["adam", "adamw", "sgd", "radam"], "default": "adamw"},
    {"name": "scheduler", "label": "스케줄러", "type": "select", "options": ["step", "cosine", "plateau", "none"], "default": "cosine"},
    {"name": "weight_decay", "label": "가중치 감쇠", "type": "float", "min": 0, "max": 0.1, "default": 1e-4},
    {"name": "early_stopping_patience", "label": "조기 종료 인내도", "type": "int", "min": 3, "max": 50, "default": 10},
    {"name": "seed", "label": "랜덤 시드", "type": "int", "min": 0, "max": 99999, "default": 42},
    {"name": "use_amp", "label": "Mixed Precision", "type": "bool", "default": True},
    {"name": "gradient_accumulation_steps", "label": "그래디언트 누적", "type": "int", "min": 1, "max": 32, "default": 1},
    {"name": "balanced_sampling", "label": "균형 샘플링", "type": "bool", "default": False},
    {"name": "dropout", "label": "드롭아웃", "type": "float", "min": 0, "max": 0.5, "default": 0.1},
]

ACCIDENT_PARAM_META = {
    "fall": [
        {"name": "accel_threshold_g", "label": "가속도 임계치 (g)", "type": "float", "min": 0.5, "max": 10.0, "default": 3.0},
        {"name": "angle_threshold_deg", "label": "자세각 임계치 (도)", "type": "float", "min": 10.0, "max": 90.0, "default": 60.0},
        {"name": "no_movement_duration_s", "label": "무움직임 시간 (초)", "type": "float", "min": 1.0, "max": 30.0, "default": 5.0},
        {"name": "window_size", "label": "윈도우 크기", "type": "int", "min": 50, "max": 500, "default": 200},
    ],
    "entanglement": [
        {"name": "reconstruction_error_threshold", "label": "복원 오차 임계치", "type": "float", "min": 0.001, "max": 1.0, "default": 0.05},
        {"name": "latent_dim", "label": "잠재 차원", "type": "int", "min": 8, "max": 128, "default": 32},
        {"name": "uwb_distance_threshold_m", "label": "UWB 거리 임계치 (m)", "type": "float", "min": 0.1, "max": 5.0, "default": 0.5},
        {"name": "anomaly_percentile", "label": "이상치 백분위", "type": "float", "min": 80.0, "max": 99.9, "default": 95.0},
    ],
    "heat_illness": [
        {"name": "wbgt_warning_threshold", "label": "WBGT 경고 임계치", "type": "float", "min": 20.0, "max": 35.0, "default": 28.0},
        {"name": "wbgt_danger_threshold", "label": "WBGT 위험 임계치", "type": "float", "min": 25.0, "max": 40.0, "default": 31.0},
        {"name": "heart_rate_abnormal_bpm", "label": "심박 이상 기준 (bpm)", "type": "int", "min": 80, "max": 200, "default": 120},
        {"name": "heat_acclimation_weight", "label": "열순응도 가중치", "type": "float", "min": 0.0, "max": 1.0, "default": 0.8},
    ],
    "electrical_fire": [
        {"name": "current_anomaly_threshold_a", "label": "전류 이상 임계치 (A)", "type": "float", "min": 1.0, "max": 100.0, "default": 15.0},
        {"name": "temperature_rise_rate_threshold", "label": "온도상승률 임계치 (C/min)", "type": "float", "min": 0.1, "max": 10.0, "default": 2.0},
        {"name": "confidence_threshold", "label": "신뢰도 임계치", "type": "float", "min": 0.1, "max": 0.99, "default": 0.7},
        {"name": "arc_noise_threshold", "label": "아크 노이즈 임계치", "type": "float", "min": 0.01, "max": 1.0, "default": 0.3},
    ],
    "vehicle_rollover": [
        {"name": "roll_threshold_deg", "label": "Roll 임계각 (도)", "type": "float", "min": 10.0, "max": 90.0, "default": 35.0},
        {"name": "pitch_threshold_deg", "label": "Pitch 임계각 (도)", "type": "float", "min": 10.0, "max": 90.0, "default": 30.0},
        {"name": "angular_velocity_threshold", "label": "각속도 임계치 (deg/s)", "type": "float", "min": 10.0, "max": 200.0, "default": 50.0},
        {"name": "slope_correction_factor", "label": "경사도 보정계수", "type": "float", "min": 0.5, "max": 2.0, "default": 1.0},
    ],
    "collision": [
        {"name": "ttc_threshold_s", "label": "TTC 임계치 (초)", "type": "float", "min": 0.5, "max": 10.0, "default": 3.0},
        {"name": "safe_distance_m", "label": "안전거리 (m)", "type": "float", "min": 1.0, "max": 30.0, "default": 5.0},
        {"name": "iou_threshold", "label": "IoU 임계치", "type": "float", "min": 0.1, "max": 0.9, "default": 0.5},
        {"name": "relative_speed_threshold", "label": "상대속도 임계치 (km/h)", "type": "float", "min": 1.0, "max": 50.0, "default": 10.0},
    ],
}
