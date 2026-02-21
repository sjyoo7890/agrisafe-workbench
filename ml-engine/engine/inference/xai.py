"""XAI (Explainable AI) — SHAP, LIME, Feature Importance."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import torch

from engine.models.base import BaseAgriSafeModel

logger = logging.getLogger(__name__)


class XAIExplainer:
    """
    모델 예측에 대한 설명을 생성합니다.

    지원 방법:
    - SHAP (SHapley Additive exPlanations)
    - LIME (Local Interpretable Model-agnostic Explanations)
    - Feature Importance (gradient 기반)
    - Attention Visualization (Transformer 모델)
    """

    def __init__(self, model: BaseAgriSafeModel, feature_names: list[str] | None = None):
        self.model = model
        self.feature_names = feature_names
        self.device = next(model.parameters()).device

    def explain(
        self,
        data: np.ndarray | torch.Tensor,
        method: str = "gradient",
        **kwargs,
    ) -> dict[str, Any]:
        """지정된 방법으로 예측을 설명합니다."""
        if method == "shap":
            return self._explain_shap(data, **kwargs)
        elif method == "lime":
            return self._explain_lime(data, **kwargs)
        elif method == "gradient":
            return self._explain_gradient(data, **kwargs)
        elif method == "attention":
            return self._explain_attention(data, **kwargs)
        else:
            raise ValueError(f"Unknown XAI method: {method}")

    def _explain_gradient(self, data: np.ndarray | torch.Tensor, target_class: int | None = None, **kwargs) -> dict[str, Any]:
        """Gradient 기반 feature importance."""
        if isinstance(data, np.ndarray):
            data = torch.tensor(data, dtype=torch.float32)
        if data.dim() == 1:
            data = data.unsqueeze(0)

        data = data.to(self.device).requires_grad_(True)
        self.model.eval()

        output = self.model(data)
        if target_class is None:
            target_class = output.argmax(dim=-1).item()

        # target class에 대한 gradient
        score = output[0, target_class]
        score.backward()

        gradients = data.grad.detach().cpu().numpy()[0]

        # importance = |gradient| × |input|
        input_vals = data.detach().cpu().numpy()[0]
        importance = np.abs(gradients) * np.abs(input_vals)

        # 정규화
        total = importance.sum()
        if total > 0:
            importance = importance / total

        # 최종 shape에 맞춰 feature name 매핑
        if importance.ndim == 1 and self.feature_names and len(self.feature_names) == len(importance):
            feature_importance = dict(zip(self.feature_names, importance.tolist()))
        else:
            feature_importance = {f"feature_{i}": float(v) for i, v in enumerate(importance.flatten()[:20])}

        return {
            "method": "gradient",
            "target_class": target_class,
            "feature_importance": feature_importance,
            "raw_gradients": gradients.tolist() if gradients.ndim <= 2 else None,
        }

    def _explain_shap(self, data: np.ndarray | torch.Tensor, num_samples: int = 100, **kwargs) -> dict[str, Any]:
        """SHAP 기반 설명."""
        try:
            import shap

            if isinstance(data, torch.Tensor):
                data = data.detach().cpu().numpy()

            def predict_fn(x):
                t = torch.tensor(x, dtype=torch.float32).to(self.device)
                self.model.eval()
                with torch.no_grad():
                    out = self.model(t)
                    return torch.softmax(out, dim=-1).cpu().numpy()

            if data.ndim <= 2:
                # Tabular / 1D
                background = data[:min(50, len(data))]
                explainer = shap.KernelExplainer(predict_fn, background)
                shap_values = explainer.shap_values(data[:min(10, len(data))], nsamples=num_samples)

                if isinstance(shap_values, list):
                    shap_values = shap_values[0]

                if self.feature_names and data.ndim == 2 and len(self.feature_names) == data.shape[1]:
                    importance = np.abs(shap_values).mean(axis=0)
                    feature_importance = dict(zip(self.feature_names, importance.tolist()))
                else:
                    importance = np.abs(shap_values).mean(axis=0)
                    feature_importance = {f"feature_{i}": float(v) for i, v in enumerate(importance.flatten()[:20])}

                return {
                    "method": "shap",
                    "feature_importance": feature_importance,
                    "shap_values": shap_values.tolist() if shap_values.ndim <= 2 else None,
                }

        except ImportError:
            logger.warning("shap not installed, falling back to gradient method")
            return self._explain_gradient(data, **kwargs)
        except Exception as e:
            logger.warning(f"SHAP failed: {e}, falling back to gradient method")
            return self._explain_gradient(data, **kwargs)

        return self._explain_gradient(data, **kwargs)

    def _explain_lime(self, data: np.ndarray | torch.Tensor, num_samples: int = 500, **kwargs) -> dict[str, Any]:
        """LIME 기반 설명."""
        try:
            import lime.lime_tabular

            if isinstance(data, torch.Tensor):
                data = data.detach().cpu().numpy()

            if data.ndim == 1:
                data = data.reshape(1, -1)

            def predict_fn(x):
                t = torch.tensor(x, dtype=torch.float32).to(self.device)
                self.model.eval()
                with torch.no_grad():
                    out = self.model(t)
                    return torch.softmax(out, dim=-1).cpu().numpy()

            feature_names = self.feature_names or [f"feature_{i}" for i in range(data.shape[1])]

            explainer = lime.lime_tabular.LimeTabularExplainer(
                data,
                feature_names=feature_names,
                class_names=[str(i) for i in range(self.model.config.num_classes)],
                mode="classification",
            )

            explanation = explainer.explain_instance(data[0], predict_fn, num_features=min(10, data.shape[1]))

            feature_importance = dict(explanation.as_list())
            return {
                "method": "lime",
                "feature_importance": feature_importance,
                "prediction_local": explanation.local_pred.tolist() if hasattr(explanation, "local_pred") else None,
            }

        except ImportError:
            logger.warning("lime not installed, falling back to gradient method")
            return self._explain_gradient(data, **kwargs)

    def _explain_attention(self, data: np.ndarray | torch.Tensor, **kwargs) -> dict[str, Any]:
        """Transformer attention weights를 추출합니다."""
        if isinstance(data, np.ndarray):
            data = torch.tensor(data, dtype=torch.float32)
        if data.dim() == 1:
            data = data.unsqueeze(0)

        data = data.to(self.device)
        self.model.eval()

        # attention weights 추출 시도
        attention_weights = None
        if hasattr(self.model, "transformer_encoder"):
            # hook으로 attention 가져오기
            attentions = []

            def hook_fn(module, input, output):
                if hasattr(module, "self_attn"):
                    # MultiheadAttention의 attention weights
                    attentions.append(output)

            hooks = []
            for layer in self.model.transformer_encoder.layers:
                h = layer.register_forward_hook(hook_fn)
                hooks.append(h)

            with torch.no_grad():
                self.model(data)

            for h in hooks:
                h.remove()

            if attentions:
                attention_weights = [a[0].cpu().numpy().tolist() if isinstance(a, tuple) else None for a in attentions]

        return {
            "method": "attention",
            "attention_weights": attention_weights,
            "num_layers": len(attention_weights) if attention_weights else 0,
        }
