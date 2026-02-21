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

interface LossChartProps {
  data: EpochMetric[];
}

export default function LossChart({ data }: LossChartProps) {
  return (
    <ResponsiveContainer width="100%" height={350}>
      <LineChart data={data} margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="epoch" label={{ value: "Epoch", position: "insideBottomRight", offset: -5 }} />
        <YAxis label={{ value: "Loss", angle: -90, position: "insideLeft" }} />
        <Tooltip />
        <Legend />
        <Line
          type="monotone"
          dataKey="train_loss"
          stroke="#1890ff"
          name="Train Loss"
          dot={false}
          strokeWidth={2}
        />
        <Line
          type="monotone"
          dataKey="val_loss"
          stroke="#ff4d4f"
          name="Val Loss"
          dot={false}
          strokeWidth={2}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
