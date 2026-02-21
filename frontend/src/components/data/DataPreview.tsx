import React, { useMemo } from 'react';
import { Table, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';

interface DataPreviewProps {
  columns: string[];
  rows: Record<string, unknown>[];
  maxRows?: number;
}

export default function DataPreview({ columns, rows, maxRows = 100 }: DataPreviewProps) {
  const tableColumns: ColumnsType<Record<string, unknown>> = useMemo(
    () =>
      columns.map((col) => ({
        title: col,
        dataIndex: col,
        key: col,
        ellipsis: true,
        render: (value: unknown) => (value == null ? '-' : String(value)),
      })),
    [columns],
  );

  const dataSource = useMemo(
    () =>
      rows.slice(0, maxRows).map((row, index) => ({
        ...row,
        key: (row as Record<string, unknown>).key ?? index,
      })),
    [rows, maxRows],
  );

  return (
    <div>
      <Typography.Text type="secondary" style={{ display: 'block', marginBottom: 8 }}>
        Showing {dataSource.length} of {rows.length} rows
      </Typography.Text>
      <Table
        columns={tableColumns}
        dataSource={dataSource}
        size="small"
        scroll={{ x: 'max-content' }}
        pagination={{
          defaultPageSize: 20,
          showSizeChanger: true,
          pageSizeOptions: ['10', '20', '50', '100'],
          showTotal: (total, range) => `${range[0]}-${range[1]} of ${total}`,
        }}
      />
    </div>
  );
}
