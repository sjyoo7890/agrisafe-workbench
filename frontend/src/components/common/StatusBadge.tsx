/* ── 상태 배지 컴포넌트 ──────────────────────────────── */

import { Tag } from "antd";
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  SyncOutlined,
  CloseCircleOutlined,
  ExclamationCircleOutlined,
  StopOutlined,
} from "@ant-design/icons";

const STATUS_MAP: Record<string, { color: string; icon: React.ReactNode; label: string }> = {
  // 공통
  created: { color: "default", icon: <ClockCircleOutlined />, label: "생성됨" },
  ready: { color: "green", icon: <CheckCircleOutlined />, label: "준비됨" },
  completed: { color: "green", icon: <CheckCircleOutlined />, label: "완료" },
  running: { color: "blue", icon: <SyncOutlined spin />, label: "실행 중" },
  failed: { color: "red", icon: <CloseCircleOutlined />, label: "실패" },
  error: { color: "red", icon: <CloseCircleOutlined />, label: "오류" },
  stopped: { color: "orange", icon: <StopOutlined />, label: "중단됨" },
  queued: { color: "geekblue", icon: <ClockCircleOutlined />, label: "대기 중" },
  pending: { color: "default", icon: <ClockCircleOutlined />, label: "대기" },
  // 모델
  draft: { color: "default", icon: <ClockCircleOutlined />, label: "Draft" },
  staging: { color: "orange", icon: <ExclamationCircleOutlined />, label: "Staging" },
  production: { color: "green", icon: <CheckCircleOutlined />, label: "Production" },
  archived: { color: "default", icon: <StopOutlined />, label: "Archived" },
  // 데이터
  uploading: { color: "blue", icon: <SyncOutlined spin />, label: "업로드 중" },
  validating: { color: "cyan", icon: <SyncOutlined spin />, label: "검증 중" },
  processing: { color: "blue", icon: <SyncOutlined spin />, label: "처리 중" },
};

interface Props {
  status: string;
  size?: "default" | "small";
}

export default function StatusBadge({ status, size }: Props) {
  const info = STATUS_MAP[status] || { color: "default", icon: null, label: status };
  return (
    <Tag color={info.color} icon={info.icon} style={size === "small" ? { fontSize: 11 } : undefined}>
      {info.label}
    </Tag>
  );
}
