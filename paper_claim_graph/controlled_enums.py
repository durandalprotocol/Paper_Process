from __future__ import annotations

import re
from typing import Any


ALLOWED_CLAIM_TYPES = {
    "efficacy",
    "safety",
    "mechanism",
    "comparison",
    "prognostic",
    "epidemiological",
    "limitation",
    "gap",
    "methodological",
}
ALLOWED_DIRECTIONS = {"positive", "negative", "neutral", "mixed"}
ALLOWED_STRENGTHS = {"strong", "moderate", "weak", "mixed", "preliminary"}
ALLOWED_SIG_FLAGS = {
    "significant",
    "non_significant",
    "not_reported",
    "not_applicable",
    "mixed",
}
ALLOWED_ENTITY_TYPES = {"drug", "drug_class", "outcome", "population"}

_COMPARATOR_RE = re.compile(r"\b(vs\.?|versus|compared with|than|relative to)\b", re.I)
_MECHANISM_RE = re.compile(
    r"\b(mechanis|pathway|receptor|mediat|biolog|signal)\b", re.I
)
_LIMITATION_RE = re.compile(
    r"\b(limitation|risk of bias|uncertain|insufficient evidence|too short|internal inconsistency|methodological limitations?)\b",
    re.I,
)
_GAP_RE = re.compile(
    r"\b(no studies|remain unknown|remains unknown|further research|require clinical validation|evidence gap|no previous synthesis)\b",
    re.I,
)
_METHODOLOGICAL_RE = re.compile(
    r"\b(post hoc|post-hoc|subgroup analysis|secondary analysis|surrogate|interaction|sensitivity analysis|meta-analysis)\b",
    re.I,
)
_PROGNOSTIC_RE = re.compile(
    r"\b(predict|predictor|prognos|risk of|mortality|survival|hazard|associated with)\b",
    re.I,
)
_POSITIVE_RE = re.compile(
    r"\b(improv|higher|increase|greater benefit|better|reduc(?:ed|tion) .* risk|lower .* incidence)\b",
    re.I,
)
_NEGATIVE_RE = re.compile(
    r"\b(lower|decrease|worse|harm|adverse|less effective)\b", re.I
)
_NEUTRAL_RE = re.compile(
    r"\b(no difference|no significant|not significant|little to no|uncertain|mixed results)\b",
    re.I,
)
_VERY_STRONG_P_RE = re.compile(r"p\s*[<=>]\s*\.?(?:0001|001|01)\b", re.I)


def _text(*parts: Any) -> str:
    return " ".join(str(part or "") for part in parts if str(part or "")).strip()


def normalize_claim_type(value: Any, *, text: str = "") -> str:
    normalized = str(value or "").strip().lower().replace("-", "_")
    if normalized in ALLOWED_CLAIM_TYPES:
        return normalized
    if normalized == "ranking":
        return "comparison"
    if normalized in {"observation", "observational", "association", "associated"}:
        normalized = ""
    if normalized in {"method", "methods"}:
        return "methodological"
    if normalized in {"limitation", "limitations"}:
        return "limitation"
    lower = text.lower()
    if _LIMITATION_RE.search(lower):
        return "limitation"
    if _GAP_RE.search(lower):
        return "gap"
    if _MECHANISM_RE.search(lower):
        return "mechanism"
    if _COMPARATOR_RE.search(lower) or "sucra" in lower or "rank" in lower:
        return "comparison"
    if _METHODOLOGICAL_RE.search(lower):
        return "methodological"
    if _PROGNOSTIC_RE.search(lower):
        return "prognostic"
    if (
        "safety" in lower
        or "adverse" in lower
        or "infection" in lower
        or "harm" in lower
    ):
        return "safety"
    if any(
        token in lower
        for token in ["effective", "efficacy", "improved", "benefit", "reduced"]
    ):
        return "efficacy"
    return "epidemiological"


def normalize_direction(value: Any, *, text: str = "") -> str:
    normalized = str(value or "").strip().lower().replace("_", "-")
    mapping = {
        "positive": "positive",
        "negative": "negative",
        "neutral": "neutral",
        "mixed": "mixed",
        "increase": "positive",
        "increased": "positive",
        "improved": "positive",
        "better": "positive",
        "decrease": "negative",
        "decreased": "negative",
        "lower": "negative",
        "reduced": "negative",
    }
    if normalized in mapping:
        return mapping[normalized]
    lower = text.lower()
    if "mixed" in lower:
        return "mixed"
    if _NEUTRAL_RE.search(lower):
        return "neutral"
    if _NEGATIVE_RE.search(lower):
        return "negative"
    if _POSITIVE_RE.search(lower):
        return "positive"
    return "neutral"


def normalize_sig_flag(value: Any, *, claim_type: str, text: str = "") -> str:
    normalized = str(value or "").strip().lower()
    mapping = {
        "significant": "significant",
        "yes": "significant",
        "true": "significant",
        "non_significant": "non_significant",
        "not_significant": "non_significant",
        "no": "non_significant",
        "false": "non_significant",
        "mixed": "mixed",
        "not_reported": "not_reported",
        "no_stats": "not_reported",
        "unknown": "not_reported",
        "": "not_reported",
    }
    if normalized in mapping:
        candidate = mapping[normalized]
    else:
        lower = text.lower()
        if re.search(r"\bp\s*[<=>]\s*0?\.0*[1-4]\b", lower):
            candidate = "significant"
        elif "not significant" in lower or "no significant" in lower:
            candidate = "non_significant"
        else:
            candidate = "not_reported"
    if candidate == "not_reported" and claim_type in {
        "limitation",
        "gap",
        "methodological",
        "mechanism",
    }:
        return "not_applicable"
    return candidate


def normalize_strength(
    value: Any,
    *,
    sig_flag: str,
    claim_type: str,
    text: str = "",
) -> str:
    normalized = str(value or "").strip().lower()
    if normalized in ALLOWED_STRENGTHS:
        return normalized
    if normalized.isdigit():
        numeric = int(normalized)
        if numeric >= 4:
            return "strong"
        if numeric == 3:
            return "moderate"
        return "weak"
    mapping = {
        "significant": "moderate",
        "suggestive": "preliminary",
        "tentative": "preliminary",
        "small-to-medium": "preliminary",
        "small_to_medium": "preliminary",
        "exploratory": "preliminary",
        "hypothesis_generating": "preliminary",
    }
    if normalized in mapping:
        return mapping[normalized]
    lower = text.lower()
    if sig_flag == "mixed":
        return "mixed"
    if sig_flag == "significant":
        if _VERY_STRONG_P_RE.search(lower) and claim_type in {
            "efficacy",
            "comparison",
            "safety",
            "prognostic",
        }:
            return "strong"
        return "moderate"
    if sig_flag == "non_significant":
        return "weak"
    if claim_type in {"gap", "methodological", "mechanism"}:
        return "preliminary"
    return "preliminary"


def normalize_claim_enums(claim: dict[str, Any]) -> dict[str, Any]:
    projected = dict(claim)
    context = _text(projected.get("claim_text"), projected.get("exact_quote"))
    claim_type = normalize_claim_type(projected.get("claim_type"), text=context)
    sig_flag = normalize_sig_flag(
        projected.get("sig_flag"), claim_type=claim_type, text=context
    )
    projected["claim_type"] = claim_type
    projected["direction"] = normalize_direction(
        projected.get("direction"), text=context
    )
    projected["sig_flag"] = sig_flag
    projected["strength"] = normalize_strength(
        projected.get("strength"),
        sig_flag=sig_flag,
        claim_type=claim_type,
        text=_text(
            context, " ".join(str(item) for item in projected.get("stats", []) or [])
        ),
    )
    return projected


def normalize_entity_type(value: Any) -> str:
    normalized = str(value or "").strip().lower().replace("-", "_")
    mapping = {
        "drug": "drug",
        "drug_class": "drug_class",
        "drugclass": "drug_class",
        "outcome": "outcome",
        "population": "population",
        "metric": "outcome",
        "metrics": "outcome",
    }
    return mapping.get(normalized, "")
