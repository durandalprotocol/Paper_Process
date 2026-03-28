from __future__ import annotations

from typing import Any

from paper_claim_graph.config import describe_provider_sdk


def resolve_ocr_route(config: dict[str, Any]) -> dict[str, Any]:
    payload = config["groups"]["OCR"]
    if payload["live_ready"]:
        sdk = describe_provider_sdk(payload)
        return {
            "provider_tier": "OCR",
            "provider": payload["provider"] or "ocr",
            "model": payload["model"],
            "config_source": payload.get("config_source", "none"),
            "configured": True,
            "degraded": False,
            "mode": "live-vision",
            "sdk_family": sdk["sdk_family"],
            "sdk_reason": sdk["sdk_reason"],
            "request_mode": sdk["request_mode"],
            "request_path": sdk["request_path"],
            "reason": f"Live OCR/vision route is available via {sdk['sdk_family']}.",
        }
    return {
        "provider_tier": "OCR",
        "provider": "none-configured",
        "model": "",
        "config_source": "none",
        "configured": False,
        "degraded": True,
        "mode": "layout-only",
        "sdk_family": "none",
        "sdk_reason": "No live OCR route selected.",
        "request_mode": "none",
        "request_path": "",
        "reason": "No live OCR provider configured; phase0 uses existing parse outputs only.",
    }
