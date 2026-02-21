"""Transformer 기반 시계열 분류 모델 — 추락·넘어짐, 차량 전복 탐지."""

from __future__ import annotations

import math
from typing import Any

import torch
import torch.nn as nn

from engine.models.base import BaseAgriSafeModel, ModelConfig, ModelRegistry


class PositionalEncoding(nn.Module):
    """시계열 데이터용 위치 인코딩."""

    def __init__(self, d_model: int, max_len: int = 5000, dropout: float = 0.1):
        super().__init__()
        self.dropout = nn.Dropout(p=dropout)

        pe = torch.zeros(max_len, d_model)
        position = torch.arange(0, max_len, dtype=torch.float).unsqueeze(1)
        div_term = torch.exp(torch.arange(0, d_model, 2).float() * (-math.log(10000.0) / d_model))
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term)
        pe = pe.unsqueeze(0)  # (1, max_len, d_model)
        self.register_buffer("pe", pe)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x + self.pe[:, :x.size(1)]
        return self.dropout(x)


@ModelRegistry.register("transformer_classifier")
class TransformerClassifier(BaseAgriSafeModel):
    """
    Transformer Encoder 기반 시계열 분류기.

    사용 사고 유형: 추락·넘어짐, 차량 전복
    입력: (batch, seq_length, input_dim) 센서 시계열
    출력: (batch, num_classes) 분류 logits
    """

    def __init__(self, config: ModelConfig):
        super().__init__(config)

        input_dim = config.input_dim or 6   # 기본: 가속도(3) + 자이로(3)
        d_model = config.extra.get("d_model", 128)
        nhead = config.extra.get("nhead", 8)
        num_layers = config.extra.get("num_layers", 4)
        dim_ff = config.extra.get("dim_feedforward", 256)

        self.input_projection = nn.Linear(input_dim, d_model)
        self.pos_encoder = PositionalEncoding(d_model, dropout=config.dropout)

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=dim_ff,
            dropout=config.dropout,
            batch_first=True,
            activation="gelu",
        )
        self.transformer_encoder = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)

        self.classifier = nn.Sequential(
            nn.LayerNorm(d_model),
            nn.Linear(d_model, d_model // 2),
            nn.GELU(),
            nn.Dropout(config.dropout),
            nn.Linear(d_model // 2, config.num_classes),
        )

    def forward(self, x: torch.Tensor, **kwargs) -> torch.Tensor:
        # x: (batch, seq_length, input_dim)
        x = self.input_projection(x)
        x = self.pos_encoder(x)
        x = self.transformer_encoder(x)
        # global average pooling
        x = x.mean(dim=1)
        return self.classifier(x)

    def predict(self, x: torch.Tensor, **kwargs) -> dict[str, Any]:
        self.eval()
        with torch.no_grad():
            logits = self.forward(x)
            probs = torch.softmax(logits, dim=-1)
            preds = torch.argmax(probs, dim=-1)
        return {
            "predictions": preds.cpu().tolist(),
            "probabilities": probs.cpu().tolist(),
            "logits": logits.cpu().tolist(),
        }
