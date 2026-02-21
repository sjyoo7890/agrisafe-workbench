/* ── 룰베이스 라벨링 설정 페이지 ──────────────────────── */

import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Card, Typography, Button, Checkbox, Slider, InputNumber, Space,
  Divider, message, Spin, Row, Col, Tag,
} from "antd";
import { ArrowLeftOutlined, PlayCircleOutlined } from "@ant-design/icons";
import { labelingApi } from "../../services/api";

const { Title, Text } = Typography;

const ACCIDENT_TYPES = [
  { key: "fall", label: "추락/넘어짐", color: "#1F4E79" },
  { key: "entanglement", label: "끼임/감김", color: "#2E75B6" },
  { key: "heat_illness", label: "온열질환", color: "#FF6B35" },
  { key: "electrical_fire", label: "전기화재", color: "#FF4D4F" },
  { key: "vehicle_rollover", label: "차량전복", color: "#FAAD14" },
  { key: "collision", label: "충돌", color: "#722ED1" },
  { key: "suffocation", label: "질식", color: "#13C2C2" },
];

export default function LabelingConfig() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [thresholds, setThresholds] = useState<Record<string, Record<string, number>>>({});
  const [selectedTypes, setSelectedTypes] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [executing, setExecuting] = useState(false);

  useEffect(() => {
    labelingApi.getThresholds()
      .then((res) => setThresholds(res.data))
      .catch(() => message.error("임계치 설정 로드 실패"))
      .finally(() => setLoading(false));
  }, []);

  const updateThreshold = (type: string, key: string, value: number) => {
    setThresholds((prev) => ({
      ...prev,
      [type]: { ...prev[type], [key]: value },
    }));
  };

  const saveThresholds = async () => {
    try {
      await labelingApi.updateThresholds(thresholds);
      message.success("임계치 설정 저장 완료");
    } catch {
      message.error("저장 실패");
    }
  };

  const executeLabelingJob = async () => {
    if (selectedTypes.length === 0) { message.warning("사고 유형을 선택해주세요"); return; }
    setExecuting(true);
    try {
      await labelingApi.createJob({
        dataset_id: id,
        target_accident_types: selectedTypes,
        threshold_config: thresholds,
      });
      message.success("라벨링 작업이 시작되었습니다");
    } catch {
      message.error("라벨링 실행 실패");
    } finally {
      setExecuting(false);
    }
  };

  if (loading) return <Spin size="large" className="flex justify-center mt-20" />;

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate(`/data/${id}`)} />
          <Title level={3} className="!mb-0">룰베이스 라벨링</Title>
        </div>
        <Space>
          <Button onClick={saveThresholds}>임계치 저장</Button>
          <Button
            type="primary"
            icon={<PlayCircleOutlined />}
            onClick={executeLabelingJob}
            loading={executing}
          >
            라벨링 실행
          </Button>
        </Space>
      </div>

      {/* 사고 유형 선택 */}
      <Card title="사고 유형 선택" className="mb-4">
        <Checkbox.Group
          value={selectedTypes}
          onChange={(v) => setSelectedTypes(v as string[])}
        >
          <Row gutter={[16, 12]}>
            {ACCIDENT_TYPES.map((t) => (
              <Col xs={12} sm={8} md={6} key={t.key}>
                <Checkbox value={t.key}>
                  <Tag color={t.color}>{t.label}</Tag>
                </Checkbox>
              </Col>
            ))}
          </Row>
        </Checkbox.Group>
      </Card>

      {/* 선택된 유형별 임계치 슬라이더 */}
      {selectedTypes.map((type) => {
        const info = ACCIDENT_TYPES.find((t) => t.key === type);
        const params = thresholds[type] || {};
        return (
          <Card
            key={type}
            title={<Tag color={info?.color}>{info?.label}</Tag>}
            className="mb-4"
            size="small"
          >
            {Object.entries(params).map(([key, value]) => (
              <div key={key} className="mb-4">
                <div className="flex justify-between mb-1">
                  <Text className="text-sm">{key}</Text>
                  <InputNumber
                    size="small"
                    value={value}
                    onChange={(v) => v !== null && updateThreshold(type, key, v)}
                    step={0.1}
                    style={{ width: 100 }}
                  />
                </div>
                <Slider
                  value={value}
                  onChange={(v) => updateThreshold(type, key, v)}
                  min={0}
                  max={key.includes("threshold") ? 100 : value * 3 || 10}
                  step={0.1}
                />
              </div>
            ))}
          </Card>
        );
      })}
    </div>
  );
}
