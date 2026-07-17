from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import UploadStatus

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "text/plain",
}


class UploadRequest(BaseModel):
    filename: str = Field(
        ...,
        min_length=1,
        examples=["resume.pdf"],
    )
    contentType: str = Field(
        ...,
        examples=["application/pdf"],
    )
    size: int = Field(
        ...,
        gt=0,
        examples=[123456],
    )

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: str) -> str:
        value = value.strip()

        if "." not in value:
            raise ValueError("Filename must contain an extension.")

        return value

    @field_validator("contentType")
    @classmethod
    def validate_content_type(cls, value: str) -> str:
        if value not in ALLOWED_CONTENT_TYPES:
            raise ValueError(
                f"Unsupported content type: {value}"
            )

        return value


class UploadResponse(BaseModel):
    id: str
    key: str
    uploadUrl: str
    expiresIn: int


class CompleteUploadResponse(BaseModel):
    status: UploadStatus


class DownloadUrlResponse(BaseModel):
    downloadUrl: str


class UploadRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    key: str
    filename: str
    content_type: str
    size: int

    status: UploadStatus

    created_at: datetime
    uploaded_at: datetime | None = None
    etag: str | None = None