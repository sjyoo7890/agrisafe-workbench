"""AgriSafe Workbench — FastAPI 메인 애플리케이션."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.core.logging import setup_logging, get_logger
from app.core.exceptions import register_exception_handlers
from app.core.middleware import RequestLoggingMiddleware
from app.database import engine
from app.models import *  # noqa: F401, F403 – register all models

from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import (
    auth,
    datasets,
    preprocessing,
    labeling,
    models as models_router,
    experiments,
    training,
    inference,
    deployments,
)
from app.api import websocket

# ── 로깅 초기화 ─────────────────────────────────────
setup_logging(log_level="INFO", json_output=True)
logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """애플리케이션 시작/종료 이벤트."""
    logger.info("application_started", version="0.1.0")
    yield
    await engine.dispose()
    logger.info("application_stopped")


app = FastAPI(
    title="AgriSafe Workbench API",
    description="농업 안전 AI 워크벤치 백엔드 API — 7대 농업 사고 유형 감지·예측",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_tags=[
        {"name": "인증", "description": "로그인, 회원가입, 토큰 관리"},
        {"name": "데이터셋", "description": "데이터 업로드, 버전 관리, 미리보기"},
        {"name": "전처리", "description": "파이프라인 생성 및 실행"},
        {"name": "라벨링", "description": "자동 라벨링 및 임계값 설정"},
        {"name": "모델", "description": "모델 등록, 버전 관리, 레지스트리"},
        {"name": "실험", "description": "실험 생성, 실행, 비교, HPO"},
        {"name": "학습", "description": "학습 실행 및 상태 조회"},
        {"name": "추론", "description": "단건 추론, 배치 추론"},
        {"name": "배포", "description": "모델 배포 및 모니터링"},
        {"name": "시스템", "description": "헬스체크, 상태 조회"},
    ],
)

# ── 미들웨어 (순서 중요: 마지막 추가 = 가장 먼저 실행) ───
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 전역 예외 핸들러 등록 ────────────────────────────
register_exception_handlers(app)

# ── 라우터 등록 ──────────────────────────────────────
PREFIX = "/api/v1"

app.include_router(auth.router, prefix=PREFIX)
app.include_router(datasets.router, prefix=PREFIX)
app.include_router(preprocessing.router, prefix=PREFIX)
app.include_router(labeling.router, prefix=PREFIX)
app.include_router(labeling.thresholds_router, prefix=PREFIX)
app.include_router(models_router.router, prefix=PREFIX)
app.include_router(experiments.router, prefix=PREFIX)
app.include_router(training.router, prefix=PREFIX)
app.include_router(inference.router, prefix=PREFIX)
app.include_router(deployments.router, prefix=PREFIX)
app.include_router(websocket.router, prefix=PREFIX)


# ── 헬스체크 ─────────────────────────────────────────
@app.get("/health", tags=["시스템"])
async def health():
    """서비스 상태 확인."""
    return {"status": "ok", "service": "agrisafe-backend", "version": "0.1.0"}
