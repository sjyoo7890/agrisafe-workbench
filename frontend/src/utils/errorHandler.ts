/* ── API 에러 핸들링 유틸리티 ──────────────────────────── */

import { message, notification } from "antd";
import type { AxiosError } from "axios";

/** 백엔드 표준 에러 응답 */
interface ApiErrorResponse {
  error_code: string;
  message: string;
  detail?: unknown;
  request_id?: string;
}

/** 에러 코드 → 사용자 메시지 매핑 */
const ERROR_MESSAGES: Record<string, string> = {
  E1000: "서버 내부 오류가 발생했습니다",
  E1001: "입력값이 올바르지 않습니다",
  E1002: "요청한 리소스를 찾을 수 없습니다",
  E1003: "접근 권한이 없습니다",
  E2001: "이메일 또는 비밀번호가 올바르지 않습니다",
  E2002: "로그인 세션이 만료되었습니다. 다시 로그인해 주세요",
  E3002: "파일 업로드에 실패했습니다",
  E3003: "지원하지 않는 파일 형식입니다",
  E5001: "학습 실행 중 오류가 발생했습니다",
  E6001: "추론 실행 중 오류가 발생했습니다",
  E8001: "MLflow 서비스에 연결할 수 없습니다",
  E8002: "파일 저장소에 연결할 수 없습니다",
};

/**
 * Axios 에러에서 사용자 친화적 메시지를 추출합니다.
 */
export function getErrorMessage(error: unknown): string {
  const axiosError = error as AxiosError<ApiErrorResponse>;

  if (axiosError.response?.data) {
    const data = axiosError.response.data;
    // 백엔드 표준 에러 응답
    if (data.error_code && ERROR_MESSAGES[data.error_code]) {
      return ERROR_MESSAGES[data.error_code];
    }
    if (data.message) return data.message;
    // FastAPI validation error
    if (typeof data === "object" && "detail" in data) {
      const detail = (data as { detail: unknown }).detail;
      if (typeof detail === "string") return detail;
      if (Array.isArray(detail)) {
        return detail.map((d: { msg?: string }) => d.msg).join(", ");
      }
    }
  }

  if (axiosError.message === "Network Error") {
    return "서버에 연결할 수 없습니다. 네트워크 상태를 확인해 주세요.";
  }

  if (axiosError.code === "ECONNABORTED") {
    return "요청 시간이 초과되었습니다. 다시 시도해 주세요.";
  }

  return "알 수 없는 오류가 발생했습니다";
}

/**
 * API 에러를 토스트 알림으로 표시합니다.
 */
export function showApiError(error: unknown, fallbackMessage?: string): void {
  const msg = fallbackMessage || getErrorMessage(error);
  const axiosError = error as AxiosError<ApiErrorResponse>;
  const statusCode = axiosError.response?.status;
  const requestId = axiosError.response?.data?.request_id;

  if (statusCode && statusCode >= 500) {
    notification.error({
      message: "서버 오류",
      description: msg,
      duration: 5,
      placement: "topRight",
    });
  } else {
    message.error(msg);
  }

  if (requestId) {
    console.error(`[API Error] request_id=${requestId}`, error);
  }
}

/**
 * Axios 인터셉터에서 사용할 전역 에러 핸들러.
 */
export function setupGlobalErrorHandler(): void {
  window.addEventListener("unhandledrejection", (event) => {
    console.error("[Unhandled Promise Rejection]", event.reason);
  });
}
