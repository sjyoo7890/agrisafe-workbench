"""1D-CNN 시계열 분류 모델 — 전기 이상패턴 탐지."""

from __future__ import annotations

from typing import Any

import torch
import torch.nn as nn

from engine.models.base import BaseAgriSafeModel, ModelConfig, ModelRegistry


@ModelRegistry.register("cnn_1d_classifier")
class CNN1DClassifier(BaseAgriSafeModel):
    """
    1D Convolutional Neural Network 시계열 분류기.

    사용 사고 유형: 전기 이상패턴 (과전류, 아크 노이즈)
    입력: (batch, input_dim, seq_length) — Conv1d 형식
    출력: (batch, num_classes)
    """

    def __init__(self, config: ModelConfig):
        super().__init__(config)

        input_dim = config.input_dim or 3
        num_filters = config.extra.get("num_filters", [64, 128, 256])
        kernel_sizes = config.extra.get("kernel_sizes", [7, 5, 3])

        layers: list[nn.Module] = []
        in_ch = input_dim
        for filters, ks in zip(num_filters, kernel_sizes):
            layers.extend([
                nn.Conv1d(in_ch, filters, kernel_size=ks, padding=ks // 2),
                nn.BatchNorm1d(filters),
                nn.ReLU(),
                nn.MaxPool1d(2),
                nn.Dropout(config.dropout),
            ])
            in_ch = filters

        self.feature_extractor = nn.Sequential(*layers)

        self.classifier = nn.Sequential(
            nn.AdaptiveAvgPool1d(1),
            nn.Flatten(),
            nn.Linear(num_filters[-1], 128),
            nn.ReLU(),
            nn.Dropout(config.dropout),
            nn.Linear(128, config.num_classes),
        )

    def forward(self, x: torch.Tensor, **kwargs) -> torch.Tensor:
        # x: (batch, input_dim, seq_length) 또는 (batch, seq_length, input_dim)
        if x.dim() == 3 and x.shape[1] != (self.config.input_dim or 3):
            x = x.transpose(1, 2)  # → (batch, input_dim, seq_length)

        features = self.feature_extractor(x)
        return self.classifier(features)

    def predict(self, x: torch.Tensor, **kwargs) -> dict[str, Any]:
        self.eval()
        with torch.no_grad():
            logits = self.forward(x)
            probs = torch.softmax(logits, dim=-1)
            preds = torch.argmax(probs, dim=-1)
        return {
            "predictions": preds.cpu().tolist(),
            "probabilities": probs.cpu().tolist(),
        }
