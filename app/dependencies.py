from functools import lru_cache

from app.config import get_settings
from app.services.s3_service import S3Service


@lru_cache
def get_s3_service() -> S3Service:
    settings = get_settings()

    return S3Service(
        bucket_name=settings.s3_bucket_name,
        endpoint_url=settings.localstack_endpoint_url,
        region_name=settings.aws_region,
        access_key=settings.aws_access_key_id,
        secret_key=settings.aws_secret_access_key,
    )