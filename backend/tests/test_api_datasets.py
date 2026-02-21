"""데이터셋 API 엔드포인트 테스트."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_datasets_empty(client: AsyncClient):
    """GET /api/v1/datasets → 빈 목록."""
    response = await client.get("/api/v1/datasets")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert isinstance(data["items"], list)


@pytest.mark.asyncio
async def test_get_dataset_not_found(client: AsyncClient):
    """GET /api/v1/datasets/{id} → 404."""
    response = await client.get("/api/v1/datasets/nonexistent-id")
    assert response.status_code in (404, 422)
