/* ── 추론 플레이그라운드 페이지 ───────────────────────────── */

import { useEffect, useState } from "react";
import {
  Card, Select, Tabs, Upload, Input, Button, Typography, Row, Col,
  Progress, Tag, Space, Spin, message, Empty,
} from "antd";
import {
  UploadOutlined, PlayCircleOutlined, InboxOutlined,
  ExperimentOutlined,
} from "@ant-design/icons";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell, LabelList,
} from "recharts";
import { inferenceApi, modelApi } from "../../services/api";
import type { MLModel, PaginatedResponse } from "../../types";

const { Title, Text, Paragraph } = Typography;
const { Dragger } = Upload;
const { TextArea } = Input;

const PRIMARY = "#1F4E79";

const ACCIDENT_COLORS: Record<string, string> = {
  fall: "#e74c3c",
  entanglement: "#e67e22",
  heat_illness: "#f39c12",
  electrical_fire: "#9b59b6",
  vehicle_rollover: "#3498db",
  collision: "#1abc9c",
  suffocation: "#7f8c8d",
};

const ACCIDENT_LABELS: Record<string, string> = {
  fall: "추락/넘어짐",
  entanglement: "끼임/감김",
  heat_illness: "온열질환",
  electrical_fire: "전기화재",
  vehicle_rollover: "차량전복",
  collision: "충돌",
  suffocation: "질식",
};

interface PredictionResult {
  predictions: number[];
  confidence: number[];
  accident_type?: string;
  accident_types?: string[];
  xai_data?: Record<string, unknown>;
}

export default function InferencePlayground() {
  const [models, setModels] = useState<MLModel[]>([]);
  const [selectedModel, setSelectedModel] = useState<string>();
  const [inputMode, setInputMode] = useState<string>("upload");
  const [file, setFile] = useState<File | null>(null);
  const [jsonText, setJsonText] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PredictionResult | null>(null);

  /* ── 모델 목록 로드 ── */
  useEffect(() => {
    modelApi.list(1, 100).then((res) => {
      const data = res.data as PaginatedResponse<MLModel>;
      setModels(data.items || []);
    }).catch(() => message.error("모델 목록을 불러올 수 없습니다"));
  }, []);

  /* ── 예측 실행 ── */
  const handlePredict = async () => {
    if (!selectedModel) {
      message.warning("모델을 선택하세요");
      return;
    }

    setLoading(true);
    setResult(null);

    try {
      let res;

      if (inputMode === "upload") {
        if (!file) {
          message.warning("파일을 업로드하세요");
          setLoading(false);
          return;
        }
        const formData = new FormData();
        formData.append("file", file);
        formData.append("model_id", selectedModel);
        res = await inferenceApi.predict(formData);
      } else {
        const payload = JSON.parse(jsonText);
        res = await inferenceApi.predictJson({ model_id: selectedModel, ...payload });
      }

      setResult(res.data);
      message.success("예측이 완료되었습니다");
    } catch (err: unknown) {
      if (inputMode === "json" && err instanceof SyntaxError) {
        message.error("올바른 JSON 형식이 아닙니다");
      } else {
        message.error("예측 실행 실패");
      }
    } finally {
      setLoading(false);
    }
  };

  /* ── XAI: Feature Importance 차트 데이터 ── */
  const featureImportanceData = (() => {
    const fi = result?.xai_data?.feature_importance as
      | Record<string, number>
      | { feature: string; importance: number }[]
      | undefined;
    if (!fi) return null;

    if (Array.isArray(fi)) {
      return fi.sort((a, b) => Math.abs(b.importance) - Math.abs(a.importance));
    }

    return Object.entries(fi)
      .map(([feature, importance]) => ({ feature, importance }))
      .sort((a, b) => Math.abs(b.importance) - Math.abs(a.importance));
  })();

  /* ── XAI: SHAP values ── */
  const shapData = (() => {
    const sv = result?.xai_data?.shap_values as
      | { feature: string; value: number; base_value?: number }[]
      | undefined;
    if (!sv) return null;
    return sv.sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
  })();

  /* ── 메인 confidence (첫번째 예측) ── */
  const mainConfidence = result?.confidence?.[0] ?? 0;
  const mainPrediction = result?.predictions?.[0];

  /* ── 사고 유형 태그 목록 ── */
  const accidentTypes = result?.accident_types ?? (result?.accident_type ? [result.accident_type] : []);

  return (
    <div>
      <Title level={3}>
        <ExperimentOutlined className="mr-2" style={{ color: PRIMARY }} />
        추론 플레이그라운드
      </Title>

      <Row gutter={[24, 24]}>
        {/* ── 좌측: 입력 섹션 ── */}
        <Col xs={24} lg={10}>
          <Card title="모델 선택" className="mb-4">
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

          <Card title="입력 데이터">
            <Tabs
              activeKey={inputMode}
              onChange={setInputMode}
              items={[
                {
                  key: "upload",
                  label: "파일 업로드",
                  children: (
                    <Dragger
                      maxCount={1}
                      beforeUpload={(f) => {
                        setFile(f);
                        return false;
                      }}
                      onRemove={() => setFile(null)}
                      accept=".csv,.json,.xlsx,.parquet"
                    >
                      <p className="ant-upload-drag-icon">
                        <InboxOutlined style={{ color: PRIMARY }} />
                      </p>
                      <p className="ant-upload-text">
                        파일을 드래그하거나 클릭하여 업로드
                      </p>
                      <p className="ant-upload-hint">
                        CSV, JSON, XLSX, Parquet 형식 지원
                      </p>
                    </Dragger>
                  ),
                },
                {
                  key: "json",
                  label: "직접 입력",
                  children: (
                    <TextArea
                      rows={12}
                      placeholder='{"features": [1.0, 2.5, 3.7, ...]}'
                      value={jsonText}
                      onChange={(e) => setJsonText(e.target.value)}
                      style={{ fontFamily: "monospace" }}
                    />
                  ),
                },
              ]}
            />

            <Button
              type="primary"
              icon={<PlayCircleOutlined />}
              size="large"
              block
              className="mt-4"
              loading={loading}
              onClick={handlePredict}
              style={{ backgroundColor: PRIMARY, borderColor: PRIMARY }}
            >
              예측 실행
            </Button>
          </Card>
        </Col>

        {/* ── 우측: 결과 섹션 ── */}
        <Col xs={24} lg={14}>
          {loading && (
            <Card className="text-center py-12">
              <Spin size="large" tip="예측 실행 중..." />
            </Card>
          )}

          {!loading && !result && (
            <Card className="text-center py-12">
              <Empty description="예측 결과가 여기에 표시됩니다" />
            </Card>
          )}

          {!loading && result && (
            <Space direction="vertical" size="middle" className="w-full">
              {/* ── 예측 결과 요약 ── */}
              <Card title="예측 결과">
                <Row gutter={24} align="middle">
                  <Col xs={24} sm={10} className="text-center">
                    <Progress
                      type="circle"
                      percent={Math.round(mainConfidence * 100)}
                      size={160}
                      strokeColor={PRIMARY}
                      format={(pct) => (
                        <div>
                          <div style={{ fontSize: 28, fontWeight: 700, color: PRIMARY }}>
                            {pct}%
                          </div>
                          <div style={{ fontSize: 12, color: "#666" }}>신뢰도</div>
                        </div>
                      )}
                    />
                  </Col>
                  <Col xs={24} sm={14}>
                    <div className="mb-3">
                      <Text type="secondary">예측 라벨</Text>
                      <div style={{ fontSize: 24, fontWeight: 600, color: PRIMARY }}>
                        {mainPrediction !== undefined ? `Class ${mainPrediction}` : "-"}
                      </div>
                    </div>

                    {accidentTypes.length > 0 && (
                      <div>
                        <Text type="secondary" className="block mb-2">사고 유형 분류</Text>
                        <Space wrap>
                          {accidentTypes.map((t) => (
                            <Tag
                              key={t}
                              color={ACCIDENT_COLORS[t] ?? "blue"}
                              style={{ fontSize: 13, padding: "2px 10px" }}
                            >
                              {ACCIDENT_LABELS[t] ?? t}
                            </Tag>
                          ))}
                        </Space>
                      </div>
                    )}

                    {result.confidence.length > 1 && (
                      <div className="mt-3">
                        <Text type="secondary" className="block mb-1">
                          전체 신뢰도 분포
                        </Text>
                        {result.confidence.slice(0, 5).map((c, i) => (
                          <div key={i} className="flex items-center gap-2 mb-1">
                            <Text className="w-16 text-xs">Class {result.predictions[i]}</Text>
                            <Progress
                              percent={Math.round(c * 100)}
                              size="small"
                              strokeColor={PRIMARY}
                              className="flex-1"
                            />
                          </div>
                        ))}
                      </div>
                    )}
                  </Col>
                </Row>
              </Card>

              {/* ── XAI: Feature Importance ── */}
              {featureImportanceData && (
                <Card title="XAI - 피처 중요도">
                  <ResponsiveContainer width="100%" height={Math.max(300, featureImportanceData.length * 32)}>
                    <BarChart
                      data={featureImportanceData.slice(0, 15)}
                      layout="vertical"
                      margin={{ top: 5, right: 30, left: 100, bottom: 5 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis type="number" />
                      <YAxis type="category" dataKey="feature" width={90} tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(v: number) => v.toFixed(4)} />
                      <Bar dataKey="importance" radius={[0, 4, 4, 0]}>
                        {featureImportanceData.slice(0, 15).map((entry, idx) => (
                          <Cell
                            key={idx}
                            fill={entry.importance >= 0 ? PRIMARY : "#e74c3c"}
                          />
                        ))}
                        <LabelList dataKey="importance" position="right" formatter={(v: number) => v.toFixed(3)} />
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </Card>
              )}

              {/* ── XAI: SHAP Force Plot 스타일 ── */}
              {shapData && (
                <Card title="XAI - SHAP Values (Force Plot)">
                  <div className="space-y-2">
                    {shapData.slice(0, 15).map((item, idx) => {
                      const maxAbs = Math.max(...shapData.map((s) => Math.abs(s.value)), 0.001);
                      const pctWidth = Math.min(Math.abs(item.value) / maxAbs * 100, 100);
                      const isPositive = item.value >= 0;
                      return (
                        <div key={idx} className="flex items-center gap-2">
                          <Text className="w-28 text-right text-xs truncate" title={item.feature}>
                            {item.feature}
                          </Text>
                          <div className="flex-1 relative h-6" style={{ backgroundColor: "#f5f5f5", borderRadius: 4 }}>
                            {isPositive ? (
                              <div
                                className="absolute left-1/2 h-full rounded-r"
                                style={{
                                  width: `${pctWidth / 2}%`,
                                  backgroundColor: "#e74c3c",
                                  opacity: 0.75,
                                }}
                              />
                            ) : (
                              <div
                                className="absolute h-full rounded-l"
                                style={{
                                  right: "50%",
                                  width: `${pctWidth / 2}%`,
                                  backgroundColor: "#3498db",
                                  opacity: 0.75,
                                }}
                              />
                            )}
                            <div
                              className="absolute top-0 h-full"
                              style={{ left: "50%", width: 1, backgroundColor: "#999" }}
                            />
                          </div>
                          <Text className="w-16 text-xs text-right">
                            {item.value > 0 ? "+" : ""}
                            {item.value.toFixed(4)}
                          </Text>
                        </div>
                      );
                    })}
                    <div className="flex justify-center gap-6 mt-3">
                      <Space>
                        <div className="w-3 h-3 rounded" style={{ backgroundColor: "#e74c3c" }} />
                        <Text className="text-xs">위험 증가</Text>
                      </Space>
                      <Space>
                        <div className="w-3 h-3 rounded" style={{ backgroundColor: "#3498db" }} />
                        <Text className="text-xs">위험 감소</Text>
                      </Space>
                    </div>
                  </div>
                </Card>
              )}

              {/* ── LLM 설명 ── */}
              {result.xai_data?.explanation && (
                <Card title="AI 설명 (LLM)">
                  <Paragraph
                    style={{
                      whiteSpace: "pre-wrap",
                      backgroundColor: "#f9fafb",
                      padding: 16,
                      borderRadius: 8,
                      border: "1px solid #e5e7eb",
                      fontSize: 14,
                      lineHeight: 1.7,
                    }}
                  >
                    {String(result.xai_data.explanation)}
                  </Paragraph>
                </Card>
              )}
            </Space>
          )}
        </Col>
      </Row>
    </div>
  );
}
