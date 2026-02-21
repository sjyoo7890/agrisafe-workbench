"""HPO (Hyperparameter Optimization) Celery 태스크."""

from __future__ import annotations

import logging
import time

from app.tasks import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.hpo_task.run_hpo", bind=True)
def run_hpo(self, study_id: str, experiment_id: str, base_hyperparameters: dict, hpo_config: dict):
    """
    HPO 스터디를 실행하는 Celery 태스크.

    1. Optuna 스터디 생성
    2. 각 trial마다 학습 실행
    3. 결과를 DB에 저장
    4. 파라미터 중요도 계산
    """
    from app.services.hpo_service import get_visualization_data, run_optuna_study

    try:
        self.update_state(state="PROGRESS", meta={
            "progress": 5,
            "message": "HPO 스터디 초기화 중...",
            "study_id": study_id,
            "completed_trials": 0,
            "total_trials": hpo_config.get("n_trials", 20),
        })

        def progress_callback(data: dict):
            completed = data.get("completed_trials", 0)
            total = data.get("total_trials", 1)
            progress = 10 + int(80 * completed / total)
            self.update_state(state="PROGRESS", meta={
                "progress": progress,
                "message": f"HPO 탐색 중... Trial {completed}/{total}",
                "study_id": study_id,
                "completed_trials": completed,
                "total_trials": total,
                "current_trial": data.get("current_trial"),
                "current_value": data.get("current_value"),
                "best_value": data.get("best_value"),
                "best_params": data.get("best_params"),
            })

        # Optuna 스터디 실행
        result = run_optuna_study(
            study_id=study_id,
            experiment_id=experiment_id,
            base_hyperparameters=base_hyperparameters,
            hpo_config_dict=hpo_config,
            progress_callback=progress_callback,
        )

        self.update_state(state="PROGRESS", meta={
            "progress": 92,
            "message": "시각화 데이터 생성 중...",
            "study_id": study_id,
        })

        # 시각화 데이터 생성
        viz_data = get_visualization_data(study_id, result)

        self.update_state(state="PROGRESS", meta={
            "progress": 98,
            "message": "결과 저장 중...",
            "study_id": study_id,
        })

        return {
            "status": "completed",
            "study_id": study_id,
            "best_params": result.get("best_params"),
            "best_value": result.get("best_value"),
            "n_completed": result.get("n_completed", 0),
            "trials": result.get("trials", []),
            "importance": result.get("importance"),
            "visualization": viz_data,
        }

    except Exception as exc:
        logger.error(f"HPO failed: {exc}", exc_info=True)
        self.update_state(state="FAILURE", meta={
            "progress": 0,
            "message": str(exc),
            "error": str(exc),
            "study_id": study_id,
        })
        raise
