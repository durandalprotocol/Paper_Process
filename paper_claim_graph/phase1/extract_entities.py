from __future__ import annotations

from collections import defaultdict
import re
from typing import Any


GENERIC_REJECTS = {
    "weight",
    "loss",
    "lower",
    "higher",
    "research",
    "study",
    "open access",
    "highlights",
    "creative commons",
    "star★methods",
    "funding information",
    "abstract",
    "1. introduction",
    "2. materials and methods",
    "2.1. study design",
    "2.2. data collection",
    "2.3. statistical analysis",
    "2.4. ethics",
}
ENTITY_TYPE_MAP = {
    "GLP-1 receptor agonists": "Drug_class",
    "tirzepatide": "Drug",
    "semaglutide": "Drug",
    "liraglutide": "Drug",
    "retatrutide": "Drug",
    "mazdutide": "Drug",
    "dulaglutide": "Drug",
    "empagliflozin": "Drug",
    "sitagliptin": "Drug",
    "placebo": "Drug",
    "weight loss": "Metric",
    "BMI": "Metric",
    "HbA1c": "Metric",
    "OR": "Metric",
    "HR": "Metric",
    "SUCRA": "Metric",
    "I²": "Metric",
    "T2D": "Population",
    "obesity": "Population",
    "PCOS": "Population",
    "RCT": "Design",
    "systematic review": "Design",
    "network meta-analysis": "Design",
}


def _normalize_entity(name: str) -> str:
    lowered = re.sub(r"\s+", " ", name.strip().lower())
    if not lowered:
        return ""
    for drug in [
        "tirzepatide",
        "semaglutide",
        "liraglutide",
        "retatrutide",
        "mazdutide",
        "dulaglutide",
        "empagliflozin",
        "sitagliptin",
        "placebo",
    ]:
        if re.fullmatch(rf"{re.escape(drug)}(?:\s+\d+(?:\.\d+)?\s*mg)?", lowered):
            return drug
    if lowered in {"glp-1", "glp-1 ra", "glp-1 ras", "glp-1 receptor agonist"}:
        return "GLP-1 receptor agonists"
    if lowered in {"weight reduction", "reduced weight"}:
        return "weight loss"
    if lowered in {"body mass index"}:
        return "BMI"
    if lowered in {"glycated hemoglobin"}:
        return "HbA1c"
    if lowered in {"type 2 diabetes", "type-2 diabetes"}:
        return "T2D"
    if lowered == "i2":
        return "I²"
    for canonical in ENTITY_TYPE_MAP:
        if lowered == canonical.lower():
            return canonical
    return lowered


def _reject_entity(name: str, headings: set[str], title: str) -> bool:
    lowered = name.lower()
    if not lowered or lowered in headings or lowered in GENERIC_REJECTS:
        return True
    if lowered.endswith("-") or lowered == "glp-":
        return True
    if title and len(lowered) > 50 and lowered == title.lower():
        return True
    return False


def _collect_claim_entities(claim: dict[str, Any]) -> list[str]:
    entities = list(claim.get("drugs", []))
    text = claim.get("claim_text", "")
    if "weight loss" in text.lower():
        entities.append("weight loss")
    if "obesity" in text.lower():
        entities.append("obesity")
    if any(token in text for token in ["OR", "odds ratio"]):
        entities.append("OR")
    if "SUCRA" in text:
        entities.append("SUCRA")
    if "I²" in text:
        entities.append("I²")
    if "network meta-analysis" in text.lower():
        entities.append("network meta-analysis")
    if "RCT" in text or "randomized controlled trial" in text.lower():
        entities.append("RCT")
    if "T2D" in text or "type 2 diabetes" in text.lower():
        entities.append("T2D")
    if "PCOS" in text:
        entities.append("PCOS")
    return entities


def extract_entities(
    claims: dict[str, Any],
    sections: dict[str, Any],
    paper_id: str,
    run_id: str,
    generated_at: str,
) -> dict[str, Any]:
    linked_claims: defaultdict[str, list[str]] = defaultdict(list)
    surface_forms: defaultdict[str, set[str]] = defaultdict(set)
    headings = {str(item.get("heading_norm") or "") for item in sections["items"]}
    title = sections["items"][0].get("heading", "") if sections["items"] else ""
    for claim in claims["items"]:
        for surface in _collect_claim_entities(claim):
            canonical = _normalize_entity(surface)
            if _reject_entity(canonical, headings, title):
                continue
            linked_claims[canonical].append(claim["claim_id"])
            surface_forms[canonical].add(surface)

    ordered_entities = sorted(
        surface_forms,
        key=lambda item: (-len(set(linked_claims[item])), item.lower()),
    )
    items: list[dict[str, Any]] = []
    for index, canonical in enumerate(ordered_entities[:20], start=1):
        items.append(
            {
                "entity_id": f"{paper_id}:entity:{index:03d}",
                "canonical_name": canonical,
                "entity_type": ENTITY_TYPE_MAP.get(canonical, "Concept"),
                "surface_forms": sorted(surface_forms[canonical]),
                "linked_claim_ids": sorted(set(linked_claims.get(canonical, []))),
                "frequency": int(len(linked_claims.get(canonical, []))),
            }
        )
    return {
        "run_id": run_id,
        "paper_id": paper_id,
        "phase": "phase1",
        "generated_at": generated_at,
        "items": items,
        "summary": {
            "entity_count": len(items),
            "rejected_entity_count": 0,
        },
    }
