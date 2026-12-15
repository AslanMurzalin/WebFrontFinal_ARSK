from functools import lru_cache
import json

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from webfront.config import settings


@lru_cache(maxsize=1)
def get_s3_client():
    """Return a cached boto3 S3 client configured for MinIO / R2 / AWS S3."""
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def ensure_bucket_ready() -> None:
    """Create the S3/MinIO bucket and configure browser CORS if storage_provider == 's3'."""
    if settings.storage_provider != "s3":
        return
    client = get_s3_client()
    try:
        client.head_bucket(Bucket=settings.s3_bucket)
    except ClientError:
        client.create_bucket(Bucket=settings.s3_bucket)

    origins = settings.parsed_cors_origins()
    if not origins and settings.app_env == "dev":
        origins = ["http://localhost:3000"]
    if not origins:
        return

    cors_config = {
        "CORSRules": [
            {
                "AllowedHeaders": ["*"],
                "AllowedMethods": ["GET", "PUT", "HEAD"],
                "AllowedOrigins": origins,
                "ExposeHeaders": ["ETag"],
                "MaxAgeSeconds": 3600,
            }
        ]
    }
    client.put_bucket_cors(Bucket=settings.s3_bucket, CORSConfiguration=cors_config)


def create_presigned_put(
    object_key: str,
    content_type: str,
    content_length: int | None = None,
    expires_in: int = 300,
) -> str:
    """Generate a presigned PUT URL (or mock URL in mock mode)."""
    if settings.storage_provider != "s3":
        return f"{settings.s3_endpoint_url}/{settings.s3_bucket}/{object_key}?mock_presign=1"
    params: dict[str, str | int] = {
        "Bucket": settings.s3_bucket,
        "Key": object_key,
        "ContentType": content_type,
    }
    if content_length is not None:
        params["ContentLength"] = content_length
    return get_s3_client().generate_presigned_url(
        "put_object",
        Params=params,
        ExpiresIn=expires_in,
    )


def create_presigned_get(object_key: str, expires_in: int = 3600) -> str:
    """Generate a presigned GET URL (or mock URL in mock mode)."""
    if settings.storage_provider != "s3":
        return f"{settings.s3_endpoint_url}/{settings.s3_bucket}/{object_key}"
    return get_s3_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": object_key},
        ExpiresIn=expires_in,
    )
