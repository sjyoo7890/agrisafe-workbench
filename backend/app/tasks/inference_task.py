import time

from app.tasks import celery_app


@celery_app.task(name="app.tasks.inference_task.run_inference", bind=True)
def run_inference(self, job_id: str, model_id: str, input_data: dict | None = None, input_path: str | None = None):
    """
    추론 실행 태스크.

    실제 구현에서는 모델을 로드하고 추론을 수행합니다.
    """
    time.sleep(1)

    self.update_state(
        state="PROGRESS",
        meta={"progress": 50, "message": "모델 로드 완료, 추론 중..."},
    )

    time.sleep(1)

    return {
        "status": "completed",
        "job_id": job_id,
        "predictions": [
            {"label": "healthy", "confidence": 0.92},
        ],
    }
