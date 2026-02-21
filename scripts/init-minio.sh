#!/bin/bash
# MinIO 초기 버킷 생성 스크립트
set -e

echo "Waiting for MinIO to be ready..."
until curl -sf http://localhost:9000/minio/health/live; do
  sleep 2
done

# mc (MinIO Client) 설정
mc alias set local http://localhost:9000 minioadmin minioadmin123

# 기본 버킷 생성
mc mb local/agrisafe-data --ignore-existing
mc mb local/mlflow-artifacts --ignore-existing
mc mb local/model-registry --ignore-existing

echo "MinIO buckets created successfully."
