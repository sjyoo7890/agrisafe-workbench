/* ── 학습 이력 페이지 ─────────────────────────────────── */

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Table, Typography, Tag, Button, Space, message } from "antd";
import { EyeOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import { experimentApi, runApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import type { Experiment, ExperimentRun, PaginatedResponse } from "../../types";

const { Title } = Typography;

export default function TrainingHistory() {
  const navigate = useNavigate();
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    experimentApi.list(1, 50)
      .then((res) => setExperiments(res.data.items || []))
      .catch(() => message.error("실험 목록 조회 실패"))
      .finally(() => setLoading(false));
  }, []);

  const columns: ColumnsType<Experiment> = [
    {
      title: "실험 이름",
      dataIndex: "name",
      render: (name: string, record) => (
        <a onClick={() => navigate(`/experiments/${record.id}/compare`)}>{name}</a>
      ),
    },
    {
      title: "상태",
      dataIndex: "status",
      width: 120,
      render: (s: string) => <StatusBadge status={s} />,
    },
    {
      title: "생성일",
      dataIndex: "created_at",
      width: 150,
      render: (d: string) => new Date(d).toLocaleString("ko-KR"),
    },
    {
      title: "",
      width: 200,
      render: (_, record) => (
        <Space>
          <Button size="small" icon={<EyeOutlined />} onClick={() => navigate(`/experiments/${record.id}/compare`)}>
            비교
          </Button>
          <Button size="small" onClick={() => navigate(`/experiments/${record.id}/hpo`)}>
            HPO
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Title level={3}>학습 이력</Title>
      <Table
        columns={columns}
        dataSource={experiments}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 20, showTotal: (t) => `총 ${t}개` }}
      />
    </div>
  );
}
