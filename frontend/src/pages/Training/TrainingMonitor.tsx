/* ── 실시간 학습 모니터링 대시보드 (WebSocket 기반) ──── */

import { useState, useRef, useCallback } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Card, Row, Col, Typography, Progress, Button, Space, Statistic, Tag, Tooltip,
} from "antd";
import {
  PauseCircleOutlined, ArrowLeftOutlined, WifiOutlined, DisconnectOutlined,
} from "@ant-design/icons";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip as RTooltip, Legend,
  ResponsiveContainer,
} from "recharts";
import {
  useWebSocket,
  type MetricUpdateData,
  type GPUStatusData,
  type LogData,
  type StatusChangeData,
} from "../../hooks/useWebSocket";
import type { EpochMetric } from "../../types";

const { Title, Text } = Typography;

/** 학습 상태 태그 색상 */
const STATUS_COLOR: Record<string, string> = {
  running: "processing",
  completed: "success",
  failed: "error",
  stopped: "warning",
  pending: "default",
};

export default function TrainingMonitor() {
  const { taskId } = useParams<{ taskId: string }>();
  const navigate = useNavigate();

  // ── 상태 ──────────────────────────────────────────
  const [status, setStatus] = useState<string>("pending");
  const [statusMsg, setStatusMsg] = useState("대기 중...");
  const [metrics, setMetrics] = useState<EpochMetric[]>([]);
  const [currentMetrics, setCurrentMetrics] = useState<MetricUpdateData | null>(null);
  const [gpu, setGpu] = useState<GPUStatusData | null>(null);
  const [logs, setLogs] = useState<string[]>([]);
  const [finished, setFinished] = useState(false);
  const [epochTimes, setEpochTimes] = useState<number[]>([]);

  const logRef = useRef<HTMLDivElement>(null);
  const lastEpochTime = useRef<number>(Date.now());

  // ── 로그 추가 헬퍼 ─────────────────────────────────
  const addLog = useCallback((level: string, msg: string) => {
    const ts = new Date().toLocaleTimeString("ko-KR");
    const prefix = level === "error" ? "❌ " : level === "warning" ? "⚠️ " : "";
    setLogs((prev) => [...prev.slice(-200), `[${ts}] ${prefix}${msg}`]);
    setTimeout(() => logRef.current?.scrollTo(0, logRef.current.scrollHeight), 50);
  }, []);

  // ── WebSocket 핸들러 ──────────────────────────────
  const onMetricUpdate = useCallback((data: MetricUpdateData) => {
    setCurrentMetrics(data);

    // 에포크별 시간 기록
    const now = Date.now();
    const elapsed = (now - lastEpochTime.current) / 1000;
    lastEpochTime.current = now;
    if (data.epoch > 1) {
      setEpochTimes((prev) => [...prev, elapsed]);
    }

    // Append 모드: 기존 메트릭 배열에 추가 (중복 방지)
    setMetrics((prev) => {
      if (prev.some((m) => m.epoch === data.epoch)) return prev;
      return [...prev, {
        epoch: data.epoch,
        train_loss: data.train_loss,
        val_loss: data.val_loss,
        val_accuracy: data.val_accuracy,
        val_f1_macro: data.val_f1,
      }];
    });
  }, []);

  const onGPUStatus = useCallback((data: GPUStatusData) => {
    setGpu(data);
  }, []);

  const onLog = useCallback((data: LogData) => {
    addLog(data.level, data.message);
  }, [addLog]);

  const onStatusChange = useCallback((data: StatusChangeData) => {
    setStatus(data.status);
    setStatusMsg(data.message);
    if (data.status === "completed" || data.status === "failed" || data.status === "stopped") {
      setFinished(true);
    }
    addLog(data.status === "failed" ? "error" : "info", data.message);
  }, [addLog]);

  // ── WebSocket 연결 ─────────────────────────────────
  const wsUrl = taskId ? `/api/v1/ws/training/${taskId}` : null;

  const { connected, retryCount, send, reconnect } = useWebSocket(wsUrl, {
    onMetricUpdate,
    onGPUStatus,
    onLog,
    onStatusChange,
  });

  // ── 학습 중단 ──────────────────────────────────────
  const handleStop = () => {
    send({ action: "stop" });
  };

  // ── 예상 잔여 시간 계산 ─────────────────────────────
  const currentEpoch = currentMetrics?.epoch || 0;
  const totalEpochs = metrics.length > 0 ? Math.max(...metrics.map((m) => m.epoch), currentEpoch) : 0;
  const progressPct = totalEpochs > 0 ? Math.round((currentEpoch / totalEpochs) * 100) : 0;

  const estimatedRemaining = (() => {
    if (epochTimes.length === 0 || finished) return "-";
    const avgTime = epochTimes.reduce((a, b) => a + b, 0) / epochTimes.length;
    const remaining = Math.max(0, (totalEpochs || 100) - currentEpoch) * avgTime;
    if (remaining < 60) return `${Math.round(remaining)}초`;
    if (remaining < 3600) return `${Math.floor(remaining / 60)}분 ${Math.round(remaining % 60)}초`;
    return `${Math.floor(remaining / 3600)}시간 ${Math.floor((remaining % 3600) / 60)}분`;
  })();

  // ── GPU 메모리 % ───────────────────────────────────
  const gpuMemPct = gpu && gpu.memory_total > 0
    ? Math.round((gpu.memory_used / gpu.memory_total) * 100)
    : 0;

  return (
    <div>
      {/* 헤더 */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/training/history")} />
          <Title level={3} className="!mb-0">학습 모니터링</Title>
          <Tag color={STATUS_COLOR[status] || "default"}>{status.toUpperCase()}</Tag>
          <Tooltip title={connected ? "WebSocket 연결됨" : `재연결 시도 ${retryCount}회`}>
            {connected
              ? <WifiOutlined style={{ color: "#52C41A", fontSize: 16 }} />
              : <DisconnectOutlined style={{ color: "#FF4D4F", fontSize: 16 }} onClick={reconnect} />
            }
          </Tooltip>
        </div>
        <Space>
          {!connected && !finished && (
            <Button size="small" onClick={reconnect}>재연결</Button>
          )}
          {!finished && (
            <Button icon={<PauseCircleOutlined />} danger onClick={handleStop}>
              학습 중단
            </Button>
          )}
        </Space>
      </div>

      {/* 진행 상태 + GPU 모니터 */}
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={gpu ? 16 : 24}>
          <Card>
            <div className="flex items-center justify-between mb-4">
              <Text className="text-lg font-medium">{statusMsg}</Text>
              <Space size="large">
                <Statistic title="Epoch" value={`${currentEpoch} / ${totalEpochs || "?"}`} />
                <Statistic title="예상 잔여" value={estimatedRemaining} />
                {currentMetrics?.learning_rate != null && (
                  <Statistic title="Learning Rate" value={currentMetrics.learning_rate.toExponential(2)} />
                )}
              </Space>
            </div>
            <Progress
              percent={finished ? 100 : progressPct}
              status={finished ? (status === "completed" ? "success" : "exception") : "active"}
              strokeColor={{ "0%": "#1F4E79", "100%": "#52C41A" }}
            />
          </Card>
        </Col>

        {/* GPU 모니터 카드 */}
        {gpu && (
          <Col xs={24} lg={8}>
            <Card title="GPU 상태" size="small">
              <Row gutter={[8, 12]}>
                <Col span={12}>
                  <div className="text-center">
                    <Progress
                      type="circle"
                      percent={gpu.gpu_util}
                      size={72}
                      strokeColor={gpu.gpu_util > 90 ? "#FF4D4F" : gpu.gpu_util > 70 ? "#FAAD14" : "#52C41A"}
                    />
                    <div className="mt-1 text-xs text-gray-500">GPU 사용률</div>
                  </div>
                </Col>
                <Col span={12}>
                  <div className="text-center">
                    <Progress
                      type="circle"
                      percent={gpuMemPct}
                      size={72}
                      format={() => `${(gpu.memory_used / 1024).toFixed(1)}G`}
                      strokeColor={gpuMemPct > 90 ? "#FF4D4F" : gpuMemPct > 70 ? "#FAAD14" : "#52C41A"}
                    />
                    <div className="mt-1 text-xs text-gray-500">
                      VRAM ({(gpu.memory_used / 1024).toFixed(1)}/{(gpu.memory_total / 1024).toFixed(1)}GB)
                    </div>
                  </div>
                </Col>
                {gpu.temperature > 0 && (
                  <Col span={24}>
                    <Statistic
                      title="온도"
                      value={gpu.temperature}
                      suffix="°C"
                      valueStyle={{
                        fontSize: 18,
                        color: gpu.temperature > 85 ? "#FF4D4F" : gpu.temperature > 70 ? "#FAAD14" : "#52C41A",
                      }}
                    />
                  </Col>
                )}
              </Row>
            </Card>
          </Col>
        )}
      </Row>

      {/* 현재 메트릭 요약 */}
      {currentMetrics && (
        <Card size="small" className="mt-4">
          <Row gutter={[16, 8]}>
            <Col xs={12} sm={6} md={4}>
              <Statistic title="Train Loss" value={currentMetrics.train_loss} precision={4} valueStyle={{ fontSize: 16 }} />
            </Col>
            <Col xs={12} sm={6} md={4}>
              <Statistic title="Val Loss" value={currentMetrics.val_loss} precision={4} valueStyle={{ fontSize: 16 }} />
            </Col>
            <Col xs={12} sm={6} md={4}>
              <Statistic title="Val Accuracy" value={currentMetrics.val_accuracy} precision={4} valueStyle={{ fontSize: 16 }} />
            </Col>
            <Col xs={12} sm={6} md={4}>
              <Statistic title="Val F1" value={currentMetrics.val_f1} precision={4} valueStyle={{ fontSize: 16 }} />
            </Col>
            <Col xs={12} sm={6} md={4}>
              <Statistic title="LR" value={currentMetrics.learning_rate?.toExponential(2) || "-"} valueStyle={{ fontSize: 16 }} />
            </Col>
            <Col xs={12} sm={6} md={4}>
              <Statistic
                title="에포크 속도"
                value={epochTimes.length > 0 ? `${(epochTimes[epochTimes.length - 1]).toFixed(1)}s` : "-"}
                valueStyle={{ fontSize: 16 }}
              />
            </Col>
          </Row>
        </Card>
      )}

      {/* 실시간 차트 */}
      <Row gutter={[16, 16]} className="mt-4">
        <Col xs={24} lg={12}>
          <Card title="Loss 곡선" size="small">
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={metrics}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="epoch" />
                <YAxis />
                <RTooltip />
                <Legend />
                <Line
                  type="monotone" dataKey="train_loss" stroke="#1F4E79"
                  name="Train Loss" dot={false} strokeWidth={2}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone" dataKey="val_loss" stroke="#FF4D4F"
                  name="Val Loss" dot={false} strokeWidth={2}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card title="Accuracy / F1" size="small">
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={metrics}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="epoch" />
                <YAxis domain={[0, 1]} />
                <RTooltip />
                <Legend />
                <Line
                  type="monotone" dataKey="val_accuracy" stroke="#52C41A"
                  name="Val Accuracy" dot={false} strokeWidth={2}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone" dataKey="val_f1_macro" stroke="#FAAD14"
                  name="Val F1-Macro" dot={false} strokeWidth={2}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </Card>
        </Col>
      </Row>

      {/* 로그 콘솔 */}
      <Card title="로그" size="small" className="mt-4" extra={
        <Tag color={connected ? "green" : "red"}>{connected ? "LIVE" : "OFFLINE"}</Tag>
      }>
        <div ref={logRef} className="log-console">
          {logs.map((log, i) => (
            <div key={i} className={log.includes("❌") ? "text-red-400" : log.includes("⚠️") ? "text-yellow-400" : ""}>
              {log}
            </div>
          ))}
          {logs.length === 0 && <div className="text-gray-500">로그 대기 중...</div>}
        </div>
      </Card>
    </div>
  );
}
