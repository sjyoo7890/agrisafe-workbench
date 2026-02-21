/* ── 배치 추론 페이지 ─────────────────────────────────── */

import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Card, Select, Upload, Button, Typography, Row, Col,
  InputNumber, Slider, Table, Progress, Space, message, Empty,
  Divider, Form,
} from "antd";
import {
  CloudUploadOutlined, ThunderboltOutlined,
  EyeOutlined, ReloadOutlined,
} from "@ant-design/icons";
import { inferenceApi, modelApi } from "../../services/api";
import type { MLModel, PaginatedResponse } from "../../types";
import StatusBadge from "../../components/common/StatusBadge";

const { Title, Text } = Typography;
const { Dragger } = Upload;

const PRIMARY = "#1F4E79";

interface BatchJob {
  id: string;
  job_id?: string;
  status: string;
  progress: number;
  total?: number;
  completed?: number;
  created_at: string;
  model_id?: string;
  error_message?: string;
}

export default function BatchInference() {
  const navigate = useNavigate();
  const [models, setModels] = useState<MLModel[]>([]);
  const [selectedModel, setSelectedModel] = useState<string>();
  const [file, setFile] = useState<File | null>(null);
  const [batchSize, setBatchSize] = useState<number>(32);
  const [threshold, setThreshold] = useState<number>(0.5);
  const [submitting, setSubmitting] = useState(false);
  const [jobs, setJobs] = useState<BatchJob[]>([]);
  const [jobsLoading, setJobsLoading] = useState(false);
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);

  /* ── 모델 목록 로드 ── */
  useEffect(() => {
    modelApi.list(1, 100).then((res) => {
      const data = res.data as PaginatedResponse<MLModel>;
      setModels(data.items || []);
    }).catch(() => message.error("모델 목록을 불러올 수 없습니다"));
  }, []);

  /* ── 작업 목록 로드 + 폴링 ── */
  const fetchJobs = async () => {
    setJobsLoading(true);
    try {
      const res = await inferenceApi.listJobs(1, 50);
      const data = res.data;
      setJobs(data.items ?? data ?? []);
    } catch {
      // silent
    } finally {
      setJobsLoading(false);
    }
  };

  useEffect(() => {
    fetchJobs();
    pollingRef.current = setInterval(fetchJobs, 5000);
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
    };
  }, []);

  /* ── 배치 추론 실행 ── */
  const handleSubmit = async () => {
    if (!selectedModel) {
      message.warning("모델을 선택하세요");
      return;
    }
    if (!file) {
      message.warning("파일을 업로드하세요");
      return;
    }

    setSubmitting(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("model_id", selectedModel);
      formData.append("batch_size", String(batchSize));
      formData.append("threshold", String(threshold));

      await inferenceApi.batch(formData);
      message.success("배치 추론 작업이 시작되었습니다");
      setFile(null);
      fetchJobs();
    } catch {
      message.error("배치 추론 실행 실패");
    } finally {
      setSubmitting(false);
    }
  };

  /* ── 테이블 컬럼 정의 ── */
  const columns = [
    {
      title: "작업 ID",
      dataIndex: "id",
      key: "id",
      width: 220,
      render: (id: string) => (
        <Text copyable className="text-xs font-mono">{id.slice(0, 12)}...</Text>
      ),
    },
    {
      title: "상태",
      dataIndex: "status",
      key: "status",
      width: 120,
      render: (status: string) => <StatusBadge status={status} />,
    },
    {
      title: "진행률",
      dataIndex: "progress",
      key: "progress",
      width: 200,
      render: (progress: number, record: BatchJob) => (
        <div>
          <Progress
            percent={Math.round(progress * 100)}
            size="small"
            strokeColor={PRIMARY}
            status={record.status === "failed" ? "exception" : record.status === "completed" ? "success" : "active"}
          />
          {record.total != null && record.completed != null && (
            <Text className="text-xs text-gray-500">
              {record.completed} / {record.total}
            </Text>
          )}
        </div>
      ),
    },
    {
      title: "생성 시각",
      dataIndex: "created_at",
      key: "created_at",
      width: 180,
      render: (dt: string) => dt ? new Date(dt).toLocaleString("ko-KR") : "-",
    },
    {
      title: "작업",
      key: "actions",
      width: 120,
      render: (_: unknown, record: BatchJob) => (
        <Button
          type="link"
          icon={<EyeOutlined />}
          disabled={record.status !== "completed"}
          onClick={() => navigate(`/inference/${record.id}/result`)}
          style={{ color: record.status === "completed" ? PRIMARY : undefined }}
        >
          결과 보기
        </Button>
      ),
    },
  ];

  return (
    <div>
      <Title level={3}>
        <ThunderboltOutlined className="mr-2" style={{ color: PRIMARY }} />
        배치 추론
      </Title>

      <Row gutter={[24, 24]}>
        {/* ── 좌측: 설정 ── */}
        <Col xs={24} lg={8}>
          <Space direction="vertical" size="middle" className="w-full">
            <Card title="모델 선택">
              <Select
                placeholder="모델을 선택하세요"
                value={selectedModel}
                onChange={setSelectedModel}
                showSearch
                optionFilterProp="label"
                style={{ width: "100%" }}
                options={models.map((m) => ({
                  value: m.id,
                  label: `${m.name} (${m.architecture ?? m.framework})`,
                }))}
              />
            </Card>

            <Card title="데이터 업로드">
              <Dragger
                maxCount={1}
                beforeUpload={(f) => {
                  setFile(f);
                  return false;
                }}
                onRemove={() => setFile(null)}
                accept=".csv,.json"
              >
                <p className="ant-upload-drag-icon">
                  <CloudUploadOutlined style={{ color: PRIMARY }} />
                </p>
                <p className="ant-upload-text">
                  CSV 또는 JSON 파일 업로드
                </p>
                <p className="ant-upload-hint">
                  배치 추론용 데이터 파일을 드래그하세요
                </p>
              </Dragger>
            </Card>

            <Card title="추론 설정">
              <Form layout="vertical">
                <Form.Item label="배치 크기 (Batch Size)">
                  <InputNumber
                    min={1}
                    max={512}
                    value={batchSize}
                    onChange={(v) => setBatchSize(v ?? 32)}
                    style={{ width: "100%" }}
                  />
                </Form.Item>

                <Form.Item label={`임계값 (Threshold): ${threshold.toFixed(2)}`}>
                  <Slider
                    min={0}
                    max={1}
                    step={0.01}
                    value={threshold}
                    onChange={setThreshold}
                    marks={{ 0: "0", 0.25: "0.25", 0.5: "0.5", 0.75: "0.75", 1: "1" }}
                    tooltip={{ formatter: (v) => v?.toFixed(2) }}
                  />
                </Form.Item>
              </Form>

              <Button
                type="primary"
                icon={<ThunderboltOutlined />}
                size="large"
                block
                loading={submitting}
                onClick={handleSubmit}
                style={{ backgroundColor: PRIMARY, borderColor: PRIMARY }}
              >
                배치 추론 실행
              </Button>
            </Card>
          </Space>
        </Col>

        {/* ── 우측: 작업 목록 ── */}
        <Col xs={24} lg={16}>
          <Card
            title="배치 작업 목록"
            extra={
              <Button
                icon={<ReloadOutlined />}
                onClick={fetchJobs}
                loading={jobsLoading}
              >
                새로고침
              </Button>
            }
          >
            <Table
              dataSource={jobs}
              columns={columns}
              rowKey={(r) => r.id || r.job_id || ""}
              loading={jobsLoading}
              pagination={{ pageSize: 10 }}
              scroll={{ x: 800 }}
              locale={{
                emptyText: (
                  <Empty description="배치 추론 작업이 없습니다" />
                ),
              }}
              onRow={(record) => ({
                className: "cursor-pointer hover:bg-gray-50",
                onDoubleClick: () => {
                  if (record.status === "completed") {
                    navigate(`/inference/${record.id}/result`);
                  }
                },
              })}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
}
