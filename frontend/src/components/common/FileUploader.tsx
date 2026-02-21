/* ── 파일 업로드 컴포넌트 ─────────────────────────────── */

import { Upload, message } from "antd";
import { InboxOutlined } from "@ant-design/icons";
import type { UploadProps } from "antd";

const { Dragger } = Upload;

interface Props {
  onUpload: (formData: FormData) => Promise<void>;
  accept?: string;
  multiple?: boolean;
  maxSize?: number; // MB
  description?: string;
}

export default function FileUploader({
  onUpload,
  accept = ".csv,.json,.parquet,.zip,.tar.gz",
  multiple = false,
  maxSize = 500,
  description,
}: Props) {
  const props: UploadProps = {
    name: "file",
    multiple,
    accept,
    customRequest: async ({ file, onSuccess, onError }) => {
      try {
        const formData = new FormData();
        formData.append("file", file as File);
        await onUpload(formData);
        onSuccess?.({});
        message.success("업로드 완료");
      } catch (err) {
        onError?.(err as Error);
        message.error("업로드 실패");
      }
    },
    beforeUpload: (file) => {
      const isLt = file.size / 1024 / 1024 < maxSize;
      if (!isLt) {
        message.error(`파일 크기는 ${maxSize}MB 이하여야 합니다`);
        return Upload.LIST_IGNORE;
      }
      return true;
    },
    showUploadList: { showPreviewIcon: false },
  };

  return (
    <Dragger {...props}>
      <p className="ant-upload-drag-icon">
        <InboxOutlined />
      </p>
      <p className="ant-upload-text">클릭하거나 파일을 드래그하여 업로드</p>
      <p className="ant-upload-hint">
        {description || `지원 형식: CSV, JSON, Parquet, ZIP (최대 ${maxSize}MB)`}
      </p>
    </Dragger>
  );
}
