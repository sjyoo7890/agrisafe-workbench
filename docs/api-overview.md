# AgriSafe Workbench API

## Base URL

```
http://localhost:8000/api/v1
```

## Endpoints

| Method | Path       | Description        |
|--------|------------|--------------------|
| GET    | `/health`  | 서비스 헬스체크     |
| GET    | `/api/v1/status` | API 상태 확인 |

## Authentication

TBD - JWT 기반 인증 예정

## 외부 서비스

| Service    | URL                     | 용도             |
|------------|-------------------------|------------------|
| MinIO      | http://localhost:9000   | 오브젝트 스토리지 |
| MLflow     | http://localhost:5001   | 실험 트래킹       |
| PostgreSQL | localhost:5432          | 메인 DB          |
| Redis      | localhost:6379          | 캐시 / 메시지 브로커 |
