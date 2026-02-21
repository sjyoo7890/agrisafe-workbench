import React, { useMemo } from 'react';
import { Descriptions, Typography } from 'antd';

interface ColumnStats {
  count: number;
  mean?: number;
  std?: number;
  min?: number;
  max?: number;
  dtype: string;
}

interface StatsSummaryProps {
  statistics: Record<string, ColumnStats>;
}

const fmt = (v: number | undefined) => (v == null ? '-' : Number(v.toFixed(4)).toString());

export default function StatsSummary({ statistics }: StatsSummaryProps) {
  const grouped = useMemo(() => {
    const groups: Record<string, [string, ColumnStats][]> = {};
    for (const [col, stats] of Object.entries(statistics)) {
      const key = stats.dtype;
      (groups[key] ??= []).push([col, stats]);
    }
    return groups;
  }, [statistics]);

  const isNumeric = (dtype: string) =>
    ['int', 'float', 'int64', 'float64', 'number', 'numeric'].some((t) =>
      dtype.toLowerCase().includes(t),
    );

  return (
    <div>
      {Object.entries(grouped).map(([dtype, cols]) => (
        <div key={dtype} style={{ marginBottom: 24 }}>
          <Typography.Title level={5} style={{ marginBottom: 12 }}>
            {dtype}
          </Typography.Title>
          {cols.map(([col, stats]) => (
            <Descriptions
              key={col}
              title={col}
              bordered
              size="small"
              column={isNumeric(dtype) ? 5 : 2}
              style={{ marginBottom: 16 }}
            >
              <Descriptions.Item label="Count">{stats.count}</Descriptions.Item>
              {isNumeric(dtype) ? (
                <>
                  <Descriptions.Item label="Mean">{fmt(stats.mean)}</Descriptions.Item>
                  <Descriptions.Item label="Std">{fmt(stats.std)}</Descriptions.Item>
                  <Descriptions.Item label="Min">{fmt(stats.min)}</Descriptions.Item>
                  <Descriptions.Item label="Max">{fmt(stats.max)}</Descriptions.Item>
                </>
              ) : (
                <Descriptions.Item label="Unique">{stats.count}</Descriptions.Item>
              )}
            </Descriptions>
          ))}
        </div>
      ))}
    </div>
  );
}
