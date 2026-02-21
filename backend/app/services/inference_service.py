import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.inference import InferenceJob, InferenceResult, InferenceStatus, InferenceType
from app.utils.exceptions import NotFoundError
from app.utils.storage import upload_file


async def create_single_inference(
    db: AsyncSession,
    *,
    model_id: uuid.UUID,
    model_version_id: uuid.UUID | None,
    input_data: dict,
    owner_id: uuid.UUID,
) -> InferenceJob:
    job = InferenceJob(
        model_id=model_id,
        model_version_id=model_version_id,
        inference_type=InferenceType.SINGLE,
        input_data=input_data,
        status=InferenceStatus.QUEUED,
        owner_id=owner_id,
    )
    db.add(job)
    await db.flush()
    return job


async def create_batch_inference(
    db: AsyncSession,
    *,
    model_id: uuid.UUID,
    model_version_id: uuid.UUID | None,
    file_data: bytes,
    filename: str,
    content_type: str,
    owner_id: uuid.UUID,
) -> InferenceJob:
    storage_path = upload_file(file_data, filename, content_type)
    job = InferenceJob(
        model_id=model_id,
        model_version_id=model_version_id,
        inference_type=InferenceType.BATCH,
        input_path=storage_path,
        status=InferenceStatus.QUEUED,
        owner_id=owner_id,
    )
    db.add(job)
    await db.flush()
    return job


async def get_inference_result(db: AsyncSession, job_id: uuid.UUID) -> dict:
    result = await db.execute(
        select(InferenceJob).where(InferenceJob.id == job_id)
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise NotFoundError("추론 작업")

    results = await db.execute(
        select(InferenceResult)
        .where(InferenceResult.job_id == job_id)
        .order_by(InferenceResult.input_index)
    )
    return {"job": job, "results": list(results.scalars().all())}
