"""룰베이스 판별 모델 — 임계치 기반 직접 판별."""

from __future__ import annotations

from typing import Any

import torch
import torch.nn as nn

from engine.models.base import BaseAgriSafeModel, ModelConfig, ModelRegistry


@ModelRegistry.register("rule_based")
class RuleBasedClassifier(BaseAgriSafeModel):
    """
    학습 없이 임계치 규칙으로 사고를 판별하는 모델.

    ML 모델과 동일한 인터페이스를 제공하여 파이프라인 호환성을 보장합니다.
    앙상블에서 ML 모델과 함께 사용하거나, 베이스라인 비교에 활용합니다.
    """

    def __init__(self, config: ModelConfig):
        super().__init__(config)

        self.rules: list[dict] = config.extra.get("rules", [])
        self.feature_names: list[str] = config.extra.get("feature_names", [])

        # dummy for nn.Module
        self._dummy = nn.Parameter(torch.zeros(1), requires_grad=False)

    def forward(self, x: torch.Tensor, **kwargs) -> torch.Tensor:
        """각 규칙의 충족 점수를 반환합니다."""
        batch_size = x.shape[0]
        scores = torch.zeros(batch_size, self.config.num_classes)

        for rule in self.rules:
            col_idx = rule.get("feature_index", 0)
            threshold = rule.get("threshold", 0.0)
            operator = rule.get("operator", ">")
            target_class = rule.get("target_class", 1)
            weight = rule.get("weight", 1.0)

            values = x[:, col_idx] if x.dim() == 2 else x[:, -1, col_idx]

            if operator == ">":
                mask = values > threshold
            elif operator == "<":
                mask = values < threshold
            elif operator == ">=":
                mask = values >= threshold
            elif operator == "<=":
                mask = values <= threshold
            else:
                mask = values == threshold

            scores[:, target_class] += mask.float() * weight

        return scores

    def predict(self, x: torch.Tensor, **kwargs) -> dict[str, Any]:
        scores = self.forward(x)
        preds = torch.argmax(scores, dim=-1)
        max_scores = scores.max(dim=-1).values
        confidence = torch.sigmoid(max_scores)

        return {
            "predictions": preds.cpu().tolist(),
            "scores": scores.cpu().tolist(),
            "confidence": confidence.cpu().tolist(),
        }
