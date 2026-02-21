"""클래스 불균형 대응 샘플러."""

from __future__ import annotations

import numpy as np
import torch
from torch.utils.data import Sampler, WeightedRandomSampler


class BalancedSampler:
    """
    클래스 불균형 대응 샘플러 팩토리.

    지원 전략:
    - oversample: 소수 클래스를 오버샘플링
    - undersample: 다수 클래스를 언더샘플링
    - weighted: 클래스 가중치 기반 샘플링
    """

    @staticmethod
    def create(
        labels: np.ndarray | list,
        strategy: str = "weighted",
        num_samples: int | None = None,
    ) -> Sampler:
        if isinstance(labels, list):
            labels = np.array(labels)

        classes, counts = np.unique(labels, return_counts=True)
        num_classes = len(classes)

        if strategy == "weighted":
            # 각 클래스의 빈도에 반비례하는 가중치
            class_weights = 1.0 / counts.astype(np.float64)
            sample_weights = class_weights[labels]
            sample_weights = torch.tensor(sample_weights, dtype=torch.double)

            n_samples = num_samples or len(labels)
            return WeightedRandomSampler(sample_weights, n_samples, replacement=True)

        elif strategy == "oversample":
            max_count = counts.max()
            indices = []
            for cls, count in zip(classes, counts):
                cls_indices = np.where(labels == cls)[0]
                # 소수 클래스를 반복하여 max_count에 맞춤
                repeats = max_count // count
                remainder = max_count % count
                expanded = np.tile(cls_indices, repeats)
                expanded = np.concatenate([expanded, cls_indices[:remainder]])
                indices.append(expanded)

            all_indices = np.concatenate(indices)
            np.random.shuffle(all_indices)
            return _ListSampler(all_indices.tolist())

        elif strategy == "undersample":
            min_count = counts.min()
            indices = []
            for cls in classes:
                cls_indices = np.where(labels == cls)[0]
                chosen = np.random.choice(cls_indices, min_count, replace=False)
                indices.append(chosen)

            all_indices = np.concatenate(indices)
            np.random.shuffle(all_indices)
            return _ListSampler(all_indices.tolist())

        else:
            raise ValueError(f"Unknown sampling strategy: {strategy}")

    @staticmethod
    def compute_class_weights(labels: np.ndarray | list) -> torch.Tensor:
        """Cross-entropy loss에 사용할 클래스 가중치를 계산합니다."""
        if isinstance(labels, list):
            labels = np.array(labels)

        classes, counts = np.unique(labels, return_counts=True)
        total = len(labels)
        weights = total / (len(classes) * counts.astype(np.float64))
        return torch.tensor(weights, dtype=torch.float32)


class _ListSampler(Sampler):
    """인덱스 리스트 기반 샘플러."""

    def __init__(self, indices: list[int]):
        self.indices = indices

    def __iter__(self):
        return iter(self.indices)

    def __len__(self):
        return len(self.indices)
