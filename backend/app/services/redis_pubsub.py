"""Redis Pub/Sub 매니저 — 학습 실시간 모니터링용."""

from __future__ import annotations

import json
import logging
from typing import AsyncIterator

import redis.asyncio as aioredis
import redis as sync_redis

from app.config import settings

logger = logging.getLogger(__name__)

# ── 채널 이름 규칙 ──────────────────────────────────────
CHANNEL_PREFIX = "training"


def channel_name(job_id: str) -> str:
    return f"{CHANNEL_PREFIX}:{job_id}"


# ── 동기 Publisher (Celery 워커에서 사용) ────────────────
class TrainingPublisher:
    """Celery 태스크(동기)에서 Redis 채널에 메시지를 발행합니다."""

    def __init__(self):
        self._client: sync_redis.Redis | None = None

    @property
    def client(self) -> sync_redis.Redis:
        if self._client is None:
            self._client = sync_redis.from_url(
                settings.redis_url,
                decode_responses=True,
            )
        return self._client

    def publish(self, job_id: str, msg_type: str, data: dict) -> None:
        message = json.dumps({"type": msg_type, "data": data}, default=str)
        try:
            self.client.publish(channel_name(job_id), message)
        except Exception as e:
            logger.warning(f"Redis publish failed: {e}")

    def metric_update(self, job_id: str, *, epoch: int, **metrics: float) -> None:
        self.publish(job_id, "metric_update", {"epoch": epoch, **metrics})

    def gpu_status(
        self, job_id: str, *,
        gpu_util: int, memory_used: int, memory_total: int, temperature: int = 0,
    ) -> None:
        self.publish(job_id, "gpu_status", {
            "gpu_util": gpu_util,
            "memory_used": memory_used,
            "memory_total": memory_total,
            "temperature": temperature,
        })

    def log(self, job_id: str, level: str, message: str) -> None:
        self.publish(job_id, "log", {"level": level, "message": message})

    def status_change(self, job_id: str, status: str, message: str = "") -> None:
        self.publish(job_id, "status_change", {
            "status": status, "message": message,
        })

    def close(self) -> None:
        if self._client:
            self._client.close()
            self._client = None


# 싱글턴 인스턴스 (워커 프로세스 내에서 재사용)
publisher = TrainingPublisher()


# ── 비동기 Subscriber (FastAPI WebSocket에서 사용) ──────
class TrainingSubscriber:
    """FastAPI에서 Redis 채널을 구독하고 메시지를 비동기 스트리밍합니다."""

    def __init__(self, job_id: str):
        self.job_id = job_id
        self._redis: aioredis.Redis | None = None
        self._pubsub: aioredis.client.PubSub | None = None

    async def connect(self) -> None:
        self._redis = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
        )
        self._pubsub = self._redis.pubsub()
        await self._pubsub.subscribe(channel_name(self.job_id))

    async def listen(self) -> AsyncIterator[dict]:
        """구독 채널에서 메시지를 비동기적으로 yield합니다."""
        if not self._pubsub:
            raise RuntimeError("Not connected. Call connect() first.")
        async for raw in self._pubsub.listen():
            if raw["type"] == "message":
                try:
                    yield json.loads(raw["data"])
                except (json.JSONDecodeError, TypeError):
                    continue

    async def close(self) -> None:
        if self._pubsub:
            await self._pubsub.unsubscribe(channel_name(self.job_id))
            await self._pubsub.close()
        if self._redis:
            await self._redis.close()
