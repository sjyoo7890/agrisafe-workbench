"""DDP 분산학습 래퍼."""

from __future__ import annotations

import logging
import os
from typing import Any

import torch
import torch.distributed as dist
import torch.nn as nn
from torch.nn.parallel import DistributedDataParallel as DDP
from torch.utils.data import DataLoader, DistributedSampler

logger = logging.getLogger(__name__)


class DistributedTrainerWrapper:
    """
    PyTorch DDP 분산학습 래퍼.

    사용법:
        wrapper = DistributedTrainerWrapper()
        wrapper.setup(rank=0, world_size=2)
        model = wrapper.wrap_model(model)
        train_loader = wrapper.wrap_dataloader(train_dataset, batch_size=32)
        # ... 학습 ...
        wrapper.cleanup()
    """

    def __init__(self, backend: str = "nccl"):
        self.backend = backend
        self.rank = 0
        self.world_size = 1
        self.is_distributed = False

    def setup(self, rank: int, world_size: int, master_addr: str = "localhost", master_port: str = "12355") -> None:
        """분산 프로세스 그룹을 초기화합니다."""
        if world_size <= 1:
            logger.info("Single GPU mode — skipping DDP setup")
            return

        os.environ["MASTER_ADDR"] = master_addr
        os.environ["MASTER_PORT"] = master_port

        dist.init_process_group(self.backend, rank=rank, world_size=world_size)
        torch.cuda.set_device(rank)

        self.rank = rank
        self.world_size = world_size
        self.is_distributed = True

        logger.info(f"DDP initialized: rank={rank}, world_size={world_size}")

    def wrap_model(self, model: nn.Module) -> nn.Module:
        """모델을 DDP로 래핑합니다."""
        if not self.is_distributed:
            return model

        model = model.to(self.rank)
        return DDP(model, device_ids=[self.rank], output_device=self.rank, find_unused_parameters=True)

    def wrap_dataloader(
        self,
        dataset,
        batch_size: int,
        shuffle: bool = True,
        num_workers: int = 4,
        **kwargs,
    ) -> DataLoader:
        """DistributedSampler가 적용된 DataLoader를 생성합니다."""
        sampler = None
        if self.is_distributed:
            sampler = DistributedSampler(dataset, num_replicas=self.world_size, rank=self.rank, shuffle=shuffle)
            shuffle = False  # sampler가 shuffle을 담당

        return DataLoader(
            dataset,
            batch_size=batch_size,
            shuffle=shuffle,
            sampler=sampler,
            num_workers=num_workers,
            pin_memory=True,
            **kwargs,
        )

    def is_main_process(self) -> bool:
        """메인 프로세스(rank 0)인지 확인합니다."""
        return self.rank == 0

    def barrier(self) -> None:
        """모든 프로세스를 동기화합니다."""
        if self.is_distributed:
            dist.barrier()

    def cleanup(self) -> None:
        """분산 프로세스 그룹을 정리합니다."""
        if self.is_distributed:
            dist.destroy_process_group()
            self.is_distributed = False
            logger.info("DDP cleanup completed")
