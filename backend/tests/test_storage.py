"""Storage abstraction unit tests (plan §9 task 6)."""

import pytest

from app.core.config import Settings
from app.storage import get_storage
from app.storage.base import new_object_key
from app.storage.s3 import S3Storage


def test_new_object_key_uses_uuid_under_prefix() -> None:
    key = new_object_key("audio")
    assert key.startswith("audio/")
    assert len(key.split("/", 1)[1]) == 36  # uuid4 string form


def test_new_object_keys_are_unguessable() -> None:
    assert new_object_key("audio") != new_object_key("audio")
    assert new_object_key("media") != new_object_key("media")


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


def test_get_storage_minio_points_at_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.storage.get_settings",
        lambda: _settings(
            storage_driver="minio",
            s3_endpoint="http://localhost:9000",
            s3_bucket="physio-ai",
        ),
    )
    storage = get_storage()
    assert isinstance(storage, S3Storage)
    assert storage._bucket == "physio-ai"
    assert storage._endpoint_url == "http://localhost:9000"


def test_get_storage_s3_has_no_custom_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.storage.get_settings",
        lambda: _settings(
            storage_driver="s3",
            s3_endpoint="http://localhost:9000",  # ignored for real S3
            s3_bucket="physio-ai-prod",
        ),
    )
    storage = get_storage()
    assert isinstance(storage, S3Storage)
    assert storage._bucket == "physio-ai-prod"
    assert storage._endpoint_url is None


def test_get_storage_rejects_unknown_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.storage.get_settings", lambda: _settings(storage_driver="ftp"))
    from app.storage.base import StorageError

    with pytest.raises(StorageError):
        get_storage()
