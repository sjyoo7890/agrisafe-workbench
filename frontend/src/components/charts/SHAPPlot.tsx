import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import type { FeatureImportance } from "../../types";

interface SHAPPlotProps {
  data: FeatureImportance[];
}

export default function SHAPPlot({ data }: SHAPPlotProps) {
  // Sort by absolute importance descending
  const sorted = [...data].sort(
    (a, b) => Math.abs(b.importance) - Math.abs(a.importance)
  );

  return (
    <ResponsiveContainer width="100%" height={Math.max(350, sorted.length * 32)}>
      <BarChart
        data={sorted}
        layout="vertical"
        margin={{ top: 5, right: 30, left: 100, bottom: 5 }}
      >
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          type="number"
          label={{ value: "SHAP Importance", position: "insideBottomRight", offset: -5 }}
        />
        <YAxis
          type="category"
          dataKey="feature"
          width={90}
          tick={{ fontSize: 12 }}
        />
        <Tooltip />
        <Bar dataKey="importance" name="Importance">
          {sorted.map((entry, idx) => (
            <Cell
              key={idx}
              fill={entry.importance >= 0 ? "#1890ff" : "#ff4d4f"}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
