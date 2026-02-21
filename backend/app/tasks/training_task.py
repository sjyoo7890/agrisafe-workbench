"""학습 실행 Celery 태스크 — ml-engine 통합 + Redis Pub/Sub 실시간 스트리밍."""

from __future__ import annotations

import logging
import sys
import time
import threading
from pathlib import Path

from app.tasks import celery_app

logger = logging.getLogger(__name__)

# ml-engine을 Python path에 추가
ML_ENGINE_PATH = str(Path(__file__).resolve().parent.parent.parent.parent / "ml-engine")
if ML_ENGINE_PATH not in sys.path:
    sys.path.insert(0, ML_ENGINE_PATH)


# ── GPU 모니터 백그라운드 스레드 ─────────────────────────
class GPUMonitorThread(threading.Thread):
    """학습 중 주기적으로 GPU 상태를 Redis로 발행합니다."""

    def __init__(self, job_id: str, interval: float = 3.0):
        super().__init__(daemon=True)
        self.job_id = job_id
        self.interval = interval
        self._stop_event = threading.Event()

    def run(self):
        from app.services.redis_pubsub import publisher
        from app.utils.gpu_monitor import get_gpu_status

        while not self._stop_event.is_set():
            try:
                gpu = get_gpu_status()
                if gpu:
                    publisher.gpu_status(self.job_id, **gpu)
            except Exception as e:
                logger.debug(f"GPU monitor error: {e}")
            self._stop_event.wait(self.interval)

    def stop(self):
        self._stop_event.set()


@celery_app.task(name="app.tasks.training_task.run_training", bind=True)
def run_training(self, experiment_run_id: str, hyperparameters: dict):
    """
    ML 학습 태스크.

    1. MinIO에서 데이터셋 로드
    2. 모델 초기화 (HuggingFace/커스텀)
    3. UnifiedTrainer로 학습 실행
    4. 모델 아티팩트 저장 (MLflow + MinIO)
    5. DB 결과 기록

    Redis Pub/Sub으로 실시간 metric_update, gpu_status, log, status_change 발행.
    """
    import numpy as np
    import torch
    from torch.utils.data import DataLoader

    from app.config import settings
    from app.services import mlflow_service
    from app.services.redis_pubsub import publisher

    # Celery task ID가 곧 job_id
    job_id = self.request.id

    gpu_thread = GPUMonitorThread(job_id)

    try:
        # ── 시작 알림 ─────────────────────────────────
        publisher.status_change(job_id, "running", "학습이 시작되었습니다.")
        publisher.log(job_id, "info", "학습 환경 초기화 중...")

        # 재현성을 위한 시드 설정
        seed = hyperparameters.get("seed", 42)
        torch.manual_seed(seed)
        np.random.seed(seed)

        epochs = hyperparameters.get("epochs", 50)

        self.update_state(state="PROGRESS", meta={
            "progress": 5, "message": "학습 환경 초기화 중...",
            "current_epoch": 0, "total_epochs": epochs,
        })

        # ── MLflow Run 시작 ───────────────────────────
        mlflow_run_id = None
        experiment_name = hyperparameters.get("experiment_name", f"experiment-{experiment_run_id}")
        tags = hyperparameters.get("tags", {})
        tags["experiment_run_id"] = experiment_run_id
        if hyperparameters.get("memo"):
            tags["memo"] = hyperparameters["memo"]

        try:
            mlflow_run_id = mlflow_service.start_run(
                experiment_name=experiment_name,
                run_name=f"run-{experiment_run_id[:8]}",
                tags=tags,
            )
            mlflow_service.log_params(hyperparameters, run_id=mlflow_run_id)
        except Exception as e:
            logger.warning(f"MLflow run start failed: {e}")

        # ── 1. 데이터 로드 ──────────────────────────
        from engine.data.dataset_loader import load_dataset_from_minio
        from engine.data.sampler import BalancedSampler

        storage_path = hyperparameters.get("dataset_storage_path", "")
        file_type = hyperparameters.get("file_type", "csv")
        label_column = hyperparameters.get("label_column")
        seq_length = hyperparameters.get("seq_length")
        split_indices = hyperparameters.get("split_indices")
        batch_size = hyperparameters.get("batch_size", 32)

        publisher.log(job_id, "info", f"데이터셋 로드 중... ({storage_path})")
        self.update_state(state="PROGRESS", meta={
            "progress": 10, "message": "데이터셋 로드 중...",
        })

        datasets = load_dataset_from_minio(
            storage_path=storage_path,
            file_type=file_type,
            minio_endpoint=settings.minio_endpoint,
            minio_access_key=settings.minio_access_key,
            minio_secret_key=settings.minio_secret_key,
            minio_bucket=settings.minio_bucket,
            minio_secure=settings.minio_secure,
            split_indices=split_indices,
            label_column=label_column,
            seq_length=seq_length,
        )

        metadata = datasets["metadata"]
        publisher.log(job_id, "info",
            f"데이터셋 로드 완료: train={len(datasets['train_dataset'])}, "
            f"val={len(datasets['val_dataset'])}, test={len(datasets['test_dataset'])}"
        )

        # 데이터셋 정보 로깅
        if mlflow_run_id:
            mlflow_service.log_dataset_info(
                run_id=mlflow_run_id,
                dataset_version=hyperparameters.get("dataset_version", "unknown"),
                dataset_path=storage_path,
                split_info={
                    "train_size": len(datasets["train_dataset"]),
                    "val_size": len(datasets["val_dataset"]),
                    "test_size": len(datasets["test_dataset"]),
                },
            )

        # 클래스 불균형 대응 샘플러
        train_labels = datasets["train_dataset"].labels
        sampler = None
        if hyperparameters.get("balanced_sampling", False) and train_labels is not None:
            sampler = BalancedSampler.create(train_labels, strategy="weighted")

        train_loader = DataLoader(
            datasets["train_dataset"], batch_size=batch_size,
            sampler=sampler, shuffle=(sampler is None), num_workers=0,
        )
        val_loader = DataLoader(datasets["val_dataset"], batch_size=batch_size, shuffle=False, num_workers=0)
        test_loader = DataLoader(datasets["test_dataset"], batch_size=batch_size, shuffle=False, num_workers=0)

        # ── 2. 모델 초기화 ──────────────────────────
        publisher.log(job_id, "info", "모델 초기화 중...")
        self.update_state(state="PROGRESS", meta={
            "progress": 15, "message": "모델 초기화 중...",
        })

        from engine.models.base import ModelConfig, ModelRegistry
        import engine.models.transformer_classifier  # noqa
        import engine.models.autoencoder_anomaly  # noqa
        import engine.models.cnn_1d_classifier  # noqa
        import engine.models.lightgbm_predictor  # noqa
        import engine.models.pose_estimator  # noqa
        import engine.models.object_detector  # noqa
        import engine.models.rule_based  # noqa

        model_type = hyperparameters.get("model_type", "transformer_classifier")
        num_classes = hyperparameters.get("num_classes", metadata.get("num_classes", 2))

        config = ModelConfig(
            name=hyperparameters.get("model_name", "agrisafe-model"),
            task=hyperparameters.get("task", "classification"),
            num_classes=num_classes,
            input_dim=hyperparameters.get("input_dim", metadata.get("feature_dim")),
            seq_length=seq_length,
            image_size=hyperparameters.get("image_size", 224),
            pretrained=hyperparameters.get("pretrained", True),
            backbone=hyperparameters.get("backbone"),
            freeze_backbone=hyperparameters.get("freeze_backbone", False),
            dropout=hyperparameters.get("dropout", 0.1),
            extra=hyperparameters.get("model_extra", {}),
        )

        # LightGBM은 별도 학습 경로
        if model_type == "lightgbm_predictor":
            result = _train_lightgbm(self, experiment_run_id, config, datasets, hyperparameters, publisher, job_id)
            if mlflow_run_id:
                mlflow_service.log_metrics(result.get("test_metrics", {}), run_id=mlflow_run_id)
                mlflow_service.end_run()
            result["mlflow_run_id"] = mlflow_run_id
            publisher.status_change(job_id, "completed", "LightGBM 학습 완료!")
            return result

        model = ModelRegistry.create(model_type, config)

        if config.freeze_backbone and hasattr(model, "freeze_backbone"):
            model.freeze_backbone()

        param_count = model.get_param_count()
        publisher.log(job_id, "info", f"모델: {model_type}, 파라미터: {param_count:,}")

        if mlflow_run_id:
            mlflow_service.log_model_info(
                run_id=mlflow_run_id,
                model_type=model_type,
                param_count=param_count,
            )

        # ── 3. Trainer로 학습 ────────────────────────
        from engine.training.trainer import UnifiedTrainer, TrainerConfig

        # GPU 모니터 시작
        gpu_thread.start()
        publisher.log(job_id, "info", f"학습 시작: {epochs} epochs, batch_size={batch_size}")

        epoch_start_time = time.time()

        def progress_callback(data: dict):
            """에포크 완료 시 Celery state + Redis pub/sub 동시 업데이트."""
            nonlocal epoch_start_time
            epoch = data.get("epoch", 0)
            metrics = data.get("metrics", {})
            epoch_duration = time.time() - epoch_start_time
            epoch_start_time = time.time()

            # 학습률 추출
            lr = data.get("learning_rate", metrics.get("learning_rate", 0))

            progress_pct = 20 + int(70 * (epoch + 1) / epochs)

            # Celery 상태 업데이트 (HTTP 폴링 호환)
            self.update_state(state="PROGRESS", meta={
                "progress": progress_pct,
                "current_epoch": epoch + 1,
                "total_epochs": epochs,
                "metrics": metrics,
                "message": f"학습 중... Epoch {epoch + 1}/{epochs}",
            })

            # Redis Pub/Sub으로 실시간 메트릭 발행
            publisher.metric_update(
                job_id,
                epoch=epoch + 1,
                train_loss=metrics.get("train_loss", 0),
                val_loss=metrics.get("val_loss", 0),
                val_f1=metrics.get("val_f1_macro", 0),
                val_accuracy=metrics.get("val_accuracy", 0),
                learning_rate=lr,
            )

            publisher.log(
                job_id, "info",
                f"Epoch {epoch + 1}/{epochs} completed. "
                f"Val F1: {metrics.get('val_f1_macro', 0):.4f}, "
                f"Val Loss: {metrics.get('val_loss', 0):.4f} "
                f"({epoch_duration:.1f}s)"
            )

            # MLflow에 에포크별 메트릭 로깅
            if mlflow_run_id:
                train_m = {k: v for k, v in metrics.items() if k.startswith("train_")}
                val_m = {k: v for k, v in metrics.items() if k.startswith("val_")}
                mlflow_service.log_epoch_metrics(mlflow_run_id, epoch, train_m, val_m)

        trainer_config = TrainerConfig(
            epochs=epochs,
            learning_rate=hyperparameters.get("learning_rate", 1e-3),
            weight_decay=hyperparameters.get("weight_decay", 1e-4),
            optimizer=hyperparameters.get("optimizer", "adamw"),
            scheduler=hyperparameters.get("scheduler", "cosine"),
            use_amp=hyperparameters.get("use_amp", True),
            gradient_accumulation_steps=hyperparameters.get("gradient_accumulation_steps", 1),
            early_stopping_patience=hyperparameters.get("early_stopping_patience", 10),
            mlflow_tracking_uri=settings.mlflow_tracking_uri,
            mlflow_experiment_name=hyperparameters.get("experiment_name"),
            backbone_lr_multiplier=hyperparameters.get("backbone_lr_multiplier", 0.1),
        )

        trainer = UnifiedTrainer(
            model=model,
            train_loader=train_loader,
            val_loader=val_loader,
            test_loader=test_loader,
            config=trainer_config,
            progress_callback=progress_callback,
        )

        # 체크포인트 복원
        resume_path = hyperparameters.get("resume_checkpoint")
        if resume_path:
            trainer.resume_from_checkpoint(resume_path)

        train_result = trainer.train()

        # GPU 모니터 정지
        gpu_thread.stop()

        # ── 4. 테스트 평가 ───────────────────────────
        publisher.log(job_id, "info", "테스트 평가 중...")
        self.update_state(state="PROGRESS", meta={
            "progress": 92, "message": "테스트 평가 중...",
        })

        test_metrics = trainer.evaluate()
        plot_data = test_metrics.pop("_plot_data", None)

        publisher.log(job_id, "info",
            f"테스트 결과: "
            + ", ".join(f"{k}={v:.4f}" for k, v in test_metrics.items() if isinstance(v, (int, float)))
        )

        if mlflow_run_id:
            mlflow_service.log_metrics(
                {f"test_{k}": v for k, v in test_metrics.items() if isinstance(v, (int, float))},
                run_id=mlflow_run_id,
            )
            if plot_data:
                for plot_name, plot_bytes in plot_data.items():
                    if isinstance(plot_bytes, bytes):
                        mlflow_service.log_artifact_bytes(
                            mlflow_run_id, plot_bytes, f"{plot_name}.png", "plots"
                        )

        # ── 5. 모델 아티팩트 저장 ─────────────────────
        publisher.log(job_id, "info", "모델 아티팩트 저장 중...")
        self.update_state(state="PROGRESS", meta={
            "progress": 96, "message": "모델 저장 중...",
        })

        import io
        from app.utils.storage import upload_file

        model_buffer = io.BytesIO()
        torch.save({
            "model_state_dict": model.state_dict(),
            "config": config.__dict__,
            "model_type": model_type,
            "train_result": train_result,
            "test_metrics": test_metrics,
        }, model_buffer)
        model_bytes = model_buffer.getvalue()

        model_path = upload_file(
            model_bytes,
            f"model_{experiment_run_id}.pt",
            "application/octet-stream",
            prefix=f"models/{experiment_run_id}",
        )

        # MLflow run 종료
        if mlflow_run_id:
            mlflow_service.end_run()

        # ── 완료 알림 ─────────────────────────────────
        publisher.status_change(job_id, "completed", "Training completed successfully.")
        publisher.log(job_id, "info", "학습이 성공적으로 완료되었습니다!")

        return {
            "status": "completed",
            "experiment_run_id": experiment_run_id,
            "model_type": model_type,
            "model_path": model_path,
            "train_result": train_result,
            "test_metrics": test_metrics,
            "param_count": param_count,
            "mlflow_run_id": mlflow_run_id,
        }

    except Exception as exc:
        logger.error(f"Training failed: {exc}", exc_info=True)

        gpu_thread.stop()

        # 실패 알림
        publisher.status_change(job_id, "failed", str(exc))
        publisher.log(job_id, "error", f"학습 실패: {exc}")

        if mlflow_run_id:
            mlflow_service.log_tags(mlflow_run_id, {"error": str(exc)})
            mlflow_service.end_run(status="FAILED")

        self.update_state(state="FAILURE", meta={
            "progress": 0, "message": str(exc), "error": str(exc),
        })
        raise


def run_training_sync(
    experiment_run_id: str,
    hyperparameters: dict,
    trial=None,
    metric_name: str = "val_f1_macro",
) -> dict:
    """
    HPO에서 호출되는 동기 학습 함수.

    Optuna trial 객체를 받아 중간 보고 및 프루닝을 지원합니다.
    """
    import numpy as np
    import torch
    from torch.utils.data import DataLoader

    from app.config import settings
    from engine.data.dataset_loader import load_dataset_from_minio
    from engine.data.sampler import BalancedSampler
    from engine.models.base import ModelConfig, ModelRegistry
    from engine.training.trainer import TrainerConfig, UnifiedTrainer

    import engine.models.transformer_classifier  # noqa
    import engine.models.autoencoder_anomaly  # noqa
    import engine.models.cnn_1d_classifier  # noqa
    import engine.models.lightgbm_predictor  # noqa
    import engine.models.pose_estimator  # noqa
    import engine.models.object_detector  # noqa
    import engine.models.rule_based  # noqa

    seed = hyperparameters.get("seed", 42)
    torch.manual_seed(seed)
    np.random.seed(seed)

    storage_path = hyperparameters.get("dataset_storage_path", "")
    file_type = hyperparameters.get("file_type", "csv")
    label_column = hyperparameters.get("label_column")
    seq_length = hyperparameters.get("seq_length")
    split_indices = hyperparameters.get("split_indices")
    batch_size = hyperparameters.get("batch_size", 32)

    datasets = load_dataset_from_minio(
        storage_path=storage_path,
        file_type=file_type,
        minio_endpoint=settings.minio_endpoint,
        minio_access_key=settings.minio_access_key,
        minio_secret_key=settings.minio_secret_key,
        minio_bucket=settings.minio_bucket,
        minio_secure=settings.minio_secure,
        split_indices=split_indices,
        label_column=label_column,
        seq_length=seq_length,
    )

    metadata = datasets["metadata"]

    train_labels = datasets["train_dataset"].labels
    sampler = None
    if hyperparameters.get("balanced_sampling", False) and train_labels is not None:
        sampler = BalancedSampler.create(train_labels, strategy="weighted")

    train_loader = DataLoader(
        datasets["train_dataset"], batch_size=batch_size,
        sampler=sampler, shuffle=(sampler is None), num_workers=0,
    )
    val_loader = DataLoader(datasets["val_dataset"], batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(datasets["test_dataset"], batch_size=batch_size, shuffle=False, num_workers=0)

    model_type = hyperparameters.get("model_type", "transformer_classifier")
    num_classes = hyperparameters.get("num_classes", metadata.get("num_classes", 2))

    config = ModelConfig(
        name=hyperparameters.get("model_name", "agrisafe-model"),
        task=hyperparameters.get("task", "classification"),
        num_classes=num_classes,
        input_dim=hyperparameters.get("input_dim", metadata.get("feature_dim")),
        seq_length=seq_length,
        image_size=hyperparameters.get("image_size", 224),
        pretrained=hyperparameters.get("pretrained", True),
        backbone=hyperparameters.get("backbone"),
        freeze_backbone=hyperparameters.get("freeze_backbone", False),
        dropout=hyperparameters.get("dropout", 0.1),
        extra=hyperparameters.get("model_extra", {}),
    )

    model = ModelRegistry.create(model_type, config)

    if config.freeze_backbone and hasattr(model, "freeze_backbone"):
        model.freeze_backbone()

    epochs = hyperparameters.get("epochs", 50)

    def progress_callback(data: dict):
        if trial is not None:
            epoch = data.get("epoch", 0)
            val_metric = data.get("metrics", {}).get(metric_name)
            if val_metric is not None:
                trial.report(float(val_metric), epoch)
                if trial.should_prune():
                    import optuna
                    raise optuna.TrialPruned()

    trainer_config = TrainerConfig(
        epochs=epochs,
        learning_rate=hyperparameters.get("learning_rate", 1e-3),
        weight_decay=hyperparameters.get("weight_decay", 1e-4),
        optimizer=hyperparameters.get("optimizer", "adamw"),
        scheduler=hyperparameters.get("scheduler", "cosine"),
        use_amp=hyperparameters.get("use_amp", True),
        gradient_accumulation_steps=hyperparameters.get("gradient_accumulation_steps", 1),
        early_stopping_patience=hyperparameters.get("early_stopping_patience", 10),
        backbone_lr_multiplier=hyperparameters.get("backbone_lr_multiplier", 0.1),
    )

    trainer = UnifiedTrainer(
        model=model,
        train_loader=train_loader,
        val_loader=val_loader,
        test_loader=test_loader,
        config=trainer_config,
        progress_callback=progress_callback,
    )

    train_result = trainer.train()
    test_metrics = trainer.evaluate()
    test_metrics.pop("_plot_data", None)

    return {
        "status": "completed",
        "experiment_run_id": experiment_run_id,
        "model_type": model_type,
        "train_result": train_result,
        "test_metrics": test_metrics,
    }


def _train_lightgbm(self, run_id: str, config, datasets: dict, hp: dict, publisher=None, job_id=None) -> dict:
    """LightGBM 학습 경로."""
    import numpy as np
    from engine.models.base import ModelRegistry
    import engine.models.lightgbm_predictor  # noqa

    self.update_state(state="PROGRESS", meta={
        "progress": 30, "message": "LightGBM 학습 중...",
    })
    if publisher and job_id:
        publisher.log(job_id, "info", "LightGBM 학습 중...")

    model = ModelRegistry.create("lightgbm_predictor", config)

    X_train = np.array([datasets["train_dataset"][i][0].numpy() for i in range(len(datasets["train_dataset"]))])
    y_train = np.array([datasets["train_dataset"][i][1].item() for i in range(len(datasets["train_dataset"]))])
    X_val = np.array([datasets["val_dataset"][i][0].numpy() for i in range(len(datasets["val_dataset"]))])
    y_val = np.array([datasets["val_dataset"][i][1].item() for i in range(len(datasets["val_dataset"]))])

    lgb_result = model.train_lgb(X_train, y_train, X_val, y_val)

    self.update_state(state="PROGRESS", meta={
        "progress": 80, "message": "LightGBM 평가 중...",
    })
    if publisher and job_id:
        publisher.log(job_id, "info", "LightGBM 평가 중...")

    X_test = np.array([datasets["test_dataset"][i][0].numpy() for i in range(len(datasets["test_dataset"]))])
    y_test = np.array([datasets["test_dataset"][i][1].item() for i in range(len(datasets["test_dataset"]))])

    import torch
    result = model.predict(torch.tensor(X_test, dtype=torch.float32))

    from engine.training.metrics import MetricCalculator
    calc = MetricCalculator(config.num_classes)
    test_metrics = calc.compute_all(y_test, np.array(result["predictions"]))

    import io
    from app.utils.storage import upload_file
    import pickle

    buf = io.BytesIO()
    pickle.dump({"lgb_model": model.lgb_model, "config": config.__dict__}, buf)
    model_path = upload_file(buf.getvalue(), f"lgb_model_{run_id}.pkl", "application/octet-stream", prefix=f"models/{run_id}")

    return {
        "status": "completed",
        "experiment_run_id": run_id,
        "model_type": "lightgbm_predictor",
        "model_path": model_path,
        "train_result": lgb_result,
        "test_metrics": test_metrics,
    }
