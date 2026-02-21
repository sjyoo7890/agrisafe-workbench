/* ── 모델 버전 상세 페이지 ────────────────────────────── */

import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { Card, Typography, Button, Space, Statistic, Row, Col, Spin, Table, Descriptions, Tag, message } from "antd";
import { ArrowLeftOutlined, TrophyOutlined, RocketOutlined, ArrowUpOutlined } from "@ant-design/icons";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { modelApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import type { MLModel, ModelVersion } from "../../types";

const { Title, Text } = Typography;

/** 승격 대상 매핑 */
const PROMOTE_TARGET: Record<string, string> = {
  draft: "staging",
  staging: "production",
};

const PROMOTE_LABEL: Record<string, string> = {
  draft: "Staging으로 승격",
  staging: "Production으로 승격",
};

/** 차트 색상 팔레트 */
const CHART_COLORS = ["#1F4E79", "#2E75B6", "#41A3E0", "#78C0E0", "#9BD4E4", "#BFE4F0"];

interface Artifact {
  id: string;
  name: string;
  file_size: number;
  artifact_type: string;
  storage_path?: string;
  created_at?: string;
}

interface ComparisonResult {
  versions: ModelVersion[];
  best_version_id?: string;
  metrics_comparison?: Record<string, Record<string, number>>;
}

export default function ModelVersionDetail() {
  const { modelId, versionId } = useParams<{ modelId: string; versionId: string }>();
  const navigate = useNavigate();

  const [model, setModel] = useState<MLModel | null>(null);
  const [version, setVersion] = useState<ModelVersion | null>(null);
  const [allVersions, setAllVersions] = useState<ModelVersion[]>([]);
  const [artifacts, setArtifacts] = useState<Artifact[]>([]);
  const [loading, setLoading] = useState(true);
  const [promoting, setPromoting] = useState(false);

  /* 비교 */
  const [comparing, setComparing] = useState(false);
  const [comparison, setComparison] = useState<ComparisonResult | null>(null);
  const [chartData, setChartData] = useState<Record<string, unknown>[]>([]);

  /* ── 데이터 로드 ── */
  useEffect(() => {
    if (!modelId || !versionId) return;

    const load = async () => {
      setLoading(true);
      try {
        const [modelRes, versionsRes, artifactsRes] = await Promise.all([
          modelApi.get(modelId),
          modelApi.getVersions(modelId),
          modelApi.getArtifacts(modelId, versionId).catch(() => ({ data: [] })),
        ]);

        const m: MLModel = modelRes.data;
        setModel(m);

        const versions: ModelVersion[] = versionsRes.data.items ?? versionsRes.data ?? [];
        setAllVersions(versions);

        // 현재 버전 찾기
        const current =
          versionId === "latest"
            ? versions.reduce((a, b) => (a.version > b.version ? a : b), versions[0])
            : versions.find((v) => v.id === versionId) ?? null;
        setVersion(current);

        const arts: Artifact[] = artifactsRes.data.items ?? artifactsRes.data ?? [];
        setArtifacts(arts);
      } catch {
        message.error("모델 정보를 불러오지 못했습니다.");
      } finally {
        setLoading(false);
      }
    };

    load();
  }, [modelId, versionId]);

  /* ── 승격 ── */
  const handlePromote = async () => {
    if (!model || !PROMOTE_TARGET[model.status]) return;
    setPromoting(true);
    try {
      const target = PROMOTE_TARGET[model.status];
      await modelApi.promote(model.id, target);
      message.success(`${model.name}이(가) ${target}으로 승격되었습니다.`);
      // 모델 정보 새로고침
      const { data } = await modelApi.get(model.id);
      setModel(data);
    } catch {
      message.error("승격에 실패했습니다.");
    } finally {
      setPromoting(false);
    }
  };

  /* ── 버전 비교 ── */
  const handleCompare = async () => {
    if (!modelId) return;
    setComparing(true);
    try {
      const { data } = await modelApi.compareVersions(modelId);
      const result: ComparisonResult = data;
      setComparison(result);

      // 차트 데이터 변환: metrics_comparison 또는 versions 기반
      if (result.metrics_comparison) {
        // { metric_name: { version_id: value } } 형태
        const metricNames = Object.keys(result.metrics_comparison);
        const cd = metricNames.map((metric) => {
          const row: Record<string, unknown> = { metric };
          const versionValues = result.metrics_comparison![metric];
          Object.entries(versionValues).forEach(([vid, val]) => {
            const ver = allVersions.find((v) => v.id === vid);
            const label = ver ? `v${ver.version}` : vid.slice(0, 6);
            row[label] = val;
          });
          return row;
        });
        setChartData(cd);
      } else {
        // versions 배열에서 직접 metrics 추출
        const versionsWithMetrics = (result.versions ?? allVersions).filter(
          (v) => v.metrics && Object.keys(v.metrics).length > 0,
        );
        const allMetricKeys = new Set<string>();
        versionsWithMetrics.forEach((v) => {
          if (v.metrics) Object.keys(v.metrics).forEach((k) => allMetricKeys.add(k));
        });

        const cd = Array.from(allMetricKeys).map((metric) => {
          const row: Record<string, unknown> = { metric };
          versionsWithMetrics.forEach((v) => {
            row[`v${v.version}`] = v.metrics?.[metric] ?? 0;
          });
          return row;
        });
        setChartData(cd);
      }
    } catch {
      message.error("버전 비교에 실패했습니다.");
    } finally {
      setComparing(false);
    }
  };

  /* ── 파일 크기 포맷 ── */
  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
    return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
  };

  /* ── 차트에서 버전 라벨 추출 ── */
  const getVersionKeys = (): string[] => {
    if (chartData.length === 0) return [];
    return Object.keys(chartData[0]).filter((k) => k !== "metric");
  };

  /* ── 아티팩트 테이블 컬럼 ── */
  const artifactColumns = [
    {
      title: "파일명",
      dataIndex: "name",
      key: "name",
      render: (name: string) => <Text strong>{name}</Text>,
    },
    {
      title: "유형",
      dataIndex: "artifact_type",
      key: "artifact_type",
      render: (t: string) => <Tag>{t}</Tag>,
    },
    {
      title: "크기",
      dataIndex: "file_size",
      key: "file_size",
      render: (s: number) => formatSize(s),
    },
  ];

  /* ── 로딩 ── */
  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <Spin size="large" tip="모델 정보 로딩 중..." />
      </div>
    );
  }

  if (!model || !version) {
    return (
      <div className="p-6">
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/registry")}>
          목록으로 돌아가기
        </Button>
        <div className="mt-8 text-center">
          <Text type="secondary">모델 또는 버전 정보를 찾을 수 없습니다.</Text>
        </div>
      </div>
    );
  }

  const canPromote = !!PROMOTE_TARGET[model.status];
  const versionKeys = getVersionKeys();

  return (
    <div className="p-6">
      {/* ── 뒤로가기 + 제목 ── */}
      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <Space>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/registry")}>
            목록
          </Button>
          <Title level={3} className="!mb-0" style={{ color: "#1F4E79" }}>
            {model.name} — v{version.version}
          </Title>
          <StatusBadge status={model.status} />
        </Space>

        <Space>
          {canPromote && (
            <Button
              type="primary"
              ghost
              icon={<ArrowUpOutlined />}
              loading={promoting}
              style={{ borderColor: "#1F4E79", color: "#1F4E79" }}
              onClick={handlePromote}
            >
              {PROMOTE_LABEL[model.status]}
            </Button>
          )}
          <Button
            type="primary"
            icon={<RocketOutlined />}
            style={{ background: "#1F4E79", borderColor: "#1F4E79" }}
            onClick={() => navigate(`/deployments/create?modelId=${model.id}&versionId=${version.id}`)}
          >
            배포하기
          </Button>
        </Space>
      </div>

      {/* ── 버전 정보 카드 ── */}
      <Card className="mb-6" title="버전 정보">
        <Descriptions column={{ xs: 1, sm: 2, lg: 3 }} bordered size="small">
          <Descriptions.Item label="버전">v{version.version}</Descriptions.Item>
          <Descriptions.Item label="모델 상태">
            <StatusBadge status={model.status} size="small" />
          </Descriptions.Item>
          <Descriptions.Item label="프레임워크">
            <Tag color="blue">{model.framework}</Tag>
          </Descriptions.Item>
          {model.architecture && (
            <Descriptions.Item label="아키텍처">
              <Tag color="volcano">{model.architecture}</Tag>
            </Descriptions.Item>
          )}
          <Descriptions.Item label="저장 경로">
            <Text code className="text-xs">
              {version.storage_path}
            </Text>
          </Descriptions.Item>
          <Descriptions.Item label="생성일">
            {new Date(version.created_at).toLocaleString("ko-KR")}
          </Descriptions.Item>
          {version.description && (
            <Descriptions.Item label="설명" span={3}>
              {version.description}
            </Descriptions.Item>
          )}
        </Descriptions>
      </Card>

      {/* ── 메트릭 카드 ── */}
      {version.metrics && Object.keys(version.metrics).length > 0 && (
        <Card className="mb-6" title="주요 메트릭">
          <Row gutter={[16, 16]}>
            {Object.entries(version.metrics).map(([key, val]) => (
              <Col key={key} xs={12} sm={8} md={6}>
                <Statistic
                  title={key}
                  value={typeof val === "number" ? val : Number(val)}
                  precision={4}
                  valueStyle={{ color: "#1F4E79", fontWeight: 600 }}
                />
              </Col>
            ))}
          </Row>
        </Card>
      )}

      {/* ── 버전 비교 ── */}
      <Card
        className="mb-6"
        title="버전 비교"
        extra={
          <Button
            type="primary"
            style={{ background: "#1F4E79", borderColor: "#1F4E79" }}
            loading={comparing}
            onClick={handleCompare}
            disabled={allVersions.length < 2}
          >
            버전 비교
          </Button>
        }
      >
        {comparison && chartData.length > 0 ? (
          <>
            {/* 최우수 버전 하이라이트 */}
            {comparison.best_version_id && (
              <div
                className="mb-4 flex items-center gap-2 rounded-lg px-4 py-3"
                style={{ background: "#F0F7FF", border: "1px solid #1F4E79" }}
              >
                <TrophyOutlined style={{ color: "#D4A017", fontSize: 20 }} />
                <Text strong style={{ color: "#1F4E79" }}>
                  최우수 버전:{" "}
                  {(() => {
                    const best = allVersions.find((v) => v.id === comparison.best_version_id);
                    return best ? `v${best.version}` : comparison.best_version_id;
                  })()}
                </Text>
              </div>
            )}

            {/* 비교 차트 */}
            <ResponsiveContainer width="100%" height={360}>
              <BarChart data={chartData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                {versionKeys.map((vk, i) => (
                  <Bar
                    key={vk}
                    dataKey={vk}
                    name={vk}
                    fill={CHART_COLORS[i % CHART_COLORS.length]}
                    radius={[4, 4, 0, 0]}
                  />
                ))}
              </BarChart>
            </ResponsiveContainer>
          </>
        ) : (
          <Text type="secondary">
            {allVersions.length < 2
              ? "비교하려면 2개 이상의 버전이 필요합니다."
              : "\"버전 비교\" 버튼을 클릭하여 버전 간 메트릭을 비교하세요."}
          </Text>
        )}
      </Card>

      {/* ── 아티팩트 목록 ── */}
      <Card className="mb-6" title="아티팩트">
        {artifacts.length > 0 ? (
          <Table
            dataSource={artifacts}
            columns={artifactColumns}
            rowKey="id"
            pagination={false}
            size="small"
          />
        ) : (
          <Text type="secondary">등록된 아티팩트가 없습니다.</Text>
        )}
      </Card>
    </div>
  );
}
