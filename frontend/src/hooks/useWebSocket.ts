/* ── WebSocket 실시간 데이터 훅 (Exponential Backoff) ──── */

import { useEffect, useRef, useState, useCallback } from "react";

/** 서버에서 전송하는 메시지 타입 */
export interface WSMessage<T = unknown> {
  type: "metric_update" | "gpu_status" | "log" | "status_change" | "pong";
  data: T;
}

export interface MetricUpdateData {
  epoch: number;
  train_loss: number;
  val_loss: number;
  val_f1: number;
  val_accuracy: number;
  learning_rate: number;
}

export interface GPUStatusData {
  gpu_util: number;
  memory_used: number;
  memory_total: number;
  temperature: number;
}

export interface LogData {
  level: "info" | "warning" | "error" | "debug";
  message: string;
}

export interface StatusChangeData {
  status: "running" | "completed" | "failed" | "stopped" | "pending";
  message: string;
}

interface UseWebSocketOptions {
  /** 개별 메시지 타입별 핸들러 */
  onMetricUpdate?: (data: MetricUpdateData) => void;
  onGPUStatus?: (data: GPUStatusData) => void;
  onLog?: (data: LogData) => void;
  onStatusChange?: (data: StatusChangeData) => void;
  /** 범용 메시지 핸들러 */
  onMessage?: (msg: WSMessage) => void;
  /** 초기 재연결 간격 (ms) — 기본 1000 */
  baseInterval?: number;
  /** 최대 재연결 간격 (ms) — 기본 30000 */
  maxInterval?: number;
  /** 최대 재연결 시도 횟수 — 기본 10 */
  maxRetries?: number;
  /** 자동 연결 여부 — 기본 true */
  autoConnect?: boolean;
}

export function useWebSocket(url: string | null, options: UseWebSocketOptions = {}) {
  const {
    onMetricUpdate,
    onGPUStatus,
    onLog,
    onStatusChange,
    onMessage,
    baseInterval = 1000,
    maxInterval = 30000,
    maxRetries = 10,
    autoConnect = true,
  } = options;

  const [connected, setConnected] = useState(false);
  const [retryCount, setRetryCount] = useState(0);

  const wsRef = useRef<WebSocket | null>(null);
  const retriesRef = useRef(0);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const unmountedRef = useRef(false);

  // 콜백을 ref에 저장하여 재연결 시 최신 콜백 사용
  const callbacksRef = useRef({
    onMetricUpdate, onGPUStatus, onLog, onStatusChange, onMessage,
  });
  callbacksRef.current = {
    onMetricUpdate, onGPUStatus, onLog, onStatusChange, onMessage,
  };

  const getBackoffDelay = useCallback((retry: number) => {
    // Exponential backoff with jitter
    const exp = Math.min(baseInterval * Math.pow(2, retry), maxInterval);
    const jitter = exp * 0.1 * Math.random();
    return exp + jitter;
  }, [baseInterval, maxInterval]);

  const connect = useCallback(() => {
    if (!url || unmountedRef.current) return;

    // 기존 연결 정리
    if (wsRef.current) {
      wsRef.current.onclose = null;
      wsRef.current.close();
    }

    const wsUrl = url.startsWith("ws")
      ? url
      : `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}${url}`;

    const ws = new WebSocket(wsUrl);

    ws.onopen = () => {
      if (unmountedRef.current) { ws.close(); return; }
      setConnected(true);
      retriesRef.current = 0;
      setRetryCount(0);
    };

    ws.onmessage = (event) => {
      try {
        const msg: WSMessage = JSON.parse(event.data);
        const cb = callbacksRef.current;

        // 범용 핸들러
        cb.onMessage?.(msg);

        // 타입별 핸들러 디스패치
        switch (msg.type) {
          case "metric_update":
            cb.onMetricUpdate?.(msg.data as MetricUpdateData);
            break;
          case "gpu_status":
            cb.onGPUStatus?.(msg.data as GPUStatusData);
            break;
          case "log":
            cb.onLog?.(msg.data as LogData);
            break;
          case "status_change":
            cb.onStatusChange?.(msg.data as StatusChangeData);
            break;
        }
      } catch {
        // 파싱 실패 무시
      }
    };

    ws.onclose = (event) => {
      if (unmountedRef.current) return;
      setConnected(false);

      // 정상 종료(1000) 또는 서버가 종료를 지시한 경우 재연결하지 않음
      if (event.code === 1000) return;

      // Exponential backoff 재연결
      if (retriesRef.current < maxRetries) {
        const delay = getBackoffDelay(retriesRef.current);
        retriesRef.current += 1;
        setRetryCount(retriesRef.current);
        timerRef.current = setTimeout(connect, delay);
      }
    };

    ws.onerror = () => {
      // onclose에서 재연결 처리
      ws.close();
    };

    wsRef.current = ws;
  }, [url, maxRetries, getBackoffDelay]);

  useEffect(() => {
    unmountedRef.current = false;
    if (autoConnect) connect();
    return () => {
      unmountedRef.current = true;
      if (timerRef.current) clearTimeout(timerRef.current);
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close();
      }
    };
  }, [connect, autoConnect]);

  /** 서버에 JSON 메시지 전송 */
  const send = useCallback((data: unknown) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(typeof data === "string" ? data : JSON.stringify(data));
    }
  }, []);

  /** 수동 재연결 */
  const reconnect = useCallback(() => {
    retriesRef.current = 0;
    setRetryCount(0);
    connect();
  }, [connect]);

  return { connected, retryCount, send, reconnect };
}
