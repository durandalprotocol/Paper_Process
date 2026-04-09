from __future__ import annotations

from typing import Any


def _evidence_type(claim: dict[str, Any], chunk: dict[str, Any]) -> str:
    if chunk["source_type"] == "table":
        return "tabular"
    if chunk["source_type"] == "figure":
        return "figure"
    if claim.get("stats"):
        return "statistical"
    if "[" in claim.get("claim_text", "") and "]" in claim.get("claim_text", ""):
        return "citation"
    if claim.get("section_type") in {"DISCUSSION", "INTRO"}:
        return "logical"
    return "empirical"


def _evidence_strength(claim: dict[str, Any], evidence_type: str) -> int:
    stats = " ".join(claim.get("stats", []))
    if evidence_type == "statistical" and "P<" in stats:
        return 4
    if evidence_type == "statistical" and "P=" in stats:
        return 2
    if evidence_type == "logical":
        return 3
    if evidence_type == "citation":
        return 2
    mapping = {"strong": 5, "moderate": 4, "weak": 2}
    return mapping.get(claim.get("strength", "weak"), 2)


def extract_evidences(
    claims: dict[str, Any],
    chunks: dict[str, Any],
    paper_id: str,
    run_id: str,
    generated_at: str,
) -> dict[str, Any]:
    chunk_lookup = {item["chunk_id"]: item for item in chunks["items"]}
    items: list[dict[str, Any]] = []
    for index, claim in enumerate(claims["items"], start=1):
        chunk = chunk_lookup[claim["chunk_id"]]
        evidence_type = _evidence_type(claim, chunk)
        strength = _evidence_strength(claim, evidence_type)
        items.append(
            {
                "evidence_id": f"{paper_id}:evidence:{index:03d}",
                "claim_id": claim["claim_id"],
                "chunk_id": claim["chunk_id"],
                "section_id": claim.get("section_id"),
                "text_span": claim.get("exact_quote") or chunk["text"][:600],
                "exact_quote": claim.get("exact_quote") or chunk["text"][:600],
                "stance": "support",
                "type": evidence_type,
                "strength": strength,
                "char_start": claim.get("char_start", 0),
                "char_end": claim.get("char_end", len(claim.get("exact_quote") or "")),
                "location_hint": chunk["source_ref"].get("section_id")
                or chunk["source_ref"].get("table_id")
                or chunk["source_ref"].get("figure_id")
                or "unknown",
                "confidence": round(min(0.99, 0.35 + (strength * 0.12)), 3),
            }
        )
    return {
        "run_id": run_id,
        "paper_id": paper_id,
        "phase": "phase1",
        "generated_at": generated_at,
        "items": items,
        "summary": {
            "evidence_count": len(items),
            "by_type": {
                evidence_type: sum(1 for item in items if item["type"] == evidence_type)
                for evidence_type in sorted({item["type"] for item in items})
            },
        },
    }
