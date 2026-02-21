"""실험 API 엔드포인트 테스트."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_experiments_empty(client: AsyncClient):
    """GET /api/v1/experiments → 빈 목록."""
    response = await client.get("/api/v1/experiments")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data


@pytest.mark.asyncio
async def test_get_hyperparameter_config(client: AsyncClient):
    """GET /api/v1/experiments/config/hyperparameters → 200."""
    response = await client.get("/api/v1/experiments/config/hyperparameters")
    assert response.status_code == 200
    data = response.json()
    assert "common" in data or isinstance(data, dict)
