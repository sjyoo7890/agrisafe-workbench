/* ── 업로드 모달 (DatasetList에서 사용) ───────────────── */

import { Modal, Tabs } from "antd";
import FileUploader from "../../components/common/FileUploader";
import { datasetApi } from "../../services/api";

interface Props {
  open: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export default function UploadModal({ open, onClose, onSuccess }: Props) {
  const handleSingleUpload = async (formData: FormData) => {
    await datasetApi.upload(formData);
    onSuccess();
    onClose();
  };

  const handleFolderUpload = async (formData: FormData) => {
    await datasetApi.uploadFolder(formData);
    onSuccess();
    onClose();
  };

  return (
    <Modal title="데이터셋 업로드" open={open} onCancel={onClose} footer={null} width={640}>
      <Tabs
        items={[
          {
            key: "single",
            label: "파일 업로드",
            children: (
              <FileUploader
                onUpload={handleSingleUpload}
                description="CSV, JSON, Parquet 파일 (최대 500MB)"
              />
            ),
          },
          {
            key: "folder",
            label: "폴더 업로드",
            children: (
              <FileUploader
                onUpload={handleFolderUpload}
                accept=".zip,.tar.gz"
                description="이미지/비디오 폴더 (ZIP 또는 TAR.GZ, 최대 10GB)"
                maxSize={10240}
              />
            ),
          },
        ]}
      />
    </Modal>
  );
}
