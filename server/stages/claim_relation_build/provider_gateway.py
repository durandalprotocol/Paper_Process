from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any
from urllib import error, request


class ProviderCallError(RuntimeError):
    pass


def _sanitize_provider_detail(value: str) -> str:
    return value


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _load_repo_credentials_payload() -> dict[str, object]:
    credentials_path = _repo_root() / "credentials" / "credentials.json"
    if not credentials_path.exists():
        return {}
    payload = json.loads(credentials_path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}


def _read_case_insensitive_group(
    payload: dict[str, object], group_name: str
) -> dict[str, str]:
    lowered = group_name.lower()
    for key, value in payload.items():
        if str(key).lower() == lowered and isinstance(value, dict):
            return {
                str(inner_key).lower(): str(inner_value).strip()
                for inner_key, inner_value in value.items()
                if inner_value is not None
            }
    return {}


def _default_request_mode(group_payload: dict[str, Any]) -> str:
    explicit = str(group_payload.get("request_mode") or "").strip().lower()
    if explicit:
        return explicit
    return "chat.completions"


def _request_path_for_mode(mode: str) -> str:
    normalized = mode.strip().lower()
    if normalized == "responses":
        return "/responses"
    return "/chat/completions"


def _gemini_generate_path(model: str) -> str:
    return f"/v1beta/models/{model}:generateContent"


def _infer_sdk_family(group_payload: dict[str, Any]) -> str:
    explicit = str(group_payload.get("sdk_family") or "").strip().lower()
    if explicit:
        return explicit
    provider = str(group_payload.get("provider") or "").strip().lower()
    model = str(group_payload.get("model") or "").strip().lower()
    base_url = str(group_payload.get("base_url") or "").strip().lower()
    if (
        provider in {"foxcode", "gemini"}
        or model.startswith("gemini")
        or "/gemini" in base_url
    ):
        return "gemini-native"
    return "openai-compatible"


def _join_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}{path}"


def _live_l2_route(group_payload: dict[str, Any]) -> dict[str, Any]:
    sdk_family = _infer_sdk_family(group_payload)
    request_mode = (
        "generateContent"
        if sdk_family == "gemini-native"
        else _default_request_mode(group_payload)
    )
    return {
        "provider_tier": "L2",
        "provider": group_payload.get("provider") or "openai-compatible",
        "model": group_payload.get("model") or "",
        "model_role": "L2",
        "configured": True,
        "available": True,
        "status": "ready",
        "mode": "live-l2-json",
        "sdk_family": sdk_family,
        "request_mode": request_mode,
        "request_path": _gemini_generate_path(str(group_payload.get("model") or ""))
        if sdk_family == "gemini-native"
        else _request_path_for_mode(request_mode),
        "config_source": group_payload.get("config_source", "server_env"),
        "reason": "",
    }


def _unavailable_l2_route(group_payload: dict[str, Any]) -> dict[str, Any]:
    configured = bool(group_payload.get("configured"))
    reason = (
        "L2 provider is configured but not live-ready."
        if configured
        else "No server-owned live L2 provider configured."
    )
    return {
        "provider_tier": "L2",
        "provider": group_payload.get("provider") or "none-configured",
        "model": group_payload.get("model") or "",
        "model_role": "L2",
        "configured": configured,
        "available": False,
        "status": "provider_unavailable",
        "mode": "provider_unavailable",
        "sdk_family": "none",
        "request_mode": "none",
        "request_path": "",
        "config_source": group_payload.get("config_source", "server_env"),
        "reason": reason,
    }


def _route_summary(route: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider_tier": route.get("provider_tier"),
        "provider": route.get("provider"),
        "model": route.get("model"),
        "mode": route.get("mode"),
        "available": bool(route.get("available")),
        "status": route.get("status", "provider_unavailable"),
        "sdk_family": route.get("sdk_family", "none"),
        "request_mode": route.get("request_mode", "none"),
        "request_path": route.get("request_path", ""),
        "config_source": route.get("config_source", "none"),
        "reason": route.get("reason", ""),
    }


@dataclass(slots=True)
class ClaimRelationBuildProviderContext:
    config_groups: dict[str, dict[str, Any]]
    l2_group: dict[str, Any]
    l2_route: dict[str, Any]
    l2_timeout_sec: int = 90

    def l2_route_summary(self) -> dict[str, Any]:
        return _route_summary(self.l2_route)

    def call_l2_json(
        self,
        *,
        system_prompt: str,
        user_content: str,
        expected_json_keys: tuple[str, ...],
        max_tokens: int = 1200,
        timeout_sec: int | None = None,
        retry_attempts: int = 1,
    ) -> tuple[Any, dict[str, Any]]:
        route_summary = self.l2_route_summary()
        if not self.l2_route.get("available"):
            raise ProviderCallError(
                self.l2_route.get("reason") or "L2 route unavailable."
            )
        if self.l2_route.get("sdk_family") == "gemini-native":
            payload, meta = _call_gemini_json(
                self.l2_group,
                system_prompt=system_prompt,
                user_content=user_content,
                expected_json_keys=expected_json_keys,
                max_tokens=max_tokens,
                timeout=max(1, int(timeout_sec or self.l2_timeout_sec)),
            )
            meta["route"] = {
                **route_summary,
                "request_mode": "generateContent",
                "request_path": _gemini_generate_path(
                    str(self.l2_group.get("model") or "")
                ),
            }
            return payload, meta
        if self.l2_route.get("sdk_family") != "openai-compatible":
            raise ProviderCallError(
                f"Unsupported L2 sdk_family={self.l2_route.get('sdk_family') or 'unknown'}"
            )
        timeout = max(1, int(timeout_sec or self.l2_timeout_sec))
        modes = [str(self.l2_route.get("request_mode") or "chat.completions")]
        if modes[0] == "responses":
            modes.append("chat.completions")
        else:
            modes.append("responses")
        last_error: Exception | None = None
        for mode in modes:
            for _attempt in range(max(1, int(retry_attempts or 1))):
                try:
                    payload, meta = _call_openai_compatible_json(
                        self.l2_group,
                        system_prompt=system_prompt,
                        user_content=user_content,
                        expected_json_keys=expected_json_keys,
                        request_mode=mode,
                        max_tokens=max_tokens,
                        timeout=timeout,
                    )
                    meta["route"] = {
                        **route_summary,
                        "request_mode": mode,
                        "request_path": _request_path_for_mode(mode),
                    }
                    return payload, meta
                except Exception as exc:
                    last_error = exc
        if last_error is None:
            raise ProviderCallError("L2 provider call failed without error detail.")
        raise ProviderCallError(sanitized_provider_error(last_error)) from last_error


def build_claim_relation_provider_context(
    config: dict[str, Any] | None = None,
    *,
    l2_timeout_sec: int | None = None,
) -> ClaimRelationBuildProviderContext:
    credentials_payload = _load_repo_credentials_payload()
    credential_group = _read_case_insensitive_group(credentials_payload, "L2")
    resolved_config = config or {
        "groups": {
            "L2": {
                "provider": str(
                    os.environ.get("ARCHITECT_ADDITION_L2_PROVIDER")
                    or credential_group.get("provider")
                    or "none-configured"
                ),
                "model": str(
                    os.environ.get("ARCHITECT_ADDITION_L2_MODEL")
                    or credential_group.get("model")
                    or ""
                ),
                "base_url": str(
                    os.environ.get("ARCHITECT_ADDITION_L2_BASE_URL")
                    or credential_group.get("base_url")
                    or ""
                ),
                "api_key": str(
                    os.environ.get("ARCHITECT_ADDITION_L2_API_KEY")
                    or credential_group.get("api_key")
                    or ""
                ),
                "request_mode": str(
                    os.environ.get("ARCHITECT_ADDITION_L2_REQUEST_MODE")
                    or credential_group.get("request_mode")
                    or ""
                ),
                "sdk_family": str(
                    os.environ.get("ARCHITECT_ADDITION_L2_SDK_FAMILY")
                    or credential_group.get("sdk_family")
                    or ""
                ),
                "live_ready": True,
                "configured": True,
                "config_source": "server_env_or_repo_credentials",
            }
        }
    }
    config_groups = dict(resolved_config.get("groups") or {})
    l2_group = dict(config_groups.get("L2") or {})
    configured = bool(
        str(l2_group.get("provider") or "").strip()
        and str(l2_group.get("model") or "").strip()
        and str(l2_group.get("base_url") or "").strip()
        and str(l2_group.get("api_key") or "").strip()
    )
    l2_group["configured"] = configured
    l2_group["sdk_family"] = _infer_sdk_family(l2_group)
    l2_group["live_ready"] = configured and l2_group["sdk_family"] in {
        "openai-compatible",
        "gemini-native",
    }
    l2_route = (
        _live_l2_route(l2_group)
        if l2_group.get("live_ready")
        else _unavailable_l2_route(l2_group)
    )
    return ClaimRelationBuildProviderContext(
        config_groups=config_groups,
        l2_group=l2_group,
        l2_route=l2_route,
        l2_timeout_sec=max(1, int(l2_timeout_sec or 90)),
    )


def sanitized_provider_error(exc: Exception) -> str:
    return _sanitize_provider_detail(str(exc)) or exc.__class__.__name__


def _call_openai_compatible_json(
    group: dict[str, Any],
    *,
    system_prompt: str,
    user_content: str,
    expected_json_keys: tuple[str, ...],
    request_mode: str,
    max_tokens: int,
    timeout: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    base_url = str(group.get("base_url") or "").strip()
    api_key = str(group.get("api_key") or "").strip()
    model = str(group.get("model") or "").strip()
    if not (base_url and api_key and model):
        raise ProviderCallError("L2 live route missing base_url/model/api_key.")
    mode = request_mode.strip().lower()
    url = _join_url(base_url, _request_path_for_mode(mode))
    payload: dict[str, Any]
    if mode == "responses":
        payload = {
            "model": model,
            "input": [
                {
                    "role": "system",
                    "content": [{"type": "input_text", "text": system_prompt}],
                },
                {
                    "role": "user",
                    "content": [{"type": "input_text", "text": user_content}],
                },
            ],
            "max_output_tokens": max_tokens,
            "text": {"format": {"type": "json_object"}},
        }
    else:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.0,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            "stream": False,
        }
    raw = _post_json(url, payload, api_key=api_key, timeout=timeout)
    text = (
        _extract_streamed_chat_text(raw)
        if mode == "chat.completions" and isinstance(raw, list)
        else _extract_response_text(raw)
    )
    parsed = _extract_json_object(text)
    missing = [key for key in expected_json_keys if key not in parsed]
    if missing:
        raise ProviderCallError(
            f"L2 response missing expected JSON keys: {', '.join(missing)}"
        )
    return parsed, {"request_mode": mode}


def _call_gemini_json(
    group: dict[str, Any],
    *,
    system_prompt: str,
    user_content: str,
    expected_json_keys: tuple[str, ...],
    max_tokens: int,
    timeout: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    base_url = str(group.get("base_url") or "").strip()
    api_key = str(group.get("api_key") or "").strip()
    model = str(group.get("model") or "").strip()
    if not (base_url and api_key and model):
        raise ProviderCallError("L2 Gemini route missing base_url/model/api_key.")
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": system_prompt},
                    {"text": user_content},
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
        },
    }
    raw = _post_json(
        _join_url(base_url, _gemini_generate_path(model)),
        payload,
        api_key=api_key,
        timeout=timeout,
    )
    text = _extract_gemini_text(raw)
    parsed = _extract_json_object(text)
    missing = [key for key in expected_json_keys if key not in parsed]
    if missing:
        raise ProviderCallError(
            f"L2 Gemini response missing expected JSON keys: {', '.join(missing)}"
        )
    return parsed, {"request_mode": "generateContent"}


def _post_json(url: str, payload: dict[str, Any], *, api_key: str, timeout: int) -> Any:
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "architect-addition-server/1.0",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=timeout) as response:
            content_type = response.headers.get("Content-Type", "")
            if payload.get("stream") and "text/event-stream" in content_type:
                return _read_sse_events(response)
            raw = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ProviderCallError(
            f"HTTP {exc.code} from L2 provider: {_sanitize_provider_detail(detail)}"
        ) from exc
    except error.URLError as exc:
        raise ProviderCallError(f"L2 provider unreachable: {exc.reason}") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ProviderCallError("L2 provider returned non-JSON HTTP payload.") from exc


def _read_sse_events(response: Any) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for raw_line in response:
        line = raw_line.decode("utf-8", errors="replace").strip()
        if not line or not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            events.append(json.loads(data))
        except json.JSONDecodeError as exc:
            raise ProviderCallError("L2 provider streamed invalid JSON event.") from exc
    if not events:
        raise ProviderCallError("L2 provider returned empty streamed response.")
    return events


def _extract_response_text(payload: Any) -> str:
    if not isinstance(payload, dict):
        raise ProviderCallError("L2 provider returned non-object payload.")
    output_text = payload.get("output_text")
    if isinstance(output_text, str) and output_text.strip():
        return output_text
    choices = payload.get("choices")
    if isinstance(choices, list) and choices:
        message = dict(choices[0].get("message") or {})
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text") or item.get("content")
                    if isinstance(text, str) and text.strip():
                        parts.append(text)
            if parts:
                return "\n".join(parts)
    output = payload.get("output")
    if isinstance(output, list):
        parts: list[str] = []
        for item in output:
            if not isinstance(item, dict):
                continue
            for content_item in item.get("content") or []:
                if isinstance(content_item, dict):
                    text = content_item.get("text")
                    if isinstance(text, str) and text.strip():
                        parts.append(text)
        if parts:
            return "\n".join(parts)
    raise ProviderCallError("Unable to extract text from L2 provider payload.")


def _extract_gemini_text(payload: Any) -> str:
    if not isinstance(payload, dict):
        raise ProviderCallError("L2 Gemini provider returned non-object payload.")
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ProviderCallError("L2 Gemini provider returned no candidates.")
    parts = (
        (candidates[0].get("content") or {}).get("parts")
        if isinstance(candidates[0], dict)
        else None
    )
    if not isinstance(parts, list):
        raise ProviderCallError("L2 Gemini provider returned no content parts.")
    texts = [
        str(item.get("text") or "").strip()
        for item in parts
        if isinstance(item, dict) and str(item.get("text") or "").strip()
    ]
    if not texts:
        raise ProviderCallError("L2 Gemini provider returned empty text.")
    return "\n".join(texts)


def _extract_streamed_chat_text(events: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for event in events:
        choices = event.get("choices")
        if not isinstance(choices, list):
            continue
        for choice in choices:
            if not isinstance(choice, dict):
                continue
            delta = choice.get("delta") or {}
            content = delta.get("content")
            if isinstance(content, str) and content:
                parts.append(content)
    text = "".join(parts).strip()
    if not text:
        raise ProviderCallError("L2 provider streamed no assistant content.")
    return text


def _extract_json_object(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = [line for line in stripped.splitlines() if not line.startswith("```")]
        stripped = "\n".join(lines).strip()
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start < 0 or end < start:
            raise ProviderCallError("L2 provider text did not contain JSON object.")
        try:
            parsed = json.loads(stripped[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ProviderCallError(
                "L2 provider text contained invalid JSON object."
            ) from exc
    if not isinstance(parsed, dict):
        raise ProviderCallError("L2 provider JSON payload must be an object.")
    return parsed
