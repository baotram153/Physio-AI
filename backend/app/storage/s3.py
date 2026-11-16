"""S3/MinIO storage implementation (aioboto3, plan §1, §8).

One client context per operation: keeps the object free of connection-pool
lifecycle (and event-loop binding) — Phase 1 job volumes are small; sharing a
long-lived client is the documented growth path.
"""

import logging
from typing import Any

import aioboto3
from botocore.exceptions import ClientError

from app.storage.base import ObjectNotFoundError, StorageError

logger = logging.getLogger(__name__)


class S3Storage:
    """S3-compatible storage. `endpoint_url` set = MinIO / self-hosted;
    None = real S3. Behavior mirrors S3 semantics, including idempotent
    DELETE of a missing key (the audio purge relies on that)."""

    def __init__(
        self,
        *,
        endpoint_url: str | None,
        region_name: str | None,
        access_key_id: str,
        secret_access_key: str,
        bucket: str,
    ) -> None:
        self._endpoint_url = endpoint_url
        self._region_name = region_name
        self._access_key_id = access_key_id
        self._secret_access_key = secret_access_key
        self._bucket = bucket
        self._session = aioboto3.Session()

    def _client(self) -> Any:
        return self._session.client(
            "s3",
            endpoint_url=self._endpoint_url,
            region_name=self._region_name,
            aws_access_key_id=self._access_key_id,
            aws_secret_access_key=self._secret_access_key,
        )

    async def put_object(self, key: str, data: bytes, *, content_type: str) -> None:
        async with self._client() as client:
            await client.put_object(
                Bucket=self._bucket, Key=key, Body=data, ContentType=content_type
            )
        # No PHI in logs — key prefixes only, never object content.
        logger.info("storage put: key_prefix=%s bytes=%d", key.split("/", 1)[0], len(data))

    async def get_object(self, key: str) -> bytes:
        async with self._client() as client:
            try:
                response = await client.get_object(Bucket=self._bucket, Key=key)
                body = response["Body"]
                data: bytes = await body.read()
                return data
            except ClientError as exc:
                code = exc.response.get("Error", {}).get("Code", "")
                if code in ("NoSuchKey", "404"):
                    raise ObjectNotFoundError(key) from exc
                raise StorageError(f"S3 get_object failed (code={code})") from exc

    async def delete_object(self, key: str) -> None:
        async with self._client() as client:
            # S3 DELETE is idempotent: deleting a missing key succeeds.
            await client.delete_object(Bucket=self._bucket, Key=key)
        logger.info("storage delete: key_prefix=%s", key.split("/", 1)[0])
