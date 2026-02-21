"""전처리 파이프라인 서비스 — 센서 데이터 + 이미지 데이터 전처리."""

from __future__ import annotations

import io
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dataset import (
    Dataset,
    DatasetStatus,
    PipelineStatus,
    PreprocessingPipeline,
)
from app.schemas.preprocessing import PipelineCreate
from app.services.dataset_service import get_dataset
from app.utils.exceptions import BadRequestError, NotFoundError
from app.utils.pagination import paginate


# ═══════════════════════════════════════════════════════════
#  파이프라인 CRUD
# ═══════════════════════════════════════════════════════════

async def create_pipeline(
    db: AsyncSession,
    dataset_id: uuid.UUID,
    *,
    data: PipelineCreate,
    owner_id: uuid.UUID,
) -> PreprocessingPipeline:
    dataset = await get_dataset(db, dataset_id)
    if dataset.status not in (DatasetStatus.READY,):
        raise BadRequestError("준비 완료(READY) 상태의 데이터셋만 전처리할 수 있습니다")

    _validate_steps(data.data_category, data.steps)

    pipeline = PreprocessingPipeline(
        dataset_id=dataset_id,
        name=data.name,
        description=data.description,
        data_category=data.data_category,
        steps=data.steps,
        status=PipelineStatus.DRAFT,
        owner_id=owner_id,
    )
    db.add(pipeline)
    await db.flush()
    return pipeline


async def get_pipeline(db: AsyncSession, pipeline_id: uuid.UUID) -> PreprocessingPipeline:
    result = await db.execute(
        select(PreprocessingPipeline).where(PreprocessingPipeline.id == pipeline_id)
    )
    pipeline = result.scalar_one_or_none()
    if pipeline is None:
        raise NotFoundError("전처리 파이프라인")
    return pipeline


async def list_pipelines(
    db: AsyncSession,
    dataset_id: uuid.UUID,
    *,
    page: int = 1,
    size: int = 20,
) -> dict:
    await get_dataset(db, dataset_id)
    query = (
        select(PreprocessingPipeline)
        .where(PreprocessingPipeline.dataset_id == dataset_id)
        .order_by(PreprocessingPipeline.created_at.desc())
    )
    return await paginate(db, query, page, size)


async def execute_pipeline(
    db: AsyncSession,
    dataset_id: uuid.UUID,
    pipeline_id: uuid.UUID,
) -> PreprocessingPipeline:
    """파이프라인을 실행 상태로 전환합니다. 실제 실행은 Celery 태스크에서 수행."""
    dataset = await get_dataset(db, dataset_id)
    pipeline = await get_pipeline(db, pipeline_id)

    if pipeline.dataset_id != dataset_id:
        raise BadRequestError("파이프라인이 해당 데이터셋에 속하지 않습니다")
    if pipeline.status == PipelineStatus.RUNNING:
        raise BadRequestError("이미 실행 중인 파이프라인입니다")

    pipeline.status = PipelineStatus.RUNNING
    pipeline.progress = 0.0
    pipeline.error_message = None
    dataset.status = DatasetStatus.PROCESSING
    await db.flush()
    return pipeline


def _validate_steps(category: str, steps: list[dict]) -> None:
    """파이프라인 단계의 유효성을 검증합니다."""
    if not steps:
        raise BadRequestError("최소 1개 이상의 전처리 단계가 필요합니다")

    sensor_types = {"fillna", "outlier_removal", "noise_filter", "resample", "windowing", "normalize"}
    image_types = {"image_resize", "image_crop", "image_augment", "image_normalize"}

    allowed = sensor_types if category == "sensor" else image_types

    for i, step in enumerate(steps):
        step_type = step.get("type")
        if not step_type:
            raise BadRequestError(f"단계 {i + 1}: type 필드가 필요합니다")
        if step_type not in allowed:
            raise BadRequestError(f"단계 {i + 1}: '{step_type}'은(는) {category} 카테고리에서 지원하지 않습니다")


# ═══════════════════════════════════════════════════════════
#  센서 데이터 전처리 로직 (Celery 태스크에서 호출)
# ═══════════════════════════════════════════════════════════

def process_sensor_data(data_bytes: bytes, steps: list[dict], delimiter: str = ",") -> tuple[bytes, dict]:
    """
    센서 데이터(CSV)에 전처리 파이프라인을 적용합니다.

    Returns:
        (처리된 CSV bytes, 메타데이터 dict)
    """
    import csv

    text = data_bytes.decode("utf-8", errors="replace")
    lines = text.strip().split("\n")
    reader = csv.reader(lines, delimiter=delimiter)
    rows = list(reader)

    if len(rows) < 2:
        return data_bytes, {"row_count": 0}

    headers = rows[0]
    data_rows = rows[1:]

    # 데이터를 컬럼별 리스트로 변환
    col_data: dict[str, list[str | None]] = {h: [] for h in headers}
    for row in data_rows:
        for i, h in enumerate(headers):
            val = row[i] if i < len(row) else None
            col_data[h].append(val if val and val.strip() != "" else None)

    applied_steps = []

    for step in steps:
        step_type = step["type"]

        if step_type == "fillna":
            col_data = _step_fillna(col_data, step)
        elif step_type == "outlier_removal":
            col_data = _step_outlier_removal(col_data, step)
        elif step_type == "noise_filter":
            col_data = _step_noise_filter(col_data, step)
        elif step_type == "resample":
            col_data = _step_resample(col_data, headers, step)
        elif step_type == "windowing":
            col_data = _step_windowing(col_data, step)
        elif step_type == "normalize":
            col_data = _step_normalize(col_data, step)

        applied_steps.append(step_type)

    # 결과를 CSV로 재직렬화
    output = io.StringIO()
    writer = csv.writer(output, delimiter=delimiter)
    writer.writerow(headers)
    n_rows = len(next(iter(col_data.values())))
    for i in range(n_rows):
        writer.writerow([col_data[h][i] if col_data[h][i] is not None else "" for h in headers])

    result_bytes = output.getvalue().encode("utf-8")
    meta = {"row_count": n_rows, "column_count": len(headers), "applied_steps": applied_steps}
    return result_bytes, meta


# ── 개별 전처리 단계 구현 ────────────────────────────────

def _to_floats(values: list[str | None]) -> list[float | None]:
    result = []
    for v in values:
        if v is None:
            result.append(None)
        else:
            try:
                result.append(float(v))
            except (ValueError, TypeError):
                result.append(None)
    return result


def _from_floats(values: list[float | None]) -> list[str | None]:
    return [str(v) if v is not None else None for v in values]


def _step_fillna(col_data: dict, step: dict) -> dict:
    method = step.get("method", "mean")
    columns = step.get("columns", list(col_data.keys()))

    for col in columns:
        if col not in col_data:
            continue
        vals = _to_floats(col_data[col])
        non_null = [v for v in vals if v is not None]

        if method == "drop":
            # 결측치 행 제거 (모든 컬럼에 영향)
            mask = [v is not None for v in vals]
            for c in col_data:
                col_data[c] = [col_data[c][i] for i, m in enumerate(mask) if m]
            return col_data
        elif method == "mean":
            fill = sum(non_null) / len(non_null) if non_null else 0
        elif method == "median":
            s = sorted(non_null)
            mid = len(s) // 2
            fill = s[mid] if len(s) % 2 == 1 else (s[mid - 1] + s[mid]) / 2 if s else 0
        elif method == "mode":
            from collections import Counter
            fill = Counter(non_null).most_common(1)[0][0] if non_null else 0
        elif method == "linear_interpolation":
            for i in range(len(vals)):
                if vals[i] is None:
                    left = right = None
                    for j in range(i - 1, -1, -1):
                        if vals[j] is not None:
                            left = (j, vals[j])
                            break
                    for j in range(i + 1, len(vals)):
                        if vals[j] is not None:
                            right = (j, vals[j])
                            break
                    if left and right:
                        ratio = (i - left[0]) / (right[0] - left[0])
                        vals[i] = left[1] + ratio * (right[1] - left[1])
                    elif left:
                        vals[i] = left[1]
                    elif right:
                        vals[i] = right[1]
            col_data[col] = _from_floats(vals)
            continue
        elif method == "forward_fill":
            last = None
            for i in range(len(vals)):
                if vals[i] is not None:
                    last = vals[i]
                elif last is not None:
                    vals[i] = last
            col_data[col] = _from_floats(vals)
            continue
        else:
            fill_val = step.get("value", 0)
            fill = float(fill_val)

        vals = [v if v is not None else fill for v in vals]
        col_data[col] = _from_floats(vals)

    return col_data


def _step_outlier_removal(col_data: dict, step: dict) -> dict:
    method = step.get("method", "iqr")
    threshold = step.get("threshold", 1.5)
    columns = step.get("columns", list(col_data.keys()))

    mask = [True] * len(next(iter(col_data.values())))

    for col in columns:
        if col not in col_data:
            continue
        vals = _to_floats(col_data[col])
        non_null = [v for v in vals if v is not None]
        if not non_null:
            continue

        if method == "iqr":
            s = sorted(non_null)
            q1 = s[len(s) // 4]
            q3 = s[3 * len(s) // 4]
            iqr = q3 - q1
            lower = q1 - threshold * iqr
            upper = q3 + threshold * iqr
            for i, v in enumerate(vals):
                if v is not None and (v < lower or v > upper):
                    mask[i] = False

        elif method == "zscore":
            mean = sum(non_null) / len(non_null)
            std = (sum((x - mean) ** 2 for x in non_null) / len(non_null)) ** 0.5
            if std > 0:
                for i, v in enumerate(vals):
                    if v is not None and abs((v - mean) / std) > threshold:
                        mask[i] = False

        elif method == "isolation_forest":
            # 간소화: MAD(Median Absolute Deviation) 기반
            med = sorted(non_null)[len(non_null) // 2]
            mad = sorted(abs(x - med) for x in non_null)[len(non_null) // 2]
            if mad > 0:
                for i, v in enumerate(vals):
                    if v is not None and abs((v - med) / mad) > 3.5:
                        mask[i] = False

    # 이상치 행 제거
    for c in col_data:
        col_data[c] = [col_data[c][i] for i, m in enumerate(mask) if m]

    return col_data


def _step_noise_filter(col_data: dict, step: dict) -> dict:
    method = step.get("method", "moving_average")
    window = step.get("window_size", 5)
    columns = step.get("columns", list(col_data.keys()))

    for col in columns:
        if col not in col_data:
            continue
        vals = _to_floats(col_data[col])

        if method == "moving_average":
            smoothed = _moving_average(vals, window)
        elif method == "lowpass":
            cutoff = step.get("cutoff_freq", 0.1)
            smoothed = _lowpass_filter(vals, cutoff)
        elif method == "kalman":
            smoothed = _kalman_filter(vals)
        elif method == "complementary":
            alpha = step.get("alpha", 0.98)
            smoothed = _complementary_filter(vals, alpha)
        else:
            smoothed = vals

        col_data[col] = _from_floats(smoothed)

    return col_data


def _moving_average(vals: list[float | None], window: int) -> list[float | None]:
    result: list[float | None] = []
    for i in range(len(vals)):
        if vals[i] is None:
            result.append(None)
            continue
        start = max(0, i - window // 2)
        end = min(len(vals), i + window // 2 + 1)
        window_vals = [v for v in vals[start:end] if v is not None]
        result.append(sum(window_vals) / len(window_vals) if window_vals else None)
    return result


def _lowpass_filter(vals: list[float | None], cutoff: float) -> list[float | None]:
    """1차 IIR 로우패스 필터."""
    import math
    dt = 1.0
    rc = 1.0 / (2.0 * math.pi * cutoff)
    alpha = dt / (rc + dt)

    result: list[float | None] = []
    prev: float | None = None
    for v in vals:
        if v is None:
            result.append(prev)
            continue
        if prev is None:
            prev = v
        else:
            prev = alpha * v + (1 - alpha) * prev
        result.append(prev)
    return result


def _kalman_filter(vals: list[float | None]) -> list[float | None]:
    """단순 1D 칼만 필터."""
    q = 1e-5   # process noise
    r = 0.01   # measurement noise
    p = 1.0
    x: float | None = None
    result: list[float | None] = []

    for v in vals:
        if v is None:
            result.append(x)
            continue
        if x is None:
            x = v
            result.append(x)
            continue
        # predict
        p = p + q
        # update
        k = p / (p + r)
        x = x + k * (v - x)
        p = (1 - k) * p
        result.append(x)

    return result


def _complementary_filter(vals: list[float | None], alpha: float) -> list[float | None]:
    """상보 필터 (단일 신호에 대한 하이패스+로우패스 조합)."""
    result: list[float | None] = []
    prev: float | None = None
    for v in vals:
        if v is None:
            result.append(prev)
            continue
        if prev is None:
            prev = v
        else:
            prev = alpha * prev + (1 - alpha) * v
        result.append(prev)
    return result


def _step_resample(col_data: dict, headers: list[str], step: dict) -> dict:
    """시계열 리샘플링 (간소화 구현)."""
    # 실제 구현에서는 pandas resample 사용
    # 여기서는 N번째 행마다 집계하는 방식
    target_freq = step.get("target_freq", "1s")
    method = step.get("method", "downsample")
    agg = step.get("agg_function", "mean")

    n_rows = len(next(iter(col_data.values())))
    if method == "downsample":
        # 간소화: 2배 다운샘플
        factor = 2
        new_data: dict[str, list] = {h: [] for h in col_data}
        for i in range(0, n_rows, factor):
            chunk_end = min(i + factor, n_rows)
            for h in col_data:
                chunk_vals = _to_floats([col_data[h][j] for j in range(i, chunk_end)])
                non_null = [v for v in chunk_vals if v is not None]
                if non_null:
                    if agg == "mean":
                        new_data[h].append(str(sum(non_null) / len(non_null)))
                    elif agg == "max":
                        new_data[h].append(str(max(non_null)))
                    elif agg == "min":
                        new_data[h].append(str(min(non_null)))
                    else:
                        new_data[h].append(str(non_null[0]))
                else:
                    new_data[h].append(col_data[h][i])
        return new_data

    return col_data


def _step_windowing(col_data: dict, step: dict) -> dict:
    """슬라이딩 윈도우 적용."""
    window_size = step.get("window_size", 100)
    stride = step.get("stride", 50)
    target_cols = step.get("columns") or list(col_data.keys())

    n_rows = len(next(iter(col_data.values())))
    new_data: dict[str, list] = {h: [] for h in col_data}

    for start in range(0, n_rows - window_size + 1, stride):
        for h in col_data:
            if h in target_cols:
                window_vals = _to_floats(col_data[h][start:start + window_size])
                non_null = [v for v in window_vals if v is not None]
                if non_null:
                    new_data[h].append(str(sum(non_null) / len(non_null)))
                else:
                    new_data[h].append(None)
            else:
                new_data[h].append(col_data[h][start])

    return new_data


def _step_normalize(col_data: dict, step: dict) -> dict:
    method = step.get("method", "minmax")
    columns = step.get("columns", list(col_data.keys()))

    for col in columns:
        if col not in col_data:
            continue
        vals = _to_floats(col_data[col])
        non_null = [v for v in vals if v is not None]
        if not non_null:
            continue

        if method == "minmax":
            mn, mx = min(non_null), max(non_null)
            rng = mx - mn if mx != mn else 1.0
            vals = [((v - mn) / rng) if v is not None else None for v in vals]
        elif method == "zscore":
            mean = sum(non_null) / len(non_null)
            std = (sum((x - mean) ** 2 for x in non_null) / len(non_null)) ** 0.5
            std = std if std > 0 else 1.0
            vals = [((v - mean) / std) if v is not None else None for v in vals]
        elif method == "robust":
            s = sorted(non_null)
            median = s[len(s) // 2]
            q1 = s[len(s) // 4]
            q3 = s[3 * len(s) // 4]
            iqr = q3 - q1 if q3 != q1 else 1.0
            vals = [((v - median) / iqr) if v is not None else None for v in vals]

        col_data[col] = _from_floats(vals)

    return col_data


# ═══════════════════════════════════════════════════════════
#  이미지 데이터 전처리 로직 (Celery 태스크에서 호출)
# ═══════════════════════════════════════════════════════════

def process_image_data(archive_bytes: bytes, steps: list[dict], archive_type: str = "zip") -> tuple[bytes, dict]:
    """
    이미지 데이터셋(zip)에 전처리 파이프라인을 적용합니다.

    Returns:
        (처리된 zip bytes, 메타데이터 dict)
    """
    import zipfile
    from PIL import Image

    image_exts = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
    processed_images: list[tuple[str, bytes]] = []
    meta = {"original_count": 0, "processed_count": 0, "applied_steps": []}

    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as zf:
        for name in zf.namelist():
            if not any(name.lower().endswith(e) for e in image_exts):
                continue
            meta["original_count"] += 1

            img_bytes = zf.read(name)
            img = Image.open(io.BytesIO(img_bytes)).convert("RGB")

            for step in steps:
                img = _apply_image_step(img, step)

            # save
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            processed_images.append((name, buf.getvalue()))

    # augmentation 단계가 있으면 추가 이미지 생성
    augment_step = next((s for s in steps if s.get("type") == "image_augment"), None)
    if augment_step:
        factor = augment_step.get("augment_factor", 2)
        augmented = []
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as zf:
            for name in zf.namelist():
                if not any(name.lower().endswith(e) for e in image_exts):
                    continue
                img_bytes = zf.read(name)
                for aug_i in range(factor - 1):
                    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
                    img = _augment_image(img, augment_step, seed=aug_i)
                    buf = io.BytesIO()
                    img.save(buf, format="PNG")
                    base, ext = name.rsplit(".", 1) if "." in name else (name, "png")
                    augmented.append((f"{base}_aug{aug_i}.png", buf.getvalue()))
        processed_images.extend(augmented)

    meta["processed_count"] = len(processed_images)
    meta["applied_steps"] = [s.get("type") for s in steps]

    # 결과를 zip으로 패키징
    output_buf = io.BytesIO()
    with zipfile.ZipFile(output_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in processed_images:
            zf.writestr(name, data)
    output_buf.seek(0)

    return output_buf.read(), meta


def _apply_image_step(img, step: dict):
    from PIL import Image

    step_type = step.get("type")

    if step_type == "image_resize":
        w = step.get("width", 224)
        h = step.get("height", 224)
        if step.get("keep_aspect_ratio", True):
            img.thumbnail((w, h), Image.LANCZOS)
            # 패딩으로 정확한 크기 맞춤
            new_img = Image.new("RGB", (w, h), (0, 0, 0))
            offset = ((w - img.width) // 2, (h - img.height) // 2)
            new_img.paste(img, offset)
            return new_img
        else:
            return img.resize((w, h), Image.LANCZOS)

    elif step_type == "image_crop":
        crop_type = step.get("crop_type", "center")
        cw = step.get("width", 224)
        ch = step.get("height", 224)
        if crop_type == "center":
            left = (img.width - cw) // 2
            top = (img.height - ch) // 2
            return img.crop((left, top, left + cw, top + ch))
        else:
            import random
            left = random.randint(0, max(0, img.width - cw))
            top = random.randint(0, max(0, img.height - ch))
            return img.crop((left, top, left + cw, top + ch))

    elif step_type == "image_normalize":
        # 정규화는 텐서 변환 시 적용 — 여기서는 패스
        return img

    elif step_type == "image_augment":
        # augmentation은 별도 처리
        return img

    return img


def _augment_image(img, step: dict, seed: int = 0):
    """이미지 증강 적용."""
    import random
    from PIL import Image, ImageEnhance

    rng = random.Random(seed)

    # Rotation
    degrees = step.get("rotation_degrees", 15.0)
    angle = rng.uniform(-degrees, degrees)
    img = img.rotate(angle, expand=False, fillcolor=(0, 0, 0))

    # Flip
    if step.get("horizontal_flip", True) and rng.random() > 0.5:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    if step.get("vertical_flip", False) and rng.random() > 0.5:
        img = img.transpose(Image.FLIP_TOP_BOTTOM)

    # Color Jitter
    if step.get("color_jitter", True):
        brightness = step.get("brightness", 0.2)
        factor = rng.uniform(1 - brightness, 1 + brightness)
        img = ImageEnhance.Brightness(img).enhance(factor)

        contrast = step.get("contrast", 0.2)
        factor = rng.uniform(1 - contrast, 1 + contrast)
        img = ImageEnhance.Contrast(img).enhance(factor)

        saturation = step.get("saturation", 0.2)
        factor = rng.uniform(1 - saturation, 1 + saturation)
        img = ImageEnhance.Color(img).enhance(factor)

    return img
