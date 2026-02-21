from celery import Celery

from app.config import settings

celery_app = Celery(
    "agrisafe",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Seoul",
    enable_utc=True,
    task_track_started=True,
    task_routes={
        "app.tasks.training_task.*": {"queue": "training"},
        "app.tasks.hpo_task.*": {"queue": "training"},
        "app.tasks.preprocessing_task.*": {"queue": "preprocessing"},
        "app.tasks.inference_task.*": {"queue": "inference"},
        "app.tasks.labeling_task.*": {"queue": "preprocessing"},
    },
)

celery_app.autodiscover_tasks(["app.tasks"])
