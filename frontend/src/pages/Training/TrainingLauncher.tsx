/* ── 학습 설정 + 실행 페이지 ──────────────────────────── */

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Card, Form, Select, InputNumber, Switch, Button, Typography,
  Divider, Row, Col, Space, Collapse, Tag, message, Slider,
} from "antd";
import { PlayCircleOutlined, SettingOutlined } from "@ant-design/icons";
import { datasetApi, modelApi, experimentApi, runApi } from "../../services/api";
import type { Dataset, MLModel, PaginatedResponse, ParamMeta } from "../../types";

const { Title, Text } = Typography;

const OPTIMIZER_OPTIONS = [
  { value: "adam", label: "Adam" },
  { value: "adamw", label: "AdamW" },
  { value: "sgd", label: "SGD" },
  { value: "radam", label: "RAdam" },
];

const SCHEDULER_OPTIONS = [
  { value: "step", label: "StepLR" },
  { value: "cosine", label: "CosineAnnealing" },
  { value: "plateau", label: "ReduceOnPlateau" },
  { value: "none", label: "없음" },
];

const BATCH_SIZES = [8, 16, 32, 64, 128, 256];

export default function TrainingLauncher() {
  const navigate = useNavigate();
  const [form] = Form.useForm();
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [models, setModels] = useState<MLModel[]>([]);
  const [accidentParams, setAccidentParams] = useState<ParamMeta[]>([]);
  const [launching, setLaunching] = useState(false);

  useEffect(() => {
    Promise.all([
      datasetApi.list(1, 100),
      modelApi.list(1, 100),
      experimentApi.getHyperparamConfig().catch(() => ({ data: null })),
    ]).then(([dRes, mRes, hpRes]) => {
      setDatasets(dRes.data.items || []);
      setModels(mRes.data.items || []);
      if (hpRes.data?.accident_types) {
        // 저장해둠
      }
    });
  }, []);

  const handleAccidentChange = (value: string) => {
    experimentApi.getHyperparamConfig().then((res) => {
      const params = res.data?.accident_types?.[value] || [];
      setAccidentParams(params);
    }).catch(() => {});
  };

  const handleLaunch = async (values: Record<string, unknown>) => {
    setLaunching(true);
    try {
      // 1. 실험 생성
      const expRes = await experimentApi.create({
        name: values.experiment_name || `exp-${Date.now()}`,
        dataset_id: values.dataset_id,
        model_id: values.model_id,
      });

      // 2. Run 생성 + 학습 시작
      const hyperparams = {
        learning_rate: values.learning_rate,
        batch_size: values.batch_size,
        epochs: values.epochs,
        optimizer: values.optimizer,
        scheduler: values.scheduler,
        weight_decay: values.weight_decay,
        early_stopping_patience: values.early_stopping_patience,
        seed: values.seed,
        use_amp: values.use_amp,
        dropout: values.dropout,
        balanced_sampling: values.balanced_sampling,
        experiment_name: values.experiment_name,
      };

      const runRes = await runApi.create(expRes.data.id, { hyperparameters: hyperparams });
      message.success("학습이 시작되었습니다");
      navigate(`/training/monitor/${runRes.data.id}`);
    } catch {
      message.error("학습 실행 실패");
    } finally {
      setLaunching(false);
    }
  };

  return (
    <div>
      <Title level={3}>학습 실행</Title>

      <Form
        form={form}
        layout="vertical"
        onFinish={handleLaunch}
        initialValues={{
          learning_rate: 0.001,
          batch_size: 32,
          epochs: 50,
          optimizer: "adamw",
          scheduler: "cosine",
          weight_decay: 0.0001,
          early_stopping_patience: 10,
          seed: 42,
          use_amp: true,
          dropout: 0.1,
          balanced_sampling: false,
        }}
      >
        <Row gutter={24}>
          {/* 좌측: 데이터 + 모델 선택 */}
          <Col xs={24} lg={10}>
            <Card title="데이터셋 & 모델">
              <Form.Item name="experiment_name" label="실험 이름" rules={[{ required: true }]}>
                <Select
                  mode="tags"
                  maxCount={1}
                  placeholder="실험 이름 입력 또는 선택"
                />
              </Form.Item>

              <Form.Item name="dataset_id" label="데이터셋" rules={[{ required: true, message: "데이터셋을 선택하세요" }]}>
                <Select placeholder="데이터셋 선택" showSearch optionFilterProp="label"
                  options={datasets.filter(d => d.status === "ready").map((d) => ({
                    value: d.id, label: `${d.name} (${d.file_type})`
                  }))}
                />
              </Form.Item>

              <Form.Item name="model_id" label="모델" rules={[{ required: true, message: "모델을 선택하세요" }]}>
                <Select placeholder="모델 선택" showSearch optionFilterProp="label"
                  options={models.map((m) => ({
                    value: m.id, label: `${m.name} (${m.architecture})`
                  }))}
                />
              </Form.Item>

              <Form.Item name="accident_type" label="사고 유형">
                <Select placeholder="사고 유형 선택 (선택사항)" allowClear onChange={handleAccidentChange}
                  options={[
                    { value: "fall", label: "추락/넘어짐" },
                    { value: "entanglement", label: "끼임/감김" },
                    { value: "heat_illness", label: "온열질환" },
                    { value: "electrical_fire", label: "전기화재" },
                    { value: "vehicle_rollover", label: "차량전복" },
                    { value: "collision", label: "충돌" },
                  ]}
                />
              </Form.Item>
            </Card>
          </Col>

          {/* 우측: 하이퍼파라미터 */}
          <Col xs={24} lg={14}>
            <Card title="하이퍼파라미터">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item name="learning_rate" label="학습률">
                    <InputNumber min={1e-6} max={0.1} step={0.0001} style={{ width: "100%" }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="batch_size" label="배치 크기">
                    <Select options={BATCH_SIZES.map((b) => ({ value: b, label: String(b) }))} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="epochs" label="에포크">
                    <InputNumber min={1} max={1000} style={{ width: "100%" }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="optimizer" label="옵티마이저">
                    <Select options={OPTIMIZER_OPTIONS} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="scheduler" label="스케줄러">
                    <Select options={SCHEDULER_OPTIONS} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="weight_decay" label="가중치 감쇠">
                    <InputNumber min={0} max={0.1} step={0.0001} style={{ width: "100%" }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="early_stopping_patience" label="조기 종료">
                    <InputNumber min={3} max={50} style={{ width: "100%" }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="seed" label="랜덤 시드">
                    <InputNumber min={0} style={{ width: "100%" }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="dropout" label="드롭아웃">
                    <InputNumber min={0} max={0.5} step={0.05} style={{ width: "100%" }} />
                  </Form.Item>
                </Col>
              </Row>

              <Divider />

              <Space>
                <Form.Item name="use_amp" label="Mixed Precision" valuePropName="checked" className="!mb-0">
                  <Switch />
                </Form.Item>
                <Form.Item name="balanced_sampling" label="균형 샘플링" valuePropName="checked" className="!mb-0">
                  <Switch />
                </Form.Item>
              </Space>

              {/* 사고유형 특화 파라미터 */}
              {accidentParams.length > 0 && (
                <>
                  <Divider>사고유형 특화 파라미터</Divider>
                  <Row gutter={16}>
                    {accidentParams.map((p) => (
                      <Col span={12} key={p.name}>
                        <Form.Item name={p.name} label={p.label} initialValue={p.default}>
                          {p.type === "select" ? (
                            <Select options={(p.options as string[]).map((o) => ({ value: o, label: String(o) }))} />
                          ) : p.type === "bool" ? (
                            <Switch />
                          ) : (
                            <InputNumber min={p.min} max={p.max} step={p.type === "int" ? 1 : 0.1} style={{ width: "100%" }} />
                          )}
                        </Form.Item>
                      </Col>
                    ))}
                  </Row>
                </>
              )}
            </Card>
          </Col>
        </Row>

        <div className="mt-4 text-right">
          <Button type="primary" htmlType="submit" icon={<PlayCircleOutlined />} size="large" loading={launching}>
            학습 시작
          </Button>
        </div>
      </Form>
    </div>
  );
}
