"""GPU 상태 모니터링 유틸리티."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def get_gpu_status() -> dict | None:
    """현재 GPU 상태를 반환합니다 (NVIDIA GPU 전용).

    Returns:
        dict with keys: gpu_util, memory_used, memory_total, temperature
        None if GPU is not available.
    """
    # 방법 1: pynvml (nvidia-ml-py3)
    try:
        import pynvml

        pynvml.nvmlInit()
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        util = pynvml.nvmlDeviceGetUtilizationRates(handle)
        mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
        temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
        pynvml.nvmlShutdown()

        return {
            "gpu_util": util.gpu,
            "memory_used": mem.used // (1024 * 1024),  # MB
            "memory_total": mem.total // (1024 * 1024),
            "temperature": temp,
        }
    except Exception:
        pass

    # 방법 2: torch.cuda
    try:
        import torch

        if torch.cuda.is_available():
            mem_used = torch.cuda.memory_allocated(0) // (1024 * 1024)
            mem_total = torch.cuda.get_device_properties(0).total_mem // (1024 * 1024)
            return {
                "gpu_util": 0,  # torch에서는 utilization 조회 불가
                "memory_used": mem_used,
                "memory_total": mem_total,
                "temperature": 0,
            }
    except Exception:
        pass

    return None
