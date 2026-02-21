"""WebSocket 엔드포인트 — Redis Pub/Sub 기반 실시간 학습 모니터링."""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from celery.result import AsyncResult

from app.tasks import celery_app
from app.services.redis_pubsub import TrainingSubscriber

logger = logging.getLogger(__name__)

router = APIRouter()


class ConnectionManager:
    """WebSocket 연결 관리."""

    def __init__(self):
        self.active: dict[str, list[WebSocket]] = {}

    async def connect(self, ws: WebSocket, job_id: str):
        await ws.accept()
        self.active.setdefault(job_id, []).append(ws)
        logger.info(f"WS connected: job={job_id}, total={len(self.active[job_id])}")

    def disconnect(self, ws: WebSocket, job_id: str):
        conns = self.active.get(job_id, [])
        if ws in conns:
            conns.remove(ws)
        if not conns:
            self.active.pop(job_id, None)
        logger.info(f"WS disconnected: job={job_id}")

    @property
    def count(self) -> int:
        return sum(len(v) for v in self.active.values())


manager = ConnectionManager()


@router.websocket("/ws/training/{job_id}")
async def training_ws(websocket: WebSocket, job_id: str):
    """
    실시간 학습 모니터링 WebSocket 엔드포인트.

    Redis Pub/Sub 채널 `training:{job_id}`를 구독하여
    metric_update, gpu_status, log, status_change 메시지를 클라이언트에 전달합니다.
    클라이언트가 "stop" 메시지를 보내면 Celery 태스크를 취소합니다.
    """
    await manager.connect(websocket, job_id)
    subscriber = TrainingSubscriber(job_id)

    try:
        await subscriber.connect()

        # 현재 Celery 태스크 상태로 초기 메시지 전송
        await _send_initial_state(websocket, job_id)

        # Redis 구독 + 클라이언트 메시지 동시 처리
        listener_task = asyncio.create_task(
            _redis_listener(websocket, subscriber, job_id)
        )
        receiver_task = asyncio.create_task(
            _client_receiver(websocket, job_id)
        )

        # 둘 중 하나가 끝나면 나머지도 정리
        done, pending = await asyncio.wait(
            [listener_task, receiver_task],
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    except WebSocketDisconnect:
        logger.debug(f"Client disconnected: job={job_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        await subscriber.close()
        manager.disconnect(websocket, job_id)


async def _send_initial_state(ws: WebSocket, job_id: str) -> None:
    """연결 직후 현재 Celery 태스크 상태를 전송합니다."""
    result = AsyncResult(job_id, app=celery_app)

    if result.state == "PROGRESS" and result.info:
        meta = result.info
        # 기존 Celery 메타를 metric_update 형식으로 변환
        if meta.get("metrics"):
            await ws.send_json({
                "type": "metric_update",
                "data": {
                    "epoch": meta.get("current_epoch", 0),
                    **meta["metrics"],
                    "learning_rate": meta["metrics"].get("learning_rate", 0),
                },
            })
        await ws.send_json({
            "type": "log",
            "data": {
                "level": "info",
                "message": meta.get("message", "학습 진행 중..."),
            },
        })
    elif result.state == "SUCCESS":
        await ws.send_json({
            "type": "status_change",
            "data": {"status": "completed", "message": "Training completed successfully."},
        })
    elif result.state == "FAILURE":
        await ws.send_json({
            "type": "status_change",
            "data": {"status": "failed", "message": str(result.result)},
        })
    elif result.state == "PENDING":
        await ws.send_json({
            "type": "status_change",
            "data": {"status": "pending", "message": "대기 중..."},
        })


async def _redis_listener(
    ws: WebSocket, subscriber: TrainingSubscriber, job_id: str,
) -> None:
    """Redis Pub/Sub 메시지를 WebSocket으로 릴레이합니다."""
    try:
        async for message in subscriber.listen():
            await ws.send_json(message)

            # status_change가 종료 상태이면 리스너 종료
            if message.get("type") == "status_change":
                status = message.get("data", {}).get("status", "")
                if status in ("completed", "failed", "stopped"):
                    return
    except asyncio.CancelledError:
        raise
    except Exception as e:
        logger.debug(f"Redis listener ended: {e}")


async def _client_receiver(ws: WebSocket, job_id: str) -> None:
    """클라이언트가 보낸 메시지를 처리합니다 (stop 명령 등)."""
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                msg = {"action": raw}

            action = msg.get("action", raw)

            if action == "stop":
                result = AsyncResult(job_id, app=celery_app)
                result.revoke(terminate=True)
                await ws.send_json({
                    "type": "status_change",
                    "data": {"status": "stopped", "message": "사용자가 학습을 중단했습니다."},
                })
                return

            elif action == "ping":
                await ws.send_json({"type": "pong", "data": {}})

    except WebSocketDisconnect:
        raise
    except asyncio.CancelledError:
        raise
    except Exception as e:
        logger.debug(f"Client receiver ended: {e}")
