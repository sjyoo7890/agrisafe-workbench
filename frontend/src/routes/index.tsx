/* ── React Router 설정 ────────────────────────────────── */

import { lazy, Suspense } from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { Spin } from "antd";

const Loader = (
  <div className="flex items-center justify-center h-64">
    <Spin size="large" tip="로딩 중..." />
  </div>
);

// Lazy-loaded pages
const Dashboard = lazy(() => import("../pages/Dashboard"));
const DatasetList = lazy(() => import("../pages/DataManagement/DatasetList"));
const DatasetDetail = lazy(() => import("../pages/DataManagement/DatasetDetail"));
const PreprocessPipeline = lazy(() => import("../pages/DataManagement/PreprocessPipeline"));
const LabelingConfig = lazy(() => import("../pages/DataManagement/LabelingConfig"));
const ModelList = lazy(() => import("../pages/ModelStudio/ModelList"));
const ModelConfig = lazy(() => import("../pages/ModelStudio/ModelConfig"));
const ModelDetail = lazy(() => import("../pages/ModelStudio/ModelDetail"));
const TrainingLauncher = lazy(() => import("../pages/Training/TrainingLauncher"));
const TrainingMonitor = lazy(() => import("../pages/Training/TrainingMonitor"));
const TrainingHistory = lazy(() => import("../pages/Training/TrainingHistory"));
const ExperimentList = lazy(() => import("../pages/Experiments/ExperimentList"));
const ExperimentCompare = lazy(() => import("../pages/Experiments/ExperimentCompare"));
const HPOConfig = lazy(() => import("../pages/Experiments/HPOConfig"));
const HPOResults = lazy(() => import("../pages/Experiments/HPOResults"));
const InferencePlayground = lazy(() => import("../pages/Inference/InferencePlayground"));
const BatchInference = lazy(() => import("../pages/Inference/BatchInference"));
const ResultViewer = lazy(() => import("../pages/Inference/ResultViewer"));
const DeploymentList = lazy(() => import("../pages/Deployments/DeploymentList"));
const DeploymentDashboard = lazy(() => import("../pages/Deployments/DeploymentDashboard"));
const RegistryList = lazy(() => import("../pages/ModelRegistry/RegistryList"));
const ModelVersionDetail = lazy(() => import("../pages/ModelRegistry/ModelVersionDetail"));

export default function AppRoutes() {
  return (
    <Suspense fallback={Loader}>
      <Routes>
        <Route path="/" element={<Dashboard />} />

        {/* 데이터 관리 */}
        <Route path="/data" element={<DatasetList />} />
        <Route path="/data/:id" element={<DatasetDetail />} />
        <Route path="/data/:id/preprocess" element={<PreprocessPipeline />} />
        <Route path="/data/:id/labeling" element={<LabelingConfig />} />

        {/* 모델 스튜디오 */}
        <Route path="/models" element={<ModelList />} />
        <Route path="/models/new" element={<ModelConfig />} />
        <Route path="/models/:id" element={<ModelDetail />} />

        {/* 학습 */}
        <Route path="/training" element={<TrainingLauncher />} />
        <Route path="/training/monitor/:taskId" element={<TrainingMonitor />} />
        <Route path="/training/history" element={<TrainingHistory />} />

        {/* 실험 */}
        <Route path="/experiments" element={<ExperimentList />} />
        <Route path="/experiments/:id/compare" element={<ExperimentCompare />} />
        <Route path="/experiments/:id/hpo" element={<HPOConfig />} />
        <Route path="/experiments/:id/hpo/:studyId" element={<HPOResults />} />

        {/* 추론 */}
        <Route path="/inference" element={<InferencePlayground />} />
        <Route path="/inference/batch" element={<BatchInference />} />
        <Route path="/inference/:jobId/result" element={<ResultViewer />} />

        {/* 배포 */}
        <Route path="/deployments" element={<DeploymentList />} />
        <Route path="/deployments/:id" element={<DeploymentDashboard />} />

        {/* 모델 레지스트리 */}
        <Route path="/registry" element={<RegistryList />} />
        <Route path="/registry/:modelId/versions/:versionId" element={<ModelVersionDetail />} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
