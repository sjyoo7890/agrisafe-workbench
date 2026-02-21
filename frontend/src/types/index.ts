/* ── AgriSafe 공통 타입 정의 ─────────────────────────────── */

// ── 페이지네이션 ──
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  total_pages: number;
}

// ── 사용자 ──
export interface User {
  id: string;
  email: string;
  name: string;
  is_active: boolean;
}

export interface AuthToken {
  access_token: string;
  token_type: string;
}

// ── 데이터셋 ──
export type FileType = "csv" | "json" | "parquet" | "image" | "video";
export type DatasetStatus = "uploading" | "validating" | "processing" | "ready" | "error" | "archived";

export interface Dataset {
  id: string;
  name: string;
  description?: string;
  file_type: FileType;
  file_size: number;
  file_count: number;
  storage_path: string;
  schema_info?: Record<string, unknown>;
  statistics?: Record<string, unknown>;
  preview_data?: unknown[];
  status: DatasetStatus;
  error_message?: string;
  current_version: number;
  owner_id: string;
  created_at: string;
  updated_at: string;
}

export interface DatasetVersion {
  id: string;
  dataset_id: string;
  version: number;
  description?: string;
  change_type: string;
  created_at: string;
}

// ── 전처리 ──
export type PipelineStatus = "pending" | "running" | "completed" | "failed";

export interface PreprocessingPipeline {
  id: string;
  name: string;
  dataset_id: string;
  steps: PreprocessStep[];
  status: PipelineStatus;
  progress: number;
  created_at: string;
}

export interface PreprocessStep {
  type: string;
  params: Record<string, unknown>;
}

// ── 라벨링 ──
export type AccidentType = "fall" | "entanglement" | "heat_illness" | "electrical_fire" | "vehicle_rollover" | "collision" | "suffocation";

export interface LabelingJob {
  id: string;
  dataset_id: string;
  target_accident_types: AccidentType[];
  status: string;
  progress: number;
  label_distribution?: Record<string, number>;
  created_at: string;
}

// ── 모델 ──
export type ModelSourceType = "huggingface" | "custom" | "uploaded";
export type ModelStatus = "draft" | "staging" | "production" | "archived";

export interface MLModel {
  id: string;
  name: string;
  description?: string;
  framework: string;
  architecture?: string;
  source_type: ModelSourceType;
  source_uri?: string;
  num_parameters?: number;
  status: ModelStatus;
  created_at: string;
  updated_at: string;
}

export interface ModelVersion {
  id: string;
  model_id: string;
  version: number;
  storage_path: string;
  metrics?: Record<string, number>;
  description?: string;
  created_at: string;
}

// ── 실험 ──
export type ExperimentStatus = "created" | "running" | "completed" | "failed";
export type RunStatus = "queued" | "running" | "completed" | "failed" | "stopped";

export interface Experiment {
  id: string;
  name: string;
  description?: string;
  dataset_id: string;
  model_id: string;
  status: ExperimentStatus;
  mlflow_experiment_id?: string;
  tags?: Record<string, string>;
  created_at: string;
  updated_at: string;
}

export interface ExperimentRun {
  id: string;
  experiment_id: string;
  run_number: number;
  hyperparameters: Record<string, unknown>;
  metrics?: Record<string, number>;
  best_metric_value?: number;
  status: RunStatus;
  mlflow_run_id?: string;
  error_message?: string;
  started_at?: string;
  completed_at?: string;
  created_at: string;
}

// ── 학습 ──
export interface TrainingProgress {
  progress: number;
  current_epoch: number;
  total_epochs: number;
  metrics?: Record<string, number>;
  message: string;
}

export interface TrainingJob {
  id: string;
  experiment_run_id: string;
  celery_task_id?: string;
  status: string;
  progress: number;
  current_epoch: number;
  total_epochs: number;
  metrics_history?: Record<string, unknown>[];
  error_message?: string;
  started_at?: string;
  completed_at?: string;
}

// ── HPO ──
export interface HPOStudy {
  id: string;
  experiment_id: string;
  status: string;
  search_strategy: string;
  n_trials: number;
  completed_trials: number;
  best_params?: Record<string, unknown>;
  best_value?: number;
  importance?: Record<string, number>;
  trials: HPOTrial[];
  created_at?: string;
}

export interface HPOTrial {
  trial_number: number;
  params: Record<string, unknown>;
  value?: number;
  state: string;
  duration_seconds?: number;
}

// ── 추론 ──
export interface InferenceResult {
  id: string;
  predictions: number[];
  confidence: number[];
  xai_data?: Record<string, unknown>;
  created_at: string;
}

// ── 배포 ──
export interface Deployment {
  id: string;
  name: string;
  model_id: string;
  model_version_id?: string;
  endpoint_url: string;
  status: string;
  created_at: string;
  updated_at: string;
}

// ── 하이퍼파라미터 메타 ──
export interface ParamMeta {
  name: string;
  label: string;
  type: "float" | "int" | "select" | "bool";
  min?: number;
  max?: number;
  default: unknown;
  log_scale?: boolean;
  options?: unknown[];
}

// ── 차트 데이터 ──
export interface EpochMetric {
  epoch: number;
  train_loss?: number;
  val_loss?: number;
  train_accuracy?: number;
  val_accuracy?: number;
  val_f1_macro?: number;
}

export interface ConfusionMatrixData {
  matrix: number[][];
  labels: string[];
}

export interface FeatureImportance {
  feature: string;
  importance: number;
}
