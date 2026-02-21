"""커스텀 예외 핸들링 테스트."""
import pytest
from app.core.exceptions import (
    AppException,
    ErrorCode,
    NotFoundException,
    AuthenticationError,
    TrainingError,
)


def test_app_exception():
    """AppException 기본 생성."""
    exc = AppException(ErrorCode.INTERNAL_ERROR, "테스트 에러", 500)
    assert exc.error_code == ErrorCode.INTERNAL_ERROR
    assert exc.message == "테스트 에러"
    assert exc.status_code == 500


def test_not_found_exception():
    """NotFoundException 생성."""
    exc = NotFoundException("데이터셋", "abc-123")
    assert "데이터셋" in exc.message
    assert "abc-123" in exc.message
    assert exc.status_code == 404


def test_authentication_error():
    """AuthenticationError 생성."""
    exc = AuthenticationError()
    assert exc.status_code == 401


def test_training_error_with_detail():
    """TrainingError에 상세 정보 포함."""
    exc = TrainingError("GPU 메모리 부족", detail={"gpu_memory": "8GB"})
    assert exc.detail == {"gpu_memory": "8GB"}
    assert exc.error_code == ErrorCode.TRAINING_FAILED


def test_error_codes_unique():
    """모든 에러 코드가 고유한지 확인."""
    values = [e.value for e in ErrorCode]
    assert len(values) == len(set(values)), "중복 에러 코드 존재"
