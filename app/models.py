from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class UploadStatus(StrEnum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"


@dataclass(slots=True)
class UploadRecord:
    id: str
    key: str
    filename: str
    content_type: str
    size: int

    status: UploadStatus = UploadStatus.PENDING

    created_at: datetime = field(
        default_factory=lambda: datetime.now(UTC)
    )
    uploaded_at: datetime | None = None

    etag: str | None = None