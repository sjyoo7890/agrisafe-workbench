/* ── 학습 상태 훅 (WebSocket 기반 + HTTP 폴백) ───────── */

import { useEffect, useRef, useCallback } from "react";
import api from "../services/api";
import { useTrainingStore } from "../store";
import { useWebSocket, type MetricUpdateData, type StatusChangeData } from "./useWebSocket";
import type { TrainingProgress } from "../types";

/**
 * 학습 상태를 Zustand 스토어에 자동 동기화합니다.
 *
 * 1차: WebSocket `/api/v1/ws/training/{taskId}` 구독
 * 2차: WebSocket 연결 실패 시 HTTP 폴링 폴백
 */
export function useTrainingStatus(taskId: string | null, interval = 5000) {
  const updateJob = useTrainingStore((s) => s.updateJob);
  const removeJob = useTrainingStore((s) => s.removeJob);
  const timerRef = useRef<ReturnType<typeof setInterval>>();
  const wsConnectedRef = useRef(false);

  // WebSocket 메시지 → Zustand 스토어
  const onMetricUpdate = useCallback((data: MetricUpdateData) => {
    if (!taskId) return;
    updateJob(taskId, {
      progress: 0, // TrainingMonitor 페이지에서 계산
      current_epoch: data.epoch,
      total_epochs: 0,
      message: `Epoch ${data.epoch}`,
      metrics: {
        train_loss: data.train_loss,
        val_loss: data.val_loss,
        val_accuracy: data.val_accuracy,
        val_f1_macro: data.val_f1,
      },
    });
  }, [taskId, updateJob]);

  const onStatusChange = useCallback((data: StatusChangeData) => {
    if (!taskId) return;
    if (data.status === "completed") {
      updateJob(taskId, {
        progress: 100,
        current_epoch: 0,
        total_epochs: 0,
        message: data.message,
      });
    } else if (data.status === "failed" || data.status === "stopped") {
      removeJob(taskId);
    }
  }, [taskId, updateJob, removeJob]);

  const wsUrl = taskId ? `/api/v1/ws/training/${taskId}` : null;
  const { connected } = useWebSocket(wsUrl, { onMetricUpdate, onStatusChange });

  // WebSocket 연결 상태를 ref에 동기화
  useEffect(() => {
    wsConnectedRef.current = connected;
  }, [connected]);

  // HTTP 폴링 폴백 (WebSocket 미연결 시)
  useEffect(() => {
    if (!taskId) return;

    const poll = async () => {
      // WebSocket이 연결되어 있으면 폴링 스킵
      if (wsConnectedRef.current) return;

      try {
        const { data } = await api.get(`/v1/training/status/${taskId}`);
        if (data.status === "PROGRESS" && data.meta) {
          updateJob(taskId, data.meta as TrainingProgress);
        } else if (data.status === "SUCCESS") {
          updateJob(taskId, {
            progress: 100,
            current_epoch: data.result?.train_result?.epochs || 0,
            total_epochs: data.result?.train_result?.epochs || 0,
            message: "학습 완료",
            metrics: data.result?.test_metrics,
          });
          clearInterval(timerRef.current);
        } else if (data.status === "FAILURE") {
          removeJob(taskId);
          clearInterval(timerRef.current);
        }
      } catch {
        /* ignore polling errors */
      }
    };

    // 초기 한 번 + 이후 폴링
    poll();
    timerRef.current = setInterval(poll, interval);

    return () => clearInterval(timerRef.current);
  }, [taskId, interval, updateJob, removeJob]);
}
