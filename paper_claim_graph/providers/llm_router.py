from __future__ import annotations

from typing import Any

from paper_claim_graph.config import describe_provider_sdk


LLM_PRIORITY = ["L2", "L1"]


def build_llm_tier_route(provider_tier: str, payload: dict[str, Any]) -> dict[str, Any]:
    sdk = describe_provider_sdk(payload)
    return {
        "provider_tier": provider_tier,
        "provider": payload["provider"] or provider_tier.lower(),
        "model": payload["model"],
        "model_role": provider_tier,
        "config_source": payload.get("config_source", "none"),
        "configured": True,
        "degraded": False,
        "mode": "live-llm",
        "sdk_family": sdk["sdk_family"],
        "sdk_reason": sdk["sdk_reason"],
        "request_mode": sdk["request_mode"],
        "request_path": sdk["request_path"],
        "transport_surface": sdk.get("transport_surface", "none/none"),
        "reason": f"Live LLM route is available via {sdk['sdk_family']}.",
    }


def resolve_llm_route(config: dict[str, Any]) -> dict[str, Any]:
    incomplete_tiers: list[str] = []
    for tier in LLM_PRIORITY:
        payload = config["groups"][tier]
        if payload["live_ready"]:
            return build_llm_tier_route(tier, payload)
        if payload["configured"]:
            incomplete_tiers.append(tier)
    missing_reason = (
        f"Incomplete live LLM config for {', '.join(incomplete_tiers)}."
        if incomplete_tiers
        else "No live LLM provider configured via L1/L2 env, repo credentials, or private config."
    )
    return {
        "provider_tier": "heuristic",
        "provider": "none-configured",
        "model": "",
        "configured": False,
        "degraded": True,
        "mode": "heuristic-fallback",
        "sdk_family": "none",
        "sdk_reason": "No live LLM route selected.",
        "request_mode": "none",
        "request_path": "",
        "transport_surface": "none/none",
        "config_source": "none",
        "reason": missing_reason,
    }
