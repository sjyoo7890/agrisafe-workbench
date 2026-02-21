import uuid

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.schemas.inference import (
    InferenceDetailResponse,
    InferenceJobResponse,
    SingleInferenceRequest,
)
from app.services import inference_service
from app.tasks.inference_task import run_inference
from app.utils.auth import get_current_user

router = APIRouter(prefix="/inference", tags=["추론"])


@router.post("/single", response_model=InferenceJobResponse, status_code=status.HTTP_201_CREATED)
async def single_inference(
    body: SingleInferenceRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    job = await inference_service.create_single_inference(
        db,
        model_id=body.model_id,
        model_version_id=body.model_version_id,
        input_data=body.input_data,
        owner_id=user.id,
    )
    run_inference.delay(str(job.id), str(body.model_id), input_data=body.input_data)
    return job


@router.post("/batch", response_model=InferenceJobResponse, status_code=status.HTTP_201_CREATED)
async def batch_inference(
    file: UploadFile = File(...),
    model_id: uuid.UUID = Form(...),
    model_version_id: uuid.UUID | None = Form(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    file_data = await file.read()
    job = await inference_service.create_batch_inference(
        db,
        model_id=model_id,
        model_version_id=model_version_id,
        file_data=file_data,
        filename=file.filename or "batch_input",
        content_type=file.content_type or "application/octet-stream",
        owner_id=user.id,
    )
    run_inference.delay(str(job.id), str(model_id), input_path=job.input_path)
    return job


@router.get("/{job_id}/result", response_model=InferenceDetailResponse)
async def get_result(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await inference_service.get_inference_result(db, job_id)
