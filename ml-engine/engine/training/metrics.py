"""학습 메트릭 계산 — Accuracy, F1, mAP, Confusion Matrix, ROC/PR Curve."""

from __future__ import annotations

import io
import logging
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class MetricCalculator:
    """분류/탐지 메트릭을 계산합니다."""

    def __init__(self, num_classes: int, class_names: list[str] | None = None):
        self.num_classes = num_classes
        self.class_names = class_names or [str(i) for i in range(num_classes)]

    def compute_all(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        y_prob: np.ndarray | None = None,
    ) -> dict[str, Any]:
        """모든 메트릭을 계산합니다."""
        results: dict[str, Any] = {}

        results["accuracy"] = self._accuracy(y_true, y_pred)
        results["f1_macro"] = self._f1_score(y_true, y_pred, average="macro")
        results["f1_weighted"] = self._f1_score(y_true, y_pred, average="weighted")
        results["precision_macro"] = self._precision(y_true, y_pred, average="macro")
        results["recall_macro"] = self._recall(y_true, y_pred, average="macro")
        results["confusion_matrix"] = self._confusion_matrix(y_true, y_pred)

        # per-class metrics
        per_class = {}
        for i, name in enumerate(self.class_names):
            binary_true = (y_true == i).astype(int)
            binary_pred = (y_pred == i).astype(int)
            tp = ((binary_true == 1) & (binary_pred == 1)).sum()
            fp = ((binary_true == 0) & (binary_pred == 1)).sum()
            fn = ((binary_true == 1) & (binary_pred == 0)).sum()
            precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
            per_class[name] = {
                "precision": round(float(precision), 4),
                "recall": round(float(recall), 4),
                "f1": round(float(f1), 4),
                "support": int(binary_true.sum()),
            }
        results["per_class"] = per_class

        # ROC/PR data (if probabilities available)
        if y_prob is not None and self.num_classes == 2:
            results["roc_curve"] = self._roc_curve(y_true, y_prob[:, 1] if y_prob.ndim > 1 else y_prob)
            results["pr_curve"] = self._pr_curve(y_true, y_prob[:, 1] if y_prob.ndim > 1 else y_prob)
            results["auc_roc"] = results["roc_curve"].get("auc", 0.0)

        return results

    def _accuracy(self, y_true: np.ndarray, y_pred: np.ndarray) -> float:
        return round(float((y_true == y_pred).mean()), 4)

    def _f1_score(self, y_true: np.ndarray, y_pred: np.ndarray, average: str = "macro") -> float:
        f1s = []
        weights = []
        for i in range(self.num_classes):
            tp = ((y_true == i) & (y_pred == i)).sum()
            fp = ((y_true != i) & (y_pred == i)).sum()
            fn = ((y_true == i) & (y_pred != i)).sum()
            precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
            f1s.append(f1)
            weights.append((y_true == i).sum())

        if average == "macro":
            return round(float(np.mean(f1s)), 4)
        elif average == "weighted":
            total = sum(weights)
            if total == 0:
                return 0.0
            return round(float(sum(f * w for f, w in zip(f1s, weights)) / total), 4)
        return round(float(np.mean(f1s)), 4)

    def _precision(self, y_true: np.ndarray, y_pred: np.ndarray, average: str = "macro") -> float:
        precisions = []
        for i in range(self.num_classes):
            tp = ((y_true == i) & (y_pred == i)).sum()
            fp = ((y_true != i) & (y_pred == i)).sum()
            precisions.append(tp / (tp + fp) if (tp + fp) > 0 else 0.0)
        return round(float(np.mean(precisions)), 4)

    def _recall(self, y_true: np.ndarray, y_pred: np.ndarray, average: str = "macro") -> float:
        recalls = []
        for i in range(self.num_classes):
            tp = ((y_true == i) & (y_pred == i)).sum()
            fn = ((y_true == i) & (y_pred != i)).sum()
            recalls.append(tp / (tp + fn) if (tp + fn) > 0 else 0.0)
        return round(float(np.mean(recalls)), 4)

    def _confusion_matrix(self, y_true: np.ndarray, y_pred: np.ndarray) -> list[list[int]]:
        cm = np.zeros((self.num_classes, self.num_classes), dtype=int)
        for t, p in zip(y_true, y_pred):
            if 0 <= t < self.num_classes and 0 <= p < self.num_classes:
                cm[t][p] += 1
        return cm.tolist()

    def _roc_curve(self, y_true: np.ndarray, y_score: np.ndarray) -> dict[str, Any]:
        """ROC curve 데이터를 계산합니다."""
        # Sort by score descending
        desc_idx = np.argsort(-y_score)
        y_true_sorted = y_true[desc_idx]

        tps = np.cumsum(y_true_sorted)
        fps = np.cumsum(1 - y_true_sorted)

        total_pos = y_true.sum()
        total_neg = len(y_true) - total_pos

        tpr = (tps / total_pos).tolist() if total_pos > 0 else [0.0]
        fpr = (fps / total_neg).tolist() if total_neg > 0 else [0.0]

        # AUC (trapezoidal)
        auc = float(np.trapz(tpr, fpr)) if len(tpr) > 1 else 0.0

        # Downsample for storage
        step = max(1, len(tpr) // 200)
        return {
            "fpr": fpr[::step],
            "tpr": tpr[::step],
            "auc": round(auc, 4),
        }

    def _pr_curve(self, y_true: np.ndarray, y_score: np.ndarray) -> dict[str, Any]:
        """PR curve 데이터를 계산합니다."""
        desc_idx = np.argsort(-y_score)
        y_true_sorted = y_true[desc_idx]

        tps = np.cumsum(y_true_sorted)
        total = np.arange(1, len(y_true_sorted) + 1)
        total_pos = y_true.sum()

        precision = (tps / total).tolist()
        recall = (tps / total_pos).tolist() if total_pos > 0 else [0.0]

        auc = float(np.trapz(precision, recall)) if len(precision) > 1 else 0.0

        step = max(1, len(precision) // 200)
        return {
            "precision": precision[::step],
            "recall": recall[::step],
            "auc": round(auc, 4),
        }

    def generate_plots(
        self, y_true: np.ndarray, y_pred: np.ndarray, y_prob: np.ndarray | None = None
    ) -> dict[str, bytes]:
        """Confusion Matrix, ROC/PR Curve 이미지를 생성합니다."""
        plots: dict[str, bytes] = {}

        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            import seaborn as sns

            # Confusion Matrix
            cm = np.array(self._confusion_matrix(y_true, y_pred))
            fig, ax = plt.subplots(figsize=(8, 6))
            sns.heatmap(cm, annot=True, fmt="d", cmap="Blues",
                        xticklabels=self.class_names, yticklabels=self.class_names, ax=ax)
            ax.set_xlabel("Predicted")
            ax.set_ylabel("Actual")
            ax.set_title("Confusion Matrix")
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
            plt.close(fig)
            plots["confusion_matrix.png"] = buf.getvalue()

            # ROC Curve (binary)
            if y_prob is not None and self.num_classes == 2:
                roc = self._roc_curve(y_true, y_prob[:, 1] if y_prob.ndim > 1 else y_prob)
                fig, ax = plt.subplots(figsize=(6, 6))
                ax.plot(roc["fpr"], roc["tpr"], label=f"AUC = {roc['auc']:.4f}")
                ax.plot([0, 1], [0, 1], "k--", alpha=0.5)
                ax.set_xlabel("False Positive Rate")
                ax.set_ylabel("True Positive Rate")
                ax.set_title("ROC Curve")
                ax.legend()
                buf = io.BytesIO()
                fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
                plt.close(fig)
                plots["roc_curve.png"] = buf.getvalue()

        except ImportError:
            logger.warning("matplotlib/seaborn not available, skipping plot generation")

        return plots
