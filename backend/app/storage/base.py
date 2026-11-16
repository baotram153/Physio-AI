"""Storage abstraction (plan §1, §8).

The backend talks to object storage only through this interface — MinIO in
Docker Compose, real S3 in production, swapped via env alone. Keys are UUIDs
under the `audio/` / `media/` prefixes; original filenames never become keys
(plan §7).
"""

import uuid
from typing import Literal, Protocol

StoragePrefix = Literal["audio", "media"]


class StorageError(Exception):
    """Base class for storage failures."""


class ObjectNotFoundError(StorageError):
    """Raised when GET targets a key that does not exist."""


class Storage(Protocol):
    """The port every consumer (jobs, API) is coded against."""

    async def put_object(self, key: str, data: bytes, *, content_type: str) -> None: ...

    async def get_object(self, key: str) -> bytes: ...

    async def delete_object(self, key: str) -> None: ...


def new_object_key(prefix: StoragePrefix = "audio") -> str:
    """Unguessable object key: `<prefix>/<uuid4>` — never a filename."""
    return f"{prefix}/{uuid.uuid4()}"
