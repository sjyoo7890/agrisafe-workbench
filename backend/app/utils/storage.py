"""MinIO 오브젝트 스토리지 유틸리티 (chunked upload 지원)."""

from __future__ import annotations

import io
import uuid
from datetime import timedelta

from minio import Minio

from app.config import settings

_client: Minio | None = None


def get_minio_client() -> Minio:
    global _client
    if _client is None:
        _client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        for bucket in (settings.minio_bucket, settings.minio_bucket_versions):
            if not _client.bucket_exists(bucket):
                _client.make_bucket(bucket)
    return _client


# ── 단일 업로드 ─────────────────────────────────────────

def upload_file(
    data: bytes,
    filename: str,
    content_type: str = "application/octet-stream",
    bucket: str | None = None,
    prefix: str | None = None,
) -> str:
    client = get_minio_client()
    bucket = bucket or settings.minio_bucket
    prefix = prefix or uuid.uuid4().hex
    object_name = f"{prefix}/{filename}"
    client.put_object(
        bucket,
        object_name,
        io.BytesIO(data),
        length=len(data),
        content_type=content_type,
    )
    return object_name


def upload_stream(
    stream: io.BytesIO,
    object_name: str,
    length: int,
    content_type: str = "application/octet-stream",
    bucket: str | None = None,
) -> str:
    client = get_minio_client()
    bucket = bucket or settings.minio_bucket
    client.put_object(bucket, object_name, stream, length=length, content_type=content_type)
    return object_name


# ── Chunked upload ──────────────────────────────────────

def init_multipart_upload(filename: str) -> tuple[str, str]:
    """멀티파트 업로드를 초기화하고 (upload_id, object_name)을 반환합니다."""
    prefix = uuid.uuid4().hex
    object_name = f"{prefix}/{filename}"
    # MinIO의 presigned URL을 사용한 멀티파트 업로드 ID 생성
    upload_id = uuid.uuid4().hex  # 클라이언트 측 추적용
    return upload_id, object_name


def upload_chunk(object_name: str, chunk_index: int, data: bytes) -> str:
    """개별 청크를 업로드합니다."""
    client = get_minio_client()
    chunk_name = f"{object_name}.parts/{chunk_index:06d}"
    client.put_object(
        settings.minio_bucket,
        chunk_name,
        io.BytesIO(data),
        length=len(data),
    )
    return chunk_name


def complete_multipart_upload(object_name: str, total_chunks: int, content_type: str) -> str:
    """청크들을 합쳐서 최종 파일을 생성합니다."""
    client = get_minio_client()
    bucket = settings.minio_bucket

    # 모든 청크를 순서대로 읽어서 합침
    parts: list[bytes] = []
    for i in range(total_chunks):
        chunk_name = f"{object_name}.parts/{i:06d}"
        response = client.get_object(bucket, chunk_name)
        parts.append(response.read())
        response.close()
        response.release_conn()

    merged = b"".join(parts)
    client.put_object(bucket, object_name, io.BytesIO(merged), length=len(merged), content_type=content_type)

    # 청크 파일 정리
    for i in range(total_chunks):
        chunk_name = f"{object_name}.parts/{i:06d}"
        client.remove_object(bucket, chunk_name)

    return object_name


# ── 다운로드 / 유틸 ────────────────────────────────────

def download_file(object_name: str, bucket: str | None = None) -> bytes:
    client = get_minio_client()
    bucket = bucket or settings.minio_bucket
    response = client.get_object(bucket, object_name)
    data = response.read()
    response.close()
    response.release_conn()
    return data


def get_presigned_url(object_name: str, expires_hours: int = 1, bucket: str | None = None) -> str:
    client = get_minio_client()
    bucket = bucket or settings.minio_bucket
    return client.presigned_get_object(bucket, object_name, expires=timedelta(hours=expires_hours))


def copy_object(src_name: str, dst_name: str, src_bucket: str | None = None, dst_bucket: str | None = None) -> str:
    from minio.commonconfig import CopySource

    client = get_minio_client()
    src_bucket = src_bucket or settings.minio_bucket
    dst_bucket = dst_bucket or settings.minio_bucket_versions
    client.copy_object(dst_bucket, dst_name, CopySource(src_bucket, src_name))
    return dst_name


def delete_file(object_name: str, bucket: str | None = None) -> None:
    client = get_minio_client()
    bucket = bucket or settings.minio_bucket
    client.remove_object(bucket, object_name)
