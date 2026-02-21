#!/bin/bash
# 개발 환경 초기 설정 스크립트
set -e

echo "=== AgriSafe Workbench 개발 환경 설정 ==="

# .env 파일 생성
if [ ! -f .env ]; then
  cp .env.example .env
  echo "[OK] .env 파일 생성됨"
else
  echo "[SKIP] .env 파일 이미 존재"
fi

# Docker Compose 빌드 및 실행
echo "Docker 이미지 빌드 중..."
docker compose build

echo "서비스 시작 중..."
docker compose up -d

echo ""
echo "=== 서비스 상태 ==="
docker compose ps

echo ""
echo "=== 접속 정보 ==="
echo "  Frontend  : http://localhost:3000"
echo "  Backend   : http://localhost:8000"
echo "  API Docs  : http://localhost:8000/docs"
echo "  MLflow    : http://localhost:5001"
echo "  MinIO     : http://localhost:9001 (minioadmin / minioadmin123)"
echo "  PostgreSQL: localhost:5432 (agrisafe / agrisafe_pass)"
echo "  Redis     : localhost:6379"
