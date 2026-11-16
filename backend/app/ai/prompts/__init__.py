"""Versioned prompts (plan §4): reviewed like code, never edited in place.

Files are named `<name>.v<version>.md`; `load_prompt(name, version)` reads and
caches them. Bumping a prompt means adding a new version file and updating
the caller — the old version stays in history.
"""

from functools import cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent

PROMPT_NAMES = ("soap_extraction", "plan_draft", "plan_revision")
CURRENT_VERSIONS = {
    "soap_extraction": 1,
    "plan_draft": 1,
    "plan_revision": 1,
}


@cache
def load_prompt(name: str, version: int | None = None) -> str:
    """Load one prompt version (default: the current version of `name`)."""
    if version is None:
        if name not in CURRENT_VERSIONS:
            raise KeyError(f"unknown prompt {name!r} (expected one of {PROMPT_NAMES})")
        version = CURRENT_VERSIONS[name]
    path = PROMPTS_DIR / f"{name}.v{version}.md"
    return path.read_text(encoding="utf-8")
