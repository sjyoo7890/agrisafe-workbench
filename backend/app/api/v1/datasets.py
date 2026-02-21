"""데이터셋 관리 API — 업로드, 조회, 버전, 분할."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.dataset import DatasetStatus, FileType
from app.models.user import User
from app.schemas.dataset import (
    ChunkedUploadInit,
    ChunkedUploadInitResponse,
    DatasetListResponse,
    DatasetResponse,
    DatasetVersionResponse,
    SplitRequest,
    SplitResponse,
    VersionDiffResponse,
)
from app.services import dataset_service
from app.utils.auth import get_current_user

router = APIRouter(prefix="/datasets", tags=["데이터셋"])


# ── 단일 파일 업로드 ────────────────────────────────────

@router.post("/upload", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    name: str = Form(...),
    description: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """파일 업로드 (CSV, JSON, Parquet, 이미지, 비디오). 최대 500 MB."""
    file_data = await file.read()
    dataset = await dataset_service.upload_dataset(
        db,
        name=name,
        description=description,
        file_data=file_data,
        filename=file.filename or "unknown",
        content_type=file.content_type or "application/octet-stream",
        owner_id=user.id,
    )
    return dataset


# ── 폴더(압축) 업로드 ───────────────────────────────────

@router.post("/upload/folder", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_folder(
    file: UploadFile = File(...),
    name: str = Form(...),
    description: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """이미지 폴더를 zip/tar로 업로드합니다. 클래스별 하위 폴더 구조 지원."""
    file_data = await file.read()
    dataset = await dataset_service.upload_folder_dataset(
        db,
        name=name,
        description=description,
        file_data=file_data,
        filename=file.filename or "images.zip",
        content_type=file.content_type or "application/zip",
        owner_id=user.id,
    )
    return dataset


# ── Chunked Upload (대용량, 최대 10 GB) ─────────────────

@router.post("/upload/init", response_model=ChunkedUploadInitResponse, status_code=status.HTTP_201_CREATED)
async def init_chunked_upload(
    body: ChunkedUploadInit,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """대용량 파일의 청크 업로드를 초기화합니다."""
    result = await dataset_service.init_chunked_upload(
        db,
        filename=body.filename,
        total_size=body.total_size,
        total_chunks=body.total_chunks,
        name=body.name,
        description=body.description,
        owner_id=user.id,
    )
    return result


@router.post("/upload/{dataset_id}/chunk")
async def upload_chunk(
    dataset_id: uuid.UUID,
    chunk_index: int = Form(...),
    chunk: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """개별 청크를 업로드합니다."""
    chunk_data = await chunk.read()
    result = await dataset_service.upload_dataset_chunk(
        db,
        dataset_id=dataset_id,
        chunk_index=chunk_index,
        chunk_data=chunk_data,
    )
    return result


@router.post("/upload/{dataset_id}/complete", response_model=DatasetResponse)
async def complete_chunked_upload(
    dataset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """청크 업로드를 완료하고 파일을 합칩니다."""
    return await dataset_service.complete_chunked_upload(db, dataset_id=dataset_id)


# ── 목록 / 상세 조회 ───────────────────────────────────

@router.get("", response_model=DatasetListResponse)
async def list_datasets(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    file_type: FileType | None = Query(None),
    dataset_status: DatasetStatus | None = Query(None, alias="status"),
    search: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """데이터셋 목록 (페이지네이션, 파일타입/상태 필터, 검색)."""
    return await dataset_service.list_datasets(
        db, page=page, size=size, file_type=file_type, status=dataset_status, search=search
    )


@router.get("/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(
    dataset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """데이터셋 상세 (스키마, 통계, 미리보기 포함)."""
    return await dataset_service.get_dataset(db, dataset_id)


# ── 버전 관리 ───────────────────────────────────────────

@router.get("/{dataset_id}/versions", response_model=list[DatasetVersionResponse])
async def get_versions(
    dataset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """데이터셋 버전 이력을 조회합니다."""
    return await dataset_service.get_versions(db, dataset_id)


@router.get("/{dataset_id}/versions/diff", response_model=VersionDiffResponse)
async def get_version_diff(
    dataset_id: uuid.UUID,
    version_a: int = Query(..., ge=1),
    version_b: int = Query(..., ge=1),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """두 버전 간의 차이를 비교합니다 (행수, 컬럼, 통계 변화)."""
    diff = await dataset_service.get_version_diff(db, dataset_id, version_a, version_b)
    return VersionDiffResponse(version_a=version_a, version_b=version_b, diff=diff)


# ── 데이터 분할 ─────────────────────────────────────────

@router.post("/{dataset_id}/split", response_model=SplitResponse)
async def split_dataset(
    dataset_id: uuid.UUID,
    body: SplitRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Train/Val/Test 분할. Stratified split 지원."""
    return await dataset_service.split_dataset(
        db,
        dataset_id,
        train_ratio=body.train_ratio,
        val_ratio=body.val_ratio,
        test_ratio=body.test_ratio,
        strategy=body.strategy,
        stratify_column=body.stratify_column,
        random_seed=body.random_seed,
    )
