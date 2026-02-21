# AgriSafe Workbench

농업 안전 AI 워크벤치 — 7대 농업 사고 유형 감지·예측 통합 플랫폼

## 개요

AgriSafe Workbench는 농업 현장에서 발생하는 7대 사고 유형을 AI 모델로 감지·예측하는 엔드투엔드 MLOps 플랫폼입니다.

### 지원 사고 유형
| 유형 | 모델 | 센서 |
|------|------|------|
| 추락·낙상 | Transformer + Attention | 가속도, 자이로, 기압 |
| 끼임·감김 | LSTM Autoencoder | UWB, IMU, 압력 |
| 온열질환 | LightGBM + Transformer | 심박수, 체온, 환경센서 |
| 전기화재 | YOLO/RT-DETR + 1D-CNN + ViT | 카메라, 전류/전압, 열화상 |
| 차량전복 | Transformer + Attention | IMU, GPS, 조향각 |
| 충돌 | YOLOv8-seg + UWB + Kalman | 카메라, UWB, IMU |
| 질식 | Rule-based + Sensor Fusion | 가스, 산소, 환기 |

## 기술 스택

### Backend
- **Framework**: FastAPI (async)
- **Database**: PostgreSQL + SQLAlchemy 2.0 (async)
- **Task Queue**: Celery + Redis
- **Object Storage**: MinIO
- **ML Tracking**: MLflow
- **Logging**: structlog (JSON 구조화)

### Frontend
- **Framework**: React 18 + TypeScript
- **UI Library**: Ant Design 5
- **State Management**: Zustand
- **Charts**: Recharts
- **Build Tool**: Vite
- **Testing**: Vitest + React Testing Library
- **Component Docs**: Storybook

### ML Engine
- **Deep Learning**: PyTorch 2.4
- **NLP/Vision**: HuggingFace Transformers
- **Traditional ML**: LightGBM, scikit-learn
- **XAI**: SHAP, LIME
- **Experiment Tracking**: MLflow + Optuna HPO

## 프로젝트 구조

```
agrisafe-workbench/
├── backend/                 # FastAPI 백엔드
│   ├── app/
│   │   ├── api/v1/          # REST API 엔드포인트
│   │   ├── core/            # 로깅, 예외, 미들웨어
│   │   ├── models/          # SQLAlchemy ORM 모델
│   │   ├── schemas/         # Pydantic 스키마
│   │   ├── services/        # 비즈니스 로직
│   │   └── tasks/           # Celery 비동기 태스크
│   ├── tests/               # pytest 테스트
│   └── alembic/             # DB 마이그레이션
├── frontend/                # React 프론트엔드
│   ├── src/
│   │   ├── components/      # 공통 컴포넌트
│   │   ├── hooks/           # 커스텀 훅
│   │   ├── layouts/         # 레이아웃
│   │   ├── pages/           # 22개 페이지
│   │   ├── services/        # API 클라이언트
│   │   ├── store/           # Zustand 스토어
│   │   └── types/           # TypeScript 타입
│   └── .storybook/          # Storybook 설정
├── ml-engine/               # ML 학습 엔진
│   ├── engine/
│   │   ├── data/            # 데이터 로더, 샘플러
│   │   ├── models/          # 모델 아키텍처
│   │   └── training/        # 학습기, 메트릭
│   ├── configs/             # 모델 설정 YAML
│   └── tests/               # ML 테스트
└── docker-compose.yml       # 인프라 오케스트레이션
```

## 설치 및 실행

### 사전 요구사항
- Python 3.11+
- Node.js 18+
- Docker & Docker Compose
- NVIDIA GPU (권장, CUDA 12.x)

### 1. 인프라 서비스 실행
```bash
docker-compose up -d postgres redis minio mlflow
```

### 2. 백엔드 실행
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# DB 마이그레이션
alembic upgrade head

# 서버 실행
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Celery 워커 실행
```bash
cd backend
celery -A app.tasks worker --loglevel=info -Q training,preprocessing,inference
```

### 4. 프론트엔드 실행
```bash
cd frontend
npm install
npm run dev
```

### 5. ML 엔진 설정
```bash
cd ml-engine
pip install -r requirements.txt
```

## API 문서

서버 실행 후 아래 URL에서 API 문서를 확인할 수 있습니다:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 개발 가이드

### 코드 품질
```bash
# Backend
cd backend
black app/ tests/          # 코드 포맷팅
isort app/ tests/          # import 정렬
flake8 app/ tests/         # 린팅
mypy app/                  # 타입 체크

# Frontend
cd frontend
npm run lint              # ESLint
npm run format            # Prettier
```

### 테스트
```bash
# Backend
cd backend
pytest                     # 전체 테스트
pytest -v tests/test_health.py  # 개별 테스트
pytest --cov=app           # 커버리지

# Frontend
cd frontend
npm test                   # Vitest
npm run test:coverage      # 커버리지

# ML Engine
cd ml-engine
pytest tests/test_smoke.py  # 모델 smoke test
```

### Storybook (컴포넌트 문서)
```bash
cd frontend
npm run storybook          # http://localhost:6006
```

## 환경 변수

`.env.example`을 `.env`로 복사하고 값을 설정합니다:

| 변수 | 설명 | 기본값 |
|------|------|--------|
| `DATABASE_URL` | PostgreSQL 접속 URL | `postgresql+asyncpg://...` |
| `REDIS_URL` | Redis 접속 URL | `redis://localhost:6379/0` |
| `CELERY_BROKER_URL` | Celery 브로커 URL | `redis://localhost:6379/1` |
| `MINIO_ENDPOINT` | MinIO 엔드포인트 | `localhost:9000` |
| `MLFLOW_TRACKING_URI` | MLflow 추적 서버 | `http://localhost:5001` |
| `SECRET_KEY` | JWT 시크릿 키 | (프로덕션에서 변경 필수) |

## 라이선스

(C) 2024-2026 AgriSafe Team. All rights reserved.
