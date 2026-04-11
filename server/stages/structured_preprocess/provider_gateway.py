from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_claim_graph.config import load_config
from paper_claim_graph.providers.llm_router import build_llm_tier_route
from paper_claim_graph.providers.ocr_router import resolve_ocr_route


class ProviderCallError(RuntimeError):
    pass


def _call_gemini_chat_json(*args, **kwargs):
    from paper_claim_graph.providers.gemini_native import call_chat_json

    return call_chat_json(*args, **kwargs)


def _build_gemini_image_parts(*args, **kwargs):
    from paper_claim_graph.providers.gemini_native import build_image_parts

    return build_image_parts(*args, **kwargs)


def _call_openai_chat_json(*args, **kwargs):
    from paper_claim_graph.providers.openai_compatible import (
        ProviderCallError as OpenAIProviderCallError,
        call_chat_json,
    )

    try:
        return call_chat_json(*args, **kwargs)
    except OpenAIProviderCallError as exc:
        raise ProviderCallError(str(exc)) from exc


def _build_openai_image_parts(*args, **kwargs):
    from paper_claim_graph.providers.openai_compatible import build_image_parts

    return build_image_parts(*args, **kwargs)


def _sanitize_provider_detail(value: str) -> str:
    try:
        from paper_claim_graph.providers.openai_compatible import (
            sanitize_provider_detail,
        )
    except ModuleNotFoundError:
        return value
    return sanitize_provider_detail(value)


def _degraded_l1_route(group_payload: dict[str, Any]) -> dict[str, Any]:
    configured = bool(group_payload.get("configured"))
    reason = (
        "L1 provider is configured but not live-ready."
        if configured
        else "No live L1 provider configured via existing paper_claim_graph config."
    )
    return {
        "provider_tier": "L1",
        "provider": group_payload.get("provider") or "none-configured",
        "model": group_payload.get("model") or "",
        "model_role": "L1",
        "configured": configured,
        "degraded": True,
        "mode": "heuristic-fallback",
        "sdk_family": "none",
        "sdk_reason": "No live L1 route selected.",
        "request_mode": "none",
        "request_path": "",
        "transport_surface": "none/none",
        "config_source": group_payload.get("config_source", "none"),
        "reason": reason,
    }


def _route_summary(route: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider_tier": route.get("provider_tier"),
        "provider": route.get("provider"),
        "model": route.get("model"),
        "mode": route.get("mode"),
        "degraded": bool(route.get("degraded")),
        "sdk_family": route.get("sdk_family", "none"),
        "request_mode": route.get("request_mode", "none"),
        "request_path": route.get("request_path", ""),
        "config_source": route.get("config_source", "none"),
        "reason": route.get("reason", ""),
    }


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
        if self.l1_route.get("degraded"):
            raise ProviderCallError(self.l1_route.get("reason") or "L1 route degraded.")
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
        return _call_openai_chat_json(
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
        if self.ocr_route.get("degraded"):
            raise ProviderCallError(
                self.ocr_route.get("reason") or "OCR route degraded."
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
        return _call_openai_chat_json(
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


def build_structured_preprocess_provider_context(
    config: dict[str, Any] | None = None,
    *,
    l1_timeout_sec: int | None = None,
    visual_timeout_sec: int | None = None,
) -> StructuredPreprocessProviderContext:
    resolved_config = config or load_config()
    config_groups = dict(resolved_config.get("groups") or {})
    l1_group = dict(config_groups.get("L1") or {})
    l1_route = (
        build_llm_tier_route("L1", l1_group)
        if l1_group.get("live_ready")
        else _degraded_l1_route(l1_group)
    )
    ocr_group = dict(config_groups.get("OCR") or {})
    ocr_route = resolve_ocr_route(resolved_config)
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
