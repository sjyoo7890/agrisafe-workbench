"""전처리 파이프라인 Celery 태스크."""

from datetime import datetime, timezone

from app.tasks import celery_app
from app.utils.storage import download_file, upload_file


@celery_app.task(name="app.tasks.preprocessing_task.run_preprocessing", bind=True)
def run_preprocessing(
    self,
    pipeline_id: str,
    dataset_id: str,
    storage_path: str,
    data_category: str,
    steps: list[dict],
):
    """
    전처리 파이프라인을 실행하고, 결과를 새 MinIO 객체로 저장합니다.

    진행률을 Celery state로 업데이트하여 WebSocket/폴링으로 추적 가능.
    """
    total_steps = len(steps)

    try:
        self.update_state(
            state="PROGRESS",
            meta={"progress": 5, "message": "원본 데이터 다운로드 중..."},
        )

        # 1) MinIO에서 원본 다운로드
        file_data = download_file(storage_path)

        self.update_state(
            state="PROGRESS",
            meta={"progress": 10, "message": "전처리 시작..."},
        )

        # 2) 카테고리별 처리
        if data_category == "sensor":
            from app.services.preprocessing_service import process_sensor_data

            # 단계별 진행률 업데이트
            result_bytes = file_data
            meta_all: dict = {}
            for i, step in enumerate(steps, 1):
                self.update_state(
                    state="PROGRESS",
                    meta={
                        "progress": 10 + int(80 * i / total_steps),
                        "current_step": i,
                        "total_steps": total_steps,
                        "step_type": step.get("type", "unknown"),
                        "message": f"센서 전처리 [{i}/{total_steps}]: {step.get('type')}",
                    },
                )
                result_bytes, meta = process_sensor_data(result_bytes, [step])
                meta_all.update(meta)

            content_type = "text/csv"
            filename = "preprocessed_sensor_data.csv"

        elif data_category == "image":
            from app.services.preprocessing_service import process_image_data

            self.update_state(
                state="PROGRESS",
                meta={"progress": 20, "message": "이미지 전처리 중..."},
            )
            result_bytes, meta_all = process_image_data(file_data, steps)
            content_type = "application/zip"
            filename = "preprocessed_images.zip"

        else:
            raise ValueError(f"지원하지 않는 데이터 카테고리: {data_category}")

        # 3) 결과를 MinIO에 업로드
        self.update_state(
            state="PROGRESS",
            meta={"progress": 95, "message": "결과 저장 중..."},
        )

        result_path = upload_file(
            result_bytes,
            filename,
            content_type,
            prefix=f"preprocessed/{pipeline_id}",
        )

        return {
            "status": "completed",
            "pipeline_id": pipeline_id,
            "dataset_id": dataset_id,
            "result_storage_path": result_path,
            "result_size_bytes": len(result_bytes),
            "metadata": meta_all,
        }

    except Exception as exc:
        self.update_state(
            state="FAILURE",
            meta={"progress": 0, "message": str(exc)},
        )
        raise
