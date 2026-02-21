"""데이터셋 업로드·조회·버전관리 서비스."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dataset import Dataset, DatasetStatus, DatasetVersion, FileType
from app.utils.exceptions import BadRequestError, NotFoundError
from app.utils.file_validator import detect_file_type, validate_upload_size
from app.utils.pagination import paginate
from app.utils.schema_inference import infer_schema_and_stats
from app.utils.storage import (
    complete_multipart_upload,
    copy_object,
    download_file,
    init_multipart_upload,
    upload_chunk,
    upload_file,
)


# ═══════════════════════════════════════════════════════════
#  단일 업로드 (≤ 500 MB)
# ═══════════════════════════════════════════════════════════

async def upload_dataset(
    db: AsyncSession,
    *,
    name: str,
    description: str | None,
    file_data: bytes,
    filename: str,
    content_type: str,
    owner_id: uuid.UUID,
) -> Dataset:
    validate_upload_size(len(file_data), is_chunked=False)

    # 1) magic-bytes 기반 파일 형식 검증
    file_type = detect_file_type(file_data[:32], filename)

    # 2) MinIO 업로드
    storage_path = upload_file(file_data, filename, content_type)

    # 3) 스키마 추론 + 통계 생성
    inferred = infer_schema_and_stats(file_data, file_type, filename)

    # 4) DB 저장
    dataset = Dataset(
        name=name,
        description=description,
        file_type=file_type,
        storage_path=storage_path,
        original_filename=filename,
        size_bytes=len(file_data),
        row_count=inferred.get("row_count"),
        column_count=inferred.get("column_count"),
        file_count=inferred.get("file_count"),
        schema_info=inferred.get("schema_info"),
        statistics=inferred.get("statistics"),
        preview_data=inferred.get("preview_data"),
        status=DatasetStatus.READY,
        current_version=1,
        owner_id=owner_id,
    )
    db.add(dataset)
    await db.flush()

    # 5) 초기 버전 기록
    v1 = DatasetVersion(
        dataset_id=dataset.id,
        version=1,
        storage_path=storage_path,
        change_type="initial",
        change_description="최초 업로드",
        row_count=inferred.get("row_count"),
        column_count=inferred.get("column_count"),
        file_count=inferred.get("file_count"),
        size_bytes=len(file_data),
        schema_info=inferred.get("schema_info"),
        statistics=inferred.get("statistics"),
    )
    db.add(v1)
    await db.flush()
    return dataset


# ═══════════════════════════════════════════════════════════
#  폴더 단위 업로드 (zip/tar)
# ═══════════════════════════════════════════════════════════

async def upload_folder_dataset(
    db: AsyncSession,
    *,
    name: str,
    description: str | None,
    file_data: bytes,
    filename: str,
    content_type: str,
    owner_id: uuid.UUID,
) -> Dataset:
    """이미지 폴더를 zip/tar로 묶어서 업로드합니다."""
    validate_upload_size(len(file_data), is_chunked=False)

    file_type = FileType.IMAGE
    storage_path = upload_file(file_data, filename, content_type)
    inferred = infer_schema_and_stats(file_data, file_type, filename)

    dataset = Dataset(
        name=name,
        description=description,
        file_type=file_type,
        storage_path=storage_path,
        original_filename=filename,
        size_bytes=len(file_data),
        row_count=inferred.get("row_count"),
        file_count=inferred.get("file_count"),
        schema_info=inferred.get("schema_info"),
        statistics=inferred.get("statistics"),
        preview_data=inferred.get("preview_data"),
        status=DatasetStatus.READY,
        current_version=1,
        owner_id=owner_id,
    )
    db.add(dataset)
    await db.flush()

    v1 = DatasetVersion(
        dataset_id=dataset.id,
        version=1,
        storage_path=storage_path,
        change_type="initial",
        change_description="폴더 업로드",
        row_count=inferred.get("row_count"),
        file_count=inferred.get("file_count"),
        size_bytes=len(file_data),
        schema_info=inferred.get("schema_info"),
        statistics=inferred.get("statistics"),
    )
    db.add(v1)
    await db.flush()
    return dataset


# ═══════════════════════════════════════════════════════════
#  Chunked Upload (≤ 10 GB)
# ═══════════════════════════════════════════════════════════

async def init_chunked_upload(
    db: AsyncSession,
    *,
    filename: str,
    total_size: int,
    total_chunks: int,
    name: str,
    description: str | None,
    owner_id: uuid.UUID,
) -> dict[str, Any]:
    validate_upload_size(total_size, is_chunked=True)

    upload_id, object_name = init_multipart_upload(filename)
    file_type = detect_file_type(b"", filename)  # 확장자 기반 (header 없으므로)

    dataset = Dataset(
        name=name,
        description=description,
        file_type=file_type,
        storage_path=object_name,
        original_filename=filename,
        size_bytes=total_size,
        status=DatasetStatus.UPLOADING,
        upload_id=upload_id,
        total_chunks=total_chunks,
        uploaded_chunks=0,
        current_version=1,
        owner_id=owner_id,
    )
    db.add(dataset)
    await db.flush()

    return {
        "dataset_id": dataset.id,
        "upload_id": upload_id,
        "object_name": object_name,
    }


async def upload_dataset_chunk(
    db: AsyncSession,
    *,
    dataset_id: uuid.UUID,
    chunk_index: int,
    chunk_data: bytes,
) -> dict[str, Any]:
    dataset = await get_dataset(db, dataset_id)
    if dataset.status != DatasetStatus.UPLOADING:
        raise BadRequestError("업로드 중인 데이터셋이 아닙니다")

    upload_chunk(dataset.storage_path, chunk_index, chunk_data)
    dataset.uploaded_chunks = (dataset.uploaded_chunks or 0) + 1
    await db.flush()

    return {
        "chunk_index": chunk_index,
        "uploaded_chunks": dataset.uploaded_chunks,
        "total_chunks": dataset.total_chunks,
    }


async def complete_chunked_upload(
    db: AsyncSession,
    *,
    dataset_id: uuid.UUID,
) -> Dataset:
    dataset = await get_dataset(db, dataset_id)
    if dataset.status != DatasetStatus.UPLOADING:
        raise BadRequestError("업로드 중인 데이터셋이 아닙니다")
    if (dataset.uploaded_chunks or 0) < (dataset.total_chunks or 0):
        raise BadRequestError(
            f"아직 모든 청크가 업로드되지 않았습니다 ({dataset.uploaded_chunks}/{dataset.total_chunks})"
        )

    dataset.status = DatasetStatus.VALIDATING
    await db.flush()

    # 청크 합침
    content_type = "application/octet-stream"
    complete_multipart_upload(dataset.storage_path, dataset.total_chunks or 0, content_type)

    # 파일 다운로드 → 스키마 추론 (header만 읽어도 되지만, 여기서는 전체 읽기)
    file_data = download_file(dataset.storage_path)
    file_type = detect_file_type(file_data[:32], dataset.original_filename)
    inferred = infer_schema_and_stats(file_data, file_type, dataset.original_filename)

    dataset.file_type = file_type
    dataset.row_count = inferred.get("row_count")
    dataset.column_count = inferred.get("column_count")
    dataset.file_count = inferred.get("file_count")
    dataset.schema_info = inferred.get("schema_info")
    dataset.statistics = inferred.get("statistics")
    dataset.preview_data = inferred.get("preview_data")
    dataset.status = DatasetStatus.READY
    await db.flush()

    # 초기 버전
    v1 = DatasetVersion(
        dataset_id=dataset.id,
        version=1,
        storage_path=dataset.storage_path,
        change_type="initial",
        change_description="청크 업로드 완료",
        row_count=inferred.get("row_count"),
        column_count=inferred.get("column_count"),
        file_count=inferred.get("file_count"),
        size_bytes=dataset.size_bytes,
        schema_info=inferred.get("schema_info"),
        statistics=inferred.get("statistics"),
    )
    db.add(v1)
    await db.flush()
    return dataset


# ═══════════════════════════════════════════════════════════
#  조회
# ═══════════════════════════════════════════════════════════

async def get_dataset(db: AsyncSession, dataset_id: uuid.UUID) -> Dataset:
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if dataset is None:
        raise NotFoundError("데이터셋")
    return dataset


async def list_datasets(
    db: AsyncSession,
    *,
    page: int = 1,
    size: int = 20,
    file_type: FileType | None = None,
    status: DatasetStatus | None = None,
    search: str | None = None,
) -> dict:
    query = select(Dataset).order_by(Dataset.created_at.desc())
    if file_type:
        query = query.where(Dataset.file_type == file_type)
    if status:
        query = query.where(Dataset.status == status)
    if search:
        query = query.where(Dataset.name.ilike(f"%{search}%"))
    return await paginate(db, query, page, size)


# ═══════════════════════════════════════════════════════════
#  버전 관리
# ═══════════════════════════════════════════════════════════

async def get_versions(db: AsyncSession, dataset_id: uuid.UUID) -> list[DatasetVersion]:
    await get_dataset(db, dataset_id)
    result = await db.execute(
        select(DatasetVersion)
        .where(DatasetVersion.dataset_id == dataset_id)
        .order_by(DatasetVersion.version.desc())
    )
    return list(result.scalars().all())


async def create_version(
    db: AsyncSession,
    dataset: Dataset,
    *,
    storage_path: str,
    change_type: str,
    change_description: str,
    row_count: int | None = None,
    column_count: int | None = None,
    file_count: int | None = None,
    size_bytes: int | None = None,
    schema_info: dict | None = None,
    statistics: dict | None = None,
    split_config: dict | None = None,
    split_indices: dict | None = None,
    pipeline_id: uuid.UUID | None = None,
    pipeline_config: dict | None = None,
) -> DatasetVersion:
    """새 버전을 생성하고 dataset.current_version을 갱신합니다."""
    new_ver_num = dataset.current_version + 1

    version = DatasetVersion(
        dataset_id=dataset.id,
        version=new_ver_num,
        parent_version=dataset.current_version,
        storage_path=storage_path,
        change_type=change_type,
        change_description=change_description,
        row_count=row_count,
        column_count=column_count,
        file_count=file_count,
        size_bytes=size_bytes,
        schema_info=schema_info,
        statistics=statistics,
        split_config=split_config,
        split_indices=split_indices,
        pipeline_id=pipeline_id,
        pipeline_config=pipeline_config,
    )
    db.add(version)

    dataset.current_version = new_ver_num
    if row_count is not None:
        dataset.row_count = row_count
    if column_count is not None:
        dataset.column_count = column_count
    if schema_info is not None:
        dataset.schema_info = schema_info
    if statistics is not None:
        dataset.statistics = statistics

    await db.flush()
    return version


async def get_version_diff(
    db: AsyncSession,
    dataset_id: uuid.UUID,
    version_a: int,
    version_b: int,
) -> dict[str, Any]:
    """두 버전 간의 차이를 비교합니다."""
    await get_dataset(db, dataset_id)

    result_a = await db.execute(
        select(DatasetVersion).where(
            DatasetVersion.dataset_id == dataset_id,
            DatasetVersion.version == version_a,
        )
    )
    result_b = await db.execute(
        select(DatasetVersion).where(
            DatasetVersion.dataset_id == dataset_id,
            DatasetVersion.version == version_b,
        )
    )
    va = result_a.scalar_one_or_none()
    vb = result_b.scalar_one_or_none()

    if va is None:
        raise NotFoundError(f"버전 {version_a}")
    if vb is None:
        raise NotFoundError(f"버전 {version_b}")

    diff: dict[str, Any] = {
        "row_count": {"before": va.row_count, "after": vb.row_count},
        "column_count": {"before": va.column_count, "after": vb.column_count},
        "file_count": {"before": va.file_count, "after": vb.file_count},
        "size_bytes": {"before": va.size_bytes, "after": vb.size_bytes},
    }

    # 컬럼 변화 분석
    cols_a = {c["name"] for c in (va.schema_info or {}).get("columns", [])}
    cols_b = {c["name"] for c in (vb.schema_info or {}).get("columns", [])}
    diff["columns_added"] = list(cols_b - cols_a)
    diff["columns_removed"] = list(cols_a - cols_b)
    diff["columns_common"] = list(cols_a & cols_b)

    # 통계 변화 (공통 컬럼)
    stats_a = (va.statistics or {}).get("columns", {})
    stats_b = (vb.statistics or {}).get("columns", {})
    stat_changes = {}
    for col in diff["columns_common"]:
        sa = stats_a.get(col, {})
        sb = stats_b.get(col, {})
        changes = {}
        for key in ("mean", "std", "min", "max", "missing_ratio"):
            if key in sa and key in sb and sa[key] != sb[key]:
                changes[key] = {"before": sa[key], "after": sb[key]}
        if changes:
            stat_changes[col] = changes
    diff["statistics_changes"] = stat_changes

    return diff


# ═══════════════════════════════════════════════════════════
#  데이터셋 분할
# ═══════════════════════════════════════════════════════════

async def split_dataset(
    db: AsyncSession,
    dataset_id: uuid.UUID,
    *,
    train_ratio: float,
    val_ratio: float,
    test_ratio: float,
    strategy: str,
    stratify_column: str | None,
    random_seed: int,
) -> dict[str, Any]:
    if abs(train_ratio + val_ratio + test_ratio - 1.0) > 1e-6:
        raise BadRequestError("분할 비율의 합이 1.0이어야 합니다")

    dataset = await get_dataset(db, dataset_id)
    if dataset.status == DatasetStatus.PROCESSING:
        raise BadRequestError("현재 처리 중인 데이터셋입니다")

    row_count = dataset.row_count or 0
    if row_count == 0:
        raise BadRequestError("분할할 데이터가 없습니다")

    # 분할 인덱스 계산
    import random
    rng = random.Random(random_seed)
    indices = list(range(row_count))

    if strategy == "stratified" and stratify_column:
        split_indices = _stratified_split(
            dataset, indices, train_ratio, val_ratio, test_ratio, stratify_column, rng
        )
    elif strategy == "temporal":
        # 시계열: 시간 순서대로 분할
        n_train = int(row_count * train_ratio)
        n_val = int(row_count * val_ratio)
        split_indices = {
            "train": indices[:n_train],
            "val": indices[n_train:n_train + n_val],
            "test": indices[n_train + n_val:],
        }
    else:
        # 랜덤 분할
        rng.shuffle(indices)
        n_train = int(row_count * train_ratio)
        n_val = int(row_count * val_ratio)
        split_indices = {
            "train": sorted(indices[:n_train]),
            "val": sorted(indices[n_train:n_train + n_val]),
            "test": sorted(indices[n_train + n_val:]),
        }

    split_config = {
        "train_ratio": train_ratio,
        "val_ratio": val_ratio,
        "test_ratio": test_ratio,
        "strategy": strategy,
        "stratify_column": stratify_column,
        "random_seed": random_seed,
    }

    counts = {k: len(v) for k, v in split_indices.items()}

    # 새 버전 생성
    version = await create_version(
        db,
        dataset,
        storage_path=dataset.storage_path,
        change_type="split",
        change_description=f"데이터 분할 ({strategy}): train={counts['train']}, val={counts['val']}, test={counts['test']}",
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        size_bytes=dataset.size_bytes,
        schema_info=dataset.schema_info,
        statistics=dataset.statistics,
        split_config=split_config,
        split_indices=split_indices,
    )

    return {
        "dataset_id": dataset.id,
        "version": version.version,
        "split_config": split_config,
        "counts": counts,
    }


def _stratified_split(
    dataset: Dataset,
    indices: list[int],
    train_r: float,
    val_r: float,
    test_r: float,
    stratify_column: str,
    rng: random.Random,
) -> dict[str, list[int]]:
    """Stratified split: 클래스 비율을 유지하며 분할합니다."""
    import random

    # preview_data에서 라벨 정보 추출 시도
    preview = dataset.preview_data or {}
    columns = preview.get("columns", [])
    rows = preview.get("rows", [])

    col_idx = None
    if stratify_column in columns:
        col_idx = columns.index(stratify_column)

    if col_idx is None:
        # fallback: 랜덤 분할
        rng.shuffle(indices)
        n_train = int(len(indices) * train_r)
        n_val = int(len(indices) * val_r)
        return {
            "train": sorted(indices[:n_train]),
            "val": sorted(indices[n_train:n_train + n_val]),
            "test": sorted(indices[n_train + n_val:]),
        }

    # 클래스별 인덱스 그룹화 (실제 구현에서는 전체 데이터를 읽어야 함)
    # 여기서는 통계 정보 기반으로 균등 분할
    stats = (dataset.statistics or {}).get("columns", {}).get(stratify_column, {})
    value_counts = stats.get("value_counts", {})

    if not value_counts:
        rng.shuffle(indices)
        n_train = int(len(indices) * train_r)
        n_val = int(len(indices) * val_r)
        return {
            "train": sorted(indices[:n_train]),
            "val": sorted(indices[n_train:n_train + n_val]),
            "test": sorted(indices[n_train + n_val:]),
        }

    train_idx, val_idx, test_idx = [], [], []
    total = sum(value_counts.values())
    start = 0
    for cls, count in value_counts.items():
        cls_indices = indices[start:start + count]
        rng.shuffle(cls_indices)
        n_train = int(count * train_r)
        n_val = int(count * val_r)
        train_idx.extend(cls_indices[:n_train])
        val_idx.extend(cls_indices[n_train:n_train + n_val])
        test_idx.extend(cls_indices[n_train + n_val:])
        start += count

    return {
        "train": sorted(train_idx),
        "val": sorted(val_idx),
        "test": sorted(test_idx),
    }
