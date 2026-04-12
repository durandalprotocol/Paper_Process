from __future__ import annotations

import mimetypes
from pathlib import Path
from time import sleep
from typing import Any

import httpx

try:
    from google import genai
    from google.genai import types
except (
    ModuleNotFoundError,
    ImportError,
):  # pragma: no cover - optional runtime dependency
    genai = None
    types = None

from paper_claim_graph.providers.openai_compatible import (
    ProviderCallError,
    extract_json_payload,
    sanitize_provider_detail,
)


def _usage_summary(response_payload: Any) -> dict[str, Any]:
    usage = getattr(response_payload, "usage_metadata", None)
    if usage is None:
        return {}
    return {
        "prompt_tokens": getattr(usage, "prompt_token_count", None),
        "completion_tokens": getattr(usage, "candidates_token_count", None),
        "total_tokens": getattr(usage, "total_token_count", None),
    }


def _claim_response_schema(
    expected_json_keys: tuple[str, ...],
) -> dict[str, Any] | None:
    if expected_json_keys != ("claims",):
        return None
    return {
        "type": "object",
        "properties": {
            "claims": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "claim_text": {"type": "string"},
                        "exact_quote": {"type": "string"},
                        "claim_type": {"type": "string"},
                        "direction": {"type": "string"},
                        "drugs": {"type": "array", "items": {"type": "string"}},
                        "stats": {"type": "array", "items": {"type": "string"}},
                        "strength": {"type": "string"},
                        "sig_flag": {"type": "string"},
                        "score": {"type": "number"},
                    },
                    "required": ["claim_text"],
                },
            }
        },
        "required": ["claims"],
    }


def call_chat_json(
    group_payload: dict[str, Any],
    *,
    system_prompt: str,
    user_content: str | list[Any],
    expected_json_keys: tuple[str, ...] = (),
    json_mode: bool = False,
    temperature: float = 0.1,
    max_tokens: int = 900,
    timeout: int = 90,
    retry_attempts: int = 3,
) -> tuple[Any, dict[str, Any]]:
    if genai is None or types is None:
        raise ProviderCallError(
            "google-genai package is not installed; gemini-native live calls are unavailable."
        )
    runtime = group_payload.get("runtime", {})
    if not group_payload.get("live_ready"):
        raise ProviderCallError(
            "Provider group is not fully configured for live calls."
        )

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=temperature,
        max_output_tokens=max_tokens,
        response_mime_type="application/json" if json_mode else None,
        response_schema=_claim_response_schema(expected_json_keys)
        if json_mode
        else None,
        thinking_config=types.ThinkingConfig(thinking_budget=0),
    )
    last_exc: Exception | None = None
    attempt_count = max(1, int(retry_attempts))
    for attempt_index in range(attempt_count):
        with httpx.Client(http2=False, timeout=timeout) as httpx_client:
            client = genai.Client(
                api_key=str(runtime.get("api_key") or ""),
                http_options=types.HttpOptions(
                    base_url=str(runtime.get("base_url") or ""),
                    api_version="v1beta",
                    timeout=timeout * 1000,
                    httpx_client=httpx_client,
                ),
            )
            try:
                response_payload = client.models.generate_content(
                    model=str(runtime.get("model") or ""),
                    contents=user_content,
                    config=config,
                )
                parsed = getattr(response_payload, "parsed", None)
                if parsed is None:
                    raw_text = str(getattr(response_payload, "text", "") or "").strip()
                    if not raw_text:
                        raise ProviderCallError(
                            "Provider response did not contain text content."
                        )
                    parsed = extract_json_payload(
                        raw_text, expected_keys=expected_json_keys
                    )
                return parsed, {
                    "response_id": str(
                        getattr(response_payload, "response_id", "") or ""
                    ),
                    "usage": _usage_summary(response_payload),
                    "request_mode": "generate_content",
                    "request_path": "/models/*:generateContent",
                    "api_version": "v1beta",
                }
            except Exception as exc:  # pragma: no cover - network dependent
                last_exc = exc
                if attempt_index + 1 < attempt_count:
                    sleep(0.75 * (attempt_index + 1))
    raise ProviderCallError(
        sanitize_provider_detail(str(last_exc)) or "Gemini provider call failed."
    ) from last_exc


def build_image_parts(prompt: str, image_path: str | Path) -> list[Any]:
    image_file = Path(image_path)
    mime_type, _ = mimetypes.guess_type(image_file.name)
    return [
        types.Part.from_text(text=prompt),
        types.Part.from_bytes(
            data=image_file.read_bytes(), mime_type=mime_type or "image/jpeg"
        ),
    ]
