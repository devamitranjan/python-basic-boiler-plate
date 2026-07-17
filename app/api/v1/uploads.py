from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.config import get_settings
from app.dependencies import get_s3_service
from app.models import UploadRecord, UploadStatus
from app.schemas import (
    CompleteUploadResponse,
    DownloadUrlResponse,
    UploadRecordResponse,
    UploadRequest,
    UploadResponse,
)
from app.services.s3_service import (
    S3ObjectNotFoundError,
    S3OperationError,
    S3Service,
)

router = APIRouter(
    prefix="/uploads",
    tags=["Uploads"],
)

settings = get_settings()

# Simulated persistence
UPLOADS: dict[str, UploadRecord] = {}


@router.post(
    "",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_upload(
    request: UploadRequest,
    s3_service: S3Service = Depends(get_s3_service),
) -> UploadResponse:
    upload_id = str(uuid4())

    extension = Path(request.filename).suffix.lstrip(".")
    object_key = f"uploads/{uuid4()}.{extension}"

    upload_url = s3_service.create_upload_url(
        key=object_key,
        content_type=request.contentType,
    )

    upload = UploadRecord(
        id=upload_id,
        key=object_key,
        filename=request.filename,
        content_type=request.contentType,
        size=request.size,
    )

    UPLOADS[upload_id] = upload

    return UploadResponse(
        id=upload.id,
        key=upload.key,
        uploadUrl=upload_url,
        expiresIn= settings.presigned_url_expiration,
    )


@router.post(
    "/{upload_id}/complete",
    response_model=CompleteUploadResponse,
)
def complete_upload(
    upload_id: str,
    s3_service: S3Service = Depends(get_s3_service),
) -> CompleteUploadResponse:
    upload = UPLOADS.get(upload_id)

    if upload is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found.",
        )

    try:
        metadata = s3_service.verify_object(
            key=upload.key,
        )

    except S3ObjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Uploaded object could not be verified.",
        )

    except S3OperationError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected S3 error.",
        )

    upload.status = UploadStatus.COMPLETED
    upload.uploaded_at = metadata["LastModified"]
    upload.etag = metadata.get("ETag")

    return CompleteUploadResponse(
        status=UploadStatus.COMPLETED,
    )


@router.get(
    "/{upload_id}/download-url",
    response_model=DownloadUrlResponse,
)
def get_download_url(
    upload_id: str,
    s3_service: S3Service = Depends(get_s3_service),
) -> DownloadUrlResponse:
    upload = UPLOADS.get(upload_id)

    if upload is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found.",
        )

    if upload.status != UploadStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Upload is not completed.",
        )

    try:
        download_url = s3_service.create_download_url(
            key=upload.key,
        )

    except S3OperationError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate download URL.",
        )

    return DownloadUrlResponse(
        downloadUrl=download_url,
    )


@router.delete(
    "/{upload_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_upload(
    upload_id: str,
    s3_service: S3Service = Depends(get_s3_service),
) -> Response:
    upload = UPLOADS.get(upload_id)

    if upload is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found.",
        )

    try:
        s3_service.delete_object(
            key=upload.key,
        )

    except S3OperationError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete object from S3.",
        )

    del UPLOADS[upload_id]

    return Response(
        status_code=status.HTTP_204_NO_CONTENT,
    )


@router.get(
    "",
    response_model=list[UploadRecordResponse],
)
def list_uploads() -> list[UploadRecordResponse]:
    return [
        UploadRecordResponse.model_validate(upload)
        for upload in UPLOADS.values()
    ]