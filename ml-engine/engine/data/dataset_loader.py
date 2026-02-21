"""데이터셋 로더 — MinIO → PyTorch DataLoader 변환."""

from __future__ import annotations

import csv
import io
import json
import logging
import zipfile
from pathlib import Path
from typing import Any, Callable

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

logger = logging.getLogger(__name__)


class AgriSafeDataset(Dataset):
    """
    범용 AgriSafe 데이터셋.

    지원 형태:
    - tabular: (features, label) 튜플
    - timeseries: (sequence, label) 튜플
    - image: (image_tensor, label) 튜플
    """

    def __init__(
        self,
        data: np.ndarray | list,
        labels: np.ndarray | list | None = None,
        transform: Callable | None = None,
        data_type: str = "tabular",  # tabular, timeseries, image
    ):
        self.data = data
        self.labels = labels
        self.transform = transform
        self.data_type = data_type

    def __len__(self) -> int:
        return len(self.data)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor | int]:
        x = self.data[idx]

        if isinstance(x, np.ndarray):
            x = torch.tensor(x, dtype=torch.float32)
        elif not isinstance(x, torch.Tensor):
            x = torch.tensor(x, dtype=torch.float32)

        if self.transform:
            x = self.transform(x)

        if self.labels is not None:
            y = self.labels[idx]
            if isinstance(y, (np.integer, int)):
                y = torch.tensor(y, dtype=torch.long)
            elif isinstance(y, (np.floating, float)):
                y = torch.tensor(y, dtype=torch.float32)
            elif not isinstance(y, torch.Tensor):
                y = torch.tensor(y, dtype=torch.long)
            return x, y

        return x, torch.tensor(0, dtype=torch.long)


def load_dataset_from_minio(
    storage_path: str,
    file_type: str,
    minio_endpoint: str,
    minio_access_key: str,
    minio_secret_key: str,
    minio_bucket: str,
    minio_secure: bool = False,
    split_indices: dict[str, list[int]] | None = None,
    label_column: str | None = None,
    seq_length: int | None = None,
    transform: Callable | None = None,
) -> dict[str, AgriSafeDataset | DataLoader]:
    """
    MinIO에서 데이터를 다운로드하고 DataLoader를 생성합니다.

    Returns:
        {
            "train_dataset": AgriSafeDataset,
            "val_dataset": AgriSafeDataset,
            "test_dataset": AgriSafeDataset,
            "metadata": dict,
        }
    """
    from minio import Minio

    client = Minio(minio_endpoint, access_key=minio_access_key, secret_key=minio_secret_key, secure=minio_secure)
    response = client.get_object(minio_bucket, storage_path)
    file_data = response.read()
    response.close()
    response.release_conn()

    if file_type in ("csv", "json", "parquet"):
        return _load_tabular(file_data, file_type, split_indices, label_column, seq_length, transform)
    elif file_type == "image":
        return _load_images(file_data, split_indices, transform)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")


def _load_tabular(
    file_data: bytes,
    file_type: str,
    split_indices: dict | None,
    label_column: str | None,
    seq_length: int | None,
    transform: Callable | None,
) -> dict:
    # Parse data
    if file_type == "csv":
        text = file_data.decode("utf-8", errors="replace")
        reader = csv.reader(text.strip().split("\n"))
        rows = list(reader)
        headers = rows[0]
        data_rows = rows[1:]

        if label_column and label_column in headers:
            label_idx = headers.index(label_column)
            feature_indices = [i for i in range(len(headers)) if i != label_idx]

            features = []
            labels = []
            for row in data_rows:
                feat = []
                for fi in feature_indices:
                    try:
                        feat.append(float(row[fi]))
                    except (ValueError, IndexError):
                        feat.append(0.0)
                features.append(feat)
                try:
                    labels.append(int(row[label_idx]))
                except (ValueError, IndexError):
                    labels.append(0)

            features = np.array(features, dtype=np.float32)
            labels = np.array(labels, dtype=np.int64)
        else:
            features = []
            for row in data_rows:
                feat = []
                for v in row:
                    try:
                        feat.append(float(v))
                    except ValueError:
                        feat.append(0.0)
                features.append(feat)
            features = np.array(features, dtype=np.float32)
            labels = np.zeros(len(features), dtype=np.int64)

    elif file_type == "json":
        text = file_data.decode("utf-8").strip()
        if text.startswith("["):
            records = json.loads(text)
        else:
            records = [json.loads(line) for line in text.split("\n") if line.strip()]

        if not records:
            features = np.zeros((0, 1), dtype=np.float32)
            labels = np.zeros(0, dtype=np.int64)
        else:
            all_keys = list(records[0].keys())
            if label_column and label_column in all_keys:
                feat_keys = [k for k in all_keys if k != label_column]
                features = np.array([[float(r.get(k, 0)) for k in feat_keys] for r in records], dtype=np.float32)
                labels = np.array([int(r.get(label_column, 0)) for r in records], dtype=np.int64)
            else:
                features = np.array([[float(r.get(k, 0)) for k in all_keys] for r in records], dtype=np.float32)
                labels = np.zeros(len(records), dtype=np.int64)

    elif file_type == "parquet":
        import pyarrow.parquet as pq
        table = pq.read_table(io.BytesIO(file_data))
        df = table.to_pandas()
        if label_column and label_column in df.columns:
            labels = df[label_column].values.astype(np.int64)
            features = df.drop(columns=[label_column]).values.astype(np.float32)
        else:
            features = df.values.astype(np.float32)
            labels = np.zeros(len(df), dtype=np.int64)
    else:
        raise ValueError(f"Unsupported tabular format: {file_type}")

    # 시계열 윈도잉
    data_type = "tabular"
    if seq_length and seq_length > 1 and len(features) >= seq_length:
        windows = []
        window_labels = []
        for i in range(len(features) - seq_length + 1):
            windows.append(features[i:i + seq_length])
            window_labels.append(labels[i + seq_length - 1])
        features = np.array(windows, dtype=np.float32)
        labels = np.array(window_labels, dtype=np.int64)
        data_type = "timeseries"

    # 분할
    if split_indices:
        train_idx = split_indices.get("train", [])
        val_idx = split_indices.get("val", [])
        test_idx = split_indices.get("test", [])

        max_idx = len(features) - 1
        train_idx = [i for i in train_idx if i <= max_idx]
        val_idx = [i for i in val_idx if i <= max_idx]
        test_idx = [i for i in test_idx if i <= max_idx]
    else:
        n = len(features)
        n_train = int(n * 0.8)
        n_val = int(n * 0.1)
        indices = np.random.permutation(n)
        train_idx = indices[:n_train].tolist()
        val_idx = indices[n_train:n_train + n_val].tolist()
        test_idx = indices[n_train + n_val:].tolist()

    return {
        "train_dataset": AgriSafeDataset(features[train_idx], labels[train_idx], transform, data_type),
        "val_dataset": AgriSafeDataset(features[val_idx], labels[val_idx], transform, data_type),
        "test_dataset": AgriSafeDataset(features[test_idx], labels[test_idx], transform, data_type),
        "metadata": {
            "total_samples": len(features),
            "feature_dim": features.shape[-1] if features.ndim <= 2 else features.shape[-1],
            "num_classes": int(labels.max()) + 1 if len(labels) > 0 else 0,
            "data_type": data_type,
        },
    }


def _load_images(
    file_data: bytes,
    split_indices: dict | None,
    transform: Callable | None,
) -> dict:
    """zip 아카이브에서 이미지 데이터셋을 로드합니다."""
    from PIL import Image
    import torchvision.transforms as T

    default_transform = transform or T.Compose([
        T.Resize((224, 224)),
        T.ToTensor(),
        T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])

    image_exts = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
    images, labels_list, class_names = [], [], []
    class_to_idx: dict[str, int] = {}

    with zipfile.ZipFile(io.BytesIO(file_data)) as zf:
        for name in sorted(zf.namelist()):
            if not any(name.lower().endswith(e) for e in image_exts):
                continue
            parts = name.replace("\\", "/").split("/")
            cls = parts[-2] if len(parts) >= 2 else "unknown"

            if cls not in class_to_idx:
                class_to_idx[cls] = len(class_to_idx)
                class_names.append(cls)

            img_bytes = zf.read(name)
            img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            img_tensor = default_transform(img)
            images.append(img_tensor)
            labels_list.append(class_to_idx[cls])

    all_data = torch.stack(images) if images else torch.zeros(0, 3, 224, 224)
    all_labels = np.array(labels_list, dtype=np.int64)

    n = len(all_data)
    if split_indices:
        train_idx = [i for i in split_indices.get("train", []) if i < n]
        val_idx = [i for i in split_indices.get("val", []) if i < n]
        test_idx = [i for i in split_indices.get("test", []) if i < n]
    else:
        perm = np.random.permutation(n)
        n_train = int(n * 0.8)
        n_val = int(n * 0.1)
        train_idx = perm[:n_train].tolist()
        val_idx = perm[n_train:n_train + n_val].tolist()
        test_idx = perm[n_train + n_val:].tolist()

    return {
        "train_dataset": AgriSafeDataset(all_data[train_idx], all_labels[train_idx], None, "image"),
        "val_dataset": AgriSafeDataset(all_data[val_idx], all_labels[val_idx], None, "image"),
        "test_dataset": AgriSafeDataset(all_data[test_idx], all_labels[test_idx], None, "image"),
        "metadata": {
            "total_samples": n,
            "num_classes": len(class_names),
            "class_names": class_names,
            "data_type": "image",
        },
    }
