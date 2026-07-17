from __future__ import annotations

from typing import Any

import boto3
from botocore.client import BaseClient
from botocore.config import Config
from botocore.exceptions import ClientError


class S3ServiceError(Exception):
    """Base exception for S3 service."""


class S3ObjectNotFoundError(S3ServiceError):
    """Raised when an S3 object does not exist."""


class S3OperationError(S3ServiceError):
    """Raised for unexpected S3 operation failures."""


class S3Service:
    def __init__(
        self,
        *,
        bucket_name: str = "my-bucket",
        endpoint_url: str = "http://localhost:4566",
        region_name: str = "ap-south-1",
        access_key: str = "test",
        secret_key: str = "test",
    ) -> None:
        self.bucket_name = bucket_name

        self.client: BaseClient = boto3.client(
            service_name="s3",
            endpoint_url=endpoint_url,
            region_name=region_name,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=Config(signature_version="s3v4"),
        )

    def create_upload_url(
        self,
        *,
        key: str,
        content_type: str,
        expires_in: int = 300,
    ) -> str:
        """Generate a presigned PUT URL."""

        try:
            return self.client.generate_presigned_url(
                ClientMethod="put_object",
                Params={
                    "Bucket": self.bucket_name,
                    "Key": key,
                    "ContentType": content_type,
                },
                ExpiresIn=expires_in,
            )
        except ClientError as exc:
            raise S3OperationError(
                "Failed to generate upload URL."
            ) from exc

    def create_download_url(
        self,
        *,
        key: str,
        expires_in: int = 300,
    ) -> str:
        """Generate a presigned GET URL."""

        try:
            return self.client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self.bucket_name,
                    "Key": key,
                },
                ExpiresIn=expires_in,
            )
        except ClientError as exc:
            raise S3OperationError(
                "Failed to generate download URL."
            ) from exc

    def verify_object(
        self,
        *,
        key: str,
    ) -> dict[str, Any]:
        """Verify that an object exists using head_object()."""

        try:
            return self.client.head_object(
                Bucket=self.bucket_name,
                Key=key,
            )

        except ClientError as exc:
            error_code = exc.response["Error"]["Code"]

            if error_code in {"404", "NoSuchKey", "NotFound"}:
                raise S3ObjectNotFoundError(
                    f"Object '{key}' not found."
                ) from exc

            raise S3OperationError(
                "Failed to verify object."
            ) from exc

    def delete_object(
        self,
        *,
        key: str,
    ) -> None:
        """Delete an object."""

        try:
            self.client.delete_object(
                Bucket=self.bucket_name,
                Key=key,
            )
        except ClientError as exc:
            raise S3OperationError(
                "Failed to delete object."
            ) from exc

    def list_objects(self) -> list[dict[str, Any]]:
        """List objects in the bucket."""

        try:
            response = self.client.list_objects_v2(
                Bucket=self.bucket_name,
            )
            return response.get("Contents", [])

        except ClientError as exc:
            raise S3OperationError(
                "Failed to list objects."
            ) from exc