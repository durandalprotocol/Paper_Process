from __future__ import annotations

import ast
import json
import mimetypes
import re
import urllib.parse
from base64 import b64encode
from pathlib import Path
from time import sleep
from typing import Any

import httpx

try:
    from openai import OpenAI
except ModuleNotFoundError:  # pragma: no cover - optional runtime dependency
    OpenAI = None

from paper_claim_graph.config import describe_provider_sdk


SECRET_RE = re.compile(r"sk-[A-Za-z0-9\-_]+")
URL_RE = re.compile(r"https?://[^\s'\"]+")
CODE_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)
THINK_TAG_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)


class ProviderCallError(RuntimeError):
    """Raised when a live provider call fails or returns unusable data."""


def _sanitize_detail(value: str) -> str:
    value = SECRET_RE.sub("***REDACTED***", value)
    value = URL_RE.sub("<redacted-url>", value)
    return " ".join(value.split())[:220]


def sanitize_provider_detail(value: str) -> str:
    return _sanitize_detail(value)


def _sdk_base_url(base_url: str) -> str:
    parsed = urllib.parse.urlparse(base_url.strip())
    normalized_path = parsed.path.rstrip("/")
    if normalized_path.endswith("/chat/completions"):
        final_path = normalized_path[: -len("/chat/completions")] or "/v1"
    elif normalized_path.endswith("/responses"):
        final_path = normalized_path[: -len("/responses")] or "/v1"
    elif normalized_path.endswith("/v1") or normalized_path.endswith("/api/v1"):
        final_path = normalized_path
    elif parsed.netloc.endswith("openrouter.ai") and not normalized_path:
        final_path = "/api/v1"
    else:
        final_path = (normalized_path or "") + "/v1"
    return urllib.parse.urlunparse(
        parsed._replace(path=final_path, params="", query="", fragment="")
    )


def _is_reasoning_model(model_name: str) -> bool:
    normalized = model_name.strip().lower()
    if not normalized:
        return False
    return (
        "reasoner" in normalized
        or "reasoning" in normalized
        or normalized.startswith(("o1", "o3", "r1"))
        or "deepseek-r1" in normalized
    )


def _coerce_text_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        fragments: list[str] = []
        for item in content:
            if isinstance(item, str):
                fragments.append(item)
            elif isinstance(item, dict):
                text = (
                    item.get("text") or item.get("content") or item.get("output_text")
                )
                if isinstance(text, str):
                    fragments.append(text)
            else:
                text = getattr(item, "text", None) or getattr(item, "content", None)
                if isinstance(text, str):
                    fragments.append(text)
        return "\n".join(fragment for fragment in fragments if fragment)
    if isinstance(content, dict):
        return _coerce_text_content(content.get("text") or content.get("content"))
    return ""


def _extract_message_text(response_payload: Any) -> str:
    choices = getattr(response_payload, "choices", None)
    if isinstance(choices, list) and choices:
        message = getattr(choices[0], "message", None)
        if message is not None:
            content = _coerce_text_content(getattr(message, "content", None))
            if content:
                return content
            reasoning_content = _coerce_text_content(
                getattr(message, "reasoning_content", None)
            )
            if reasoning_content:
                return reasoning_content
    raise ProviderCallError("Provider response did not contain text content.")


def _extract_responses_text(response_payload: Any) -> str:
    if isinstance(response_payload, dict):
        output_text = str(response_payload.get("output_text") or "").strip()
        if output_text:
            return output_text

        output_items = response_payload.get("output", None)
        if isinstance(output_items, list):
            fragments: list[str] = []
            for item in output_items:
                if not isinstance(item, dict):
                    continue
                content_items = item.get("content", None) or []
                for content_item in content_items:
                    if not isinstance(content_item, dict):
                        continue
                    item_type = str(content_item.get("type") or "")
                    if item_type == "output_text":
                        text = str(content_item.get("text") or "").strip()
                        if text:
                            fragments.append(text)
            if fragments:
                return "".join(fragments)

    output_text = str(getattr(response_payload, "output_text", "") or "").strip()
    if output_text:
        return output_text

    output_items = getattr(response_payload, "output", None)
    if isinstance(output_items, list):
        fragments: list[str] = []
        for item in output_items:
            content_items = getattr(item, "content", None) or []
            for content_item in content_items:
                item_type = getattr(content_item, "type", "")
                if item_type == "output_text":
                    text = str(getattr(content_item, "text", "") or "").strip()
                    if text:
                        fragments.append(text)
        if fragments:
            return "".join(fragments)

    raise ProviderCallError("Provider response did not contain text content.")


def _strip_reasoning_wrappers(raw_text: str) -> str:
    text = THINK_TAG_RE.sub(" ", raw_text or "")
    text = text.replace("\ufeff", "").strip()
    if text.lower().startswith("json\n"):
        text = text[5:].strip()
    return text


def _balanced_json_candidates(text: str) -> list[str]:
    pairs = {"{": "}", "[": "]"}
    candidates: list[str] = []
    for start, char in enumerate(text):
        closing = pairs.get(char)
        if not closing:
            continue
        expected = [closing]
        in_string = False
        escape = False
        for index in range(start + 1, len(text)):
            current = text[index]
            if escape:
                escape = False
                continue
            if current == "\\" and in_string:
                escape = True
                continue
            if current == '"':
                in_string = not in_string
                continue
            if in_string:
                continue
            if current in pairs:
                expected.append(pairs[current])
                continue
            if current in "]}":
                if not expected or current != expected[-1]:
                    break
                expected.pop()
                if not expected:
                    candidates.append(text[start : index + 1].strip())
                    break
    return candidates


def _candidate_sort_key(
    candidate: str, expected_keys: tuple[str, ...]
) -> tuple[int, int, int]:
    stripped = candidate.strip()
    key_hits = sum(
        1 for key in expected_keys if f'"{key}"' in stripped or f"'{key}'" in stripped
    )
    object_bonus = 1 if stripped.startswith("{") else 0
    return (-key_hits, -object_bonus, len(stripped))


def _ordered_json_candidates(
    raw_text: str, expected_keys: tuple[str, ...]
) -> list[str]:
    text = _strip_reasoning_wrappers(raw_text)
    decoder = json.JSONDecoder()
    candidates: list[str] = []
    seen: set[str] = set()

    def _push(candidate: str) -> None:
        stripped = candidate.strip()
        if not stripped or stripped in seen:
            return
        seen.add(stripped)
        candidates.append(stripped)

    for match in CODE_FENCE_RE.finditer(text):
        _push(match.group(1))
    _push(text)
    for candidate in _balanced_json_candidates(text):
        _push(candidate)
    for index, char in enumerate(text):
        if char not in "[{":
            continue
        try:
            _payload, end = decoder.raw_decode(text[index:])
            _push(text[index : index + end])
        except json.JSONDecodeError:
            continue
    return sorted(
        candidates, key=lambda value: _candidate_sort_key(value, expected_keys)
    )


def _parse_json_candidate(candidate: str) -> Any:
    stripped = candidate.strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    decoder = json.JSONDecoder()
    try:
        payload, _ = decoder.raw_decode(stripped)
        return payload
    except json.JSONDecodeError:
        pass

    try:
        payload = ast.literal_eval(stripped)
    except (SyntaxError, ValueError):
        raise ProviderCallError("Provider did not return valid JSON.") from None
    if isinstance(payload, (dict, list)):
        return payload
    raise ProviderCallError("Provider did not return valid JSON.")


def extract_json_payload(raw_text: str, expected_keys: tuple[str, ...] = ()) -> Any:
    for candidate in _ordered_json_candidates(raw_text, expected_keys):
        try:
            payload = _parse_json_candidate(candidate)
        except ProviderCallError:
            continue
        if expected_keys:
            if isinstance(payload, dict):
                if not any(key in payload for key in expected_keys):
                    continue
            elif isinstance(payload, list) and len(expected_keys) == 1:
                payload = {expected_keys[0]: payload}
            else:
                continue
        return payload
    raise ProviderCallError("Provider did not return valid JSON.")


def _usage_summary(response_payload: Any) -> dict[str, Any]:
    if isinstance(response_payload, dict):
        usage = response_payload.get("usage", None)
        if not isinstance(usage, dict):
            return {}
        prompt_tokens = usage.get("prompt_tokens") or usage.get("input_tokens")
        completion_tokens = usage.get("completion_tokens") or usage.get("output_tokens")
        total_tokens = usage.get("total_tokens")
        if total_tokens is None:
            total_tokens = (prompt_tokens or 0) + (completion_tokens or 0)
        return {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        }

    usage = getattr(response_payload, "usage", None)
    if usage is None:
        return {}
    return {
        "prompt_tokens": getattr(usage, "prompt_tokens", None)
        or getattr(usage, "input_tokens", None),
        "completion_tokens": getattr(usage, "completion_tokens", None)
        or getattr(usage, "output_tokens", None),
        "total_tokens": getattr(usage, "total_tokens", None)
        or (
            (getattr(usage, "input_tokens", None) or 0)
            + (getattr(usage, "output_tokens", None) or 0)
        ),
    }


def _thinking_disabled_payload(
    group_payload: dict[str, Any], *, json_mode: bool, request_mode: str
) -> dict[str, Any]:
    if not json_mode:
        return {}
    if request_mode != "responses":
        return {}
    group_name = str(group_payload.get("name") or "").upper()
    if group_name != "L1":
        return {}
    return {
        "thinking": {
            "budget_tokens": 0,
        }
    }


def _responses_user_content(
    user_content: str | list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if isinstance(user_content, str):
        return [{"type": "input_text", "text": user_content}]

    content_items: list[dict[str, Any]] = []
    for item in user_content:
        item_type = str(item.get("type") or "")
        if item_type == "text":
            content_items.append(
                {"type": "input_text", "text": str(item.get("text") or "")}
            )
            continue
        if item_type == "image_url":
            image_url = item.get("image_url") or {}
            content_items.append(
                {
                    "type": "input_image",
                    "image_url": str(image_url.get("url") or ""),
                }
            )
    return content_items


def _responses_input_from_messages(
    system_prompt: str,
    user_content: str | list[dict[str, Any]],
) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    if system_prompt.strip():
        messages.append(
            {
                "role": "developer",
                "content": [{"type": "input_text", "text": system_prompt}],
            }
        )
    messages.append(
        {
            "role": "user",
            "content": _responses_user_content(user_content),
        }
    )
    return messages


def _responses_endpoint(base_url: str) -> str:
    return f"{_sdk_base_url(base_url).rstrip('/')}/responses"


def _iter_sse_data_lines(response: httpx.Response):
    event_data_lines: list[str] = []
    raw_body_lines: list[str] = []
    saw_sse_data = False
    for raw_line in response.iter_lines():
        line = (
            raw_line
            if isinstance(raw_line, str)
            else raw_line.decode("utf-8", "replace")
        )
        if line == "":
            if event_data_lines:
                yield "\n".join(event_data_lines)
                event_data_lines = []
            continue
        if line.startswith((":", "event:", "id:", "retry:")):
            continue
        if line.startswith("data:"):
            saw_sse_data = True
            event_data_lines.append(line[5:].lstrip())
            continue
        raw_body_lines.append(line)
    if event_data_lines:
        yield "\n".join(event_data_lines)
    if raw_body_lines and not saw_sse_data:
        yield "".join(raw_body_lines)


def _call_responses_json(
    *,
    api_key: str,
    base_url: str,
    model_name: str,
    system_prompt: str,
    user_content: str | list[dict[str, Any]],
    expected_json_keys: tuple[str, ...],
    json_mode: bool,
    temperature: float,
    max_tokens: int,
    timeout: int,
    extra_payload: dict[str, Any] | None = None,
) -> tuple[Any, dict[str, Any]]:
    payload: dict[str, Any] = {
        "model": model_name,
        "input": _responses_input_from_messages(system_prompt, user_content),
        "temperature": temperature,
        "max_output_tokens": max_tokens,
        "stream": True,
    }
    if extra_payload:
        payload.update(extra_payload)
    if json_mode:
        payload["text"] = {"format": {"type": "json_object"}}

    stream_text_chunks: list[str] = []
    stream_error: str = ""
    response_payload: dict[str, Any] | None = None
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }
    try:
        with httpx.Client(timeout=httpx.Timeout(float(timeout)), http2=False) as client:
            with client.stream(
                "POST",
                _responses_endpoint(base_url),
                headers=headers,
                json=payload,
            ) as response:
                if response.status_code >= 400:
                    body = response.read().decode("utf-8", errors="replace")
                    raise ProviderCallError(f"HTTP {response.status_code}: {body}")
                for data in _iter_sse_data_lines(response):
                    if not data or data == "[DONE]":
                        continue
                    try:
                        event = json.loads(data)
                    except json.JSONDecodeError:
                        response_payload = response_payload or {}
                        response_payload.setdefault("output_text", data)
                        continue
                    event_type = str(event.get("type") or "")
                    if event_type == "response.output_text.delta":
                        delta = str(event.get("delta") or "")
                        if delta:
                            stream_text_chunks.append(delta)
                    elif event_type == "response.output_text.done":
                        text = str(event.get("text") or "")
                        if text:
                            stream_text_chunks.append(text)
                    elif event_type == "response.completed":
                        response_payload = event.get("response") or {}
                    elif event_type in {"response.failed", "response.error", "error"}:
                        error_payload = event.get("error") or {}
                        stream_error = str(
                            event.get("message") or error_payload.get("message") or data
                        )
        if response_payload:
            try:
                raw_text = _extract_responses_text(response_payload)
                parsed = extract_json_payload(raw_text, expected_json_keys)
                return parsed, {
                    "response_id": str(response_payload.get("id") or ""),
                    "usage": _usage_summary(response_payload),
                    "request_mode": "responses",
                    "request_path": "/responses",
                    "stream_source": "response.completed",
                }
            except ProviderCallError:
                fallback_text = "".join(stream_text_chunks).strip()
                if fallback_text:
                    parsed = extract_json_payload(fallback_text, expected_json_keys)
                    return parsed, {
                        "response_id": str(response_payload.get("id") or ""),
                        "usage": _usage_summary(response_payload),
                        "request_mode": "responses",
                        "request_path": "/responses",
                        "stream_source": "response.output_text.delta",
                        "stream_fallback": True,
                    }
        fallback_text = "".join(stream_text_chunks).strip()
        if fallback_text:
            parsed = extract_json_payload(fallback_text, expected_json_keys)
            return parsed, {
                "response_id": "",
                "usage": {},
                "request_mode": "responses",
                "request_path": "/responses",
                "stream_fallback": True,
            }
        if stream_error:
            raise ProviderCallError(stream_error)
        raise ProviderCallError(
            "Provider response stream did not contain response.completed output_text."
        )
    except Exception as exc:
        raise ProviderCallError(
            sanitize_provider_detail(str(exc))
            or "OpenAI-compatible responses provider call failed."
        ) from exc


def call_chat_json(
    group_payload: dict[str, Any],
    *,
    system_prompt: str,
    user_content: str | list[dict[str, Any]],
    expected_json_keys: tuple[str, ...] = (),
    json_mode: bool = False,
    temperature: float = 0.1,
    max_tokens: int = 900,
    timeout: int = 90,
    retry_attempts: int = 3,
) -> tuple[Any, dict[str, Any]]:
    if OpenAI is None:
        raise ProviderCallError(
            "openai package is not installed; openai-compatible live calls are unavailable."
        )
    runtime = group_payload.get("runtime", {})
    if not group_payload.get("live_ready"):
        raise ProviderCallError(
            "Provider group is not fully configured for live calls."
        )

    model_name = str(runtime.get("model") or "")
    effective_timeout = (
        max(timeout, 150) if json_mode and _is_reasoning_model(model_name) else timeout
    )
    effective_max_tokens = (
        max(max_tokens, 4096)
        if json_mode and _is_reasoning_model(model_name)
        else max_tokens
    )
    sdk = describe_provider_sdk(group_payload)
    request_mode = str(sdk.get("request_mode") or "chat.completions")
    extra_payload = _thinking_disabled_payload(
        group_payload, json_mode=json_mode, request_mode=request_mode
    )
    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "temperature": temperature,
        "max_tokens": effective_max_tokens,
    }
    last_exc: Exception | None = None
    attempt_count = max(1, int(retry_attempts))
    for attempt_index in range(attempt_count):
        try:
            if request_mode == "responses":
                return _call_responses_json(
                    api_key=str(runtime.get("api_key") or ""),
                    base_url=str(runtime.get("base_url") or ""),
                    model_name=model_name,
                    system_prompt=system_prompt,
                    user_content=user_content,
                    expected_json_keys=expected_json_keys,
                    json_mode=json_mode,
                    temperature=temperature,
                    max_tokens=effective_max_tokens,
                    timeout=effective_timeout,
                    extra_payload=extra_payload,
                )

            client = OpenAI(
                api_key=str(runtime.get("api_key") or ""),
                base_url=_sdk_base_url(str(runtime.get("base_url") or "")),
                timeout=effective_timeout,
                max_retries=0,
                http_client=httpx.Client(
                    http2=False,
                    timeout=httpx.Timeout(float(effective_timeout)),
                ),
            )
            attempt_payload = dict(payload)
            if json_mode and attempt_index == 0:
                attempt_payload["response_format"] = {"type": "json_object"}
            if extra_payload:
                attempt_payload["extra_body"] = extra_payload
            response_payload = client.chat.completions.create(**attempt_payload)
            text = _extract_message_text(response_payload)
            parsed = extract_json_payload(text, expected_json_keys)
            return parsed, {
                "response_id": str(getattr(response_payload, "id", "") or ""),
                "usage": _usage_summary(response_payload),
                "request_mode": "chat.completions",
                "request_path": "/chat/completions",
                "thinking_disabled": bool(extra_payload),
                "json_contract_mode": (
                    "response_format"
                    if json_mode and attempt_index == 0
                    else "prompt_only"
                ),
            }
        except Exception as exc:  # pragma: no cover - network dependent
            last_exc = exc
            if attempt_index + 1 < attempt_count:
                sleep(0.75 * (attempt_index + 1))
    raise ProviderCallError(
        sanitize_provider_detail(str(last_exc))
        or "OpenAI-compatible provider call failed."
    ) from last_exc


def build_image_parts(prompt: str, image_path: str | Path) -> list[dict[str, Any]]:
    image_file = Path(image_path)
    mime_type, _ = mimetypes.guess_type(image_file.name)
    encoded = b64encode(image_file.read_bytes()).decode("ascii")
    return [
        {"type": "text", "text": prompt},
        {
            "type": "image_url",
            "image_url": {"url": f"data:{mime_type or 'image/jpeg'};base64,{encoded}"},
        },
    ]
