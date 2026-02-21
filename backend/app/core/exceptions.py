"""커스텀 예외 및 전역 에러 핸들링."""
from __future__ import annotations

from enum import Enum
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.logging import get_logger

logger = get_logger("error_handler")


class ErrorCode(str, Enum):
    """AgriSafe 에러 코드 체계."""
    # 일반 (1xxx)
    INTERNAL_ERROR = "E1000"
    VALIDATION_ERROR = "E1001"
    NOT_FOUND = "E1002"
    PERMISSION_DENIED = "E1003"
    RATE_LIMITED = "E1004"

    # 인증 (2xxx)
    AUTH_INVALID_CREDENTIALS = "E2001"
    AUTH_TOKEN_EXPIRED = "E2002"
    AUTH_INSUFFICIENT_PERMISSIONS = "E2003"

    # 데이터 (3xxx)
    DATASET_NOT_FOUND = "E3001"
    DATASET_UPLOAD_FAILED = "E3002"
    DATASET_INVALID_FORMAT = "E3003"
    PREPROCESSING_FAILED = "E3004"
    LABELING_FAILED = "E3005"

    # 모델 (4xxx)
    MODEL_NOT_FOUND = "E4001"
    MODEL_LOAD_FAILED = "E4002"
    MODEL_INCOMPATIBLE = "E4003"
    MODEL_VERSION_CONFLICT = "E4004"

    # 학습 (5xxx)
    TRAINING_FAILED = "E5001"
    TRAINING_RESOURCE_UNAVAILABLE = "E5002"
    HPO_FAILED = "E5003"
    CHECKPOINT_NOT_FOUND = "E5004"

    # 추론 (6xxx)
    INFERENCE_FAILED = "E6001"
    INFERENCE_TIMEOUT = "E6002"
    INFERENCE_INPUT_INVALID = "E6003"

    # 배포 (7xxx)
    DEPLOYMENT_FAILED = "E7001"
    DEPLOYMENT_NOT_FOUND = "E7002"
    DEPLOYMENT_ALREADY_EXISTS = "E7003"

    # 외부 서비스 (8xxx)
    MLFLOW_ERROR = "E8001"
    MINIO_ERROR = "E8002"
    REDIS_ERROR = "E8003"
    CELERY_ERROR = "E8004"


class ErrorResponse(BaseModel):
    """표준 에러 응답."""
    error_code: str
    message: str
    detail: Any | None = None
    request_id: str | None = None


class AppException(Exception):
    """애플리케이션 기본 예외."""

    def __init__(
        self,
        error_code: ErrorCode,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        detail: Any | None = None,
    ):
        self.error_code = error_code
        self.message = message
        self.status_code = status_code
        self.detail = detail
        super().__init__(message)


class NotFoundException(AppException):
    def __init__(self, resource: str, resource_id: str | None = None):
        msg = f"{resource}을(를) 찾을 수 없습니다"
        if resource_id:
            msg += f" (ID: {resource_id})"
        super().__init__(ErrorCode.NOT_FOUND, msg, status.HTTP_404_NOT_FOUND)


class AuthenticationError(AppException):
    def __init__(self, message: str = "인증에 실패했습니다"):
        super().__init__(ErrorCode.AUTH_INVALID_CREDENTIALS, message, status.HTTP_401_UNAUTHORIZED)


class PermissionError(AppException):
    def __init__(self, message: str = "권한이 없습니다"):
        super().__init__(ErrorCode.PERMISSION_DENIED, message, status.HTTP_403_FORBIDDEN)


class TrainingError(AppException):
    def __init__(self, message: str, detail: Any = None):
        super().__init__(ErrorCode.TRAINING_FAILED, message, status.HTTP_500_INTERNAL_SERVER_ERROR, detail)


class ExternalServiceError(AppException):
    def __init__(self, service: str, message: str, error_code: ErrorCode = ErrorCode.INTERNAL_ERROR):
        super().__init__(error_code, f"{service} 오류: {message}", status.HTTP_502_BAD_GATEWAY)


def register_exception_handlers(app: FastAPI) -> None:
    """FastAPI 앱에 전역 예외 핸들러를 등록합니다."""
    from app.core.logging import request_id_ctx

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        logger.warning(
            "app_exception",
            error_code=exc.error_code.value,
            message=exc.message,
            status_code=exc.status_code,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                error_code=exc.error_code.value,
                message=exc.message,
                detail=exc.detail,
                request_id=request_id_ctx.get(""),
            ).model_dump(),
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
        logger.warning("validation_error", error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=ErrorResponse(
                error_code=ErrorCode.VALIDATION_ERROR.value,
                message=str(exc),
                request_id=request_id_ctx.get(""),
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled_exception", error=str(exc), exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErrorResponse(
                error_code=ErrorCode.INTERNAL_ERROR.value,
                message="서버 내부 오류가 발생했습니다",
                request_id=request_id_ctx.get(""),
            ).model_dump(),
        )
