#!/bin/bash
exec mlflow server \
  --host 0.0.0.0 \
  --port 5001 \
  --backend-store-uri "${MLFLOW_BACKEND_STORE_URI}" \
  --default-artifact-root "${MLFLOW_ARTIFACT_ROOT}"
