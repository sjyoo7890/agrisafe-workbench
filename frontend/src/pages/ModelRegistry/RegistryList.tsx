/* ── 모델 레지스트리 목록 페이지 ─────────────────────────── */

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Card, Typography, Button, Space, Tag, Row, Col, Spin, message, Segmented, Empty } from "antd";
import { RocketOutlined, ArrowUpOutlined, EyeOutlined, CloudUploadOutlined } from "@ant-design/icons";
import { modelApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import type { MLModel, ModelVersion } from "../../types";

const { Title, Text } = Typography;

type StatusFilter = "all" | "draft" | "staging" | "production";

const FILTER_OPTIONS: { label: string; value: StatusFilter }[] = [
  { label: "전체", value: "all" },
  { label: "Draft", value: "draft" },
  { label: "Staging", value: "staging" },
  { label: "Production", value: "production" },
];

/** 프레임워크 태그 색상 매핑 */
const FRAMEWORK_COLOR: Record<string, string> = {
  pytorch: "orange",
  tensorflow: "blue",
  sklearn: "green",
  onnx: "purple",
  xgboost: "cyan",
};

/** 승격 대상 상태 */
const PROMOTE_TARGET: Record<string, string> = {
  draft: "staging",
  staging: "production",
};

const PROMOTE_LABEL: Record<string, string> = {
  draft: "Staging으로 승격",
  staging: "Production으로 승격",
};

export default function RegistryList() {
  const navigate = useNavigate();
  const [models, setModels] = useState<MLModel[]>([]);
  const [latestVersions, setLatestVersions] = useState<Record<string, ModelVersion | null>>({});
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<StatusFilter>("all");
  const [promoting, setPromoting] = useState<string | null>(null);

  /* ── 모델 목록 로드 ── */
  const fetchModels = async () => {
    setLoading(true);
    try {
      const statusParam = filter === "all" ? undefined : filter;
      const { data } = await modelApi.list(1, 100, statusParam);
      const items: MLModel[] = data.items ?? data;
      setModels(items);

      // 각 모델의 최신 버전 조회
      const versionMap: Record<string, ModelVersion | null> = {};
      await Promise.all(
        items.map(async (m) => {
          try {
            const vRes = await modelApi.getVersions(m.id);
            const versions: ModelVersion[] = vRes.data.items ?? vRes.data ?? [];
            versionMap[m.id] =
              versions.length > 0
                ? versions.reduce((a, b) => (a.version > b.version ? a : b))
                : null;
          } catch {
            versionMap[m.id] = null;
          }
        }),
      );
      setLatestVersions(versionMap);
    } catch {
      message.error("모델 목록을 불러오지 못했습니다.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchModels();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter]);

  /* ── 승격 ── */
  const handlePromote = async (model: MLModel) => {
    const target = PROMOTE_TARGET[model.status];
    if (!target) return;
    setPromoting(model.id);
    try {
      await modelApi.promote(model.id, target);
      message.success(`${model.name}이(가) ${target}으로 승격되었습니다.`);
      fetchModels();
    } catch {
      message.error("승격에 실패했습니다.");
    } finally {
      setPromoting(null);
    }
  };

  /* ── 카드 클릭 → 상세 ── */
  const handleCardClick = (model: MLModel) => {
    const latest = latestVersions[model.id];
    if (latest) {
      navigate(`/registry/${model.id}/versions/${latest.id}`);
    } else {
      navigate(`/registry/${model.id}/versions/latest`);
    }
  };

  /* ── 배포 생성 이동 ── */
  const handleDeploy = (model: MLModel) => {
    navigate(`/deployments/create?modelId=${model.id}`);
  };

  /* ── 메트릭 포맷팅 ── */
  const renderMetrics = (version: ModelVersion | null) => {
    if (!version?.metrics || Object.keys(version.metrics).length === 0) return null;
    const entries = Object.entries(version.metrics).slice(0, 3);
    return (
      <div className="mt-2 flex flex-wrap gap-2">
        {entries.map(([key, val]) => (
          <Tag key={key} color="geekblue" className="text-xs">
            {key}: {typeof val === "number" ? val.toFixed(4) : val}
          </Tag>
        ))}
      </div>
    );
  };

  return (
    <div className="p-6">
      {/* 헤더 */}
      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <Title level={3} className="!mb-0" style={{ color: "#1F4E79" }}>
          모델 레지스트리
        </Title>
        <Button
          type="primary"
          icon={<CloudUploadOutlined />}
          style={{ background: "#1F4E79", borderColor: "#1F4E79" }}
          onClick={() => navigate("/models/create")}
        >
          모델 등록
        </Button>
      </div>

      {/* 필터 탭 */}
      <div className="mb-6">
        <Segmented
          options={FILTER_OPTIONS}
          value={filter}
          onChange={(v) => setFilter(v as StatusFilter)}
          size="large"
        />
      </div>

      {/* 모델 카드 그리드 */}
      {loading ? (
        <div className="flex h-64 items-center justify-center">
          <Spin size="large" tip="모델 목록 로딩 중..." />
        </div>
      ) : models.length === 0 ? (
        <Empty description="등록된 모델이 없습니다." />
      ) : (
        <Row gutter={[16, 16]}>
          {models.map((model) => {
            const latest = latestVersions[model.id];
            const canPromote = !!PROMOTE_TARGET[model.status];

            return (
              <Col key={model.id} xs={24} md={12} lg={8}>
                <Card
                  hoverable
                  className="h-full transition-shadow hover:shadow-lg"
                  styles={{
                    body: { display: "flex", flexDirection: "column", height: "100%" },
                  }}
                  onClick={() => handleCardClick(model)}
                >
                  {/* 카드 상단: 이름 + 상태 */}
                  <div className="mb-3 flex items-start justify-between">
                    <Text strong className="text-base" style={{ color: "#1F4E79" }}>
                      {model.name}
                    </Text>
                    <StatusBadge status={model.status} />
                  </div>

                  {/* 태그 영역 */}
                  <Space size={[4, 4]} wrap className="mb-3">
                    {model.architecture && (
                      <Tag color="volcano">{model.architecture}</Tag>
                    )}
                    <Tag color={FRAMEWORK_COLOR[model.framework?.toLowerCase()] ?? "default"}>
                      {model.framework}
                    </Tag>
                    {model.source_type && (
                      <Tag>{model.source_type}</Tag>
                    )}
                  </Space>

                  {/* 최신 버전 */}
                  <div className="mb-2">
                    <Text type="secondary" className="text-sm">
                      최신 버전:{" "}
                      {latest ? (
                        <Text strong>v{latest.version}</Text>
                      ) : (
                        <Text type="secondary">-</Text>
                      )}
                    </Text>
                  </div>

                  {/* 주요 메트릭 */}
                  {renderMetrics(latest)}

                  {/* 파라미터 수 */}
                  {model.num_parameters && (
                    <div className="mt-2">
                      <Text type="secondary" className="text-xs">
                        파라미터: {(model.num_parameters / 1e6).toFixed(1)}M
                      </Text>
                    </div>
                  )}

                  {/* 하단 액션 버튼 */}
                  <div className="mt-auto pt-4 flex gap-2">
                    <Button
                      size="small"
                      icon={<EyeOutlined />}
                      onClick={(e) => {
                        e.stopPropagation();
                        handleCardClick(model);
                      }}
                    >
                      상세보기
                    </Button>

                    {canPromote && (
                      <Button
                        size="small"
                        type="primary"
                        ghost
                        icon={<ArrowUpOutlined />}
                        loading={promoting === model.id}
                        style={{ borderColor: "#1F4E79", color: "#1F4E79" }}
                        onClick={(e) => {
                          e.stopPropagation();
                          handlePromote(model);
                        }}
                      >
                        {PROMOTE_LABEL[model.status]}
                      </Button>
                    )}

                    {model.status === "production" && (
                      <Button
                        size="small"
                        type="primary"
                        icon={<RocketOutlined />}
                        style={{ background: "#1F4E79", borderColor: "#1F4E79" }}
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDeploy(model);
                        }}
                      >
                        배포
                      </Button>
                    )}
                  </div>
                </Card>
              </Col>
            );
          })}
        </Row>
      )}
    </div>
  );
}
