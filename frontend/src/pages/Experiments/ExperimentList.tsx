/* ── 실험 목록 페이지 ─────────────────────────────────── */

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Table, Typography, Button, Input, Space, Modal, Form, Select, message,
} from "antd";
import { PlusOutlined, SearchOutlined, BarChartOutlined, ThunderboltOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import { experimentApi, datasetApi, modelApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import type { Experiment, Dataset, MLModel, PaginatedResponse } from "../../types";

const { Title } = Typography;

export default function ExperimentList() {
  const navigate = useNavigate();
  const [data, setData] = useState<PaginatedResponse<Experiment> | null>(null);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [createOpen, setCreateOpen] = useState(false);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [models, setModels] = useState<MLModel[]>([]);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await experimentApi.list(page, 20, search || undefined);
      setData(res.data);
    } catch {
      message.error("실험 목록 조회 실패");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [page, search]);

  const openCreate = async () => {
    try {
      const [dRes, mRes] = await Promise.all([
        datasetApi.list(1, 100),
        modelApi.list(1, 100),
      ]);
      setDatasets(dRes.data.items || []);
      setModels(mRes.data.items || []);
      setCreateOpen(true);
    } catch {
      message.error("데이터 로드 실패");
    }
  };

  const handleCreate = async (values: Record<string, unknown>) => {
    try {
      await experimentApi.create(values);
      message.success("실험이 생성되었습니다");
      setCreateOpen(false);
      form.resetFields();
      fetchData();
    } catch {
      message.error("실험 생성 실패");
    }
  };

  const columns: ColumnsType<Experiment> = [
    {
      title: "실험 이름",
      dataIndex: "name",
      render: (name: string, record) => (
        <a onClick={() => navigate(`/experiments/${record.id}/compare`)}>{name}</a>
      ),
    },
    { title: "상태", dataIndex: "status", width: 120, render: (s: string) => <StatusBadge status={s} /> },
    { title: "생성일", dataIndex: "created_at", width: 150, render: (d: string) => new Date(d).toLocaleString("ko-KR") },
    {
      title: "",
      width: 200,
      render: (_, record) => (
        <Space>
          <Button size="small" icon={<BarChartOutlined />} onClick={() => navigate(`/experiments/${record.id}/compare`)}>
            비교
          </Button>
          <Button size="small" icon={<ThunderboltOutlined />} onClick={() => navigate(`/experiments/${record.id}/hpo`)}>
            HPO
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <Title level={3} className="!mb-0">실험 관리</Title>
        <Space>
          <Input placeholder="검색..." prefix={<SearchOutlined />} value={search} onChange={(e) => setSearch(e.target.value)} allowClear style={{ width: 200 }} />
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>새 실험</Button>
        </Space>
      </div>

      <Table columns={columns} dataSource={data?.items || []} rowKey="id" loading={loading}
        pagination={{ current: page, total: data?.total || 0, pageSize: 20, onChange: setPage, showTotal: (t) => `총 ${t}개` }}
      />

      <Modal title="새 실험 생성" open={createOpen} onCancel={() => setCreateOpen(false)} onOk={() => form.submit()} okText="생성">
        <Form form={form} layout="vertical" onFinish={handleCreate}>
          <Form.Item name="name" label="실험 이름" rules={[{ required: true }]}>
            <Input placeholder="실험 이름" />
          </Form.Item>
          <Form.Item name="description" label="설명">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="dataset_id" label="데이터셋" rules={[{ required: true }]}>
            <Select placeholder="데이터셋 선택" options={datasets.map((d) => ({ value: d.id, label: d.name }))} />
          </Form.Item>
          <Form.Item name="model_id" label="모델" rules={[{ required: true }]}>
            <Select placeholder="모델 선택" options={models.map((m) => ({ value: m.id, label: m.name }))} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
