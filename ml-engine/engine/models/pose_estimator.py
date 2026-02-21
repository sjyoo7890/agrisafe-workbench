"""Pose Estimation 모델 — 추락/끼임 비전 기반 탐지."""

from __future__ import annotations

from typing import Any

import torch
import torch.nn as nn

from engine.models.base import BaseAgriSafeModel, ModelConfig, ModelRegistry


@ModelRegistry.register("pose_estimator")
class PoseEstimator(BaseAgriSafeModel):
    """
    HuggingFace ViT 기반 Pose-aware 분류 모델.

    사용 사고 유형: 추락, 끼임 (비전 기반)
    입력: (batch, 3, H, W) 이미지
    출력: (batch, num_classes) 자세 분류 결과
    """

    def __init__(self, config: ModelConfig):
        super().__init__(config)

        backbone = config.backbone or "google/vit-base-patch16-224"
        self.backbone_name = backbone

        try:
            from transformers import AutoModel

            self.backbone = AutoModel.from_pretrained(backbone)
            hidden_size = self.backbone.config.hidden_size

            if config.freeze_backbone:
                self.freeze_backbone()

        except (ImportError, OSError):
            # fallback: simple CNN backbone
            hidden_size = 512
            self.backbone = nn.Sequential(
                nn.Conv2d(3, 64, 7, stride=2, padding=3), nn.ReLU(), nn.MaxPool2d(3, 2, 1),
                nn.Conv2d(64, 128, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
                nn.Conv2d(128, 256, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
                nn.Conv2d(256, 512, 3, padding=1), nn.ReLU(),
                nn.AdaptiveAvgPool2d(1), nn.Flatten(),
            )

        self.classifier = nn.Sequential(
            nn.LayerNorm(hidden_size),
            nn.Dropout(config.dropout),
            nn.Linear(hidden_size, 256),
            nn.GELU(),
            nn.Dropout(config.dropout),
            nn.Linear(256, config.num_classes),
        )

    def forward(self, x: torch.Tensor, **kwargs) -> torch.Tensor:
        if hasattr(self.backbone, "config"):
            # HuggingFace ViT
            outputs = self.backbone(pixel_values=x)
            features = outputs.last_hidden_state[:, 0]  # [CLS] token
        else:
            features = self.backbone(x)

        return self.classifier(features)

    def predict(self, x: torch.Tensor, **kwargs) -> dict[str, Any]:
        self.eval()
        with torch.no_grad():
            logits = self.forward(x)
            probs = torch.softmax(logits, dim=-1)
            preds = torch.argmax(probs, dim=-1)

        label_map = {0: "normal", 1: "fall", 2: "entanglement", 3: "other"}
        labels = [label_map.get(p, "unknown") for p in preds.cpu().tolist()]

        return {
            "predictions": preds.cpu().tolist(),
            "labels": labels,
            "probabilities": probs.cpu().tolist(),
        }
