/* ── 실험 비교 페이지 ─────────────────────────────────── */

import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Card, Table, Typography, Button, Space, Checkbox, Tag, Spin, Row, Col, message,
} from "antd";
import { ArrowLeftOutlined, BarChartOutlined, TrophyOutlined } from "@ant-design/icons";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer,
} from "recharts";
import { runApi, experimentApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import type { Experiment, ExperimentRun } from "../../types";

const { Title, Text } = Typography;

const COLORS = ["#1F4E79", "#FF4D4F", "#52C41A", "#FAAD14", "#722ED1", "#13C2C2", "#FF6B35", "#2E75B6"];

export default function ExperimentCompare() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [experiment, setExperiment] = useState<Experiment | null>(null);
  const [runs, setRuns] = useState<ExperimentRun[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [comparison, setComparison] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    Promise.all([
      experimentApi.get(id),
      runApi.list(id, 1, 50),
    ]).then(([eRes, rRes]) => {
      setExperiment(eRes.data);
      setRuns(rRes.data.items || []);
    }).catch(() => message.error("실험 조회 실패"))
      .finally(() => setLoading(false));
  }, [id]);

  const handleCompare = async () => {
    if (!id || selectedIds.length < 2) {
      message.warning("2개 이상의 실행을 선택하세요");
      return;
    }
    // MLflow run ID로 비교
    const mlflowIds = runs
      .filter((r) => selectedIds.includes(r.id) && r.mlflow_run_id)
      .map((r) => r.mlflow_run_id!);

    if (mlflowIds.length < 2) {
      message.warning("MLflow 연동된 실행이 부족합니다");
      return;
    }

    try {
      const res = await runApi.compare(id, mlflowIds);
      setComparison(res.data);
    } catch {
      message.error("비교 실패");
    }
  };

  if (loading) return <Spin size="large" className="flex justify-center mt-20" />;

  const metricsTable = (comparison as { metrics_table?: Record<string, unknown>[] })?.metrics_table || [];
  const learningCurves = (comparison as { learning_curves?: Record<string, Record<string, { step: number; value: number }[]>> })?.learning_curves || {};
  const paramsDiff = (comparison as { params_diff?: Record<string, Record<string, string>> })?.params_diff || {};
  const bestRun = (comparison as { best_run?: { run_id: string; score: number } })?.best_run;

  // 학습 곡선 데이터 변환
  const lossOverlay: Record<number, Record<string, number>>[] = [];
  Object.entries(learningCurves).forEach(([runId, curves]) => {
    const lossData = curves["train_loss"] || curves["val_loss"];
    if (lossData) {
      lossData.forEach((point) => {
        const existing = lossOverlay.find((p) => (p as Record<string, unknown>)["step"] === point.step);
        if (existing) {
          (existing as Record<string, unknown>)[runId.slice(0, 8)] = point.value;
        } else {
          lossOverlay.push({ step: point.step, [runId.slice(0, 8)]: point.value } as unknown as Record<number, Record<string, number>>);
        }
      });
    }
  });

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/experiments")} />
          <Title level={3} className="!mb-0">{experiment?.name} — 실험 비교</Title>
        </div>
        <Button type="primary" icon={<BarChartOutlined />} onClick={handleCompare} disabled={selectedIds.length < 2}>
          비교 ({selectedIds.length}개 선택)
        </Button>
      </div>

      {/* Run 목록 */}
      <Card title="실행 목록" className="mb-4" size="small">
        <Table
          rowSelection={{
            selectedRowKeys: selectedIds,
            onChange: (keys) => setSelectedIds(keys as string[]),
          }}
          dataSource={runs}
          rowKey="id"
          pagination={false}
          size="small"
          columns={[
            { title: "#", dataIndex: "run_number", width: 50 },
            { title: "상태", dataIndex: "status", width: 100, render: (s: string) => <StatusBadge status={s} size="small" /> },
            {
              title: "메트릭",
              dataIndex: "metrics",
              render: (m: Record<string, number> | undefined) =>
                m ? Object.entries(m).slice(0, 3).map(([k, v]) => (
                  <Tag key={k} className="text-xs">{k}: {typeof v === "number" ? v.toFixed(4) : v}</Tag>
                )) : "-",
            },
            { title: "생성일", dataIndex: "created_at", width: 150, render: (d: string) => new Date(d).toLocaleDateString("ko-KR") },
          ]}
        />
      </Card>

      {/* 비교 결과 */}
      {comparison && (
        <>
          {/* Best run */}
          {bestRun && (
            <Card size="small" className="mb-4 border-green-200 bg-green-50">
              <Space>
                <TrophyOutlined style={{ color: "#FAAD14", fontSize: 20 }} />
                <Text strong>Best Run: {bestRun.run_id.slice(0, 8)}</Text>
                <Tag color="green">Score: {bestRun.score.toFixed(4)}</Tag>
              </Space>
            </Card>
          )}

          {/* 메트릭 비교 테이블 */}
          <Card title="메트릭 비교" className="mb-4" size="small">
            <Table
              dataSource={metricsTable}
              rowKey="run_id"
              pagination={false}
              size="small"
              scroll={{ x: "max-content" }}
              columns={
                metricsTable.length > 0
                  ? Object.keys(metricsTable[0]).map((key) => ({
                      title: key,
                      dataIndex: key,
                      render: (v: unknown) =>
                        typeof v === "number" ? v.toFixed(4) : String(v ?? "-"),
                    }))
                  : []
              }
            />
          </Card>

          {/* 파라미터 diff */}
          {Object.keys(paramsDiff).length > 0 && (
            <Card title="파라미터 차이" className="mb-4" size="small">
              <Table
                dataSource={Object.entries(paramsDiff).map(([param, vals]) => ({ param, ...vals }))}
                rowKey="param"
                pagination={false}
                size="small"
                columns={[
                  { title: "파라미터", dataIndex: "param", fixed: "left", width: 150 },
                  ...Object.keys(Object.values(paramsDiff)[0] || {}).map((runId) => ({
                    title: runId.slice(0, 8),
                    dataIndex: runId,
                  })),
                ]}
              />
            </Card>
          )}

          {/* 학습 곡선 오버레이 */}
          {lossOverlay.length > 0 && (
            <Card title="학습 곡선 오버레이" size="small">
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={lossOverlay}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="step" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  {Object.keys(learningCurves).map((runId, i) => (
                    <Line
                      key={runId}
                      type="monotone"
                      dataKey={runId.slice(0, 8)}
                      stroke={COLORS[i % COLORS.length]}
                      dot={false}
                      strokeWidth={2}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
