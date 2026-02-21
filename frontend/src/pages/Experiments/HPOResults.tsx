/* ── HPO 결과 페이지 ──────────────────────────────────── */

import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Card, Typography, Spin, Tag, Statistic, Row, Col, Table, Button, Space, message,
} from "antd";
import { ArrowLeftOutlined, TrophyOutlined, StopOutlined } from "@ant-design/icons";
import {
  ScatterChart, Scatter, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, BarChart, Bar, Cell, Legend,
} from "recharts";
import { hpoApi, trainingApi } from "../../services/api";
import StatusBadge from "../../components/common/StatusBadge";
import type { HPOStudy, HPOTrial } from "../../types";

const { Title, Text } = Typography;

export default function HPOResults() {
  const { id, studyId } = useParams<{ id: string; studyId: string }>();
  const navigate = useNavigate();
  const [study, setStudy] = useState<HPOStudy | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchStudy = async () => {
    if (!id || !studyId) return;
    try {
      const res = await hpoApi.get(id, studyId);
      setStudy(res.data);
    } catch {
      message.error("HPO 스터디 조회 실패");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStudy();
    // 실행 중이면 폴링
    const timer = setInterval(() => {
      if (study?.status === "running" || study?.status === "created") {
        fetchStudy();
      }
    }, 5000);
    return () => clearInterval(timer);
  }, [id, studyId]);

  const handleStop = async () => {
    if (!id || !studyId) return;
    try {
      await hpoApi.stop(id, studyId);
      message.success("HPO 스터디가 중단되었습니다");
      fetchStudy();
    } catch {
      message.error("중단 실패");
    }
  };

  if (loading) return <Spin size="large" className="flex justify-center mt-20" />;
  if (!study) return <div>스터디를 찾을 수 없습니다</div>;

  const trials = study.trials || [];
  const completedTrials = trials.filter((t) => t.state === "complete");
  const importanceData = study.importance
    ? Object.entries(study.importance).map(([param, imp]) => ({ param, importance: imp }))
    : [];

  // Optimization history
  const historyData = completedTrials.map((t, i) => ({
    trial: t.trial_number,
    value: t.value,
    best: completedTrials.slice(0, i + 1).reduce((best, cur) =>
      (cur.value ?? -Infinity) > (best ?? -Infinity) ? cur.value : best, null as number | null),
  }));

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate(`/experiments/${id}/hpo`)} />
          <Title level={3} className="!mb-0">HPO 결과</Title>
          <StatusBadge status={study.status} />
        </div>
        {(study.status === "running" || study.status === "created") && (
          <Button danger icon={<StopOutlined />} onClick={handleStop}>중단</Button>
        )}
      </div>

      {/* 요약 카드 */}
      <Row gutter={[16, 16]} className="mb-4">
        <Col xs={12} sm={6}>
          <Card size="small">
            <Statistic title="전략" value={study.search_strategy} />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card size="small">
            <Statistic title="진행" value={`${study.completed_trials}/${study.n_trials}`} />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card size="small">
            <Statistic title="최고 점수" value={study.best_value?.toFixed(4) || "-"} prefix={<TrophyOutlined style={{ color: "#FAAD14" }} />} />
          </Card>
        </Col>
        <Col xs={12} sm={6}>
          <Card size="small">
            <Statistic title="총 시행" value={trials.length} />
          </Card>
        </Col>
      </Row>

      {/* 최적 파라미터 */}
      {study.best_params && (
        <Card title="최적 하이퍼파라미터" className="mb-4 border-green-200" size="small">
          <Space wrap>
            {Object.entries(study.best_params).map(([k, v]) => (
              <Tag key={k} color="green">{k}: {typeof v === "number" ? (v as number).toFixed(6) : String(v)}</Tag>
            ))}
          </Space>
        </Card>
      )}

      <Row gutter={[16, 16]}>
        {/* Optimization History */}
        <Col xs={24} lg={12}>
          <Card title="최적화 이력" size="small">
            <ResponsiveContainer width="100%" height={280}>
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="trial" name="Trial" />
                <YAxis name="Value" />
                <Tooltip />
                <Scatter data={historyData} fill="#1F4E79" name="Trial Value">
                  {historyData.map((_, i) => (
                    <Cell key={i} fill={historyData[i].value === study.best_value ? "#FAAD14" : "#1F4E79"} />
                  ))}
                </Scatter>
              </ScatterChart>
            </ResponsiveContainer>
          </Card>
        </Col>

        {/* Parameter Importance */}
        <Col xs={24} lg={12}>
          <Card title="파라미터 중요도" size="small">
            {importanceData.length > 0 ? (
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={importanceData} layout="vertical" margin={{ left: 100 }}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" domain={[0, 1]} />
                  <YAxis type="category" dataKey="param" />
                  <Tooltip />
                  <Bar dataKey="importance" fill="#2E75B6" barSize={20} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="text-center py-12 text-gray-400">중요도 계산 중...</div>
            )}
          </Card>
        </Col>
      </Row>

      {/* Trial 목록 */}
      <Card title="Trial 결과" className="mt-4" size="small">
        <Table
          dataSource={trials}
          rowKey="trial_number"
          pagination={{ pageSize: 10 }}
          size="small"
          columns={[
            { title: "#", dataIndex: "trial_number", width: 60 },
            { title: "상태", dataIndex: "state", width: 100, render: (s: string) => <StatusBadge status={s} size="small" /> },
            { title: "점수", dataIndex: "value", width: 100, render: (v: number | null) => v?.toFixed(4) ?? "-" },
            { title: "소요시간", dataIndex: "duration_seconds", width: 100, render: (d: number | null) => d ? `${d.toFixed(1)}s` : "-" },
            {
              title: "파라미터",
              dataIndex: "params",
              render: (p: Record<string, unknown>) =>
                Object.entries(p || {}).map(([k, v]) => (
                  <Tag key={k} className="text-xs">{k}: {typeof v === "number" ? (v as number).toFixed(4) : String(v)}</Tag>
                )),
            },
          ]}
        />
      </Card>
    </div>
  );
}
