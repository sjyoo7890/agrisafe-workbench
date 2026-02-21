"""자동 라벨링 Celery 태스크."""

import json

from app.tasks import celery_app
from app.utils.storage import download_file, upload_file


@celery_app.task(name="app.tasks.labeling_task.run_labeling", bind=True)
def run_labeling(
    self,
    job_id: str,
    dataset_id: str,
    storage_path: str,
    target_types: list[str],
    threshold_config: dict,
):
    """
    룰베이스 자동 라벨링을 수행합니다.

    1. MinIO에서 데이터 다운로드
    2. 사고 유형별 규칙 평가
    3. 라벨 결과를 JSON으로 MinIO에 저장
    """
    try:
        self.update_state(
            state="PROGRESS",
            meta={"progress": 10, "message": "데이터 로드 중..."},
        )

        file_data = download_file(storage_path)

        self.update_state(
            state="PROGRESS",
            meta={"progress": 30, "message": "라벨링 규칙 적용 중..."},
        )

        from app.services.labeling_service import label_sensor_data

        result = label_sensor_data(
            file_data,
            target_types,
            threshold_config,
        )

        self.update_state(
            state="PROGRESS",
            meta={
                "progress": 80,
                "message": "라벨 결과 저장 중...",
                "labeled_count": result["labeled_count"],
                "total_samples": result["total_samples"],
            },
        )

        # 라벨 결과를 JSON으로 저장
        result_json = json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8")
        result_path = upload_file(
            result_json,
            "labels.json",
            "application/json",
            prefix=f"labels/{job_id}",
        )

        return {
            "status": "completed",
            "job_id": job_id,
            "result_storage_path": result_path,
            "total_samples": result["total_samples"],
            "labeled_count": result["labeled_count"],
            "label_distribution": result["label_distribution"],
        }

    except Exception as exc:
        self.update_state(
            state="FAILURE",
            meta={"progress": 0, "message": str(exc)},
        )
        raise
