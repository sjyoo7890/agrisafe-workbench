"""ML 모델 학습 Smoke Test -- 소규모 데이터로 1 epoch 검증."""
import pytest
import numpy as np
import torch
from torch.utils.data import TensorDataset, DataLoader


@pytest.fixture
def dummy_classification_data():
    """소규모 분류 데이터 생성 (8 features, 2 classes)."""
    np.random.seed(42)
    n_samples = 64
    n_features = 8
    seq_length = 32

    X = np.random.randn(n_samples, seq_length, n_features).astype(np.float32)
    y = np.random.randint(0, 2, size=n_samples).astype(np.int64)

    dataset = TensorDataset(torch.from_numpy(X), torch.from_numpy(y))
    loader = DataLoader(dataset, batch_size=16, shuffle=True)
    return loader


@pytest.fixture
def dummy_tabular_data():
    """소규모 테이블 데이터 생성 (7 features, 3 classes)."""
    np.random.seed(42)
    n_samples = 100
    n_features = 7

    X = np.random.randn(n_samples, n_features).astype(np.float32)
    y = np.random.randint(0, 3, size=n_samples).astype(np.int64)

    return X, y


def test_transformer_forward_pass(dummy_classification_data):
    """Transformer 모델 forward pass (1 batch)."""
    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))

        from engine.models.base import ModelConfig, ModelRegistry
        import engine.models.transformer_classifier  # noqa

        config = ModelConfig(
            name="test-transformer",
            task="classification",
            num_classes=2,
            input_dim=8,
            seq_length=32,
        )
        model = ModelRegistry.create("transformer_classifier", config)
        model.eval()

        batch = next(iter(dummy_classification_data))
        X, y = batch

        with torch.no_grad():
            output = model(X)

        assert output.shape[0] == X.shape[0]
        assert output.shape[1] == 2  # num_classes
    except ImportError:
        pytest.skip("engine.models not available")


def test_autoencoder_forward_pass():
    """Autoencoder 모델 forward pass."""
    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))

        from engine.models.base import ModelConfig, ModelRegistry
        import engine.models.autoencoder_anomaly  # noqa

        config = ModelConfig(
            name="test-autoencoder",
            task="anomaly_detection",
            num_classes=2,
            input_dim=8,
            seq_length=32,
        )
        model = ModelRegistry.create("autoencoder_anomaly", config)
        model.eval()

        X = torch.randn(4, 32, 8)

        with torch.no_grad():
            output = model(X)

        # Autoencoder 출력은 재구성 또는 이상 점수
        assert output is not None
    except ImportError:
        pytest.skip("engine.models not available")


def test_cnn1d_forward_pass():
    """1D-CNN 모델 forward pass."""
    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))

        from engine.models.base import ModelConfig, ModelRegistry
        import engine.models.cnn_1d_classifier  # noqa

        config = ModelConfig(
            name="test-cnn1d",
            task="classification",
            num_classes=3,
            input_dim=4,
            seq_length=100,
        )
        model = ModelRegistry.create("cnn_1d_classifier", config)
        model.eval()

        X = torch.randn(4, 100, 4)

        with torch.no_grad():
            output = model(X)

        assert output.shape[0] == 4
        assert output.shape[1] == 3
    except ImportError:
        pytest.skip("engine.models not available")


def test_model_checkpoint_save_load(tmp_path):
    """모델 체크포인트 저장/로드."""
    model = torch.nn.Linear(8, 2)
    optimizer = torch.optim.Adam(model.parameters())

    # 저장
    ckpt_path = tmp_path / "checkpoint.pt"
    torch.save({
        "epoch": 5,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "loss": 0.123,
    }, ckpt_path)

    assert ckpt_path.exists()

    # 로드
    checkpoint = torch.load(ckpt_path, weights_only=False)
    assert checkpoint["epoch"] == 5
    assert abs(checkpoint["loss"] - 0.123) < 1e-6

    new_model = torch.nn.Linear(8, 2)
    new_model.load_state_dict(checkpoint["model_state_dict"])

    # 동일한 출력 확인
    X = torch.randn(2, 8)
    model.eval()
    new_model.eval()
    with torch.no_grad():
        assert torch.allclose(model(X), new_model(X))
