"""추론 엔진 — 모델 로딩 + 배치/단건 추론."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch.utils.data import DataLoader

from engine.models.base import BaseAgriSafeModel, ModelConfig, ModelRegistry

logger = logging.getLogger(__name__)


class Predictor:
    """
    통합 추론 엔진.

    모델을 로드하고 단건/배치 추론을 수행합니다.
    """

    def __init__(
        self,
        model: BaseAgriSafeModel | None = None,
        checkpoint_path: str | Path | None = None,
        model_name: str | None = None,
        config: ModelConfig | None = None,
        device: str | None = None,
    ):
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))

        if model is not None:
            self.model = model
        elif checkpoint_path is not None:
            self.model = self._load_model(checkpoint_path, model_name, config)
        else:
            raise ValueError("model 또는 checkpoint_path 중 하나를 제공해야 합니다")

        self.model.to(self.device)
        self.model.eval()
        logger.info(f"Predictor initialized on {self.device}")

    def _load_model(self, path: str | Path, model_name: str | None, config: ModelConfig | None) -> BaseAgriSafeModel:
        checkpoint = torch.load(path, map_location="cpu", weights_only=False)

        if config is None:
            config = ModelConfig(**checkpoint.get("config", {}))

        if model_name:
            model = ModelRegistry.create(model_name, config)
        else:
            # config에서 모델 이름 추론
            name = config.extra.get("model_type", config.name)
            model = ModelRegistry.create(name, config)

        model.load_state_dict(checkpoint["model_state_dict"])
        return model

    def predict_single(self, data: np.ndarray | torch.Tensor | dict) -> dict[str, Any]:
        """단건 추론."""
        if isinstance(data, dict):
            # dict → tensor 변환
            values = list(data.values())
            tensor = torch.tensor(values, dtype=torch.float32).unsqueeze(0)
        elif isinstance(data, np.ndarray):
            tensor = torch.tensor(data, dtype=torch.float32)
            if tensor.dim() == 1:
                tensor = tensor.unsqueeze(0)
        else:
            tensor = data
            if tensor.dim() == 1:
                tensor = tensor.unsqueeze(0)

        tensor = tensor.to(self.device)
        return self.model.predict(tensor)

    def predict_batch(
        self,
        dataloader: DataLoader | None = None,
        data: np.ndarray | torch.Tensor | None = None,
        batch_size: int = 32,
    ) -> dict[str, Any]:
        """배치 추론."""
        if dataloader is None and data is not None:
            if isinstance(data, np.ndarray):
                data = torch.tensor(data, dtype=torch.float32)
            dataset = torch.utils.data.TensorDataset(data)
            dataloader = DataLoader(dataset, batch_size=batch_size, shuffle=False)

        if dataloader is None:
            raise ValueError("dataloader 또는 data를 제공해야 합니다")

        all_preds = []
        all_probs = []

        with torch.no_grad():
            for batch in dataloader:
                if isinstance(batch, (list, tuple)):
                    inputs = batch[0].to(self.device)
                else:
                    inputs = batch.to(self.device)

                result = self.model.predict(inputs)
                all_preds.extend(result.get("predictions", []))
                all_probs.extend(result.get("probabilities", []))

        return {
            "predictions": all_preds,
            "probabilities": all_probs,
            "total": len(all_preds),
        }

    def get_model_info(self) -> dict[str, Any]:
        """모델 정보를 반환합니다."""
        params = self.model.get_param_count()
        return {
            "name": self.model.config.name,
            "task": self.model.config.task,
            "num_classes": self.model.config.num_classes,
            "device": str(self.device),
            **params,
        }
