/* ── 배포 목록 페이지 ─────────────────────────────────── */

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Table, Typography, Button, Space, Modal, Form, Input, Select, message, Popconfirm,
} from "antd";
import { PlusOutlined, DeleteOutlined, CopyOutlined, LinkOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import { deploymentApi, modelApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import type { Deployment, MLModel, PaginatedResponse } from "../../types";

const { Title, Text } = Typography;

export default function DeploymentList() {
  const navigate = useNavigate();
  const [data, setData] = useState<PaginatedResponse<Deployment> | null>(null);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [models, setModels] = useState<MLModel[]>([]);
  const [form] = Form.useForm();

  /* ── 목록 조회 ── */
  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await deploymentApi.list(page, 20);
      setData(res.data);
    } catch {
      message.error("배포 목록 조회 실패");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [page]);

  /* ── 모달 열기: 모델 목록 로드 ── */
  const openCreate = async () => {
    try {
      const res = await modelApi.list(1, 100);
      setModels(res.data.items || []);
      setCreateOpen(true);
    } catch {
      message.error("모델 목록 로드 실패");
    }
  };

  /* ── 배포 생성 ── */
  const handleCreate = async (values: Record<string, unknown>) => {
    setCreating(true);
    try {
      await deploymentApi.create(values);
      message.success("배포가 생성되었습니다");
      setCreateOpen(false);
      form.resetFields();
      fetchData();
    } catch {
      message.error("배포 생성 실패");
    } finally {
      setCreating(false);
    }
  };

  /* ── 배포 삭제 ── */
  const handleDelete = async (id: string) => {
    try {
      await deploymentApi.delete(id);
      message.success("배포가 삭제되었습니다");
      fetchData();
    } catch {
      message.error("배포 삭제 실패");
    }
  };

  /* ── 엔드포인트 복사 ── */
  const copyEndpoint = (url: string) => {
    navigator.clipboard.writeText(url);
    message.success("엔드포인트 URL이 복사되었습니다");
  };

  /* ── 테이블 컬럼 ── */
  const columns: ColumnsType<Deployment> = [
    {
      title: "배포 이름",
      dataIndex: "name",
      render: (name: string, record) => (
        <a
          className="font-medium"
          style={{ color: "#1F4E79" }}
          onClick={() => navigate(`/deployments/${record.id}`)}
        >
          {name}
        </a>
      ),
    },
    {
      title: "모델 ID",
      dataIndex: "model_id",
      width: 180,
      render: (id: string) => (
        <Text copyable={{ text: id }} className="text-xs text-gray-500">
          {id.length > 12 ? `${id.slice(0, 12)}...` : id}
        </Text>
      ),
    },
    {
      title: "엔드포인트 URL",
      dataIndex: "endpoint_url",
      ellipsis: true,
      render: (url: string) => (
        <Space size={4}>
          <LinkOutlined className="text-gray-400" />
          <Text className="text-xs" ellipsis style={{ maxWidth: 220 }}>
            {url}
          </Text>
          <Button
            type="text"
            size="small"
            icon={<CopyOutlined />}
            onClick={() => copyEndpoint(url)}
          />
        </Space>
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
      width: 160,
      render: (d: string) => new Date(d).toLocaleString("ko-KR"),
    },
    {
      title: "",
      width: 80,
      render: (_, record) => (
        <Popconfirm
          title="배포 삭제"
          description="이 배포를 삭제하시겠습니까?"
          onConfirm={() => handleDelete(record.id)}
          okText="삭제"
          cancelText="취소"
          okButtonProps={{ danger: true }}
        >
          <Button type="text" danger size="small" icon={<DeleteOutlined />} />
        </Popconfirm>
      ),
    },
  ];

  return (
    <div>
      {/* ── 헤더 ── */}
      <div className="flex items-center justify-between mb-4">
        <Title level={3} className="!mb-0">배포 관리</Title>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={openCreate}
          style={{ backgroundColor: "#1F4E79", borderColor: "#1F4E79" }}
        >
          새 배포
        </Button>
      </div>

      {/* ── 테이블 ── */}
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

      {/* ── 새 배포 모달 ── */}
      <Modal
        title="새 배포 생성"
        open={createOpen}
        onCancel={() => {
          setCreateOpen(false);
          form.resetFields();
        }}
        onOk={() => form.submit()}
        confirmLoading={creating}
        okText="생성"
        cancelText="취소"
        okButtonProps={{ style: { backgroundColor: "#1F4E79", borderColor: "#1F4E79" } }}
      >
        <Form form={form} layout="vertical" onFinish={handleCreate}>
          <Form.Item
            name="name"
            label="배포 이름"
            rules={[{ required: true, message: "배포 이름을 입력하세요" }]}
          >
            <Input placeholder="예: pest-detection-prod" />
          </Form.Item>

          <Form.Item
            name="model_id"
            label="모델 선택"
            rules={[{ required: true, message: "모델을 선택하세요" }]}
          >
            <Select
              placeholder="배포할 모델을 선택하세요"
              showSearch
              optionFilterProp="label"
              options={models.map((m) => ({
                value: m.id,
                label: `${m.name} (${m.framework} / ${m.status})`,
              }))}
            />
          </Form.Item>

          <Form.Item
            name="endpoint_url"
            label="엔드포인트 설정"
            rules={[{ required: true, message: "엔드포인트 경로를 입력하세요" }]}
          >
            <Input addonBefore="https://" placeholder="api.example.com/v1/predict" />
          </Form.Item>

          <Form.Item name="description" label="설명">
            <Input.TextArea rows={2} placeholder="배포에 대한 설명 (선택)" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
