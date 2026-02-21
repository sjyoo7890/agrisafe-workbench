/* ── 모델 상세 페이지 ─────────────────────────────────── */

import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Card, Tabs, Typography, Descriptions, Button, Space, Tag, Table, Spin, message,
} from "antd";
import { ArrowLeftOutlined, RocketOutlined } from "@ant-design/icons";
import { modelApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import type { MLModel, ModelVersion } from "../../types";

const { Title } = Typography;

export default function ModelDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [model, setModel] = useState<MLModel | null>(null);
  const [versions, setVersions] = useState<ModelVersion[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    Promise.all([modelApi.get(id), modelApi.getVersions(id)])
      .then(([mRes, vRes]) => {
        setModel(mRes.data);
        setVersions(vRes.data || []);
      })
      .catch(() => message.error("모델 조회 실패"))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <Spin size="large" className="flex justify-center mt-20" />;
  if (!model) return <div>모델을 찾을 수 없습니다</div>;

  const handlePromote = async (status: string) => {
    try {
      await modelApi.promote(model.id, status);
      message.success(`모델 상태가 ${status}로 변경되었습니다`);
      const res = await modelApi.get(model.id);
      setModel(res.data);
    } catch {
      message.error("상태 변경 실패");
    }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/models")} />
          <Title level={3} className="!mb-0">{model.name}</Title>
          <StatusBadge status={model.status} />
        </div>
        <Space>
          {model.status === "draft" && (
            <Button onClick={() => handlePromote("staging")}>Staging 승격</Button>
          )}
          {model.status === "staging" && (
            <Button type="primary" icon={<RocketOutlined />} onClick={() => handlePromote("production")}>
              Production 배포
            </Button>
          )}
        </Space>
      </div>

      <Tabs items={[
        {
          key: "info",
          label: "기본 정보",
          children: (
            <Card>
              <Descriptions column={2} bordered size="small">
                <Descriptions.Item label="아키텍처">{model.architecture}</Descriptions.Item>
                <Descriptions.Item label="프레임워크"><Tag>{model.framework}</Tag></Descriptions.Item>
                <Descriptions.Item label="소스 유형">{model.source_type}</Descriptions.Item>
                <Descriptions.Item label="소스 URI">{model.source_uri || "-"}</Descriptions.Item>
                <Descriptions.Item label="파라미터 수">
                  {model.num_parameters ? `${(model.num_parameters / 1e6).toFixed(2)}M` : "-"}
                </Descriptions.Item>
                <Descriptions.Item label="생성일">
                  {new Date(model.created_at).toLocaleString("ko-KR")}
                </Descriptions.Item>
                {model.description && (
                  <Descriptions.Item label="설명" span={2}>{model.description}</Descriptions.Item>
                )}
              </Descriptions>
            </Card>
          ),
        },
        {
          key: "versions",
          label: `버전 (${versions.length})`,
          children: (
            <Table
              dataSource={versions}
              rowKey="id"
              columns={[
                { title: "버전", dataIndex: "version", render: (v: number) => `v${v}` },
                { title: "설명", dataIndex: "description" },
                {
                  title: "메트릭",
                  dataIndex: "metrics",
                  render: (m: Record<string, number> | null) =>
                    m ? Object.entries(m).slice(0, 3).map(([k, v]) => (
                      <Tag key={k}>{k}: {typeof v === "number" ? v.toFixed(3) : v}</Tag>
                    )) : "-",
                },
                {
                  title: "생성일",
                  dataIndex: "created_at",
                  render: (d: string) => new Date(d).toLocaleDateString("ko-KR"),
                },
                {
                  title: "",
                  render: (_, record) => (
                    <Button size="small" onClick={() => navigate(`/registry/${model.id}/versions/${record.id}`)}>
                      상세
                    </Button>
                  ),
                },
              ]}
              pagination={false}
            />
          ),
        },
      ]} />
    </div>
  );
}
