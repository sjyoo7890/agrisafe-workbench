"""스키마 자동 추론 및 기본 통계 생성."""

from __future__ import annotations

import io
import json
from typing import Any

from app.models.dataset import FileType


def infer_schema_and_stats(
    file_data: bytes,
    file_type: FileType,
    filename: str,
) -> dict[str, Any]:
    """
    파일 데이터에서 스키마/통계/미리보기를 추론합니다.

    Returns:
        {
            "row_count": int,
            "column_count": int,
            "schema_info": {"columns": [{"name": str, "dtype": str, "nullable": bool}]},
            "statistics": {"columns": {col: {...stats...}}, "missing_ratio": float},
            "preview_data": {"columns": [...], "rows": [...]},
        }
    """
    if file_type == FileType.CSV:
        return _infer_csv(file_data, filename)
    elif file_type == FileType.JSON:
        return _infer_json(file_data)
    elif file_type == FileType.PARQUET:
        return _infer_parquet(file_data)
    elif file_type == FileType.IMAGE:
        return _infer_image_folder(file_data, filename)
    elif file_type == FileType.VIDEO:
        return _infer_video(file_data, filename)
    return {"row_count": None, "column_count": None, "schema_info": None, "statistics": None, "preview_data": None}


# ── CSV ──────────────────────────────────────────────────

def _infer_csv(data: bytes, filename: str) -> dict[str, Any]:
    import csv

    text = data.decode("utf-8", errors="replace")
    # detect delimiter
    sniffer = csv.Sniffer()
    try:
        dialect = sniffer.sniff(text[:8192])
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","

    lines = text.strip().split("\n")
    reader = csv.reader(lines, delimiter=delimiter)
    rows_raw = list(reader)

    if len(rows_raw) < 2:
        return {"row_count": 0, "column_count": 0, "schema_info": None, "statistics": None, "preview_data": None}

    headers = rows_raw[0]
    data_rows = rows_raw[1:]
    row_count = len(data_rows)
    col_count = len(headers)

    # dtype inference + stats
    columns_info = []
    col_stats: dict[str, Any] = {}
    total_missing = 0

    for ci, col_name in enumerate(headers):
        values = [row[ci] if ci < len(row) else "" for row in data_rows]
        missing = sum(1 for v in values if v.strip() == "")
        total_missing += missing
        non_empty = [v for v in values if v.strip() != ""]

        dtype = _guess_dtype(non_empty)
        nullable = missing > 0
        columns_info.append({"name": col_name, "dtype": dtype, "nullable": nullable})

        stat: dict[str, Any] = {
            "count": len(non_empty),
            "missing": missing,
            "missing_ratio": round(missing / row_count, 4) if row_count > 0 else 0,
        }

        if dtype in ("int", "float") and non_empty:
            nums = []
            for v in non_empty:
                try:
                    nums.append(float(v))
                except ValueError:
                    pass
            if nums:
                nums.sort()
                stat["min"] = nums[0]
                stat["max"] = nums[-1]
                stat["mean"] = round(sum(nums) / len(nums), 4)
                mid = len(nums) // 2
                stat["median"] = nums[mid] if len(nums) % 2 == 1 else round((nums[mid - 1] + nums[mid]) / 2, 4)
                stat["std"] = round((sum((x - stat["mean"]) ** 2 for x in nums) / len(nums)) ** 0.5, 4)
        elif dtype == "str" and non_empty:
            unique = set(non_empty)
            stat["unique_count"] = len(unique)
            if len(unique) <= 20:
                from collections import Counter
                stat["value_counts"] = dict(Counter(non_empty).most_common(20))

        col_stats[col_name] = stat

    overall_missing = round(total_missing / (row_count * col_count), 4) if row_count * col_count > 0 else 0

    # preview (상위 10행)
    preview_rows = data_rows[:10]

    return {
        "row_count": row_count,
        "column_count": col_count,
        "schema_info": {"columns": columns_info, "delimiter": delimiter},
        "statistics": {"columns": col_stats, "missing_ratio": overall_missing},
        "preview_data": {"columns": headers, "rows": preview_rows},
    }


def _guess_dtype(values: list[str]) -> str:
    if not values:
        return "str"
    sample = values[:200]

    # int check
    int_count = 0
    float_count = 0
    for v in sample:
        try:
            int(v)
            int_count += 1
            continue
        except ValueError:
            pass
        try:
            float(v)
            float_count += 1
        except ValueError:
            pass

    ratio = len(sample)
    if int_count / ratio > 0.9:
        return "int"
    if (int_count + float_count) / ratio > 0.9:
        return "float"

    # bool check
    bool_vals = {"true", "false", "0", "1", "yes", "no"}
    if all(v.lower() in bool_vals for v in sample):
        return "bool"

    # datetime heuristic
    date_patterns = ["-", "/", "T", ":"]
    if len(sample[0]) >= 8 and sum(1 for p in date_patterns if p in sample[0]) >= 2:
        return "datetime"

    return "str"


# ── JSON ─────────────────────────────────────────────────

def _infer_json(data: bytes) -> dict[str, Any]:
    text = data.decode("utf-8", errors="replace").strip()

    # JSON Lines 또는 표준 JSON array
    records: list[dict] = []
    if text.startswith("["):
        parsed = json.loads(text)
        if isinstance(parsed, list):
            records = [r for r in parsed if isinstance(r, dict)]
    else:
        for line in text.split("\n"):
            line = line.strip()
            if line:
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        records.append(obj)
                except json.JSONDecodeError:
                    continue

    if not records:
        return {"row_count": 0, "column_count": 0, "schema_info": None, "statistics": None, "preview_data": None}

    all_keys: list[str] = []
    seen = set()
    for r in records:
        for k in r:
            if k not in seen:
                all_keys.append(k)
                seen.add(k)

    columns_info = []
    for key in all_keys:
        sample_vals = [r.get(key) for r in records[:200] if key in r]
        dtype = _guess_json_dtype(sample_vals)
        nullable = any(r.get(key) is None for r in records[:200])
        columns_info.append({"name": key, "dtype": dtype, "nullable": nullable})

    preview_rows = [list(r.get(k, None) for k in all_keys) for r in records[:10]]

    return {
        "row_count": len(records),
        "column_count": len(all_keys),
        "schema_info": {"columns": columns_info, "format": "json"},
        "statistics": None,  # JSON 은 CSV 수준의 통계 생략
        "preview_data": {"columns": all_keys, "rows": preview_rows},
    }


def _guess_json_dtype(values: list) -> str:
    non_null = [v for v in values if v is not None]
    if not non_null:
        return "null"
    types = {type(v).__name__ for v in non_null[:50]}
    if types == {"int"}:
        return "int"
    if types <= {"int", "float"}:
        return "float"
    if types == {"bool"}:
        return "bool"
    if types == {"str"}:
        return "str"
    if types == {"list"}:
        return "array"
    if types == {"dict"}:
        return "object"
    return "mixed"


# ── Parquet ──────────────────────────────────────────────

def _infer_parquet(data: bytes) -> dict[str, Any]:
    try:
        import pyarrow.parquet as pq

        table = pq.read_table(io.BytesIO(data))
        schema = table.schema
        row_count = table.num_rows
        col_count = len(schema)

        columns_info = [
            {"name": field.name, "dtype": str(field.type), "nullable": field.nullable}
            for field in schema
        ]

        # basic stats via pandas
        df = table.to_pandas()
        col_stats = {}
        for col in df.columns:
            s = df[col]
            stat: dict[str, Any] = {
                "count": int(s.count()),
                "missing": int(s.isna().sum()),
                "missing_ratio": round(float(s.isna().mean()), 4),
            }
            if s.dtype.kind in ("i", "f"):
                stat["min"] = float(s.min()) if s.count() > 0 else None
                stat["max"] = float(s.max()) if s.count() > 0 else None
                stat["mean"] = round(float(s.mean()), 4) if s.count() > 0 else None
                stat["std"] = round(float(s.std()), 4) if s.count() > 0 else None
            elif s.dtype == object:
                stat["unique_count"] = int(s.nunique())
            col_stats[col] = stat

        preview_rows = df.head(10).values.tolist()

        return {
            "row_count": row_count,
            "column_count": col_count,
            "schema_info": {"columns": columns_info, "format": "parquet"},
            "statistics": {"columns": col_stats, "missing_ratio": round(float(df.isna().mean().mean()), 4)},
            "preview_data": {"columns": list(df.columns), "rows": preview_rows},
        }
    except ImportError:
        return {"row_count": None, "column_count": None, "schema_info": None, "statistics": None, "preview_data": None}


# ── Image folder ─────────────────────────────────────────

def _infer_image_folder(data: bytes, filename: str) -> dict[str, Any]:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext in ("zip", "tar", "gz"):
        return _count_archive_images(data, ext)

    # single image
    return {
        "row_count": 1,
        "column_count": None,
        "file_count": 1,
        "schema_info": {"format": "image", "filename": filename},
        "statistics": None,
        "preview_data": None,
    }


def _count_archive_images(data: bytes, archive_type: str) -> dict[str, Any]:
    import zipfile
    import tarfile

    image_exts = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff"}
    file_list: list[str] = []
    class_counts: dict[str, int] = {}

    if archive_type == "zip":
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for name in zf.namelist():
                if any(name.lower().endswith(e) for e in image_exts):
                    file_list.append(name)
                    parts = name.replace("\\", "/").split("/")
                    if len(parts) >= 2:
                        cls = parts[-2]
                        class_counts[cls] = class_counts.get(cls, 0) + 1
    elif archive_type in ("tar", "gz"):
        mode = "r:gz" if archive_type == "gz" else "r"
        try:
            with tarfile.open(fileobj=io.BytesIO(data), mode=mode) as tf:
                for member in tf.getmembers():
                    if member.isfile() and any(member.name.lower().endswith(e) for e in image_exts):
                        file_list.append(member.name)
                        parts = member.name.replace("\\", "/").split("/")
                        if len(parts) >= 2:
                            cls = parts[-2]
                            class_counts[cls] = class_counts.get(cls, 0) + 1
        except Exception:
            pass

    return {
        "row_count": len(file_list),
        "column_count": None,
        "file_count": len(file_list),
        "schema_info": {
            "format": "image_folder",
            "classes": list(class_counts.keys()),
            "class_count": len(class_counts),
        },
        "statistics": {
            "total_images": len(file_list),
            "class_distribution": class_counts,
        },
        "preview_data": {"files": file_list[:20]},
    }


# ── Video ────────────────────────────────────────────────

def _infer_video(data: bytes, filename: str) -> dict[str, Any]:
    return {
        "row_count": 1,
        "column_count": None,
        "file_count": 1,
        "schema_info": {"format": "video", "filename": filename},
        "statistics": {"size_bytes": len(data)},
        "preview_data": None,
    }
