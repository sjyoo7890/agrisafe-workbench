/* ── 데이터셋 목록 페이지 ─────────────────────────────── */

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Table, Button, Input, Space, Typography, Tag, Modal, message,
} from "antd";
import { PlusOutlined, SearchOutlined, ReloadOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import { datasetApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import FileUploader from "../../components/common/FileUploader";
import type { Dataset, PaginatedResponse } from "../../types";

const { Title } = Typography;

const FILE_TYPE_COLORS: Record<string, string> = {
  csv: "blue", json: "green", parquet: "purple", image: "orange", video: "red",
};

export default function DatasetList() {
  const navigate = useNavigate();
  const [data, setData] = useState<PaginatedResponse<Dataset> | null>(null);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [uploadOpen, setUploadOpen] = useState(false);

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await datasetApi.list(page, 20, search || undefined);
      setData(res.data);
    } catch {
      message.error("데이터셋 목록 조회 실패");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [page, search]);

  const columns: ColumnsType<Dataset> = [
    {
      title: "이름",
      dataIndex: "name",
      render: (name: string, record) => (
        <a onClick={() => navigate(`/data/${record.id}`)}>{name}</a>
      ),
    },
    {
      title: "파일 유형",
      dataIndex: "file_type",
      width: 100,
      render: (t: string) => <Tag color={FILE_TYPE_COLORS[t] || "default"}>{t.toUpperCase()}</Tag>,
    },
    {
      title: "파일 수",
      dataIndex: "file_count",
      width: 80,
      align: "right",
    },
    {
      title: "크기",
      dataIndex: "file_size",
      width: 100,
      render: (s: number) => {
        if (s > 1024 * 1024 * 1024) return `${(s / 1024 / 1024 / 1024).toFixed(1)} GB`;
        if (s > 1024 * 1024) return `${(s / 1024 / 1024).toFixed(1)} MB`;
        return `${(s / 1024).toFixed(1)} KB`;
      },
    },
    {
      title: "버전",
      dataIndex: "current_version",
      width: 70,
      render: (v: number) => `v${v}`,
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
      width: 120,
      render: (d: string) => new Date(d).toLocaleDateString("ko-KR"),
    },
    {
      title: "",
      width: 160,
      render: (_, record) => (
        <Space>
          <Button size="small" onClick={() => navigate(`/data/${record.id}/preprocess`)}>
            전처리
          </Button>
          <Button size="small" onClick={() => navigate(`/data/${record.id}/labeling`)}>
            라벨링
          </Button>
        </Space>
      ),
    },
  ];

  const handleUpload = async (formData: FormData) => {
    await datasetApi.upload(formData);
    setUploadOpen(false);
    fetchData();
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <Title level={3} className="!mb-0">데이터 관리</Title>
        <Space>
          <Input
            placeholder="검색..."
            prefix={<SearchOutlined />}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            allowClear
            style={{ width: 240 }}
          />
          <Button icon={<ReloadOutlined />} onClick={fetchData} />
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setUploadOpen(true)}>
            업로드
          </Button>
        </Space>
      </div>

      <Table
        columns={columns}
        dataSource={data?.items || []}
        rowKey="id"
        loading={loading}
        pagination={{
          current: page,
          total: data?.total || 0,
          pageSize: 20,
          onChange: setPage,
          showTotal: (t) => `총 ${t}개`,
        }}
      />

      <Modal
        title="데이터셋 업로드"
        open={uploadOpen}
        onCancel={() => setUploadOpen(false)}
        footer={null}
        width={600}
      >
        <FileUploader onUpload={handleUpload} />
      </Modal>
    </div>
  );
}
