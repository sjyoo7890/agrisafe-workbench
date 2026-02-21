import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import type { EpochMetric } from "../../types";

const COLORS = ["#1890ff", "#52c41a", "#faad14", "#722ed1", "#eb2f96", "#13c2c2"];

interface MetricsChartProps {
  data: EpochMetric[];
  metrics?: string[];
}

export default function MetricsChart({
  data,
  metrics = ["val_accuracy", "val_f1_macro"],
}: MetricsChartProps) {
  return (
    <ResponsiveContainer width="100%" height={350}>
      <LineChart data={data} margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="epoch" label={{ value: "Epoch", position: "insideBottomRight", offset: -5 }} />
        <YAxis domain={[0, 1]} label={{ value: "Score", angle: -90, position: "insideLeft" }} />
        <Tooltip />
        <Legend />
        {metrics.map((metric, idx) => (
          <Line
            key={metric}
            type="monotone"
            dataKey={metric}
            stroke={COLORS[idx % COLORS.length]}
            name={metric}
            dot={false}
            strokeWidth={2}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
