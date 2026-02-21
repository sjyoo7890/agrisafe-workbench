"""학습 체크포인트 관리 — 자동 저장 및 복구."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import torch

logger = logging.getLogger(__name__)


class CheckpointManager:
    """학습 중 체크포인트를 관리합니다.

    기능:
    - 주기적 체크포인트 저장 (N 에포크마다)
    - 학습 실패 시 자동 비상 체크포인트 저장
    - Best 모델 저장 (metric 기반)
    - 체크포인트에서 학습 재개
    """

    def __init__(
        self,
        save_dir: str | Path,
        model_name: str = "model",
        save_every_n_epochs: int = 5,
        max_checkpoints: int = 3,
    ):
        self.save_dir = Path(save_dir)
        self.save_dir.mkdir(parents=True, exist_ok=True)
        self.model_name = model_name
        self.save_every_n_epochs = save_every_n_epochs
        self.max_checkpoints = max_checkpoints

        self._saved_checkpoints: list[Path] = []
        self._best_metric: float | None = None
        self._best_path: Path | None = None

    def save_checkpoint(
        self,
        model: torch.nn.Module,
        optimizer: torch.optim.Optimizer,
        epoch: int,
        metrics: dict[str, float] | None = None,
        scheduler: Any = None,
        extra: dict | None = None,
        tag: str = "",
    ) -> Path:
        """체크포인트를 저장합니다.

        Args:
            model: PyTorch 모델
            optimizer: 옵티마이저
            epoch: 현재 에포크
            metrics: 현재 메트릭
            scheduler: 학습률 스케줄러 (optional)
            extra: 추가 저장 데이터
            tag: 파일명 태그 (예: "best", "emergency")

        Returns:
            저장된 체크포인트 경로
        """
        suffix = f"_{tag}" if tag else ""
        filename = f"{self.model_name}_epoch{epoch:04d}{suffix}.pt"
        path = self.save_dir / filename

        state = {
            "epoch": epoch,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "metrics": metrics or {},
            "timestamp": time.time(),
        }

        if scheduler is not None:
            state["scheduler_state_dict"] = scheduler.state_dict()

        if extra:
            state.update(extra)

        torch.save(state, path)
        logger.info(f"Checkpoint saved: {path} (epoch={epoch})")

        # 주기적 체크포인트 관리 (tag 없는 일반 체크포인트만)
        if not tag:
            self._saved_checkpoints.append(path)
            self._cleanup_old_checkpoints()

        return path

    def save_best(
        self,
        model: torch.nn.Module,
        optimizer: torch.optim.Optimizer,
        epoch: int,
        metric_value: float,
        metric_name: str = "val_f1_macro",
        mode: str = "max",
        **kwargs,
    ) -> Path | None:
        """메트릭이 개선되었을 때만 best 모델을 저장합니다.

        Returns:
            저장된 경로 (개선 시) 또는 None
        """
        is_better = (
            self._best_metric is None
            or (mode == "max" and metric_value > self._best_metric)
            or (mode == "min" and metric_value < self._best_metric)
        )

        if is_better:
            self._best_metric = metric_value
            path = self.save_checkpoint(
                model, optimizer, epoch,
                metrics={metric_name: metric_value},
                tag="best",
                **kwargs,
            )
            # 이전 best 삭제
            if self._best_path and self._best_path.exists() and self._best_path != path:
                self._best_path.unlink()
            self._best_path = path
            logger.info(f"New best {metric_name}={metric_value:.6f} at epoch {epoch}")
            return path

        return None

    def save_emergency(
        self,
        model: torch.nn.Module,
        optimizer: torch.optim.Optimizer,
        epoch: int,
        error: Exception,
        metrics: dict[str, float] | None = None,
        scheduler: Any = None,
    ) -> Path:
        """학습 실패 시 비상 체크포인트를 저장합니다.

        Args:
            model: 현재 모델 상태
            optimizer: 현재 옵티마이저 상태
            epoch: 마지막 에포크
            error: 발생한 예외
            metrics: 마지막 메트릭
            scheduler: 스케줄러

        Returns:
            비상 체크포인트 경로
        """
        logger.warning(f"Emergency checkpoint: epoch={epoch}, error={error}")

        path = self.save_checkpoint(
            model, optimizer, epoch,
            metrics=metrics,
            scheduler=scheduler,
            extra={
                "emergency": True,
                "error_type": type(error).__name__,
                "error_message": str(error),
            },
            tag="emergency",
        )

        # 에러 로그도 별도 저장
        error_log_path = self.save_dir / f"{self.model_name}_error_log.txt"
        with open(error_log_path, "a", encoding="utf-8") as f:
            import traceback
            f.write(f"\n{'='*60}\n")
            f.write(f"Epoch: {epoch}\n")
            f.write(f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Error: {error}\n")
            f.write(f"Metrics: {metrics}\n")
            f.write(f"Traceback:\n{traceback.format_exc()}\n")

        return path

    def should_save(self, epoch: int) -> bool:
        """이번 에포크에 체크포인트를 저장해야 하는지 확인합니다."""
        return epoch > 0 and epoch % self.save_every_n_epochs == 0

    def load_checkpoint(
        self,
        path: str | Path,
        model: torch.nn.Module,
        optimizer: torch.optim.Optimizer | None = None,
        scheduler: Any = None,
    ) -> dict:
        """체크포인트에서 모델 상태를 복원합니다.

        Returns:
            체크포인트 데이터 (epoch, metrics 등)
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Checkpoint not found: {path}")

        checkpoint = torch.load(path, map_location="cpu", weights_only=False)

        model.load_state_dict(checkpoint["model_state_dict"])
        logger.info(f"Model state loaded from {path}")

        if optimizer and "optimizer_state_dict" in checkpoint:
            optimizer.load_state_dict(checkpoint["optimizer_state_dict"])

        if scheduler and "scheduler_state_dict" in checkpoint:
            scheduler.load_state_dict(checkpoint["scheduler_state_dict"])

        return checkpoint

    def get_latest_checkpoint(self) -> Path | None:
        """가장 최근 체크포인트 경로를 반환합니다."""
        pattern = f"{self.model_name}_epoch*.pt"
        checkpoints = sorted(self.save_dir.glob(pattern), key=lambda p: p.stat().st_mtime)
        return checkpoints[-1] if checkpoints else None

    def get_best_checkpoint(self) -> Path | None:
        """Best 체크포인트 경로를 반환합니다."""
        if self._best_path and self._best_path.exists():
            return self._best_path
        # 파일 시스템에서 검색
        best_files = list(self.save_dir.glob(f"{self.model_name}_*_best.pt"))
        return best_files[-1] if best_files else None

    def _cleanup_old_checkpoints(self) -> None:
        """오래된 체크포인트를 삭제합니다 (max_checkpoints 유지)."""
        while len(self._saved_checkpoints) > self.max_checkpoints:
            old = self._saved_checkpoints.pop(0)
            if old.exists() and old != self._best_path:
                old.unlink()
                logger.debug(f"Removed old checkpoint: {old}")
