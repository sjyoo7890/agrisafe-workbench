"""Autoencoder 이상탐지 모델 — 끼임·감김 탐지."""

from __future__ import annotations

from typing import Any

import torch
import torch.nn as nn

from engine.models.base import BaseAgriSafeModel, ModelConfig, ModelRegistry


@ModelRegistry.register("autoencoder_anomaly")
class AutoencoderAnomaly(BaseAgriSafeModel):
    """
    LSTM-Autoencoder 기반 이상탐지 모델.

    사용 사고 유형: 끼임·감김
    정상 패턴을 학습한 후, reconstruction error가 임계값 이상이면 이상으로 판별.
    입력: (batch, seq_length, input_dim)
    출력: (batch, seq_length, input_dim) 재구성 결과
    """

    def __init__(self, config: ModelConfig):
        config.task = "anomaly"
        super().__init__(config)

        input_dim = config.input_dim or 6
        hidden_dim = config.extra.get("hidden_dim", 64)
        latent_dim = config.extra.get("latent_dim", 32)
        num_layers = config.extra.get("num_layers", 2)

        # Encoder
        self.encoder = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=config.dropout if num_layers > 1 else 0,
        )
        self.encoder_fc = nn.Linear(hidden_dim, latent_dim)

        # Decoder
        self.decoder_fc = nn.Linear(latent_dim, hidden_dim)
        self.decoder = nn.LSTM(
            input_size=hidden_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=config.dropout if num_layers > 1 else 0,
        )
        self.output_layer = nn.Linear(hidden_dim, input_dim)

        # 이상탐지 임계값 (학습 후 validation에서 결정)
        self.anomaly_threshold: float = config.extra.get("anomaly_threshold", 0.5)

    def forward(self, x: torch.Tensor, **kwargs) -> torch.Tensor:
        batch_size, seq_len, _ = x.shape

        # Encode
        enc_out, (h_n, c_n) = self.encoder(x)
        latent = self.encoder_fc(enc_out[:, -1, :])  # 마지막 타임스텝의 hidden

        # Decode
        dec_input = self.decoder_fc(latent).unsqueeze(1).repeat(1, seq_len, 1)
        dec_out, _ = self.decoder(dec_input)
        reconstructed = self.output_layer(dec_out)

        return reconstructed

    def predict(self, x: torch.Tensor, **kwargs) -> dict[str, Any]:
        self.eval()
        with torch.no_grad():
            reconstructed = self.forward(x)
            # per-sample reconstruction error
            mse_per_sample = ((x - reconstructed) ** 2).mean(dim=(1, 2))
            is_anomaly = (mse_per_sample > self.anomaly_threshold).long()

        return {
            "predictions": is_anomaly.cpu().tolist(),
            "reconstruction_error": mse_per_sample.cpu().tolist(),
            "threshold": self.anomaly_threshold,
            "reconstructed": reconstructed.cpu().tolist(),
        }

    def compute_threshold(self, val_errors: list[float], percentile: float = 95.0) -> float:
        """Validation 데이터의 reconstruction error 분포에서 임계값을 결정합니다."""
        import numpy as np
        self.anomaly_threshold = float(np.percentile(val_errors, percentile))
        return self.anomaly_threshold

    def get_criterion(self) -> nn.Module:
        return nn.MSELoss()
