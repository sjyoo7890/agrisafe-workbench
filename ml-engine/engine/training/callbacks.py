"""학습 콜백 — EarlyStopping, Checkpoint, LR Scheduler, MetricLogger."""

from __future__ import annotations

import abc
import logging
from pathlib import Path
from typing import Any

import torch

logger = logging.getLogger(__name__)


class Callback(abc.ABC):
    """콜백 베이스 클래스."""
    def on_epoch_end(self, epoch: int, logs: dict[str, Any]) -> None: ...
    def on_train_end(self, logs: dict[str, Any]) -> None: ...
    @property
    def should_stop(self) -> bool:
        return False


class EarlyStopping(Callback):
    """
    검증 메트릭이 patience 동안 개선되지 않으면 학습을 중단합니다.

    Args:
        monitor: 모니터링할 메트릭 키 (e.g. "val_loss", "val_f1")
        patience: 개선 없이 허용할 epoch 수
        mode: "min" (loss) 또는 "max" (accuracy, f1)
        min_delta: 개선으로 간주할 최소 변화량
    """

    def __init__(self, monitor: str = "val_loss", patience: int = 10, mode: str = "min", min_delta: float = 0.0):
        self.monitor = monitor
        self.patience = patience
        self.mode = mode
        self.min_delta = min_delta
        self.best_value: float | None = None
        self.counter = 0
        self._should_stop = False

    @property
    def should_stop(self) -> bool:
        return self._should_stop

    def on_epoch_end(self, epoch: int, logs: dict[str, Any]) -> None:
        current = logs.get(self.monitor)
        if current is None:
            return

        if self.best_value is None:
            self.best_value = current
            return

        if self.mode == "min":
            improved = current < self.best_value - self.min_delta
        else:
            improved = current > self.best_value + self.min_delta

        if improved:
            self.best_value = current
            self.counter = 0
        else:
            self.counter += 1
            if self.counter >= self.patience:
                logger.info(f"EarlyStopping: {self.monitor} not improved for {self.patience} epochs")
                self._should_stop = True


class ModelCheckpoint(Callback):
    """
    최적의 모델을 저장합니다.

    Args:
        filepath: 체크포인트 저장 경로
        monitor: 모니터링할 메트릭
        mode: "min" 또는 "max"
        save_best_only: True면 최적 모델만 저장
    """

    def __init__(
        self,
        filepath: str | Path,
        monitor: str = "val_loss",
        mode: str = "min",
        save_best_only: bool = True,
    ):
        self.filepath = Path(filepath)
        self.monitor = monitor
        self.mode = mode
        self.save_best_only = save_best_only
        self.best_value: float | None = None
        self.best_path: Path | None = None
        self._model = None

    def set_model(self, model: torch.nn.Module) -> None:
        self._model = model

    def on_epoch_end(self, epoch: int, logs: dict[str, Any]) -> None:
        if self._model is None:
            return

        current = logs.get(self.monitor)
        if current is None:
            return

        save = False
        if self.best_value is None:
            save = True
        elif self.mode == "min" and current < self.best_value:
            save = True
        elif self.mode == "max" and current > self.best_value:
            save = True

        if save or not self.save_best_only:
            self.best_value = current
            self.filepath.parent.mkdir(parents=True, exist_ok=True)
            path = self.filepath.parent / f"checkpoint_epoch{epoch}_{self.monitor}_{current:.4f}.pt"
            torch.save({
                "epoch": epoch,
                "model_state_dict": self._model.state_dict(),
                "metrics": logs,
            }, path)
            self.best_path = path
            logger.info(f"Checkpoint saved: {path}")


class LRSchedulerCallback(Callback):
    """
    Learning Rate Scheduler 래퍼.

    Args:
        scheduler_type: "step", "cosine", "plateau"
        optimizer: PyTorch optimizer
        config: scheduler 설정
    """

    def __init__(self, scheduler_type: str, optimizer: torch.optim.Optimizer, **config):
        self.scheduler_type = scheduler_type

        if scheduler_type == "step":
            self.scheduler = torch.optim.lr_scheduler.StepLR(
                optimizer,
                step_size=config.get("step_size", 10),
                gamma=config.get("gamma", 0.1),
            )
        elif scheduler_type == "cosine":
            self.scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
                optimizer,
                T_max=config.get("T_max", 50),
                eta_min=config.get("eta_min", 1e-6),
            )
        elif scheduler_type == "plateau":
            self.scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
                optimizer,
                mode=config.get("mode", "min"),
                factor=config.get("factor", 0.5),
                patience=config.get("patience", 5),
            )
        else:
            raise ValueError(f"Unknown scheduler: {scheduler_type}")

    def on_epoch_end(self, epoch: int, logs: dict[str, Any]) -> None:
        if self.scheduler_type == "plateau":
            val_loss = logs.get("val_loss", 0)
            self.scheduler.step(val_loss)
        else:
            self.scheduler.step()

        current_lr = self.scheduler.optimizer.param_groups[0]["lr"]
        logger.debug(f"LR: {current_lr:.2e}")


class MetricLogger(Callback):
    """학습 메트릭을 MLflow에 로깅합니다."""

    def __init__(self, mlflow_tracking_uri: str | None = None, experiment_name: str | None = None):
        self.tracking_uri = mlflow_tracking_uri
        self.experiment_name = experiment_name
        self._initialized = False
        self.history: list[dict[str, Any]] = []

    def _init_mlflow(self) -> None:
        if self._initialized or not self.tracking_uri:
            return
        try:
            import mlflow
            mlflow.set_tracking_uri(self.tracking_uri)
            if self.experiment_name:
                mlflow.set_experiment(self.experiment_name)
            self._initialized = True
        except Exception as e:
            logger.warning(f"MLflow init failed: {e}")

    def on_epoch_end(self, epoch: int, logs: dict[str, Any]) -> None:
        self.history.append({"epoch": epoch, **logs})

        self._init_mlflow()
        if self._initialized:
            try:
                import mlflow
                mlflow.log_metrics(
                    {k: v for k, v in logs.items() if isinstance(v, (int, float))},
                    step=epoch,
                )
            except Exception as e:
                logger.warning(f"MLflow logging failed: {e}")

    def on_train_end(self, logs: dict[str, Any]) -> None:
        if self._initialized:
            try:
                import mlflow
                # log final metrics as summary
                for k, v in logs.items():
                    if isinstance(v, (int, float)):
                        mlflow.log_metric(f"final_{k}", v)
            except Exception:
                pass
