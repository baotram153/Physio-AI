"""AI gateway client (plan §1, §4).

The `openai` Python SDK pointed at `HY_LLM_BASE_URL` with `HY_LLM_API_KEY`;
model names come from `HY_LLM_STT_MODEL` / `HY_LLM_CHAT_MODEL` so the gateway
contract is a config change, not code. Server-side only — the key never
reaches the browser or the Next.js server.

All failures are normalized to `AiGatewayError` (which the job wiring maps to
the machine error code `AI_GATEWAY_ERROR`); no gateway response text is ever
logged — message-free exceptions only (no PHI in logs, plan §3).
"""

import json
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from openai import AsyncOpenAI

from app.ai.prompts import load_prompt
from app.ai.schemas import SttResult
from app.core.config import get_settings

# A prompt-bound chat caller: payload dict → raw JSON dict.
PromptCaller = Callable[[dict[str, object]], Awaitable[dict[str, Any]]]


class AiGatewayError(Exception):
    """Any gateway transport/protocol failure. The message is a fixed
    machine-oriented string — never gateway or content data."""


class GatewayClient:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        stt_model: str,
        chat_model: str,
    ) -> None:
        if not stt_model or not chat_model:
            raise AiGatewayError("STT/chat model not configured")
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key)
        self._stt_model = stt_model
        self._chat_model = chat_model

    async def transcribe(
        self, audio: bytes, filename: str, content_type: str
    ) -> SttResult:
        """Audio bytes → transcript text (gateway audio endpoint)."""
        try:
            result = await self._client.audio.transcriptions.create(
                model=self._stt_model,
                file=(filename, audio, content_type),
            )
        except Exception as exc:
            raise AiGatewayError("transcription failed") from exc
        if not result.text:
            raise AiGatewayError("transcription returned no text")
        return SttResult(text=result.text, segments=[])

    async def complete_json(
        self, *, system_prompt: str, payload: Mapping[str, object]
    ) -> dict[str, Any]:
        """Chat completion with a JSON response format → parsed dict.

        The payload is serialized here so callers never log it (it carries
        PHI by design — it is the clinical context sent to the gateway).
        """
        try:
            completion = await self._client.chat.completions.create(
                model=self._chat_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(payload)},
                ],
                response_format={"type": "json_object"},
            )
            content = completion.choices[0].message.content or ""
            parsed = json.loads(content)
        except Exception as exc:
            raise AiGatewayError("chat completion failed") from exc
        if not isinstance(parsed, dict):
            raise AiGatewayError("chat completion returned non-object JSON")
        return parsed


def get_gateway_client() -> GatewayClient:
    """Build a client from the env-configured settings. Raises when no API
    key is configured — callers branch on `is_mock_mode()` first and only
    reach for the client in real mode."""
    settings = get_settings()
    if settings.hy_llm_api_key is None:
        raise AiGatewayError("no API key configured")
    return GatewayClient(
        base_url=settings.hy_llm_base_url,
        api_key=settings.hy_llm_api_key,
        stt_model=settings.hy_llm_stt_model,
        chat_model=settings.hy_llm_chat_model,
    )


def make_prompt_caller(
    client: GatewayClient, prompt_name: str
) -> PromptCaller:
    """Bind a gateway chat caller to one versioned prompt — the real-mode
    callable the Procrastinate tasks pass to the AI jobs."""
    prompt = load_prompt(prompt_name)

    async def call(payload: dict[str, object]) -> dict[str, Any]:
        return await client.complete_json(system_prompt=prompt, payload=payload)

    return call
