"""객체탐지 모델 — YOLO/RT-DETR 기반 화재·충돌 탐지."""

from __future__ import annotations

from typing import Any

import torch
import torch.nn as nn

from engine.models.base import BaseAgriSafeModel, ModelConfig, ModelRegistry


@ModelRegistry.register("object_detector")
class ObjectDetector(BaseAgriSafeModel):
    """
    HuggingFace Transformers 기반 객체탐지 모델.

    사용 사고 유형: 화재, 충돌
    지원 백본: RT-DETR, DETR, YOLOS
    입력: (batch, 3, H, W) 이미지
    출력: boxes, labels, scores
    """

    def __init__(self, config: ModelConfig):
        config.task = "detection"
        super().__init__(config)

        backbone = config.backbone or "PekingU/rtdetr_r50vd"
        self.backbone_name = backbone
        self.num_classes = config.num_classes

        try:
            from transformers import AutoModelForObjectDetection, AutoImageProcessor

            self.processor = AutoImageProcessor.from_pretrained(backbone)
            self.backbone = AutoModelForObjectDetection.from_pretrained(
                backbone,
                num_labels=config.num_classes,
                ignore_mismatched_sizes=True,
            )

            if config.freeze_backbone:
                self.freeze_backbone()

        except ImportError:
            # transformers 미설치 시 fallback
            self.processor = None
            self.backbone = self._build_simple_detector(config)

    def _build_simple_detector(self, config: ModelConfig) -> nn.Module:
        """간소화된 SSD-like 디텍터 (fallback)."""
        return nn.Sequential(
            nn.Conv2d(3, 64, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(64, 128, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(128, 256, 3, padding=1), nn.ReLU(),
            nn.AdaptiveAvgPool2d(7),
            nn.Flatten(),
            nn.Linear(256 * 7 * 7, 512),
            nn.ReLU(),
            nn.Linear(512, config.num_classes + 4),  # class scores + bbox
        )

    def forward(self, x: torch.Tensor, labels: list[dict] | None = None, **kwargs) -> Any:
        if self.processor is not None and hasattr(self.backbone, "model"):
            # HuggingFace 모델
            outputs = self.backbone(pixel_values=x, labels=labels)
            return outputs
        else:
            return self.backbone(x)

    def predict(self, x: torch.Tensor, **kwargs) -> dict[str, Any]:
        self.eval()
        with torch.no_grad():
            outputs = self.forward(x)

        if hasattr(outputs, "logits"):
            # HuggingFace 형식
            from transformers import AutoImageProcessor
            target_sizes = kwargs.get("target_sizes", [(x.shape[-2], x.shape[-1])] * x.shape[0])
            target_sizes_tensor = torch.tensor(target_sizes)
            results = self.processor.post_process_object_detection(
                outputs, threshold=0.5, target_sizes=target_sizes_tensor
            )
            return {
                "detections": [
                    {
                        "boxes": r["boxes"].cpu().tolist(),
                        "labels": r["labels"].cpu().tolist(),
                        "scores": r["scores"].cpu().tolist(),
                    }
                    for r in results
                ]
            }

        # Fallback
        return {"raw_output": outputs.cpu().tolist()}
