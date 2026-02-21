import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.models.dataset import PipelineStatus


# ── 센서 데이터 전처리 단계 정의 ──────────────────────────

class FillNaStep(BaseModel):
    type: Literal["fillna"] = "fillna"
    columns: list[str]
    method: Literal["drop", "mean", "median", "mode", "linear_interpolation", "forward_fill"] = "mean"
    value: float | None = None  # method가 특정 값일 때


class OutlierStep(BaseModel):
    type: Literal["outlier_removal"] = "outlier_removal"
    columns: list[str]
    method: Literal["iqr", "zscore", "isolation_forest"] = "iqr"
    threshold: float = 1.5  # IQR 배수 또는 Z-score 임계값
    contamination: float = 0.1  # Isolation Forest용


class NoiseFilterStep(BaseModel):
    type: Literal["noise_filter"] = "noise_filter"
    columns: list[str]
    method: Literal["kalman", "complementary", "moving_average", "lowpass"] = "moving_average"
    window_size: int = 5
    cutoff_freq: float | None = None  # lowpass 필터용
    alpha: float = 0.98  # 상보 필터 계수


class ResampleStep(BaseModel):
    type: Literal["resample"] = "resample"
    time_column: str
    target_freq: str  # e.g. "1s", "100ms", "1min"
    method: Literal["upsample", "downsample"] = "downsample"
    agg_function: str = "mean"  # downsample 시 집계 함수


class WindowingStep(BaseModel):
    type: Literal["windowing"] = "windowing"
    window_size: int = 100
    stride: int = 50
    columns: list[str] | None = None  # None이면 전체 컬럼


class NormalizeStep(BaseModel):
    type: Literal["normalize"] = "normalize"
    columns: list[str]
    method: Literal["minmax", "zscore", "robust"] = "minmax"


# ── 이미지 데이터 전처리 단계 정의 ────────────────────────

class ImageResizeStep(BaseModel):
    type: Literal["image_resize"] = "image_resize"
    width: int = 224
    height: int = 224
    keep_aspect_ratio: bool = True


class ImageCropStep(BaseModel):
    type: Literal["image_crop"] = "image_crop"
    crop_type: Literal["center", "random"] = "center"
    width: int = 224
    height: int = 224


class ImageAugmentStep(BaseModel):
    type: Literal["image_augment"] = "image_augment"
    rotation_degrees: float = 15.0
    horizontal_flip: bool = True
    vertical_flip: bool = False
    color_jitter: bool = True
    brightness: float = 0.2
    contrast: float = 0.2
    saturation: float = 0.2
    hue: float = 0.1
    mixup_alpha: float | None = None     # None이면 비활성
    cutmix_alpha: float | None = None    # None이면 비활성
    augment_factor: int = 2  # 원본 대비 증강 배수


class ImageNormalizeStep(BaseModel):
    type: Literal["image_normalize"] = "image_normalize"
    preset: Literal["imagenet", "custom"] = "imagenet"
    mean: list[float] | None = None   # custom일 때
    std: list[float] | None = None    # custom일 때


# ── 파이프라인 ───────────────────────────────────────────

# 모든 단계의 Union type
SensorStep = FillNaStep | OutlierStep | NoiseFilterStep | ResampleStep | WindowingStep | NormalizeStep
ImageStep = ImageResizeStep | ImageCropStep | ImageAugmentStep | ImageNormalizeStep
PipelineStep = SensorStep | ImageStep


class PipelineCreate(BaseModel):
    name: str
    description: str | None = None
    data_category: Literal["sensor", "image"]
    steps: list[dict[str, Any]]  # 각 step은 type 필드로 구분


class PipelineResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    name: str
    description: str | None
    data_category: str
    steps: list[dict[str, Any]]
    status: PipelineStatus
    progress: float
    result_version_id: uuid.UUID | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class PipelineListResponse(BaseModel):
    items: list[PipelineResponse]
    total: int
    page: int
    size: int
    total_pages: int
