/* ── HPO 설정 페이지 ──────────────────────────────────── */

import { useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Card, Form, Select, InputNumber, Button, Typography, Space,
  Table, Input, Switch, Divider, message, Tag, Row, Col,
} from "antd";
import { PlusOutlined, DeleteOutlined, PlayCircleOutlined, ArrowLeftOutlined } from "@ant-design/icons";
import { hpoApi } from "../../services/api";

const { Title } = Typography;

interface ParamRange {
  key: string;
  name: string;
  type: "float" | "int" | "categorical";
  low?: number;
  high?: number;
  step?: number;
  log: boolean;
  choices?: string;
}

export default function HPOConfig() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [form] = Form.useForm();
  const [ranges, setRanges] = useState<ParamRange[]>([
    { key: "1", name: "learning_rate", type: "float", low: 1e-5, high: 1e-2, log: true },
    { key: "2", name: "dropout", type: "float", low: 0, high: 0.5, step: 0.05, log: false },
    { key: "3", name: "batch_size", type: "categorical", log: false, choices: "16,32,64,128" },
  ]);
  const [launching, setLaunching] = useState(false);

  const addRange = () => {
    setRanges([...ranges, { key: Date.now().toString(), name: "", type: "float", low: 0, high: 1, log: false }]);
  };

  const removeRange = (key: string) => {
    setRanges(ranges.filter((r) => r.key !== key));
  };

  const updateRange = (key: string, field: string, value: unknown) => {
    setRanges(ranges.map((r) => r.key === key ? { ...r, [field]: value } : r));
  };

  const handleLaunch = async (values: Record<string, unknown>) => {
    if (!id) return;
    setLaunching(true);
    try {
      const paramRanges = ranges.map((r) => {
        if (r.type === "categorical") {
          return { name: r.name, type: "categorical", choices: r.choices?.split(",").map((s) => s.trim()) };
        }
        return { name: r.name, type: r.type, low: r.low, high: r.high, step: r.step, log: r.log };
      });

      const res = await hpoApi.start(id, {
        experiment_id: id,
        base_hyperparameters: {
          common: {
            learning_rate: 1e-3,
            batch_size: 32,
            epochs: values.epochs || 30,
            optimizer: "adamw",
            scheduler: "cosine",
            weight_decay: 1e-4,
            early_stopping_patience: 10,
            seed: 42,
            use_amp: true,
          },
        },
        hpo_config: {
          search_strategy: values.search_strategy,
          n_trials: values.n_trials,
          n_parallel: values.n_parallel || 1,
          metric: values.metric || "val_f1_macro",
          direction: values.direction || "maximize",
          timeout_seconds: values.timeout || null,
          param_ranges: paramRanges,
          pruner: values.pruner || "median",
        },
      });

      message.success("HPO 스터디가 시작되었습니다");
      navigate(`/experiments/${id}/hpo/${res.data.study_id}`);
    } catch {
      message.error("HPO 실행 실패");
    } finally {
      setLaunching(false);
    }
  };

  return (
    <div>
      <div className="flex items-center gap-3 mb-4">
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate(`/experiments`)} />
        <Title level={3} className="!mb-0">하이퍼파라미터 탐색 (HPO)</Title>
      </div>

      <Form form={form} layout="vertical" onFinish={handleLaunch}
        initialValues={{ search_strategy: "bayesian", n_trials: 20, metric: "val_f1_macro", direction: "maximize", epochs: 30, pruner: "median" }}>
        <Row gutter={24}>
          <Col xs={24} lg={10}>
            <Card title="탐색 설정">
              <Form.Item name="search_strategy" label="탐색 전략">
                <Select options={[
                  { value: "bayesian", label: "Bayesian (TPE) - 추천" },
                  { value: "random", label: "Random Search" },
                  { value: "grid", label: "Grid Search" },
                ]} />
              </Form.Item>
              <Row gutter={12}>
                <Col span={12}>
                  <Form.Item name="n_trials" label="시행 횟수">
                    <InputNumber min={1} max={500} style={{ width: "100%" }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="n_parallel" label="동시 실행">
                    <InputNumber min={1} max={8} style={{ width: "100%" }} />
                  </Form.Item>
                </Col>
              </Row>
              <Form.Item name="metric" label="최적화 메트릭">
                <Select options={[
                  { value: "val_f1_macro", label: "F1-Score (Macro)" },
                  { value: "val_accuracy", label: "Accuracy" },
                  { value: "val_loss", label: "Validation Loss" },
                ]} />
              </Form.Item>
              <Form.Item name="direction" label="최적화 방향">
                <Select options={[
                  { value: "maximize", label: "최대화" },
                  { value: "minimize", label: "최소화" },
                ]} />
              </Form.Item>
              <Form.Item name="pruner" label="프루너">
                <Select options={[
                  { value: "median", label: "Median Pruner" },
                  { value: "hyperband", label: "Hyperband" },
                  { value: "none", label: "없음" },
                ]} />
              </Form.Item>
              <Form.Item name="epochs" label="에포크 (trial 당)">
                <InputNumber min={5} max={200} style={{ width: "100%" }} />
              </Form.Item>
            </Card>
          </Col>

          <Col xs={24} lg={14}>
            <Card title="탐색 범위" extra={<Button icon={<PlusOutlined />} onClick={addRange} size="small">추가</Button>}>
              {ranges.map((r) => (
                <div key={r.key} className="flex gap-2 items-start mb-3 p-3 bg-gray-50 rounded">
                  <Input placeholder="파라미터명" value={r.name} onChange={(e) => updateRange(r.key, "name", e.target.value)} style={{ width: 140 }} size="small" />
                  <Select value={r.type} onChange={(v) => updateRange(r.key, "type", v)} style={{ width: 110 }} size="small"
                    options={[{ value: "float", label: "Float" }, { value: "int", label: "Int" }, { value: "categorical", label: "범주형" }]} />
                  {r.type === "categorical" ? (
                    <Input placeholder="값1,값2,값3" value={r.choices} onChange={(e) => updateRange(r.key, "choices", e.target.value)} style={{ flex: 1 }} size="small" />
                  ) : (
                    <>
                      <InputNumber placeholder="min" value={r.low} onChange={(v) => updateRange(r.key, "low", v)} style={{ width: 80 }} size="small" />
                      <InputNumber placeholder="max" value={r.high} onChange={(v) => updateRange(r.key, "high", v)} style={{ width: 80 }} size="small" />
                      <InputNumber placeholder="step" value={r.step} onChange={(v) => updateRange(r.key, "step", v)} style={{ width: 70 }} size="small" />
                      <Switch checkedChildren="log" unCheckedChildren="선형" checked={r.log} onChange={(v) => updateRange(r.key, "log", v)} size="small" />
                    </>
                  )}
                  <Button danger icon={<DeleteOutlined />} onClick={() => removeRange(r.key)} size="small" />
                </div>
              ))}
            </Card>
          </Col>
        </Row>

        <div className="mt-4 text-right">
          <Button type="primary" htmlType="submit" icon={<PlayCircleOutlined />} size="large" loading={launching}>
            HPO 시작
          </Button>
        </div>
      </Form>
    </div>
  );
}
