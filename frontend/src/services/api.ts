/* ── Axios API 인스턴스 + 엔드포인트 함수 ─────────────── */

import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api/v1",
  timeout: 60000,
  headers: { "Content-Type": "application/json" },
});

// JWT 토큰 주입
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("token");
      window.location.href = "/login";
    }
    return Promise.reject(err);
  },
);

export default api;

/* ── Auth ── */
export const authApi = {
  login: (email: string, password: string) =>
    api.post("/auth/login", new URLSearchParams({ username: email, password }), {
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    }),
  register: (email: string, password: string, name: string) =>
    api.post("/auth/register", { email, password, name }),
  me: () => api.get("/auth/me"),
};

/* ── Datasets ── */
export const datasetApi = {
  list: (page = 1, size = 20, search?: string) =>
    api.get("/datasets", { params: { page, size, search } }),
  get: (id: string) => api.get(`/datasets/${id}`),
  upload: (formData: FormData) =>
    api.post("/datasets/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 600000,
    }),
  uploadFolder: (formData: FormData) =>
    api.post("/datasets/upload/folder", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 600000,
    }),
  getVersions: (id: string) => api.get(`/datasets/${id}/versions`),
  getVersionDiff: (id: string, v1: number, v2: number) =>
    api.get(`/datasets/${id}/versions/diff`, { params: { version_a: v1, version_b: v2 } }),
  split: (id: string, data: unknown) => api.post(`/datasets/${id}/split`, data),
};

/* ── Preprocessing ── */
export const preprocessApi = {
  createPipeline: (data: unknown) => api.post("/preprocessing/pipelines", data),
  listPipelines: (datasetId: string) =>
    api.get("/preprocessing/pipelines", { params: { dataset_id: datasetId } }),
  executePipeline: (id: string) => api.post(`/preprocessing/pipelines/${id}/execute`),
};

/* ── Labeling ── */
export const labelingApi = {
  createJob: (data: unknown) => api.post("/labeling/jobs", data),
  listJobs: (datasetId: string) =>
    api.get("/labeling/jobs", { params: { dataset_id: datasetId } }),
  getThresholds: () => api.get("/labeling/thresholds"),
  updateThresholds: (data: unknown) => api.put("/labeling/thresholds", data),
};

/* ── Models ── */
export const modelApi = {
  list: (page = 1, size = 20, status?: string, search?: string) =>
    api.get("/models", { params: { page, size, status, search } }),
  get: (id: string) => api.get(`/models/${id}`),
  create: (data: unknown) => api.post("/models", data),
  updateStatus: (id: string, status: string) =>
    api.put(`/models/${id}/status`, { status }),
  getVersions: (id: string) => api.get(`/models/${id}/versions`),
  compareVersions: (id: string, versionIds?: string[]) =>
    api.post(`/models/${id}/versions/compare`, { version_ids: versionIds }),
  promote: (id: string, targetStatus: string) =>
    api.post(`/models/${id}/promote`, { target_status: targetStatus }),
  getRegistry: (id: string) => api.get(`/models/${id}/registry`),
  getProduction: (id: string) => api.get(`/models/${id}/registry/production`),
  getArtifacts: (modelId: string, versionId: string) =>
    api.get(`/models/${modelId}/versions/${versionId}/artifacts`),
};

/* ── Experiments ── */
export const experimentApi = {
  list: (page = 1, size = 20, search?: string) =>
    api.get("/experiments", { params: { page, size, search } }),
  get: (id: string) => api.get(`/experiments/${id}`),
  create: (data: unknown) => api.post("/experiments", data),
  delete: (id: string) => api.delete(`/experiments/${id}`),
  getHyperparamConfig: () => api.get("/experiments/config/hyperparameters"),
  validateHyperparams: (data: unknown) =>
    api.post("/experiments/config/hyperparameters/validate", data),
};

/* ── Experiment Runs ── */
export const runApi = {
  list: (expId: string, page = 1, size = 20) =>
    api.get(`/experiments/${expId}/runs`, { params: { page, size } }),
  get: (expId: string, runId: string) =>
    api.get(`/experiments/${expId}/runs/${runId}`),
  create: (expId: string, data: unknown) =>
    api.post(`/experiments/${expId}/runs`, data),
  getMetrics: (expId: string, runId: string) =>
    api.get(`/experiments/${expId}/runs/${runId}/metrics`),
  stop: (expId: string, runId: string) =>
    api.post(`/experiments/${expId}/runs/${runId}/stop`),
  getBest: (expId: string, topK = 5) =>
    api.get(`/experiments/${expId}/best-runs`, { params: { top_k: topK } }),
  compare: (expId: string, runIds: string[]) =>
    api.post(`/experiments/${expId}/compare`, { run_ids: runIds }),
  getMlflowDetail: (expId: string, runId: string) =>
    api.get(`/experiments/${expId}/mlflow/runs/${runId}`),
  searchBest: (expId: string, metric: string, topK = 5) =>
    api.post(`/experiments/${expId}/mlflow/best-runs`, { metric, top_k: topK }),
};

/* ── HPO ── */
export const hpoApi = {
  start: (expId: string, data: unknown) =>
    api.post(`/experiments/${expId}/hpo`, data),
  list: (expId: string) => api.get(`/experiments/${expId}/hpo`),
  get: (expId: string, studyId: string) =>
    api.get(`/experiments/${expId}/hpo/${studyId}`),
  stop: (expId: string, studyId: string) =>
    api.post(`/experiments/${expId}/hpo/${studyId}/stop`),
};

/* ── Training Status ── */
export const trainingApi = {
  getStatus: (taskId: string) => api.get(`/training/status/${taskId}`),
  getHPOStatus: (taskId: string) => api.get(`/training/status/hpo/${taskId}`),
};

/* ── Inference ── */
export const inferenceApi = {
  predict: (data: FormData) =>
    api.post("/inference/predict", data, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 300000,
    }),
  predictJson: (data: unknown) => api.post("/inference/predict", data),
  batch: (data: unknown) => api.post("/inference/batch", data),
  getJob: (jobId: string) => api.get(`/inference/jobs/${jobId}`),
  listJobs: (page = 1, size = 20) =>
    api.get("/inference/jobs", { params: { page, size } }),
};

/* ── Deployments ── */
export const deploymentApi = {
  list: (page = 1, size = 20) =>
    api.get("/deployments", { params: { page, size } }),
  get: (id: string) => api.get(`/deployments/${id}`),
  create: (data: unknown) => api.post("/deployments", data),
  delete: (id: string) => api.delete(`/deployments/${id}`),
  getMetrics: (id: string) => api.get(`/deployments/${id}/metrics`),
  updateStatus: (id: string, status: string) =>
    api.put(`/deployments/${id}/status`, { status }),
};

