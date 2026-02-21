"""UnifiedTrainer — 통합 학습 루프 (AMP, Gradient Accumulation, Checkpoint Resume)."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np
import torch
import torch.nn as nn
from torch.cuda.amp import GradScaler, autocast
from torch.utils.data import DataLoader

from engine.models.base import BaseAgriSafeModel
from engine.training.callbacks import Callback, EarlyStopping, LRSchedulerCallback, MetricLogger, ModelCheckpoint
from engine.training.metrics import MetricCalculator

logger = logging.getLogger(__name__)


@dataclass
class TrainerConfig:
    """학습 설정."""
    epochs: int = 50
    learning_rate: float = 1e-3
    weight_decay: float = 1e-4
    optimizer: str = "adamw"            # adam, adamw, sgd
    scheduler: str = "cosine"           # step, cosine, plateau, none
    scheduler_config: dict = field(default_factory=dict)

    # AMP
    use_amp: bool = True

    # Gradient Accumulation
    gradient_accumulation_steps: int = 1
    max_grad_norm: float = 1.0

    # Early Stopping
    early_stopping_patience: int = 10
    early_stopping_monitor: str = "val_loss"
    early_stopping_mode: str = "min"

    # Checkpoint
    checkpoint_dir: str = "./checkpoints"
    save_best_only: bool = True

    # MLflow
    mlflow_tracking_uri: str | None = None
    mlflow_experiment_name: str | None = None

    # HuggingFace Fine-tuning
    backbone_lr_multiplier: float = 0.1  # backbone에 적용할 학습률 배수

    # Misc
    log_interval: int = 10  # batch 단위 로깅 간격


class UnifiedTrainer:
    """
    통합 학습 루프.

    지원 기능:
    - Mixed Precision Training (AMP)
    - Gradient Accumulation
    - Checkpoint 저장/복원
    - Early Stopping
    - LR Scheduler (Step, Cosine, ReduceOnPlateau)
    - MLflow 메트릭 로깅
    - 실시간 GPU 모니터링
    - 학습률 차등 적용 (backbone freeze/fine-tune)
    """

    def __init__(
        self,
        model: BaseAgriSafeModel,
        train_loader: DataLoader,
        val_loader: DataLoader,
        test_loader: DataLoader | None = None,
        config: TrainerConfig | None = None,
        progress_callback: Callable[[dict], None] | None = None,
    ):
        self.config = config or TrainerConfig()
        self.model = model
        self.train_loader = train_loader
        self.val_loader = val_loader
        self.test_loader = test_loader
        self.progress_callback = progress_callback

        # Device
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device)
        logger.info(f"Training on: {self.device}")

        # Criterion
        self.criterion = model.get_criterion().to(self.device)

        # Optimizer (backbone 학습률 차등)
        self.optimizer = self._build_optimizer()

        # AMP
        self.scaler = GradScaler(enabled=self.config.use_amp and self.device.type == "cuda")

        # Callbacks
        self.callbacks: list[Callback] = self._build_callbacks()

        # State
        self.current_epoch = 0
        self.global_step = 0
        self.best_metric: float | None = None
        self.history: list[dict[str, Any]] = []

    def _build_optimizer(self) -> torch.optim.Optimizer:
        """학습률 차등 적용이 가능한 optimizer를 구성합니다."""
        lr = self.config.learning_rate
        wd = self.config.weight_decay
        backbone_lr = lr * self.config.backbone_lr_multiplier

        # backbone / head 파라미터 분리
        backbone_params = []
        head_params = []
        for name, param in self.model.named_parameters():
            if not param.requires_grad:
                continue
            if "backbone" in name or "encoder" in name or "transformer" in name:
                backbone_params.append(param)
            else:
                head_params.append(param)

        if backbone_params:
            param_groups = [
                {"params": backbone_params, "lr": backbone_lr},
                {"params": head_params, "lr": lr},
            ]
        else:
            param_groups = [{"params": self.model.parameters(), "lr": lr}]

        if self.config.optimizer == "adamw":
            return torch.optim.AdamW(param_groups, weight_decay=wd)
        elif self.config.optimizer == "adam":
            return torch.optim.Adam(param_groups, weight_decay=wd)
        elif self.config.optimizer == "sgd":
            return torch.optim.SGD(param_groups, momentum=0.9, weight_decay=wd)
        else:
            return torch.optim.AdamW(param_groups, weight_decay=wd)

    def _build_callbacks(self) -> list[Callback]:
        callbacks: list[Callback] = []

        # Early Stopping
        callbacks.append(EarlyStopping(
            monitor=self.config.early_stopping_monitor,
            patience=self.config.early_stopping_patience,
            mode=self.config.early_stopping_mode,
        ))

        # Checkpoint
        ckpt = ModelCheckpoint(
            filepath=Path(self.config.checkpoint_dir) / "best.pt",
            monitor=self.config.early_stopping_monitor,
            mode=self.config.early_stopping_mode,
            save_best_only=self.config.save_best_only,
        )
        ckpt.set_model(self.model)
        callbacks.append(ckpt)

        # LR Scheduler
        if self.config.scheduler != "none":
            scheduler_config = {"T_max": self.config.epochs, **self.config.scheduler_config}
            callbacks.append(LRSchedulerCallback(
                self.config.scheduler,
                self.optimizer,
                **scheduler_config,
            ))

        # MLflow Logger
        callbacks.append(MetricLogger(
            mlflow_tracking_uri=self.config.mlflow_tracking_uri,
            experiment_name=self.config.mlflow_experiment_name,
        ))

        return callbacks

    # ═══════════════════════════════════════════════════
    #  메인 학습 루프
    # ═══════════════════════════════════════════════════

    def train(self) -> dict[str, Any]:
        """전체 학습을 수행합니다."""
        logger.info(f"Starting training: {self.config.epochs} epochs")
        logger.info(f"Model params: {self.model.get_param_count()}")

        total_start = time.time()

        for epoch in range(self.current_epoch, self.config.epochs):
            self.current_epoch = epoch
            epoch_start = time.time()

            # Train
            train_metrics = self._train_epoch()

            # Validate
            val_metrics = self._validate_epoch()

            # Merge logs
            logs = {
                "epoch": epoch,
                "train_loss": train_metrics["loss"],
                "val_loss": val_metrics["loss"],
                "val_accuracy": val_metrics.get("accuracy", 0),
                "val_f1": val_metrics.get("f1_macro", 0),
                "lr": self.optimizer.param_groups[0]["lr"],
                "epoch_time": time.time() - epoch_start,
            }
            logs.update({f"val_{k}": v for k, v in val_metrics.items() if k != "loss"})
            self.history.append(logs)

            # GPU monitoring
            gpu_info = self._get_gpu_info()
            if gpu_info:
                logs.update(gpu_info)

            # Progress callback (WebSocket/Celery)
            if self.progress_callback:
                self.progress_callback({
                    "type": "epoch_end",
                    "epoch": epoch,
                    "total_epochs": self.config.epochs,
                    "progress": (epoch + 1) / self.config.epochs * 100,
                    "metrics": logs,
                })

            logger.info(
                f"Epoch {epoch}/{self.config.epochs} — "
                f"train_loss: {logs['train_loss']:.4f}, "
                f"val_loss: {logs['val_loss']:.4f}, "
                f"val_f1: {logs['val_f1']:.4f}"
            )

            # Callbacks
            for cb in self.callbacks:
                cb.on_epoch_end(epoch, logs)
                if cb.should_stop:
                    logger.info(f"Training stopped by {cb.__class__.__name__}")
                    break
            else:
                continue
            break

        total_time = time.time() - total_start

        # Final summary
        final_logs = {
            "total_time_seconds": total_time,
            "best_val_loss": min(h["val_loss"] for h in self.history) if self.history else 0,
            "best_val_f1": max(h.get("val_f1", 0) for h in self.history) if self.history else 0,
            "epochs_trained": len(self.history),
        }

        for cb in self.callbacks:
            cb.on_train_end(final_logs)

        return final_logs

    def _train_epoch(self) -> dict[str, float]:
        """단일 epoch 학습."""
        self.model.train()
        total_loss = 0.0
        num_batches = 0
        self.optimizer.zero_grad()

        for batch_idx, (inputs, targets) in enumerate(self.train_loader):
            inputs = inputs.to(self.device)
            targets = targets.to(self.device)

            with autocast(enabled=self.config.use_amp and self.device.type == "cuda"):
                outputs = self.model(inputs)

                # anomaly 모델은 reconstruction loss
                if self.model.config.task == "anomaly":
                    loss = self.criterion(outputs, inputs)
                else:
                    loss = self.criterion(outputs, targets)

                loss = loss / self.config.gradient_accumulation_steps

            self.scaler.scale(loss).backward()

            if (batch_idx + 1) % self.config.gradient_accumulation_steps == 0:
                self.scaler.unscale_(self.optimizer)
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.config.max_grad_norm)
                self.scaler.step(self.optimizer)
                self.scaler.update()
                self.optimizer.zero_grad()
                self.global_step += 1

            total_loss += loss.item() * self.config.gradient_accumulation_steps
            num_batches += 1

        avg_loss = total_loss / max(num_batches, 1)
        return {"loss": avg_loss}

    @torch.no_grad()
    def _validate_epoch(self) -> dict[str, Any]:
        """단일 epoch 검증."""
        self.model.eval()
        total_loss = 0.0
        all_preds = []
        all_targets = []
        all_probs = []
        num_batches = 0

        for inputs, targets in self.val_loader:
            inputs = inputs.to(self.device)
            targets = targets.to(self.device)

            with autocast(enabled=self.config.use_amp and self.device.type == "cuda"):
                outputs = self.model(inputs)

                if self.model.config.task == "anomaly":
                    loss = self.criterion(outputs, inputs)
                    # anomaly: reconstruction error를 score로
                    errors = ((inputs - outputs) ** 2).mean(dim=tuple(range(1, inputs.dim())))
                    preds = (errors > getattr(self.model, "anomaly_threshold", 0.5)).long()
                    all_preds.append(preds.cpu().numpy())
                else:
                    loss = self.criterion(outputs, targets)
                    probs = torch.softmax(outputs, dim=-1)
                    preds = torch.argmax(probs, dim=-1)
                    all_preds.append(preds.cpu().numpy())
                    all_probs.append(probs.cpu().numpy())

            total_loss += loss.item()
            num_batches += 1
            all_targets.append(targets.cpu().numpy())

        avg_loss = total_loss / max(num_batches, 1)
        y_true = np.concatenate(all_targets) if all_targets else np.array([])
        y_pred = np.concatenate(all_preds) if all_preds else np.array([])
        y_prob = np.concatenate(all_probs) if all_probs else None

        metrics: dict[str, Any] = {"loss": avg_loss}
        if len(y_true) > 0 and len(y_pred) > 0:
            calc = MetricCalculator(self.model.config.num_classes)
            computed = calc.compute_all(y_true, y_pred, y_prob)
            metrics.update(computed)

        return metrics

    # ═══════════════════════════════════════════════════
    #  테스트 평가
    # ═══════════════════════════════════════════════════

    def evaluate(self, loader: DataLoader | None = None) -> dict[str, Any]:
        """테스트 데이터에서 최종 평가를 수행합니다."""
        loader = loader or self.test_loader
        if loader is None:
            return {}

        self.model.eval()
        all_preds, all_targets, all_probs = [], [], []

        with torch.no_grad():
            for inputs, targets in loader:
                inputs = inputs.to(self.device)
                outputs = self.model(inputs)

                if self.model.config.task != "anomaly":
                    probs = torch.softmax(outputs, dim=-1)
                    preds = torch.argmax(probs, dim=-1)
                    all_probs.append(probs.cpu().numpy())
                else:
                    errors = ((inputs - outputs) ** 2).mean(dim=tuple(range(1, inputs.dim())))
                    preds = (errors > getattr(self.model, "anomaly_threshold", 0.5)).long()

                all_preds.append(preds.cpu().numpy())
                all_targets.append(targets.cpu().numpy())

        y_true = np.concatenate(all_targets)
        y_pred = np.concatenate(all_preds)
        y_prob = np.concatenate(all_probs) if all_probs else None

        calc = MetricCalculator(self.model.config.num_classes)
        metrics = calc.compute_all(y_true, y_pred, y_prob)

        # 차트 생성
        plots = calc.generate_plots(y_true, y_pred, y_prob)
        metrics["plots"] = {k: len(v) for k, v in plots.items()}  # metadata only
        metrics["_plot_data"] = plots  # binary data

        return metrics

    # ═══════════════════════════════════════════════════
    #  Checkpoint 복원
    # ═══════════════════════════════════════════════════

    def resume_from_checkpoint(self, checkpoint_path: str | Path) -> None:
        """체크포인트에서 학습을 재개합니다."""
        checkpoint = torch.load(checkpoint_path, map_location=self.device, weights_only=False)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        if "optimizer_state_dict" in checkpoint:
            self.optimizer.load_state_dict(checkpoint["optimizer_state_dict"])
        self.current_epoch = checkpoint.get("epoch", 0) + 1
        self.global_step = checkpoint.get("global_step", 0)
        logger.info(f"Resumed from epoch {self.current_epoch}")

    # ═══════════════════════════════════════════════════
    #  GPU 모니터링
    # ═══════════════════════════════════════════════════

    @staticmethod
    def _get_gpu_info() -> dict[str, float]:
        """GPU 사용률 정보를 수집합니다."""
        if not torch.cuda.is_available():
            return {}
        try:
            import GPUtil
            gpus = GPUtil.getGPUs()
            if gpus:
                gpu = gpus[0]
                return {
                    "gpu_utilization": gpu.load * 100,
                    "gpu_memory_used_mb": gpu.memoryUsed,
                    "gpu_memory_total_mb": gpu.memoryTotal,
                    "gpu_temperature": gpu.temperature,
                }
        except ImportError:
            # fallback: torch 내장
            mem_used = torch.cuda.memory_allocated() / 1024 / 1024
            mem_total = torch.cuda.get_device_properties(0).total_mem / 1024 / 1024
            return {
                "gpu_memory_used_mb": round(mem_used, 1),
                "gpu_memory_total_mb": round(mem_total, 1),
            }
        return {}
