"""Consistency guards between the backend seed and the frontend constants.

The consent policy version is deliberately duplicated (seed data vs. the
onboarding UI's policy step). Until the API exposes the current policy
version (hardening task), this test pins the two copies together so drift
fails CI instead of seeding a consent the UI no longer serves.
"""

from pathlib import Path

from scripts import seed_data

from app.core.config import get_settings  # noqa: F401  (env loading sanity)

_FRONTEND_PAGE = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "src"
    / "app"
    / "app"
    / "onboarding"
    / "page.tsx"
)


def test_seed_policy_version_matches_onboarding_ui() -> None:
    source = _FRONTEND_PAGE.read_text(encoding="utf-8")
    needle = 'const POLICY_VERSION = "'
    start = source.index(needle) + len(needle)
    end = source.index('"', start)
    frontend_version = source[start:end]
    assert frontend_version == seed_data.DEMO_POLICY_VERSION, (
        "The onboarding UI POLICY_VERSION and the seed's DEMO_POLICY_VERSION "
        "have drifted apart — update them together."
    )
