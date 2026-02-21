import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";

const COLORS = ["#1890ff", "#52c41a", "#faad14", "#722ed1", "#eb2f96", "#13c2c2"];

interface ROCCurveProps {
  data: { fpr: number[]; tpr: number[] }[];
  labels?: string[];
}

/** Compute AUC via trapezoidal rule */
function computeAUC(fpr: number[], tpr: number[]): number {
  let auc = 0;
  for (let i = 1; i < fpr.length; i++) {
    auc += (fpr[i] - fpr[i - 1]) * (tpr[i] + tpr[i - 1]) / 2;
  }
  return auc;
}

export default function ROCCurve({ data, labels }: ROCCurveProps) {
  // Merge all curves into a single data array keyed by index
  const maxLen = Math.max(...data.map((d) => d.fpr.length));
  const merged = Array.from({ length: maxLen }, (_, i) => {
    const point: Record<string, number> = {};
    data.forEach((curve, idx) => {
      if (i < curve.fpr.length) {
        point[`fpr_${idx}`] = curve.fpr[i];
        point[`tpr_${idx}`] = curve.tpr[i];
      }
    });
    return point;
  });

  // Build a diagonal reference dataset
  const diagonal = [
    { x: 0, y: 0 },
    { x: 1, y: 1 },
  ];

  const aucs = data.map((curve) => computeAUC(curve.fpr, curve.tpr));

  return (
    <ResponsiveContainer width="100%" height={350}>
      <LineChart margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          type="number"
          dataKey="x"
          domain={[0, 1]}
          label={{ value: "False Positive Rate", position: "insideBottomRight", offset: -5 }}
          allowDuplicatedCategory={false}
        />
        <YAxis
          type="number"
          domain={[0, 1]}
          label={{ value: "True Positive Rate", angle: -90, position: "insideLeft" }}
        />
        <Tooltip />
        <Legend />
        {/* Diagonal reference line */}
        <Line
          data={diagonal}
          dataKey="y"
          stroke="#d9d9d9"
          strokeDasharray="5 5"
          dot={false}
          name="Random (AUC=0.50)"
          legendType="none"
        />
        {/* ROC curves */}
        {data.map((curve, idx) => {
          const curveData = curve.fpr.map((fpr, i) => ({
            x: fpr,
            y: curve.tpr[i],
          }));
          const label = labels?.[idx] ?? `Class ${idx}`;
          return (
            <Line
              key={idx}
              data={curveData}
              dataKey="y"
              stroke={COLORS[idx % COLORS.length]}
              name={`${label} (AUC=${aucs[idx].toFixed(2)})`}
              dot={false}
              strokeWidth={2}
            />
          );
        })}
        <ReferenceLine
          segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]}
          stroke="#bfbfbf"
          strokeDasharray="5 5"
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
