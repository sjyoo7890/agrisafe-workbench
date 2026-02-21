"""BaseModel 추상 클래스 — 모든 AgriSafe 모델의 공통 인터페이스."""

from __future__ import annotations

import abc
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import torch
import torch.nn as nn

logger = logging.getLogger(__name__)


@dataclass
class ModelConfig:
    """모델 생성에 필요한 공통 설정."""
    name: str = "agrisafe-model"
    task: str = "classification"        # classification, detection, anomaly, regression
    num_classes: int = 2
    input_dim: int | None = None        # 시계열/표형 데이터 입력 차원
    seq_length: int | None = None       # 시계열 시퀀스 길이
    image_size: int = 224               # 이미지 입력 크기
    pretrained: bool = True
    backbone: str | None = None         # HuggingFace 모델 ID 또는 아키텍처명
    freeze_backbone: bool = False
    dropout: float = 0.1
    extra: dict = field(default_factory=dict)


class BaseAgriSafeModel(nn.Module, abc.ABC):
    """
    모든 AgriSafe 모델의 추상 베이스 클래스.

    서브클래스는 다음 메서드를 구현해야 합니다:
    - forward(): 순전파
    - predict(): 추론 (후처리 포함)
    - get_param_count(): 파라미터 수 반환
    """

    def __init__(self, config: ModelConfig):
        super().__init__()
        self.config = config
        self._is_compiled = False

    @abc.abstractmethod
    def forward(self, x: torch.Tensor, **kwargs) -> torch.Tensor:
        """순전파. 학습 시 loss 계산에 사용할 logits/output을 반환."""
        ...

    @abc.abstractmethod
    def predict(self, x: torch.Tensor, **kwargs) -> dict[str, Any]:
        """추론. 후처리된 예측 결과를 dict로 반환."""
        ...

    def get_param_count(self) -> dict[str, int]:
        """학습 가능/전체 파라미터 수를 반환합니다."""
        total = sum(p.numel() for p in self.parameters())
        trainable = sum(p.numel() for p in self.parameters() if p.requires_grad)
        return {"total": total, "trainable": trainable, "frozen": total - trainable}

    def freeze_backbone(self) -> None:
        """백본의 파라미터를 고정합니다."""
        if hasattr(self, "backbone"):
            for param in self.backbone.parameters():
                param.requires_grad = False
            logger.info("Backbone parameters frozen")

    def unfreeze_backbone(self, from_layer: int | None = None) -> None:
        """백본의 파라미터를 해제합니다."""
        if hasattr(self, "backbone"):
            for param in self.backbone.parameters():
                param.requires_grad = True
            logger.info("Backbone parameters unfrozen")

    def save_checkpoint(self, path: str | Path, extra: dict | None = None) -> None:
        """모델 체크포인트를 저장합니다."""
        checkpoint = {
            "model_state_dict": self.state_dict(),
            "config": self.config.__dict__,
        }
        if extra:
            checkpoint.update(extra)
        torch.save(checkpoint, path)
        logger.info(f"Checkpoint saved: {path}")

    @classmethod
    def load_checkpoint(cls, path: str | Path, config: ModelConfig | None = None) -> "BaseAgriSafeModel":
        """체크포인트에서 모델을 복원합니다."""
        checkpoint = torch.load(path, map_location="cpu", weights_only=False)
        if config is None:
            config = ModelConfig(**checkpoint["config"])
        model = cls(config)
        model.load_state_dict(checkpoint["model_state_dict"])
        logger.info(f"Checkpoint loaded: {path}")
        return model

    def get_criterion(self) -> nn.Module:
        """태스크에 적합한 기본 loss function을 반환합니다."""
        if self.config.task == "classification":
            return nn.CrossEntropyLoss()
        elif self.config.task == "regression":
            return nn.MSELoss()
        elif self.config.task == "anomaly":
            return nn.MSELoss()  # reconstruction loss
        elif self.config.task == "detection":
            return nn.CrossEntropyLoss()  # 실제로는 YOLO loss 등 사용
        return nn.CrossEntropyLoss()


# ═══════════════════════════════════════════════════════════
#  Model Registry — 모델 이름으로 인스턴스를 생성
# ═══════════════════════════════════════════════════════════

class ModelRegistry:
    """모델 클래스를 등록하고, 설정으로부터 인스턴스를 생성합니다."""

    _registry: dict[str, type[BaseAgriSafeModel]] = {}

    @classmethod
    def register(cls, name: str):
        def decorator(model_cls: type[BaseAgriSafeModel]):
            cls._registry[name] = model_cls
            return model_cls
        return decorator

    @classmethod
    def create(cls, name: str, config: ModelConfig) -> BaseAgriSafeModel:
        if name not in cls._registry:
            available = ", ".join(cls._registry.keys())
            raise ValueError(f"Unknown model: '{name}'. Available: {available}")
        return cls._registry[name](config)

    @classmethod
    def list_models(cls) -> list[str]:
        return list(cls._registry.keys())
