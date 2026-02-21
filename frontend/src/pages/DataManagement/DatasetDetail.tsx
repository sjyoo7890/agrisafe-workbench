/* ── 데이터셋 상세 페이지 ─────────────────────────────── */

import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Card, Tabs, Typography, Descriptions, Button, Space, Spin, Tag, message,
} from "antd";
import { ArrowLeftOutlined, BranchesOutlined, ScissorOutlined } from "@ant-design/icons";
import { datasetApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import DataPreview from "../../components/data/DataPreview";
import StatsSummary from "../../components/data/StatsSummary";
import type { Dataset, DatasetVersion } from "../../types";

const { Title } = Typography;

export default function DatasetDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [versions, setVersions] = useState<DatasetVersion[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    Promise.all([
      datasetApi.get(id),
      datasetApi.getVersions(id),
    ]).then(([dRes, vRes]) => {
      setDataset(dRes.data);
      setVersions(vRes.data?.items || vRes.data || []);
    }).catch(() => {
      message.error("데이터셋 조회 실패");
    }).finally(() => setLoading(false));
  }, [id]);

  if (loading) return <Spin size="large" className="flex justify-center mt-20" />;
  if (!dataset) return <div>데이터셋을 찾을 수 없습니다</div>;

  const previewColumns = dataset.schema_info
    ? Object.keys(dataset.schema_info as Record<string, unknown>)
    : [];

  return (
    <div>
      <div className="flex items-center gap-3 mb-4">
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/data")} />
        <Title level={3} className="!mb-0">{dataset.name}</Title>
        <StatusBadge status={dataset.status} />
      </div>

      <Tabs
        items={[
          {
            key: "info",
            label: "기본 정보",
            children: (
              <Card>
                <Descriptions column={2} bordered size="small">
                  <Descriptions.Item label="파일 유형">
                    <Tag color="blue">{dataset.file_type?.toUpperCase()}</Tag>
                  </Descriptions.Item>
                  <Descriptions.Item label="파일 수">{dataset.file_count}</Descriptions.Item>
                  <Descriptions.Item label="크기">
                    {((dataset.file_size || 0) / 1024 / 1024).toFixed(2)} MB
                  </Descriptions.Item>
                  <Descriptions.Item label="현재 버전">v{dataset.current_version}</Descriptions.Item>
                  <Descriptions.Item label="생성일">
                    {new Date(dataset.created_at).toLocaleString("ko-KR")}
                  </Descriptions.Item>
                  <Descriptions.Item label="경로">{dataset.storage_path}</Descriptions.Item>
                  {dataset.description && (
                    <Descriptions.Item label="설명" span={2}>{dataset.description}</Descriptions.Item>
                  )}
                </Descriptions>

                <Space className="mt-4">
                  <Button icon={<ScissorOutlined />} onClick={() => navigate(`/data/${id}/preprocess`)}>
                    전처리
                  </Button>
                  <Button onClick={() => navigate(`/data/${id}/labeling`)}>
                    라벨링
                  </Button>
                </Space>
              </Card>
            ),
          },
          {
            key: "preview",
            label: "데이터 미리보기",
            children: (
              <Card>
                {dataset.preview_data && previewColumns.length > 0 ? (
                  <DataPreview
                    columns={previewColumns}
                    rows={dataset.preview_data as Record<string, unknown>[]}
                  />
                ) : (
                  <div className="text-center py-8 text-gray-400">미리보기 데이터가 없습니다</div>
                )}
              </Card>
            ),
          },
          {
            key: "stats",
            label: "통계",
            children: (
              <Card>
                {dataset.statistics ? (
                  <StatsSummary statistics={dataset.statistics as Record<string, Record<string, unknown>>} />
                ) : (
                  <div className="text-center py-8 text-gray-400">통계 정보가 없습니다</div>
                )}
              </Card>
            ),
          },
          {
            key: "versions",
            label: `버전 (${versions.length})`,
            children: (
              <Card>
                {versions.map((v) => (
                  <div key={v.id} className="flex items-center justify-between py-2 border-b last:border-0">
                    <Space>
                      <BranchesOutlined />
                      <span className="font-medium">v{v.version}</span>
                      <Tag>{v.change_type}</Tag>
                    </Space>
                    <span className="text-gray-400 text-sm">
                      {new Date(v.created_at).toLocaleString("ko-KR")}
                    </span>
                  </div>
                ))}
              </Card>
            ),
          },
        ]}
      />
    </div>
  );
}
