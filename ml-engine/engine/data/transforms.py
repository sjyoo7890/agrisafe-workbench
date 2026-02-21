"""데이터 변환 파이프라인 — 센서/이미지 데이터 변환."""

from __future__ import annotations

from typing import Any

import numpy as np
import torch


# ═══════════════════════════════════════════════════════════
#  센서 데이터 변환
# ═══════════════════════════════════════════════════════════

class SensorNormalize:
    """센서 데이터 정규화."""
    def __init__(self, mean: list[float] | None = None, std: list[float] | None = None):
        self.mean = torch.tensor(mean) if mean else None
        self.std = torch.tensor(std) if std else None

    def __call__(self, x: torch.Tensor) -> torch.Tensor:
        if self.mean is None:
            self.mean = x.mean(dim=0)
        if self.std is None:
            self.std = x.std(dim=0)
            self.std[self.std == 0] = 1.0
        return (x - self.mean) / self.std


class SensorJitter:
    """센서 데이터 노이즈 증강."""
    def __init__(self, sigma: float = 0.05):
        self.sigma = sigma

    def __call__(self, x: torch.Tensor) -> torch.Tensor:
        return x + torch.randn_like(x) * self.sigma


class SensorScaling:
    """센서 데이터 스케일링 증강."""
    def __init__(self, sigma: float = 0.1):
        self.sigma = sigma

    def __call__(self, x: torch.Tensor) -> torch.Tensor:
        factor = torch.randn(1) * self.sigma + 1.0
        return x * factor


class SensorTimeWarp:
    """시계열 시간 왜곡 증강."""
    def __init__(self, sigma: float = 0.2):
        self.sigma = sigma

    def __call__(self, x: torch.Tensor) -> torch.Tensor:
        if x.dim() < 2:
            return x
        seq_len = x.shape[0]
        warp = torch.cumsum(torch.randn(seq_len) * self.sigma + 1.0, dim=0)
        warp = warp / warp[-1] * (seq_len - 1)
        warp = warp.clamp(0, seq_len - 1).long()
        return x[warp]


class Compose:
    """변환 파이프라인 조합."""
    def __init__(self, transforms: list):
        self.transforms = transforms

    def __call__(self, x: torch.Tensor) -> torch.Tensor:
        for t in self.transforms:
            x = t(x)
        return x


def build_sensor_transforms(
    config: dict[str, Any],
    is_train: bool = True,
) -> Compose:
    """설정에서 센서 데이터 변환 파이프라인을 구축합니다."""
    transforms = []

    if is_train:
        if config.get("jitter", True):
            transforms.append(SensorJitter(config.get("jitter_sigma", 0.05)))
        if config.get("scaling", True):
            transforms.append(SensorScaling(config.get("scaling_sigma", 0.1)))
        if config.get("time_warp", False):
            transforms.append(SensorTimeWarp(config.get("time_warp_sigma", 0.2)))

    mean = config.get("normalize_mean")
    std = config.get("normalize_std")
    if config.get("normalize", True):
        transforms.append(SensorNormalize(mean, std))

    return Compose(transforms)


# ═══════════════════════════════════════════════════════════
#  이미지 데이터 변환
# ═══════════════════════════════════════════════════════════

def build_image_transforms(
    config: dict[str, Any],
    is_train: bool = True,
) -> Any:
    """설정에서 이미지 변환 파이프라인을 구축합니다."""
    import torchvision.transforms as T

    image_size = config.get("image_size", 224)
    mean = config.get("normalize_mean", [0.485, 0.456, 0.406])
    std = config.get("normalize_std", [0.229, 0.224, 0.225])

    if is_train:
        return T.Compose([
            T.RandomResizedCrop(image_size, scale=(0.8, 1.0)),
            T.RandomHorizontalFlip(),
            T.RandomRotation(config.get("rotation_degrees", 15)),
            T.ColorJitter(
                brightness=config.get("brightness", 0.2),
                contrast=config.get("contrast", 0.2),
                saturation=config.get("saturation", 0.2),
                hue=config.get("hue", 0.1),
            ),
            T.ToTensor(),
            T.Normalize(mean=mean, std=std),
        ])
    else:
        return T.Compose([
            T.Resize(int(image_size * 1.14)),
            T.CenterCrop(image_size),
            T.ToTensor(),
            T.Normalize(mean=mean, std=std),
        ])
