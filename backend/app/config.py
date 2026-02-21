from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── Database ────────────────────────────────────
    database_url: str = "postgresql+asyncpg://agrisafe:agrisafe_pass@localhost:5432/agrisafe_db"

    # ── Redis / Celery ──────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # ── MinIO ───────────────────────────────────────
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin123"
    minio_bucket: str = "agrisafe-data"
    minio_bucket_versions: str = "agrisafe-versions"
    minio_secure: bool = False

    # ── MLflow ──────────────────────────────────────
    mlflow_tracking_uri: str = "http://localhost:5001"

    # ── JWT Auth ────────────────────────────────────
    secret_key: str = "dev-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # ── CORS ────────────────────────────────────────
    cors_origins: list[str] = ["http://localhost:3000"]

    model_config = {"env_file": ".env"}


settings = Settings()
