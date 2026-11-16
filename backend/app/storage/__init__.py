"""Object storage factory (plan §1, §8).

`get_storage()` resolves the env-configured driver — `minio` (S3-compatible,
endpoint from S3_ENDPOINT) or `s3` (real S3, no custom endpoint). The rest of
the backend codes against the `Storage` protocol only.
"""

from app.core.config import get_settings
from app.storage.base import Storage, StorageError
from app.storage.s3 import S3Storage

SUPPORTED_DRIVERS = frozenset({"minio", "s3"})


def get_storage() -> Storage:
    settings = get_settings()
    driver = settings.storage_driver.strip().lower()
    if driver not in SUPPORTED_DRIVERS:
        raise StorageError(
            f"unknown STORAGE_DRIVER {settings.storage_driver!r} "
            f"(expected one of {sorted(SUPPORTED_DRIVERS)})"
        )
    return S3Storage(
        endpoint_url=settings.s3_endpoint if driver == "minio" else None,
        region_name=settings.s3_region or None,
        access_key_id=settings.s3_access_key_id,
        secret_access_key=settings.s3_secret_access_key,
        bucket=settings.s3_bucket,
    )
