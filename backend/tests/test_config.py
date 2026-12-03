import pytest
from pydantic import ValidationError

from app.core.config import DEV_SESSION_SECRET, Settings


def test_dev_allows_default_session_secret() -> None:
    settings = Settings(
        _env_file=None,
        environment="dev",
        session_secret=DEV_SESSION_SECRET,
    )
    assert settings.session_secret == DEV_SESSION_SECRET


def test_production_rejects_default_session_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="production",
            session_secret=DEV_SESSION_SECRET,
        )


def test_production_rejects_blank_session_secret() -> None:
    for blank in ("", "   "):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, environment="production", session_secret=blank)


def test_production_accepts_real_secret() -> None:
    settings = Settings(
        _env_file=None,
        environment="production",
        session_secret="a-real-production-secret",
    )
    assert settings.is_production


def test_environment_is_normalized() -> None:
    settings = Settings(
        _env_file=None,
        environment=" Production ",
        session_secret="a-real-production-secret",
    )
    assert settings.environment == "production"
    assert settings.is_production


def test_blank_api_key_means_mock_mode() -> None:
    """`.env.example` ships `HY_LLM_API_KEY=`; an empty or whitespace value
    must be treated as absent so every AI path degrades to mock mode."""
    from app.ai.config import is_mock_mode

    for blank in ("", "   "):
        settings = Settings(_env_file=None, hy_llm_api_key=blank)
        assert settings.hy_llm_api_key is None
        assert is_mock_mode(settings)

    real = Settings(_env_file=None, hy_llm_api_key="a-key")
    assert real.hy_llm_api_key == "a-key"
    assert not is_mock_mode(real)


def test_cased_production_environment_still_rejects_insecure_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="Production",
            session_secret=DEV_SESSION_SECRET,
        )
    with pytest.raises(ValidationError):
        Settings(_env_file=None, environment="PRODUCTION", session_secret="")
