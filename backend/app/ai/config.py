"""AI module configuration (plan §4).

Mock mode has a single source of truth: `is_mock_mode()` returns true when
`HY_LLM_API_KEY` is absent **or** `HY_LLM_FORCE_MOCK=true` (a dev/test escape
even when a key exists). Every AI path branches on this one function; the UI
"mock mode" badge reads the same flag from a server-provided boolean, never a
second config.
"""

import asyncio

from app.core.config import Settings, get_settings

# Mock-mode jobs resolve from fixtures after ~1.5s so the whole flow feels
# like a real gateway round-trip in demos (plan §4).
MOCK_DELAY_SECONDS = 1.5


def is_mock_mode(settings: Settings | None = None) -> bool:
    settings = settings or get_settings()
    return settings.hy_llm_api_key is None or settings.hy_llm_force_mock


async def mock_job_delay() -> None:
    """The deliberate mock-mode latency (skipped by tests via `mock=False`)."""
    await asyncio.sleep(MOCK_DELAY_SECONDS)
