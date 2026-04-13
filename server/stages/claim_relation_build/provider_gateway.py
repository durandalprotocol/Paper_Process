from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Any


class ProviderCallError(RuntimeError):
    pass


def _sanitize_provider_detail(value: str) -> str:
    return value


def _degraded_l2_route(group_payload: dict[str, Any]) -> dict[str, Any]:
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
        "degraded": True,
        "mode": "structured-fallback",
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
        "degraded": bool(route.get("degraded")),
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

    def call_l2_json(self, **_: Any) -> tuple[Any, dict[str, Any]]:
        raise ProviderCallError(self.l2_route.get("reason") or "L2 route degraded.")


def build_claim_relation_provider_context(
    config: dict[str, Any] | None = None,
    *,
    l2_timeout_sec: int | None = None,
) -> ClaimRelationBuildProviderContext:
    resolved_config = config or {
        "groups": {
            "L2": {
                "provider": str(
                    os.environ.get("ARCHITECT_ADDITION_L2_PROVIDER")
                    or "none-configured"
                ),
                "model": str(os.environ.get("ARCHITECT_ADDITION_L2_MODEL") or ""),
                "live_ready": False,
                "configured": False,
                "config_source": "server_env",
            }
        }
    }
    config_groups = dict(resolved_config.get("groups") or {})
    l2_group = dict(config_groups.get("L2") or {})
    l2_route = _degraded_l2_route(l2_group)
    return ClaimRelationBuildProviderContext(
        config_groups=config_groups,
        l2_group=l2_group,
        l2_route=l2_route,
        l2_timeout_sec=max(1, int(l2_timeout_sec or 90)),
    )


def sanitized_provider_error(exc: Exception) -> str:
    return _sanitize_provider_detail(str(exc)) or exc.__class__.__name__
