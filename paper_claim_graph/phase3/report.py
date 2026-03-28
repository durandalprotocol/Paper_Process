from __future__ import annotations

import re
from typing import Any

from paper_claim_graph.providers.gemini_native import (
    call_chat_json as call_gemini_chat_json,
)
from paper_claim_graph.providers.llm_router import build_llm_tier_route
from paper_claim_graph.providers.openai_compatible import (
    call_chat_json as call_openai_chat_json,
)


def _report_system_prompt() -> str:
    return (
        "You produce concise scientific controversy summaries. "
        "Return exactly one JSON object and nothing else."
    )


def _report_prompt(cluster: dict[str, Any]) -> str:
    return (
        "Return JSON only with keys: topic, side_a, side_b, possible_reasons, severity. "
        "side_a and side_b must each contain claim, papers, key_evidence, confidence. "
        "possible_reasons must contain at least one item and every item must be specific.\n\n"
        f"cluster_representative={cluster['representative']}\n"
        f"cross_paper_stats={cluster['cross_paper_stats']}\n"
        f"by_paper={cluster['by_paper']}"
    )


def _call_live_report_json(
    route: dict[str, Any],
    provider_group: dict[str, Any],
    prompt: str,
    *,
    timeout_sec: int,
) -> tuple[Any, dict[str, Any]]:
    if route.get("sdk_family") == "gemini-native":
        return call_gemini_chat_json(
            provider_group,
            system_prompt=_report_system_prompt(),
            user_content=prompt,
            json_mode=True,
            temperature=0.0,
            max_tokens=900,
            timeout=timeout_sec,
        )
    return call_openai_chat_json(
        provider_group,
        system_prompt=_report_system_prompt(),
        user_content=prompt,
        expected_json_keys=(
            "topic",
            "side_a",
            "side_b",
            "possible_reasons",
            "severity",
        ),
        json_mode=True,
        temperature=0.0,
        max_tokens=900,
        timeout=timeout_sec,
    )


def _heuristic_controversy(cluster: dict[str, Any]) -> dict[str, Any]:
    agree_side = next(
        (item for item in cluster.get("by_paper", []) if item.get("stance") == "AGREE"),
        None,
    )
    contradict_side = next(
        (
            item
            for item in cluster.get("by_paper", [])
            if item.get("stance") == "CONTRADICT"
        ),
        None,
    )
    if not agree_side or not contradict_side:
        return {}
    return {
        "topic": cluster["representative"],
        "side_a": {
            "claim": agree_side["claim_text"],
            "papers": [agree_side["paper_id"]],
            "key_evidence": agree_side["evidences"][0]["quote"]
            if agree_side.get("evidences")
            else agree_side["exact_quote"],
            "confidence": agree_side["local_confidence"],
        },
        "side_b": {
            "claim": contradict_side["claim_text"],
            "papers": [contradict_side["paper_id"]],
            "key_evidence": contradict_side["evidences"][0]["quote"]
            if contradict_side.get("evidences")
            else contradict_side["exact_quote"],
            "confidence": contradict_side["local_confidence"],
        },
        "possible_reasons": [
            "Different study populations, comparators, or baseline severity may explain the conflicting result.",
            "The contradiction may also reflect non-significant intervals or a ranking claim that refines rather than fully overturns the comparator claim.",
        ],
        "severity": "high"
        if cluster["type"] in {"efficacy", "comparison", "ranking"}
        else "medium",
        "degraded": True,
    }


def build_report(
    run_id: str,
    generated_at: str,
    clusters: dict[str, Any],
    config_groups: dict[str, dict[str, Any]] | None = None,
    report_timeout_sec: int = 90,
) -> dict[str, Any]:
    route = {
        "provider_tier": "heuristic",
        "mode": "not-triggered",
        "degraded": False,
        "attempted_live_calls": 0,
        "successful_live_calls": 0,
        "failed_live_calls": 0,
    }
    live_l2 = (config_groups or {}).get("L2", {})
    controversies = []
    for cluster in clusters.get("clusters", []):
        if not cluster.get("cross_paper_stats", {}).get("is_controversial"):
            continue
        controversy = _heuristic_controversy(cluster)
        if not controversy:
            continue
        if live_l2.get("live_ready"):
            live_route = build_llm_tier_route("L2", live_l2)
            route["attempted_live_calls"] += 1
            try:
                payload, _meta = _call_live_report_json(
                    live_route,
                    live_l2,
                    _report_prompt(cluster),
                    timeout_sec=report_timeout_sec,
                )
                controversy = {
                    "topic": re.sub(
                        r"\s+", " ", str(payload.get("topic") or controversy["topic"])
                    ).strip(),
                    "side_a": payload.get("side_a") or controversy["side_a"],
                    "side_b": payload.get("side_b") or controversy["side_b"],
                    "possible_reasons": [
                        re.sub(r"\s+", " ", str(item)).strip()
                        for item in payload.get("possible_reasons", [])
                        if str(item).strip()
                    ]
                    or controversy["possible_reasons"],
                    "severity": str(payload.get("severity") or controversy["severity"]),
                    "degraded": False,
                }
                route["successful_live_calls"] += 1
                route["provider_tier"] = "L2"
                route["mode"] = "live-llm"
            except Exception:
                route["failed_live_calls"] += 1
        controversies.append(
            {
                "controversy_id": len(controversies) + 1,
                **controversy,
            }
        )
    degraded = any(item.get("degraded") for item in controversies)
    quality_flag = None
    notes = [
        "Phase3 only reports cross-paper synthesis clusters that remain schema-valid after Phase2 gating.",
    ]
    if not controversies:
        notes.append(
            "No cross-paper controversy cluster was detected in the selected run."
        )
    if degraded:
        quality_flag = "degraded_controversy"
        route["degraded"] = True
        notes.append(
            "At least one controversy used degraded heuristic synthesis because L3 generation did not complete."
        )
    return {
        "run_id": run_id,
        "phase": "phase3",
        "generated_at": generated_at,
        "route": route,
        "degraded": route["degraded"],
        "quality_flag": quality_flag,
        "controversies": controversies,
        "notes": notes,
        "summary": {
            "controversy_count": len(controversies),
            "degraded_count": sum(1 for item in controversies if item.get("degraded")),
        },
    }
