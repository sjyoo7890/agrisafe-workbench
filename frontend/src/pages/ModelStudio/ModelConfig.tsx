/* ── 모델 설정 페이지 ─────────────────────────────────── */

import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  Card, Form, Input, Select, Button, Space, Typography, Switch, InputNumber, message,
} from "antd";
import { ArrowLeftOutlined, SaveOutlined } from "@ant-design/icons";
import { modelApi } from "../../services/api";

const { Title } = Typography;

const MODEL_TYPES = [
  { value: "transformer_classifier", label: "Transformer Classifier" },
  { value: "autoencoder_anomaly", label: "Autoencoder Anomaly Detector" },
  { value: "cnn_1d_classifier", label: "CNN 1D Classifier" },
  { value: "lightgbm_predictor", label: "LightGBM Predictor" },
  { value: "object_detector", label: "Object Detector (HuggingFace)" },
  { value: "pose_estimator", label: "Pose Estimator (HuggingFace)" },
  { value: "rule_based", label: "Rule-Based Classifier" },
];

export default function ModelConfig() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [form] = Form.useForm();
  const [saving, setSaving] = useState(false);
  const presetType = searchParams.get("type");

  const handleSave = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await modelApi.create({
        name: values.name,
        description: values.description,
        framework: values.framework || "pytorch",
        architecture: values.architecture,
        source_type: values.source_type || "custom",
        source_uri: values.source_uri,
      });
      message.success("모델이 등록되었습니다");
      navigate("/models");
    } catch {
      message.error("모델 등록 실패");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="flex items-center gap-3 mb-4">
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/models")} />
        <Title level={3} className="!mb-0">새 모델 등록</Title>
      </div>

      <Card>
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSave}
          initialValues={{
            architecture: presetType || "transformer_classifier",
            framework: "pytorch",
            source_type: "custom",
          }}
          style={{ maxWidth: 640 }}
        >
          <Form.Item name="name" label="모델 이름" rules={[{ required: true, message: "이름을 입력해주세요" }]}>
            <Input placeholder="예: fall-detection-v1" />
          </Form.Item>

          <Form.Item name="description" label="설명">
            <Input.TextArea rows={3} placeholder="모델에 대한 설명" />
          </Form.Item>

          <Form.Item name="architecture" label="아키텍처">
            <Select options={MODEL_TYPES} />
          </Form.Item>

          <Form.Item name="source_type" label="소스 유형">
            <Select
              options={[
                { value: "custom", label: "커스텀 모델" },
                { value: "huggingface", label: "HuggingFace 모델" },
                { value: "uploaded", label: "업로드 모델" },
              ]}
            />
          </Form.Item>

          <Form.Item name="source_uri" label="소스 URI (HuggingFace 모델명 등)">
            <Input placeholder="예: PekingU/rtdetr_r50vd" />
          </Form.Item>

          <Form.Item name="framework" label="프레임워크">
            <Select
              options={[
                { value: "pytorch", label: "PyTorch" },
                { value: "lightgbm", label: "LightGBM" },
              ]}
            />
          </Form.Item>

          <Form.Item>
            <Space>
              <Button onClick={() => navigate("/models")}>취소</Button>
              <Button type="primary" htmlType="submit" icon={<SaveOutlined />} loading={saving}>
                등록
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Card>
    </div>
  );
}
