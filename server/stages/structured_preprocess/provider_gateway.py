from __future__ import annotations

import base64
from dataclasses import dataclass
import json
import mimetypes
import os
from pathlib import Path
from typing import Any
from urllib import error, request


class ProviderCallError(RuntimeError):
    pass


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


def _request_mode_attempts(preferred_mode: str | None) -> list[str]:
    preferred = str(preferred_mode or "").strip().lower() or "chat.completions"
    ordered: list[str] = []
    for mode in (preferred, "responses", "chat.completions"):
        normalized = mode.strip().lower()
        if normalized not in {"responses", "chat.completions"}:
            continue
        if normalized not in ordered:
            ordered.append(normalized)
    return ordered or ["chat.completions"]


def _join_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}{path}"


def _gemini_generate_path(model: str) -> str:
    return f"/v1beta/models/{model}:generateContent"


def _infer_sdk_family(group_payload: dict[str, Any], *, default: str) -> str:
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
    return default


def _call_gemini_chat_json(
    group: dict[str, Any],
    *,
    system_prompt: str,
    user_content: str | list[dict[str, Any]],
    expected_json_keys: tuple[str, ...],
    json_mode: bool,
    temperature: float,
    max_tokens: int,
    timeout: int,
    retry_attempts: int,
) -> tuple[Any, dict[str, Any]]:
    base_url = str(group.get("base_url") or "").strip()
    api_key = str(group.get("api_key") or "").strip()
    model = str(group.get("model") or "").strip()
    if not (base_url and api_key and model):
        raise ProviderCallError("Gemini live route missing base_url/model/api_key.")
    contents = _normalize_gemini_contents(system_prompt, user_content)
    payload: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    last_error: Exception | None = None
    for _attempt in range(max(1, int(retry_attempts or 1))):
        try:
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
                    f"Gemini response missing expected JSON keys: {', '.join(missing)}"
                )
            return parsed, {"request_mode": "generateContent"}
        except Exception as exc:
            last_error = exc
    if last_error is None:
        raise ProviderCallError("Gemini provider call failed without error detail.")
    raise ProviderCallError(sanitized_provider_error(last_error)) from last_error


def _normalize_gemini_contents(
    system_prompt: str,
    user_content: str | list[dict[str, Any]],
) -> list[dict[str, Any]]:
    user_parts: list[dict[str, Any]] = [{"text": system_prompt}]
    if isinstance(user_content, str):
        user_parts.append({"text": user_content})
    else:
        user_parts.extend(user_content)
    return [{"role": "user", "parts": user_parts}]


def _build_gemini_image_parts(
    prompt: str, image_path: str | Path
) -> list[dict[str, Any]]:
    path = Path(image_path)
    if not path.exists():
        raise ProviderCallError(f"OCR image path does not exist: {path}")
    mime_type = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
    return [
        {"text": prompt},
        {"inline_data": {"mime_type": mime_type, "data": encoded}},
    ]


def _call_openai_chat_json(
    group: dict[str, Any],
    *,
    system_prompt: str,
    user_content: str | list[dict[str, Any]],
    expected_json_keys: tuple[str, ...],
    json_mode: bool,
    temperature: float,
    max_tokens: int,
    timeout: int,
    retry_attempts: int,
    request_mode: str | None = None,
) -> tuple[Any, dict[str, Any]]:
    base_url = str(group.get("base_url") or "").strip()
    api_key = str(group.get("api_key") or "").strip()
    model = str(group.get("model") or "").strip()
    if not (base_url and api_key and model):
        raise ProviderCallError(
            "OpenAI-compatible live route missing base_url/model/api_key."
        )
    attempted_modes = _request_mode_attempts(
        request_mode or _default_request_mode(group)
    )
    last_error: Exception | None = None
    mode_failures: list[str] = []
    for mode in attempted_modes:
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
                        "content": _to_openai_response_content(user_content),
                    },
                ],
                "max_output_tokens": max_tokens,
            }
            if json_mode:
                payload["text"] = {"format": {"type": "json_object"}}
        else:
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": _to_openai_chat_content(user_content)},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": True,
            }
            if json_mode:
                payload["response_format"] = {"type": "json_object"}
        for _attempt in range(max(1, int(retry_attempts or 1))):
            try:
                raw = _post_json(
                    _join_url(base_url, _request_path_for_mode(mode)),
                    payload,
                    api_key=api_key,
                    timeout=timeout,
                )
                text = (
                    _extract_streamed_chat_text(raw)
                    if mode == "chat.completions" and isinstance(raw, list)
                    else _extract_response_text(raw)
                )
                parsed = _extract_json_object(text)
                missing = [key for key in expected_json_keys if key not in parsed]
                if missing:
                    raise ProviderCallError(
                        f"OpenAI-compatible response missing expected JSON keys: {', '.join(missing)}"
                    )
                return parsed, {
                    "request_mode": mode,
                    "attempted_request_modes": attempted_modes,
                }
            except Exception as exc:
                last_error = exc
        if last_error is not None:
            mode_failures.append(f"{mode}: {sanitized_provider_error(last_error)}")
    if last_error is None:
        raise ProviderCallError(
            "OpenAI-compatible provider call failed without error detail."
        )
    raise ProviderCallError(
        "OpenAI-compatible provider call failed across request modes: "
        + " | ".join(mode_failures)
    ) from last_error


def _to_openai_chat_content(user_content: str | list[dict[str, Any]]) -> Any:
    if isinstance(user_content, str):
        return user_content
    parts: list[dict[str, Any]] = []
    for item in user_content:
        if "text" in item:
            parts.append({"type": "text", "text": str(item.get("text") or "")})
        elif "image_url" in item:
            parts.append(
                {"type": "image_url", "image_url": dict(item.get("image_url") or {})}
            )
    return parts


def _to_openai_response_content(
    user_content: str | list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if isinstance(user_content, str):
        return [{"type": "input_text", "text": user_content}]
    parts: list[dict[str, Any]] = []
    for item in user_content:
        if "text" in item:
            parts.append({"type": "input_text", "text": str(item.get("text") or "")})
        elif "image_url" in item:
            image_url = dict(item.get("image_url") or {})
            parts.append({"type": "input_image", "image_url": image_url.get("url", "")})
    return parts


def _build_openai_image_parts(
    prompt: str, image_path: str | Path
) -> list[dict[str, Any]]:
    path = Path(image_path)
    if not path.exists():
        raise ProviderCallError(f"OCR image path does not exist: {path}")
    mime_type = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
    return [
        {"text": prompt},
        {"image_url": {"url": f"data:{mime_type};base64,{encoded}"}},
    ]


def _sanitize_provider_detail(value: str) -> str:
    return value


def _unavailable_l1_route(group_payload: dict[str, Any]) -> dict[str, Any]:
    configured = bool(group_payload.get("configured"))
    reason = (
        "L1 provider is configured but not live-ready."
        if configured
        else "No server-owned live L1 provider configured."
    )
    return {
        "provider_tier": "L1",
        "provider": group_payload.get("provider") or "none-configured",
        "model": group_payload.get("model") or "",
        "model_role": "L1",
        "configured": configured,
        "available": False,
        "status": "provider_unavailable",
        "mode": "provider_unavailable",
        "sdk_family": "none",
        "sdk_reason": "No live L1 route selected.",
        "request_mode": "none",
        "request_path": "",
        "transport_surface": "none/none",
        "config_source": group_payload.get("config_source", "none"),
        "reason": reason,
    }


def _live_route(group_payload: dict[str, Any], *, provider_tier: str) -> dict[str, Any]:
    sdk_family = _infer_sdk_family(
        group_payload,
        default="openai-compatible" if provider_tier == "L1" else "gemini-native",
    )
    request_mode = (
        "generateContent"
        if sdk_family == "gemini-native"
        else _default_request_mode(group_payload)
    )
    request_path = (
        _gemini_generate_path(str(group_payload.get("model") or ""))
        if sdk_family == "gemini-native"
        else _request_path_for_mode(request_mode)
    )
    return {
        "provider_tier": provider_tier,
        "provider": group_payload.get("provider") or "openai-compatible",
        "model": group_payload.get("model") or "",
        "model_role": provider_tier,
        "configured": True,
        "available": True,
        "status": "ready",
        "mode": f"live-{provider_tier.lower()}-json",
        "sdk_family": sdk_family,
        "sdk_reason": "Live route selected from server env or repo credentials.",
        "request_mode": request_mode,
        "request_path": request_path,
        "transport_surface": f"{sdk_family}/{request_mode}",
        "config_source": group_payload.get(
            "config_source", "server_env_or_repo_credentials"
        ),
        "reason": "",
    }


def _route_summary(route: dict[str, Any]) -> dict[str, Any]:
    summary = {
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
    attempted_modes = route.get("attempted_request_modes")
    if isinstance(attempted_modes, list) and attempted_modes:
        summary["attempted_request_modes"] = list(attempted_modes)
    return summary


def _mark_route_unavailable(route: dict[str, Any], *, reason: str) -> dict[str, Any]:
    updated = dict(route)
    updated["available"] = False
    updated["status"] = "provider_unavailable"
    updated["mode"] = "provider_unavailable"
    updated["reason"] = reason
    return updated


def _probe_l1_route(group: dict[str, Any], route: dict[str, Any]) -> dict[str, Any]:
    if not route.get("available"):
        return route
    try:
        sdk_family = str(route.get("sdk_family") or "")
        if sdk_family == "gemini-native":
            _call_gemini_chat_json(
                group,
                system_prompt="Return JSON only.",
                user_content='Return {"probe":"ok"} as JSON.',
                expected_json_keys=("probe",),
                json_mode=True,
                temperature=0.0,
                max_tokens=32,
                timeout=20,
                retry_attempts=1,
            )
        else:
            _payload, meta = _call_openai_chat_json(
                group,
                system_prompt="Return JSON only.",
                user_content='Return {"probe":"ok"} as JSON.',
                expected_json_keys=("probe",),
                json_mode=True,
                temperature=0.0,
                max_tokens=32,
                timeout=20,
                retry_attempts=1,
                request_mode=str(route.get("request_mode") or ""),
            )
            attempted_modes = meta.get("attempted_request_modes")
            if isinstance(attempted_modes, list) and attempted_modes:
                route["attempted_request_modes"] = list(attempted_modes)
            resolved_mode = str(
                meta.get("request_mode") or route.get("request_mode") or ""
            )
            if resolved_mode:
                route["request_mode"] = resolved_mode
                route["request_path"] = _request_path_for_mode(resolved_mode)
                route["transport_surface"] = (
                    f"{route.get('sdk_family', 'openai-compatible')}/{resolved_mode}"
                )
    except Exception as exc:
        unavailable_route = _mark_route_unavailable(
            route,
            reason=f"live_probe_failed: {sanitized_provider_error(exc)}",
        )
        attempted_modes = _request_mode_attempts(str(route.get("request_mode") or ""))
        unavailable_route["attempted_request_modes"] = attempted_modes
        if len(attempted_modes) > 1:
            unavailable_route["request_mode"] = "multi_fallback_exhausted"
            unavailable_route["request_path"] = ""
            unavailable_route["transport_surface"] = (
                f"{route.get('sdk_family', 'openai-compatible')}/multi_fallback_exhausted"
            )
        return unavailable_route
    return route


@dataclass(slots=True)
class StructuredPreprocessProviderContext:
    config_groups: dict[str, dict[str, Any]]
    l1_group: dict[str, Any]
    l1_route: dict[str, Any]
    ocr_group: dict[str, Any]
    ocr_route: dict[str, Any]
    l1_timeout_sec: int = 90
    visual_timeout_sec: int = 90

    def l1_route_summary(self) -> dict[str, Any]:
        return _route_summary(self.l1_route)

    def ocr_route_summary(self) -> dict[str, Any]:
        return _route_summary(self.ocr_route)

    def call_l1_json(
        self,
        *,
        system_prompt: str,
        user_content: str | list[dict[str, Any]],
        expected_json_keys: tuple[str, ...],
        max_tokens: int = 900,
        timeout_sec: int | None = None,
        retry_attempts: int = 1,
    ) -> tuple[Any, dict[str, Any]]:
        if not self.l1_route.get("available"):
            raise ProviderCallError(
                self.l1_route.get("reason") or "L1 route unavailable."
            )
        timeout = max(1, int(timeout_sec or self.l1_timeout_sec))
        if self.l1_route.get("sdk_family") == "gemini-native":
            return _call_gemini_chat_json(
                self.l1_group,
                system_prompt=system_prompt,
                user_content=user_content,
                expected_json_keys=expected_json_keys,
                json_mode=True,
                temperature=0.0,
                max_tokens=max_tokens,
                timeout=timeout,
                retry_attempts=retry_attempts,
            )
        payload, meta = _call_openai_chat_json(
            self.l1_group,
            system_prompt=system_prompt,
            user_content=user_content,
            expected_json_keys=expected_json_keys,
            json_mode=True,
            temperature=0.0,
            max_tokens=max_tokens,
            timeout=timeout,
            retry_attempts=retry_attempts,
            request_mode=str(self.l1_route.get("request_mode") or ""),
        )
        resolved_mode = str(meta.get("request_mode") or "")
        if resolved_mode:
            self.l1_route["request_mode"] = resolved_mode
            self.l1_route["request_path"] = _request_path_for_mode(resolved_mode)
            self.l1_route["transport_surface"] = (
                f"{self.l1_route.get('sdk_family', 'openai-compatible')}/{resolved_mode}"
            )
        attempted_modes = meta.get("attempted_request_modes")
        if isinstance(attempted_modes, list) and attempted_modes:
            self.l1_route["attempted_request_modes"] = list(attempted_modes)
        return payload, meta

    def build_ocr_user_content(self, prompt: str, image_path: str | Path) -> Any:
        if self.ocr_route.get("sdk_family") == "gemini-native":
            return _build_gemini_image_parts(prompt, image_path)
        return _build_openai_image_parts(prompt, image_path)

    def call_ocr_json(
        self,
        *,
        system_prompt: str,
        prompt: str,
        image_path: str | Path,
        expected_json_keys: tuple[str, ...],
        max_tokens: int = 700,
        timeout_sec: int | None = None,
        retry_attempts: int = 1,
    ) -> tuple[Any, dict[str, Any]]:
        if not self.ocr_route.get("available"):
            raise ProviderCallError(
                self.ocr_route.get("reason") or "OCR route unavailable."
            )
        timeout = max(1, int(timeout_sec or self.visual_timeout_sec))
        user_content = self.build_ocr_user_content(prompt, image_path)
        if self.ocr_route.get("sdk_family") == "gemini-native":
            return _call_gemini_chat_json(
                self.ocr_group,
                system_prompt=system_prompt,
                user_content=user_content,
                expected_json_keys=expected_json_keys,
                json_mode=True,
                temperature=0.0,
                max_tokens=max_tokens,
                timeout=timeout,
                retry_attempts=retry_attempts,
            )
        payload, meta = _call_openai_chat_json(
            self.ocr_group,
            system_prompt=system_prompt,
            user_content=user_content,
            expected_json_keys=expected_json_keys,
            json_mode=True,
            temperature=0.0,
            max_tokens=max_tokens,
            timeout=timeout,
            retry_attempts=retry_attempts,
            request_mode=str(self.ocr_route.get("request_mode") or ""),
        )
        resolved_mode = str(meta.get("request_mode") or "")
        if resolved_mode:
            self.ocr_route["request_mode"] = resolved_mode
            self.ocr_route["request_path"] = _request_path_for_mode(resolved_mode)
            self.ocr_route["transport_surface"] = (
                f"{self.ocr_route.get('sdk_family', 'openai-compatible')}/{resolved_mode}"
            )
        attempted_modes = meta.get("attempted_request_modes")
        if isinstance(attempted_modes, list) and attempted_modes:
            self.ocr_route["attempted_request_modes"] = list(attempted_modes)
        return payload, meta


def build_structured_preprocess_provider_context(
    config: dict[str, Any] | None = None,
    *,
    l1_timeout_sec: int | None = None,
    visual_timeout_sec: int | None = None,
    probe_l1_route: bool = False,
) -> StructuredPreprocessProviderContext:
    credentials_payload = _load_repo_credentials_payload()
    l1_credential_group = _read_case_insensitive_group(credentials_payload, "L1")
    ocr_credential_group = _read_case_insensitive_group(credentials_payload, "OCR")
    resolved_config = config or {
        "groups": {
            "L1": {
                "provider": str(
                    os.environ.get("ARCHITECT_ADDITION_L1_PROVIDER")
                    or l1_credential_group.get("provider")
                    or "none-configured"
                ),
                "model": str(
                    os.environ.get("ARCHITECT_ADDITION_L1_MODEL")
                    or l1_credential_group.get("model")
                    or ""
                ),
                "base_url": str(
                    os.environ.get("ARCHITECT_ADDITION_L1_BASE_URL")
                    or l1_credential_group.get("base_url")
                    or ""
                ),
                "api_key": str(
                    os.environ.get("ARCHITECT_ADDITION_L1_API_KEY")
                    or l1_credential_group.get("api_key")
                    or ""
                ),
                "request_mode": str(
                    os.environ.get("ARCHITECT_ADDITION_L1_REQUEST_MODE")
                    or l1_credential_group.get("request_mode")
                    or ""
                ),
                "sdk_family": str(
                    os.environ.get("ARCHITECT_ADDITION_L1_SDK_FAMILY")
                    or l1_credential_group.get("sdk_family")
                    or ""
                ),
                "live_ready": True,
                "configured": True,
                "config_source": "server_env_or_repo_credentials",
            },
            "OCR": {
                "provider": str(
                    os.environ.get("ARCHITECT_ADDITION_OCR_PROVIDER")
                    or ocr_credential_group.get("provider")
                    or "none-configured"
                ),
                "model": str(
                    os.environ.get("ARCHITECT_ADDITION_OCR_MODEL")
                    or ocr_credential_group.get("model")
                    or ""
                ),
                "base_url": str(
                    os.environ.get("ARCHITECT_ADDITION_OCR_BASE_URL")
                    or ocr_credential_group.get("base_url")
                    or ""
                ),
                "api_key": str(
                    os.environ.get("ARCHITECT_ADDITION_OCR_API_KEY")
                    or ocr_credential_group.get("api_key")
                    or ""
                ),
                "request_mode": str(
                    os.environ.get("ARCHITECT_ADDITION_OCR_REQUEST_MODE")
                    or ocr_credential_group.get("request_mode")
                    or ""
                ),
                "sdk_family": str(
                    os.environ.get("ARCHITECT_ADDITION_OCR_SDK_FAMILY")
                    or ocr_credential_group.get("sdk_family")
                    or ""
                ),
                "live_ready": True,
                "configured": True,
                "config_source": "server_env_or_repo_credentials",
            },
        }
    }
    config_groups = dict(resolved_config.get("groups") or {})
    l1_group = dict(config_groups.get("L1") or {})
    l1_group["configured"] = bool(
        str(l1_group.get("provider") or "").strip()
        and str(l1_group.get("model") or "").strip()
        and str(l1_group.get("base_url") or "").strip()
        and str(l1_group.get("api_key") or "").strip()
    )
    l1_group["live_ready"] = bool(l1_group.get("configured"))
    l1_route = (
        _live_route(l1_group, provider_tier="L1")
        if l1_group.get("live_ready")
        else _unavailable_l1_route(l1_group)
    )
    if probe_l1_route:
        l1_route = _probe_l1_route(l1_group, l1_route)
    ocr_group = dict(config_groups.get("OCR") or {})
    ocr_group["configured"] = bool(
        str(ocr_group.get("provider") or "").strip()
        and str(ocr_group.get("model") or "").strip()
        and str(ocr_group.get("base_url") or "").strip()
        and str(ocr_group.get("api_key") or "").strip()
    )
    ocr_group["live_ready"] = bool(ocr_group.get("configured"))
    ocr_route = (
        _live_route(ocr_group, provider_tier="OCR")
        if ocr_group.get("live_ready")
        else _unavailable_l1_route(ocr_group)
    )
    return StructuredPreprocessProviderContext(
        config_groups=config_groups,
        l1_group=l1_group,
        l1_route=l1_route,
        ocr_group=ocr_group,
        ocr_route=ocr_route,
        l1_timeout_sec=max(1, int(l1_timeout_sec or 90)),
        visual_timeout_sec=max(1, int(visual_timeout_sec or 90)),
    )


def sanitized_provider_error(exc: Exception) -> str:
    return _sanitize_provider_detail(str(exc)) or exc.__class__.__name__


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
            f"HTTP {exc.code} from provider: {_sanitize_provider_detail(detail)}"
        ) from exc
    except error.URLError as exc:
        raise ProviderCallError(f"Provider unreachable: {exc.reason}") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ProviderCallError("Provider returned non-JSON HTTP payload.") from exc


def _extract_gemini_text(payload: Any) -> str:
    if not isinstance(payload, dict):
        raise ProviderCallError("Gemini provider returned non-object payload.")
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ProviderCallError("Gemini provider returned no candidates.")
    parts = (
        ((candidates[0] or {}).get("content") or {}).get("parts")
        if isinstance(candidates[0], dict)
        else None
    )
    if not isinstance(parts, list):
        raise ProviderCallError("Gemini candidate content missing parts.")
    texts = [str(item.get("text") or "") for item in parts if isinstance(item, dict)]
    text = "\n".join(part for part in texts if part.strip()).strip()
    if not text:
        raise ProviderCallError("Gemini provider returned empty text.")
    return text


def _extract_response_text(payload: Any) -> str:
    if not isinstance(payload, dict):
        raise ProviderCallError("Provider returned non-object payload.")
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
            texts: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    block_text = _extract_text_from_response_content_block(item)
                    if block_text:
                        texts.append(block_text)
            if texts:
                return "\n".join(texts)
    output = payload.get("output")
    if isinstance(output, list) and output:
        texts = _extract_texts_from_response_output(output)
        if texts:
            return "\n".join(texts)
    raise ProviderCallError(
        "Unable to extract text from provider payload. "
        + _summarize_response_payload_shape(payload)
    )


def _extract_texts_from_response_output(output: list[Any]) -> list[str]:
    texts: list[str] = []
    for item in output:
        if not isinstance(item, dict):
            continue
        direct_text = item.get("text")
        if isinstance(direct_text, str) and direct_text.strip():
            texts.append(direct_text)
        content = item.get("content")
        if isinstance(content, list):
            for block in content:
                if not isinstance(block, dict):
                    continue
                block_text = _extract_text_from_response_content_block(block)
                if block_text:
                    texts.append(block_text)
    return texts


def _extract_text_from_response_content_block(block: dict[str, Any]) -> str:
    for key in ("text", "content"):
        value = block.get(key)
        if isinstance(value, str) and value.strip():
            return value
        if isinstance(value, dict):
            nested_text = value.get("text")
            if isinstance(nested_text, str) and nested_text.strip():
                return nested_text
    return ""


def _summarize_response_payload_shape(payload: dict[str, Any]) -> str:
    status = str(payload.get("status") or "")
    output = payload.get("output")
    choices = payload.get("choices")
    output_len = len(output) if isinstance(output, list) else 0
    choices_len = len(choices) if isinstance(choices, list) else 0
    output_types: list[str] = []
    content_types: list[str] = []
    if isinstance(output, list):
        for item in output[:5]:
            if not isinstance(item, dict):
                continue
            item_type = str(item.get("type") or "")
            if item_type:
                output_types.append(item_type)
            content = item.get("content")
            if isinstance(content, list):
                for block in content[:5]:
                    if not isinstance(block, dict):
                        continue
                    block_type = str(block.get("type") or "")
                    if block_type:
                        content_types.append(block_type)
    parts = [
        f"status={status or 'unknown'}",
        f"output_len={output_len}",
        f"choices_len={choices_len}",
    ]
    if output_types:
        parts.append(f"output_types={sorted(set(output_types))}")
    if content_types:
        parts.append(f"content_types={sorted(set(content_types))}")
    return "payload_shape(" + ", ".join(parts) + ")"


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
            raise ProviderCallError("Provider streamed invalid JSON event.") from exc
    if not events:
        raise ProviderCallError("Provider returned empty streamed response.")
    return events


def _extract_streamed_chat_text(events: Any) -> str:
    if not isinstance(events, list):
        raise ProviderCallError("Streamed provider payload must be a list of events.")
    parts: list[str] = []
    for event in events:
        if not isinstance(event, dict):
            continue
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
        raise ProviderCallError("Provider streamed no assistant content.")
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
            raise ProviderCallError("Provider text did not contain JSON object.")
        try:
            parsed = json.loads(stripped[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ProviderCallError(
                "Provider text contained invalid JSON object."
            ) from exc
    if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
        parsed = parsed[0]
    if not isinstance(parsed, dict):
        raise ProviderCallError("Provider JSON payload must be an object.")
    return parsed
