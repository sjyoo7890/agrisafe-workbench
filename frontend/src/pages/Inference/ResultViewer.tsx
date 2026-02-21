/* ── 추론 결과 뷰어 페이지 ─────────────────────────────── */

import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  Card, Table, Progress, Typography, Row, Col,
  Statistic, Button, Space, Spin, message, Tag, Empty,
} from "antd";
import {
  ArrowLeftOutlined, DownloadOutlined,
  BarChartOutlined, PieChartOutlined,
  CheckCircleOutlined, PercentageOutlined,
} from "@ant-design/icons";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, PieChart, Pie, Cell, Legend,
} from "recharts";
import { inferenceApi } from "../../services/api";

const { Title, Text } = Typography;

const PRIMARY = "#1F4E79";

const ACCIDENT_LABELS: Record<string, string> = {
  fall: "추락/넘어짐",
  entanglement: "끼임/감김",
  heat_illness: "온열질환",
  electrical_fire: "전기화재",
  vehicle_rollover: "차량전복",
  collision: "충돌",
  suffocation: "질식",
};

const PIE_COLORS = [
  "#1F4E79", "#e74c3c", "#2ecc71", "#f39c12",
  "#9b59b6", "#3498db", "#1abc9c", "#e67e22",
];

interface ResultItem {
  index: number;
  prediction: number;
  confidence: number;
  accident_type?: string;
}

interface JobResult {
  id: string;
  status: string;
  results?: ResultItem[];
  predictions?: number[];
  confidence?: number[];
  accident_types?: string[];
  created_at: string;
}

export default function ResultViewer() {
  const { jobId } = useParams<{ jobId: string }>();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState<JobResult | null>(null);

  /* ── 결과 로드 ── */
  useEffect(() => {
    if (!jobId) return;
    setLoading(true);
    inferenceApi.getJob(jobId)
      .then((res) => setData(res.data))
      .catch(() => message.error("결과를 불러올 수 없습니다"))
      .finally(() => setLoading(false));
  }, [jobId]);

  /* ── 결과를 통일된 형태로 변환 ── */
  const results: ResultItem[] = useMemo(() => {
    if (!data) return [];

    if (data.results && Array.isArray(data.results)) {
      return data.results.map((r, i) => ({
        index: r.index ?? i,
        prediction: r.prediction,
        confidence: r.confidence,
        accident_type: r.accident_type,
      }));
    }

    if (data.predictions) {
      return data.predictions.map((pred, i) => ({
        index: i,
        prediction: pred,
        confidence: data.confidence?.[i] ?? 0,
        accident_type: data.accident_types?.[i],
      }));
    }

    return [];
  }, [data]);

  /* ── 통계 계산 ── */
  const totalCount = results.length;
  const avgConfidence = totalCount > 0
    ? results.reduce((s, r) => s + r.confidence, 0) / totalCount
    : 0;

  /* ── 사고 유형 분포 ── */
  const accidentDistribution = useMemo(() => {
    const map: Record<string, number> = {};
    results.forEach((r) => {
      const key = r.accident_type || `Class ${r.prediction}`;
      map[key] = (map[key] || 0) + 1;
    });
    return Object.entries(map).map(([name, value]) => ({
      name: ACCIDENT_LABELS[name] || name,
      value,
    }));
  }, [results]);

  /* ── 신뢰도 분포 히스토그램 데이터 ── */
  const confidenceHistogram = useMemo(() => {
    const bins = Array.from({ length: 10 }, (_, i) => ({
      range: `${(i * 10)}~${(i + 1) * 10}%`,
      count: 0,
      min: i * 0.1,
      max: (i + 1) * 0.1,
    }));
    results.forEach((r) => {
      const idx = Math.min(Math.floor(r.confidence * 10), 9);
      bins[idx].count += 1;
    });
    return bins;
  }, [results]);

  /* ── CSV 다운로드 ── */
  const handleDownloadCSV = () => {
    if (results.length === 0) return;

    const header = "index,prediction,confidence,accident_type";
    const rows = results.map(
      (r) => `${r.index},${r.prediction},${r.confidence.toFixed(4)},${r.accident_type ?? ""}`
    );
    const csv = [header, ...rows].join("\n");
    const blob = new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `inference_result_${jobId}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    message.success("CSV 파일이 다운로드되었습니다");
  };

  /* ── 테이블 컬럼 ── */
  const columns = [
    {
      title: "번호",
      dataIndex: "index",
      key: "index",
      width: 80,
      sorter: (a: ResultItem, b: ResultItem) => a.index - b.index,
    },
    {
      title: "예측",
      dataIndex: "prediction",
      key: "prediction",
      width: 100,
      render: (v: number) => <Tag color="blue">Class {v}</Tag>,
      sorter: (a: ResultItem, b: ResultItem) => a.prediction - b.prediction,
    },
    {
      title: "신뢰도",
      dataIndex: "confidence",
      key: "confidence",
      width: 200,
      render: (v: number) => (
        <Progress
          percent={Math.round(v * 100)}
          size="small"
          strokeColor={v >= 0.8 ? "#52c41a" : v >= 0.5 ? PRIMARY : "#faad14"}
        />
      ),
      sorter: (a: ResultItem, b: ResultItem) => a.confidence - b.confidence,
    },
    {
      title: "사고 유형",
      dataIndex: "accident_type",
      key: "accident_type",
      width: 140,
      render: (v: string | undefined) =>
        v ? (
          <Tag color={PRIMARY}>{ACCIDENT_LABELS[v] || v}</Tag>
        ) : (
          <Text type="secondary">-</Text>
        ),
      filters: accidentDistribution.map((d) => ({ text: d.name, value: d.name })),
      onFilter: (value: unknown, record: ResultItem) =>
        (ACCIDENT_LABELS[record.accident_type ?? ""] || record.accident_type || "") === value,
    },
  ];

  /* ── 렌더 ── */
  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <Spin size="large" tip="결과 로딩 중..." />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="text-center py-24">
        <Empty description="결과를 찾을 수 없습니다" />
        <Button className="mt-4" onClick={() => navigate("/inference/batch")}>
          배치 추론으로 돌아가기
        </Button>
      </div>
    );
  }

  return (
    <div>
      {/* ── 헤더 ── */}
      <div className="flex items-center justify-between mb-6">
        <Space>
          <Button
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate("/inference/batch")}
          >
            돌아가기
          </Button>
          <Title level={3} className="!mb-0">
            추론 결과
          </Title>
          <Text type="secondary" className="text-xs font-mono">
            {jobId}
          </Text>
        </Space>
        <Button
          type="primary"
          icon={<DownloadOutlined />}
          onClick={handleDownloadCSV}
          disabled={results.length === 0}
          style={{ backgroundColor: PRIMARY, borderColor: PRIMARY }}
        >
          CSV 다운로드
        </Button>
      </div>

      {/* ── 요약 카드 ── */}
      <Row gutter={[16, 16]} className="mb-6">
        <Col xs={24} sm={8}>
          <Card>
            <Statistic
              title="전체 예측 수"
              value={totalCount}
              prefix={<CheckCircleOutlined style={{ color: PRIMARY }} />}
              valueStyle={{ color: PRIMARY }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={8}>
          <Card>
            <Statistic
              title="평균 신뢰도"
              value={Math.round(avgConfidence * 100)}
              suffix="%"
              prefix={<PercentageOutlined style={{ color: PRIMARY }} />}
              valueStyle={{ color: avgConfidence >= 0.7 ? "#52c41a" : "#faad14" }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={8}>
          <Card>
            <Statistic
              title="사고 유형 수"
              value={accidentDistribution.length}
              prefix={<BarChartOutlined style={{ color: PRIMARY }} />}
              valueStyle={{ color: PRIMARY }}
            />
          </Card>
        </Col>
      </Row>

      {/* ── 차트 ── */}
      <Row gutter={[24, 24]} className="mb-6">
        {/* 신뢰도 분포 히스토그램 */}
        <Col xs={24} lg={14}>
          <Card
            title={
              <Space>
                <BarChartOutlined style={{ color: PRIMARY }} />
                <span>신뢰도 분포</span>
              </Space>
            }
          >
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={confidenceHistogram}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="range" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} />
                <Tooltip
                  formatter={(v: number) => [`${v}건`, "건수"]}
                  labelFormatter={(l) => `신뢰도: ${l}`}
                />
                <Bar dataKey="count" fill={PRIMARY} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </Card>
        </Col>

        {/* 사고 유형 파이 차트 */}
        <Col xs={24} lg={10}>
          <Card
            title={
              <Space>
                <PieChartOutlined style={{ color: PRIMARY }} />
                <span>사고 유형 분포</span>
              </Space>
            }
          >
            {accidentDistribution.length > 0 ? (
              <ResponsiveContainer width="100%" height={300}>
                <PieChart>
                  <Pie
                    data={accidentDistribution}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    outerRadius={100}
                    label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
                    labelLine
                  >
                    {accidentDistribution.map((_, idx) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(v: number) => [`${v}건`, "건수"]} />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <Empty description="사고 유형 데이터 없음" />
            )}
          </Card>
        </Col>
      </Row>

      {/* ── 결과 테이블 ── */}
      <Card title="상세 결과">
        <Table
          dataSource={results}
          columns={columns}
          rowKey="index"
          pagination={{ pageSize: 20, showSizeChanger: true, showTotal: (t) => `총 ${t}건` }}
          scroll={{ x: 600 }}
          locale={{ emptyText: <Empty description="결과 데이터가 없습니다" /> }}
        />
      </Card>
    </div>
  );
}
