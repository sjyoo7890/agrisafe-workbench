/* ── 모델 목록 페이지 ─────────────────────────────────── */

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Card, Row, Col, Typography, Button, Input, Select, Space, Tag, message,
} from "antd";
import { PlusOutlined, SearchOutlined } from "@ant-design/icons";
import { modelApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import type { MLModel, PaginatedResponse } from "../../types";

const { Title, Text, Paragraph } = Typography;

const MODEL_TEMPLATES = [
  { type: "transformer_classifier", name: "Transformer Classifier", desc: "추락/전복 감지 (시계열)", color: "#1F4E79" },
  { type: "autoencoder_anomaly", name: "Autoencoder Anomaly", desc: "끼임 이상탐지", color: "#2E75B6" },
  { type: "lightgbm_predictor", name: "LightGBM", desc: "온열질환 예측", color: "#52C41A" },
  { type: "cnn_1d_classifier", name: "CNN 1D", desc: "전기패턴 분류", color: "#FAAD14" },
  { type: "object_detector", name: "Object Detector", desc: "화재/충돌 객체 감지", color: "#FF4D4F" },
  { type: "pose_estimator", name: "Pose Estimator", desc: "자세 추정", color: "#722ED1" },
];

export default function ModelList() {
  const navigate = useNavigate();
  const [data, setData] = useState<PaginatedResponse<MLModel> | null>(null);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string | undefined>();

  const fetchModels = async () => {
    setLoading(true);
    try {
      const res = await modelApi.list(1, 50, statusFilter, search || undefined);
      setData(res.data);
    } catch {
      message.error("모델 목록 조회 실패");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchModels(); }, [search, statusFilter]);

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <Title level={3} className="!mb-0">모델 스튜디오</Title>
        <Space>
          <Input placeholder="검색..." prefix={<SearchOutlined />} value={search} onChange={(e) => setSearch(e.target.value)} allowClear style={{ width: 200 }} />
          <Select placeholder="상태" allowClear value={statusFilter} onChange={setStatusFilter} style={{ width: 120 }}
            options={[
              { value: "draft", label: "Draft" },
              { value: "staging", label: "Staging" },
              { value: "production", label: "Production" },
            ]}
          />
          <Button type="primary" icon={<PlusOutlined />} onClick={() => navigate("/models/new")}>
            새 모델
          </Button>
        </Space>
      </div>

      {/* 추천 템플릿 카드 */}
      <Title level={5}>사고유형별 추천 모델</Title>
      <Row gutter={[12, 12]} className="mb-6">
        {MODEL_TEMPLATES.map((t) => (
          <Col xs={12} sm={8} md={4} key={t.type}>
            <Card
              hoverable
              size="small"
              className="text-center"
              onClick={() => navigate(`/models/new?type=${t.type}`)}
            >
              <Tag color={t.color} className="mb-2">{t.name}</Tag>
              <div className="text-xs text-gray-500">{t.desc}</div>
            </Card>
          </Col>
        ))}
      </Row>

      {/* 등록된 모델 목록 */}
      <Title level={5}>등록된 모델 ({data?.total || 0})</Title>
      <Row gutter={[16, 16]}>
        {(data?.items || []).map((model) => (
          <Col xs={24} sm={12} md={8} key={model.id}>
            <Card
              hoverable
              onClick={() => navigate(`/models/${model.id}`)}
              title={model.name}
              extra={<StatusBadge status={model.status} size="small" />}
              size="small"
            >
              <Paragraph ellipsis={{ rows: 2 }} className="text-gray-500 text-sm !mb-2">
                {model.description || "설명 없음"}
              </Paragraph>
              <Space>
                <Tag>{model.framework}</Tag>
                {model.architecture && <Tag color="blue">{model.architecture}</Tag>}
                {model.num_parameters && (
                  <Text type="secondary" className="text-xs">
                    {(model.num_parameters / 1000000).toFixed(1)}M params
                  </Text>
                )}
              </Space>
            </Card>
          </Col>
        ))}
      </Row>
    </div>
  );
}
