/* ── 전처리 파이프라인 빌더 ────────────────────────────── */

import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Card, Typography, Button, Select, Space, Form, InputNumber, Switch,
  List, Tag, message, Steps, Popconfirm,
} from "antd";
import {
  PlusOutlined, DeleteOutlined, ArrowLeftOutlined,
  PlayCircleOutlined, ArrowUpOutlined, ArrowDownOutlined,
} from "@ant-design/icons";
import { preprocessApi } from "../../services/api";
import type { PreprocessStep } from "../../types";

const { Title } = Typography;

const SENSOR_STEPS = [
  { value: "fillna", label: "결측치 처리", params: [
    { name: "method", type: "select", options: ["mean", "median", "forward", "backward", "interpolate", "zero"], default: "mean" },
  ]},
  { value: "outlier_removal", label: "이상치 제거", params: [
    { name: "method", type: "select", options: ["iqr", "zscore", "mad"], default: "iqr" },
    { name: "threshold", type: "number", default: 1.5 },
  ]},
  { value: "noise_filter", label: "노이즈 필터", params: [
    { name: "method", type: "select", options: ["moving_average", "lowpass", "kalman", "complementary"], default: "moving_average" },
    { name: "window_size", type: "number", default: 5 },
  ]},
  { value: "resample", label: "리샘플링", params: [
    { name: "target_freq", type: "text", default: "100ms" },
  ]},
  { value: "windowing", label: "윈도잉", params: [
    { name: "window_size", type: "number", default: 200 },
    { name: "stride", type: "number", default: 100 },
  ]},
  { value: "normalize", label: "정규화", params: [
    { name: "method", type: "select", options: ["minmax", "zscore", "robust"], default: "zscore" },
  ]},
];

const IMAGE_STEPS = [
  { value: "resize", label: "리사이즈", params: [
    { name: "width", type: "number", default: 224 },
    { name: "height", type: "number", default: 224 },
    { name: "keep_aspect", type: "switch", default: true },
  ]},
  { value: "crop", label: "크롭", params: [
    { name: "method", type: "select", options: ["center", "random"], default: "center" },
    { name: "size", type: "number", default: 224 },
  ]},
  { value: "augment", label: "증강", params: [
    { name: "rotation", type: "number", default: 15 },
    { name: "horizontal_flip", type: "switch", default: true },
    { name: "color_jitter", type: "switch", default: false },
  ]},
  { value: "normalize", label: "정규화", params: [
    { name: "method", type: "select", options: ["imagenet", "minmax"], default: "imagenet" },
  ]},
];

export default function PreprocessPipeline() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [steps, setSteps] = useState<PreprocessStep[]>([]);
  const [dataType, setDataType] = useState<"sensor" | "image">("sensor");
  const [executing, setExecuting] = useState(false);

  const availableSteps = dataType === "sensor" ? SENSOR_STEPS : IMAGE_STEPS;

  const addStep = (type: string) => {
    const stepDef = availableSteps.find((s) => s.value === type);
    if (!stepDef) return;
    const defaultParams: Record<string, unknown> = { type };
    stepDef.params.forEach((p) => { defaultParams[p.name] = p.default; });
    setSteps([...steps, { type, params: defaultParams }]);
  };

  const removeStep = (idx: number) => {
    setSteps(steps.filter((_, i) => i !== idx));
  };

  const moveStep = (idx: number, dir: -1 | 1) => {
    const newSteps = [...steps];
    const target = idx + dir;
    if (target < 0 || target >= newSteps.length) return;
    [newSteps[idx], newSteps[target]] = [newSteps[target], newSteps[idx]];
    setSteps(newSteps);
  };

  const updateStepParam = (idx: number, key: string, value: unknown) => {
    const newSteps = [...steps];
    newSteps[idx] = { ...newSteps[idx], params: { ...newSteps[idx].params, [key]: value } };
    setSteps(newSteps);
  };

  const executePipeline = async () => {
    if (steps.length === 0) { message.warning("전처리 단계를 추가해주세요"); return; }
    setExecuting(true);
    try {
      const res = await preprocessApi.createPipeline({
        name: `pipeline-${Date.now()}`,
        dataset_id: id,
        steps: steps.map((s) => s.params),
      });
      await preprocessApi.executePipeline(res.data.id);
      message.success("파이프라인 실행이 시작되었습니다");
    } catch {
      message.error("파이프라인 실행 실패");
    } finally {
      setExecuting(false);
    }
  };

  return (
    <div>
      <div className="flex items-center gap-3 mb-4">
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate(`/data/${id}`)} />
        <Title level={3} className="!mb-0">전처리 파이프라인</Title>
      </div>

      <div className="flex gap-4">
        {/* 단계 추가 패널 */}
        <Card title="단계 추가" className="w-64 flex-shrink-0" size="small">
          <Space direction="vertical" className="w-full">
            <Select
              value={dataType}
              onChange={setDataType}
              options={[
                { value: "sensor", label: "센서 데이터" },
                { value: "image", label: "이미지 데이터" },
              ]}
              className="w-full"
            />
            {availableSteps.map((s) => (
              <Button
                key={s.value}
                block
                icon={<PlusOutlined />}
                onClick={() => addStep(s.value)}
                size="small"
              >
                {s.label}
              </Button>
            ))}
          </Space>
        </Card>

        {/* 파이프라인 빌더 */}
        <Card
          title={`파이프라인 (${steps.length}단계)`}
          className="flex-1"
          extra={
            <Button
              type="primary"
              icon={<PlayCircleOutlined />}
              onClick={executePipeline}
              loading={executing}
              disabled={steps.length === 0}
            >
              실행
            </Button>
          }
        >
          {steps.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              왼쪽에서 전처리 단계를 추가해주세요
            </div>
          ) : (
            <Steps
              direction="vertical"
              current={-1}
              items={steps.map((step, idx) => {
                const def = availableSteps.find((s) => s.value === step.type);
                return {
                  title: (
                    <div className="flex items-center justify-between">
                      <Space>
                        <Tag color="blue">{idx + 1}</Tag>
                        <span className="font-medium">{def?.label || step.type}</span>
                      </Space>
                      <Space size="small">
                        <Button size="small" icon={<ArrowUpOutlined />} onClick={() => moveStep(idx, -1)} disabled={idx === 0} />
                        <Button size="small" icon={<ArrowDownOutlined />} onClick={() => moveStep(idx, 1)} disabled={idx === steps.length - 1} />
                        <Button size="small" danger icon={<DeleteOutlined />} onClick={() => removeStep(idx)} />
                      </Space>
                    </div>
                  ),
                  description: (
                    <div className="flex flex-wrap gap-3 mt-2">
                      {def?.params.map((p) => (
                        <div key={p.name} className="flex items-center gap-1">
                          <span className="text-xs text-gray-500">{p.name}:</span>
                          {p.type === "select" ? (
                            <Select
                              size="small"
                              value={step.params[p.name] as string}
                              onChange={(v) => updateStepParam(idx, p.name, v)}
                              options={(p.options as string[]).map((o) => ({ value: o, label: o }))}
                              style={{ width: 130 }}
                            />
                          ) : p.type === "switch" ? (
                            <Switch
                              size="small"
                              checked={step.params[p.name] as boolean}
                              onChange={(v) => updateStepParam(idx, p.name, v)}
                            />
                          ) : (
                            <InputNumber
                              size="small"
                              value={step.params[p.name] as number}
                              onChange={(v) => updateStepParam(idx, p.name, v)}
                              style={{ width: 80 }}
                            />
                          )}
                        </div>
                      ))}
                    </div>
                  ),
                };
              })}
            />
          )}
        </Card>
      </div>
    </div>
  );
}
