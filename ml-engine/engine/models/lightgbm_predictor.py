"""LightGBM 기반 표형 데이터 예측 모델 — 온열질환 예측."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import torch
import torch.nn as nn

from engine.models.base import BaseAgriSafeModel, ModelConfig, ModelRegistry

logger = logging.getLogger(__name__)


@ModelRegistry.register("lightgbm_predictor")
class LightGBMPredictor(BaseAgriSafeModel):
    """
    LightGBM 기반 표형 데이터 분류/회귀 모델.

    사용 사고 유형: 온열질환 (WBGT, 심박, 체온 등 다변량 표형 특성)
    nn.Module을 상속하되, 실제 학습/추론은 LightGBM으로 수행.
    PyTorch 인터페이스와의 호환을 위한 래퍼입니다.
    """

    def __init__(self, config: ModelConfig):
        super().__init__(config)

        self.lgb_model = None
        self.feature_names: list[str] = config.extra.get("feature_names", [])
        self.lgb_params = {
            "objective": "multiclass" if config.num_classes > 2 else "binary",
            "num_class": config.num_classes if config.num_classes > 2 else 1,
            "metric": "multi_logloss" if config.num_classes > 2 else "binary_logloss",
            "learning_rate": config.extra.get("learning_rate", 0.05),
            "num_leaves": config.extra.get("num_leaves", 31),
            "max_depth": config.extra.get("max_depth", -1),
            "min_child_samples": config.extra.get("min_child_samples", 20),
            "subsample": config.extra.get("subsample", 0.8),
            "colsample_bytree": config.extra.get("colsample_bytree", 0.8),
            "reg_alpha": config.extra.get("reg_alpha", 0.1),
            "reg_lambda": config.extra.get("reg_lambda", 0.1),
            "n_estimators": config.extra.get("n_estimators", 500),
            "verbose": -1,
        }

        # dummy parameter for nn.Module compatibility
        self._dummy = nn.Parameter(torch.zeros(1), requires_grad=False)

    def train_lgb(self, X_train: np.ndarray, y_train: np.ndarray,
                  X_val: np.ndarray | None = None, y_val: np.ndarray | None = None) -> dict[str, Any]:
        """LightGBM 학습을 수행합니다."""
        import lightgbm as lgb

        train_data = lgb.Dataset(X_train, label=y_train, feature_name=self.feature_names or "auto")
        callbacks = [lgb.log_evaluation(50), lgb.early_stopping(50)]

        valid_sets = [train_data]
        valid_names = ["train"]
        if X_val is not None and y_val is not None:
            val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)
            valid_sets.append(val_data)
            valid_names.append("val")

        self.lgb_model = lgb.train(
            self.lgb_params,
            train_data,
            valid_sets=valid_sets,
            valid_names=valid_names,
            callbacks=callbacks,
        )

        importance = self.lgb_model.feature_importance(importance_type="gain")
        feature_names = self.lgb_model.feature_name()

        return {
            "best_iteration": self.lgb_model.best_iteration,
            "feature_importance": dict(zip(feature_names, importance.tolist())),
        }

    def forward(self, x: torch.Tensor, **kwargs) -> torch.Tensor:
        """PyTorch 호환 forward — LightGBM 예측을 텐서로 반환."""
        if self.lgb_model is None:
            return torch.zeros(x.shape[0], self.config.num_classes)

        x_np = x.detach().cpu().numpy()
        preds = self.lgb_model.predict(x_np)

        if self.config.num_classes == 2 and preds.ndim == 1:
            preds = np.stack([1 - preds, preds], axis=1)

        return torch.tensor(preds, dtype=torch.float32)

    def predict(self, x: torch.Tensor, **kwargs) -> dict[str, Any]:
        probs = self.forward(x)
        preds = torch.argmax(probs, dim=-1)
        return {
            "predictions": preds.cpu().tolist(),
            "probabilities": probs.cpu().tolist(),
        }

    def save_checkpoint(self, path, extra=None):
        import pickle
        data = {
            "lgb_model": self.lgb_model,
            "config": self.config.__dict__,
            "lgb_params": self.lgb_params,
            "feature_names": self.feature_names,
        }
        if extra:
            data.update(extra)
        with open(path, "wb") as f:
            pickle.dump(data, f)

    @classmethod
    def load_checkpoint(cls, path, config=None):
        import pickle
        with open(path, "rb") as f:
            data = pickle.load(f)
        if config is None:
            config = ModelConfig(**data["config"])
        model = cls(config)
        model.lgb_model = data["lgb_model"]
        model.feature_names = data.get("feature_names", [])
        return model
