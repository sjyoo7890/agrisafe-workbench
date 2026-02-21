"""파일 형식 검증 (magic bytes 기반)."""

from app.models.dataset import FileType
from app.utils.exceptions import BadRequestError

# magic bytes → FileType 매핑
_MAGIC_SIGNATURES: list[tuple[bytes, FileType]] = [
    # Images
    (b"\x89PNG\r\n\x1a\n", FileType.IMAGE),        # PNG
    (b"\xff\xd8\xff", FileType.IMAGE),              # JPEG
    (b"GIF87a", FileType.IMAGE),                    # GIF87
    (b"GIF89a", FileType.IMAGE),                    # GIF89
    (b"RIFF", FileType.IMAGE),                      # WebP (RIFF header)
    # Video
    (b"\x00\x00\x00\x1cftyp", FileType.VIDEO),     # MP4 (ftyp)
    (b"\x00\x00\x00\x18ftyp", FileType.VIDEO),     # MP4 variant
    (b"\x00\x00\x00\x20ftyp", FileType.VIDEO),     # MP4 variant
    (b"RIFF", FileType.VIDEO),                      # AVI (also RIFF, disambiguate by ext)
    (b"\x1aE\xdf\xa3", FileType.VIDEO),             # MKV/WebM
    # Parquet
    (b"PAR1", FileType.PARQUET),
    # JSON (heuristic)
    (b"{", FileType.JSON),
    (b"[", FileType.JSON),
]

_EXTENSION_MAP: dict[str, FileType] = {
    "csv": FileType.CSV, "tsv": FileType.CSV,
    "json": FileType.JSON, "jsonl": FileType.JSON, "ndjson": FileType.JSON,
    "parquet": FileType.PARQUET, "pq": FileType.PARQUET,
    "png": FileType.IMAGE, "jpg": FileType.IMAGE, "jpeg": FileType.IMAGE,
    "gif": FileType.IMAGE, "webp": FileType.IMAGE, "tiff": FileType.IMAGE, "bmp": FileType.IMAGE,
    "mp4": FileType.VIDEO, "avi": FileType.VIDEO, "mkv": FileType.VIDEO, "mov": FileType.VIDEO,
    "zip": FileType.IMAGE,   # 폴더 업로드 시 zip으로 묶어 전송
    "tar": FileType.IMAGE,
    "gz": FileType.IMAGE,
}

ALLOWED_CONTENT_TYPES = {
    "text/csv", "application/json", "application/x-ndjson",
    "application/octet-stream", "application/x-parquet",
    "image/png", "image/jpeg", "image/gif", "image/webp",
    "video/mp4", "video/x-msvideo", "video/webm",
    "application/zip", "application/x-tar", "application/gzip",
}

MAX_SINGLE_UPLOAD = 500 * 1024 * 1024   # 500 MB 단일 업로드
MAX_CHUNKED_UPLOAD = 10 * 1024 * 1024 * 1024  # 10 GB 청크 업로드
CHUNK_SIZE = 10 * 1024 * 1024  # 10 MB per chunk


def detect_file_type(header_bytes: bytes, filename: str) -> FileType:
    """magic bytes + 확장자로 파일 타입을 결정합니다."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    # magic bytes 검사
    for magic, ftype in _MAGIC_SIGNATURES:
        if header_bytes.startswith(magic):
            # RIFF 는 AVI/WebP 모두 사용 → 확장자로 구분
            if magic == b"RIFF":
                if ext in ("avi",):
                    return FileType.VIDEO
                if ext in ("webp",):
                    return FileType.IMAGE
                continue
            return ftype

    # 확장자 fallback
    if ext in _EXTENSION_MAP:
        return _EXTENSION_MAP[ext]

    # CSV heuristic: 텍스트 파일이면서 콤마/탭 포함
    try:
        text = header_bytes[:4096].decode("utf-8", errors="ignore")
        lines = text.strip().split("\n")
        if len(lines) >= 2:
            delimiters = [",", "\t", ";"]
            for d in delimiters:
                counts = [line.count(d) for line in lines[:5]]
                if all(c > 0 for c in counts) and len(set(counts)) == 1:
                    return FileType.CSV
    except Exception:
        pass

    raise BadRequestError(f"지원하지 않는 파일 형식입니다: {filename}")


def validate_upload_size(size_bytes: int, is_chunked: bool = False) -> None:
    limit = MAX_CHUNKED_UPLOAD if is_chunked else MAX_SINGLE_UPLOAD
    if size_bytes > limit:
        limit_mb = limit / (1024 * 1024)
        raise BadRequestError(f"파일 크기가 제한을 초과했습니다 (최대 {limit_mb:.0f} MB)")
