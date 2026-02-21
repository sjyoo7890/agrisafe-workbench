import { Progress, Statistic, Space } from "antd";

interface GPUMonitorProps {
  utilization: number;
  memory_used: number;
  memory_total: number;
  temperature?: number;
}

function formatBytes(bytes: number): string {
  const gb = bytes / (1024 * 1024 * 1024);
  return `${gb.toFixed(1)} GB`;
}

export default function GPUMonitor({
  utilization,
  memory_used,
  memory_total,
  temperature,
}: GPUMonitorProps) {
  const memoryPercent =
    memory_total > 0 ? Math.round((memory_used / memory_total) * 100) : 0;

  const utilizationColor =
    utilization > 90 ? "#ff4d4f" : utilization > 70 ? "#faad14" : "#52c41a";
  const memoryColor =
    memoryPercent > 90 ? "#ff4d4f" : memoryPercent > 70 ? "#faad14" : "#1890ff";

  return (
    <Space size="large" align="start" wrap>
      <div style={{ textAlign: "center" }}>
        <Progress
          type="circle"
          percent={utilization}
          strokeColor={utilizationColor}
          format={(pct) => `${pct}%`}
        />
        <div style={{ marginTop: 8, fontWeight: 500 }}>GPU Utilization</div>
      </div>

      <div style={{ textAlign: "center" }}>
        <Progress
          type="circle"
          percent={memoryPercent}
          strokeColor={memoryColor}
          format={() => `${memoryPercent}%`}
        />
        <div style={{ marginTop: 8, fontWeight: 500 }}>VRAM Usage</div>
      </div>

      <Space direction="vertical" size="middle" style={{ minWidth: 140 }}>
        <Statistic
          title="Memory Used"
          value={formatBytes(memory_used)}
          suffix={`/ ${formatBytes(memory_total)}`}
        />
        {temperature !== undefined && (
          <Statistic
            title="Temperature"
            value={temperature}
            suffix="°C"
            valueStyle={{
              color:
                temperature > 85
                  ? "#ff4d4f"
                  : temperature > 70
                    ? "#faad14"
                    : "#52c41a",
            }}
          />
        )}
      </Space>
    </Space>
  );
}
