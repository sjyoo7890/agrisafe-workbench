/* ── 대시보드 페이지 ──────────────────────────────────── */

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Card, Col, Row, Statistic, Button, List, Progress, Typography, Space, Tag,
} from "antd";
import {
  DatabaseOutlined, ExperimentOutlined, RocketOutlined,
  ThunderboltOutlined, PlusOutlined, UploadOutlined, PlayCircleOutlined,
} from "@ant-design/icons";
import {
  PieChart, Pie, Cell, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
} from "recharts";
import { useTrainingStore } from "../../store";
import StatusBadge from "../../components/common/StatusBadge";
import api from "../../services/api";

const { Title } = Typography;

const ACCIDENT_COLORS: Record<string, string> = {
  추락: "#1F4E79", 끼임: "#2E75B6", 온열질환: "#FF6B35",
  전기화재: "#FF4D4F", 차량전복: "#FAAD14", 충돌: "#722ED1", 질식: "#13C2C2",
};

const accidentData = [
  { name: "추락", value: 2340 },
  { name: "끼임", value: 1850 },
  { name: "온열질환", value: 1200 },
  { name: "전기화재", value: 980 },
  { name: "차량전복", value: 760 },
  { name: "충돌", value: 540 },
  { name: "질식", value: 320 },
];

const recentMetrics = [
  { name: "추락 감지", accuracy: 94.2, f1: 92.1 },
  { name: "끼임 감지", accuracy: 91.5, f1: 89.8 },
  { name: "온열질환", accuracy: 96.3, f1: 95.0 },
  { name: "전기화재", accuracy: 88.7, f1: 86.4 },
  { name: "차량전복", accuracy: 93.1, f1: 91.2 },
];

export default function Dashboard() {
  const navigate = useNavigate();
  const activeJobs = useTrainingStore((s) => s.activeJobs);
  const [stats, setStats] = useState({ datasets: 0, models: 0, experiments: 0, deployments: 0 });

  useEffect(() => {
    // 통계 로드 (간소화)
    Promise.allSettled([
      api.get("/datasets", { params: { page: 1, size: 1 } }),
      api.get("/models", { params: { page: 1, size: 1 } }),
      api.get("/experiments", { params: { page: 1, size: 1 } }),
      api.get("/deployments", { params: { page: 1, size: 1 } }),
    ]).then(([d, m, e, dp]) => {
      setStats({
        datasets: d.status === "fulfilled" ? d.value.data.total : 0,
        models: m.status === "fulfilled" ? m.value.data.total : 0,
        experiments: e.status === "fulfilled" ? e.value.data.total : 0,
        deployments: dp.status === "fulfilled" ? dp.value.data.total : 0,
      });
    });
  }, []);

  const jobEntries = Object.entries(activeJobs);

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <Title level={3} className="!mb-0">대시보드</Title>
        <Space>
          <Button icon={<UploadOutlined />} onClick={() => navigate("/data")}>데이터 업로드</Button>
          <Button icon={<PlusOutlined />} onClick={() => navigate("/experiments")}>새 실험</Button>
          <Button type="primary" icon={<PlayCircleOutlined />} onClick={() => navigate("/training")}>
            학습 실행
          </Button>
        </Space>
      </div>

      {/* 요약 통계 카드 */}
      <Row gutter={[16, 16]}>
        <Col xs={12} sm={6}>
          <Card hoverable onClick={() => navigate("/data")}>
            <Statistic title="데이터셋" value={stats.datasets} prefix={<DatabaseOutlined />} />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card hoverable onClick={() => navigate("/models")}>
            <Statistic title="모델" value={stats.models} prefix={<ExperimentOutlined />} />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card hoverable onClick={() => navigate("/experiments")}>
            <Statistic title="실험" value={stats.experiments} prefix={<ThunderboltOutlined />} />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card hoverable onClick={() => navigate("/deployments")}>
            <Statistic title="배포" value={stats.deployments} prefix={<RocketOutlined />} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} className="mt-4">
        {/* 실행 중인 학습 작업 */}
        <Col xs={24} lg={14}>
          <Card title="실행 중인 학습 작업" extra={<Tag color="blue">{jobEntries.length}개</Tag>}>
            {jobEntries.length === 0 ? (
              <div className="text-center py-8 text-gray-400">실행 중인 학습 작업이 없습니다</div>
            ) : (
              <List
                dataSource={jobEntries}
                renderItem={([id, job]) => (
                  <List.Item
                    extra={
                      <Button size="small" onClick={() => navigate(`/training/monitor/${id}`)}>
                        모니터링
                      </Button>
                    }
                  >
                    <List.Item.Meta
                      title={
                        <Space>
                          <span className="pulse-dot inline-block w-2 h-2 rounded-full bg-blue-500" />
                          {job.message}
                        </Space>
                      }
                      description={
                        <div>
                          <Progress
                            percent={job.progress}
                            size="small"
                            status="active"
                            strokeColor="#1F4E79"
                          />
                          <span className="text-xs text-gray-500">
                            Epoch {job.current_epoch}/{job.total_epochs}
                          </span>
                        </div>
                      }
                    />
                  </List.Item>
                )}
              />
            )}
          </Card>
        </Col>

        {/* 사고유형별 데이터 분포 */}
        <Col xs={24} lg={10}>
          <Card title="사고유형별 데이터 분포">
            <ResponsiveContainer width="100%" height={280}>
              <PieChart>
                <Pie
                  data={accidentData}
                  cx="50%"
                  cy="50%"
                  outerRadius={90}
                  innerRadius={50}
                  dataKey="value"
                  label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
                  labelLine={false}
                >
                  {accidentData.map((entry) => (
                    <Cell key={entry.name} fill={ACCIDENT_COLORS[entry.name] || "#999"} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </Card>
        </Col>
      </Row>

      {/* 최근 실험 결과 */}
      <Card title="최근 실험 결과 요약" className="mt-4">
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={recentMetrics} layout="vertical" margin={{ left: 80 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis type="number" domain={[80, 100]} />
            <YAxis type="category" dataKey="name" />
            <Tooltip />
            <Bar dataKey="accuracy" name="Accuracy" fill="#1F4E79" barSize={16} />
            <Bar dataKey="f1" name="F1-Score" fill="#2E75B6" barSize={16} />
          </BarChart>
        </ResponsiveContainer>
      </Card>
    </div>
  );
}
