/* ── 배포 대시보드 페이지 ──────────────────────────────── */

import { useEffect, useState, useCallback, useRef } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Card, Typography, Button, Space, Statistic, Row, Col, Spin, message, Popconfirm, Tag,
} from "antd";
import {
  ArrowLeftOutlined, StopOutlined, PlayCircleOutlined, DeleteOutlined, CopyOutlined,
} from "@ant-design/icons";
import {
  LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from "recharts";
import { deploymentApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import type { Deployment } from "../../types";

const { Title, Text } = Typography;

const PRIMARY = "#1F4E79";

interface DeploymentMetrics {
  total_requests: number;
  avg_latency_ms: number;
  error_rate: number;
  uptime_percent: number;
  request_volume: { time: string; count: number }[];
  latency_distribution: { range: string; count: number }[];
}

export default function DeploymentDashboard() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [deployment, setDeployment] = useState<Deployment | null>(null);
  const [metrics, setMetrics] = useState<DeploymentMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  /* ── 배포 정보 조회 ── */
  const fetchDeployment = useCallback(async () => {
    if (!id) return;
    try {
      const res = await deploymentApi.get(id);
      setDeployment(res.data);
    } catch {
      message.error("배포 정보 조회 실패");
    }
  }, [id]);

  /* ── 메트릭 조회 ── */
  const fetchMetrics = useCallback(async () => {
    if (!id) return;
    try {
      const res = await deploymentApi.getMetrics(id);
      setMetrics(res.data);
    } catch {
      /* 메트릭 실패는 조용히 무시 */
    }
  }, [id]);

  /* ── 초기 로드 ── */
  useEffect(() => {
    const init = async () => {
      setLoading(true);
      await Promise.all([fetchDeployment(), fetchMetrics()]);
      setLoading(false);
    };
    init();
  }, [fetchDeployment, fetchMetrics]);

  /* ── 자동 새로고침 (running 상태일 때 30초 간격) ── */
  useEffect(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }

    if (deployment?.status === "running") {
      intervalRef.current = setInterval(() => {
        fetchMetrics();
      }, 30_000);
    }

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [deployment?.status, fetchMetrics]);

  /* ── 상태 변경 (시작 / 중지) ── */
  const handleStatusChange = async (newStatus: string) => {
    if (!id) return;
    setActionLoading(true);
    try {
      await deploymentApi.updateStatus(id, newStatus);
      message.success(newStatus === "running" ? "배포가 시작되었습니다" : "배포가 중지되었습니다");
      await fetchDeployment();
    } catch {
      message.error("상태 변경 실패");
    } finally {
      setActionLoading(false);
    }
  };

  /* ── 삭제 ── */
  const handleDelete = async () => {
    if (!id) return;
    try {
      await deploymentApi.delete(id);
      message.success("배포가 삭제되었습니다");
      navigate("/deployments");
    } catch {
      message.error("배포 삭제 실패");
    }
  };

  /* ── 엔드포인트 복사 ── */
  const copyEndpoint = () => {
    if (!deployment?.endpoint_url) return;
    navigator.clipboard.writeText(deployment.endpoint_url);
    message.success("엔드포인트 URL이 복사되었습니다");
  };

  /* ── 로딩 ── */
  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Spin size="large" tip="배포 정보 로드 중..." />
      </div>
    );
  }

  if (!deployment) {
    return (
      <div className="text-center py-20">
        <Text type="secondary">배포 정보를 찾을 수 없습니다.</Text>
        <br />
        <Button className="mt-4" onClick={() => navigate("/deployments")}>
          목록으로 돌아가기
        </Button>
      </div>
    );
  }

  const isRunning = deployment.status === "running";

  return (
    <div className="space-y-6">
      {/* ── 헤더 ── */}
      <div className="flex items-center justify-between">
        <Space>
          <Button
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate("/deployments")}
          >
            목록
          </Button>
          <Title level={3} className="!mb-0">{deployment.name}</Title>
          <StatusBadge status={deployment.status} />
        </Space>

        <Space>
          {isRunning ? (
            <Button
              icon={<StopOutlined />}
              loading={actionLoading}
              onClick={() => handleStatusChange("stopped")}
              danger
            >
              중지
            </Button>
          ) : (
            <Button
              icon={<PlayCircleOutlined />}
              loading={actionLoading}
              onClick={() => handleStatusChange("running")}
              style={{ color: PRIMARY, borderColor: PRIMARY }}
            >
              시작
            </Button>
          )}
          <Popconfirm
            title="배포 삭제"
            description="이 배포를 영구적으로 삭제하시겠습니까?"
            onConfirm={handleDelete}
            okText="삭제"
            cancelText="취소"
            okButtonProps={{ danger: true }}
          >
            <Button danger icon={<DeleteOutlined />}>삭제</Button>
          </Popconfirm>
        </Space>
      </div>

      {/* ── 상태 카드 ── */}
      <Card
        className="border-l-4"
        style={{ borderLeftColor: PRIMARY }}
      >
        <Row gutter={[24, 16]}>
          <Col span={8}>
            <Text type="secondary" className="text-xs">배포 이름</Text>
            <div className="font-semibold text-base">{deployment.name}</div>
          </Col>
          <Col span={8}>
            <Text type="secondary" className="text-xs">모델 ID</Text>
            <div>
              <Tag color="blue">{deployment.model_id}</Tag>
              {deployment.model_version_id && (
                <Tag color="geekblue" className="ml-1">v{deployment.model_version_id}</Tag>
              )}
            </div>
          </Col>
          <Col span={8}>
            <Text type="secondary" className="text-xs">생성일</Text>
            <div className="text-sm">{new Date(deployment.created_at).toLocaleString("ko-KR")}</div>
          </Col>
          <Col span={24}>
            <Text type="secondary" className="text-xs">엔드포인트 URL</Text>
            <div className="flex items-center gap-2 mt-1">
              <code
                className="px-3 py-1 rounded text-sm flex-1"
                style={{ backgroundColor: "#f0f5ff", color: PRIMARY }}
              >
                {deployment.endpoint_url}
              </code>
              <Button
                type="text"
                icon={<CopyOutlined />}
                onClick={copyEndpoint}
                size="small"
              />
            </div>
          </Col>
        </Row>
      </Card>

      {/* ── 메트릭 요약 ── */}
      {metrics && (
        <>
          <Row gutter={16}>
            <Col span={6}>
              <Card>
                <Statistic
                  title="총 요청 수"
                  value={metrics.total_requests}
                  valueStyle={{ color: PRIMARY }}
                  suffix="건"
                />
              </Card>
            </Col>
            <Col span={6}>
              <Card>
                <Statistic
                  title="평균 지연 시간"
                  value={metrics.avg_latency_ms}
                  precision={1}
                  valueStyle={{ color: "#3498db" }}
                  suffix="ms"
                />
              </Card>
            </Col>
            <Col span={6}>
              <Card>
                <Statistic
                  title="오류율"
                  value={metrics.error_rate}
                  precision={2}
                  valueStyle={{ color: metrics.error_rate > 5 ? "#e74c3c" : "#27ae60" }}
                  suffix="%"
                />
              </Card>
            </Col>
            <Col span={6}>
              <Card>
                <Statistic
                  title="가동률"
                  value={metrics.uptime_percent}
                  precision={2}
                  valueStyle={{ color: "#27ae60" }}
                  suffix="%"
                />
              </Card>
            </Col>
          </Row>

          {/* ── 요청 볼륨 차트 ── */}
          <Card title="요청 볼륨 추이">
            <div style={{ width: "100%", height: 300 }}>
              <ResponsiveContainer>
                <LineChart data={metrics.request_volume}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e8e8e8" />
                  <XAxis
                    dataKey="time"
                    tick={{ fontSize: 12 }}
                    stroke="#999"
                  />
                  <YAxis
                    tick={{ fontSize: 12 }}
                    stroke="#999"
                  />
                  <Tooltip
                    contentStyle={{
                      borderRadius: 8,
                      border: `1px solid ${PRIMARY}`,
                    }}
                    labelFormatter={(label) => `시간: ${label}`}
                    formatter={(value: number) => [`${value}건`, "요청 수"]}
                  />
                  <Line
                    type="monotone"
                    dataKey="count"
                    stroke={PRIMARY}
                    strokeWidth={2}
                    dot={{ r: 3, fill: PRIMARY }}
                    activeDot={{ r: 5, fill: PRIMARY }}
                    name="요청 수"
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>

          {/* ── 지연 시간 분포 차트 ── */}
          <Card title="지연 시간 분포">
            <div style={{ width: "100%", height: 300 }}>
              <ResponsiveContainer>
                <BarChart data={metrics.latency_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e8e8e8" />
                  <XAxis
                    dataKey="range"
                    tick={{ fontSize: 12 }}
                    stroke="#999"
                  />
                  <YAxis
                    tick={{ fontSize: 12 }}
                    stroke="#999"
                  />
                  <Tooltip
                    contentStyle={{
                      borderRadius: 8,
                      border: `1px solid ${PRIMARY}`,
                    }}
                    formatter={(value: number) => [`${value}건`, "요청 수"]}
                  />
                  <Bar
                    dataKey="count"
                    fill={PRIMARY}
                    radius={[4, 4, 0, 0]}
                    name="요청 수"
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </>
      )}

      {/* ── 메트릭 없음 ── */}
      {!metrics && !loading && (
        <Card>
          <div className="text-center py-10 text-gray-400">
            메트릭 데이터가 없습니다. 배포가 실행 중일 때 자동으로 수집됩니다.
          </div>
        </Card>
      )}
    </div>
  );
}
