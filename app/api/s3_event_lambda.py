from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def _extract_s3_records(event: dict[str, Any]) -> list[dict[str, Any]]:
    s3_records: list[dict[str, Any]] = []

    for record in event.get("Records", []):
        body = record.get("body")

        if isinstance(body, str):
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                logger.warning("Skipping message with invalid JSON body: %s", body)
                continue
        else:
            payload = body or {}

        nested_records = payload.get("Records", [])
        if not nested_records:
            continue

        s3_records.extend(nested_records)

    return s3_records


def lambda_handler(event: dict[str, Any], context: Any | None = None) -> dict[str, str]:
    """Process SQS-triggered S3 events and log object metadata."""

    s3_records = _extract_s3_records(event)

    for record in s3_records:
        event_name = record.get("eventName", "unknown")
        s3_info = record.get("s3", {})
        bucket_name = s3_info.get("bucket", {}).get("name", "unknown")
        object_info = s3_info.get("object", {})
        object_key = object_info.get("key", "unknown")
        object_size = object_info.get("size")
        etag = object_info.get("eTag")

        logger.info(
            "S3 event received: event=%s bucket=%s key=%s size=%s etag=%s",
            event_name,
            bucket_name,
            object_key,
            object_size,
            etag,
        )

    return {"status": "processed"}
