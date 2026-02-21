import type { ConfusionMatrixData } from "../../types";

interface ConfusionMatrixProps {
  data: ConfusionMatrixData;
}

function getCellColor(value: number, max: number): string {
  if (max === 0) return "rgb(255, 255, 255)";
  const intensity = value / max;
  const r = Math.round(255 - intensity * 230);
  const g = Math.round(255 - intensity * 230);
  const b = 255;
  return `rgb(${r}, ${g}, ${b})`;
}

export default function ConfusionMatrix({ data }: ConfusionMatrixProps) {
  const { matrix, labels } = data;
  const maxVal = Math.max(...matrix.flat(), 1);

  return (
    <div style={{ overflowX: "auto" }}>
      <table
        style={{
          borderCollapse: "collapse",
          textAlign: "center",
          fontSize: 13,
        }}
      >
        <thead>
          <tr>
            <th style={{ padding: "6px 10px", border: "1px solid #d9d9d9" }}>
              Actual \ Predicted
            </th>
            {labels.map((label) => (
              <th
                key={label}
                style={{
                  padding: "6px 10px",
                  border: "1px solid #d9d9d9",
                  fontWeight: 600,
                }}
              >
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, rowIdx) => (
            <tr key={labels[rowIdx]}>
              <td
                style={{
                  padding: "6px 10px",
                  border: "1px solid #d9d9d9",
                  fontWeight: 600,
                }}
              >
                {labels[rowIdx]}
              </td>
              {row.map((cell, colIdx) => (
                <td
                  key={`${rowIdx}-${colIdx}`}
                  style={{
                    padding: "6px 10px",
                    border: "1px solid #d9d9d9",
                    backgroundColor: getCellColor(cell, maxVal),
                    color: cell / maxVal > 0.6 ? "#fff" : "#000",
                    fontWeight: rowIdx === colIdx ? 700 : 400,
                    minWidth: 48,
                  }}
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
