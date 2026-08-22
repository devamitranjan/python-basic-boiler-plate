from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    s3_bucket_name: str
    localstack_endpoint_url: str
    aws_region: str
    aws_access_key_id: str
    aws_secret_access_key: str
    presigned_url_expiration: int = 300

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()