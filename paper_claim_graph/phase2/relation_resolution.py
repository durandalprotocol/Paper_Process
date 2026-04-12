from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
import os
from typing import Any

from paper_claim_graph.controlled_enums import ALLOWED_CLAIM_TYPES
from paper_claim_graph.providers.gemini_native import (
    call_chat_json as call_gemini_chat_json,
)
from paper_claim_graph.providers.llm_router import build_llm_tier_route
from paper_claim_graph.providers.openai_compatible import (
    ProviderCallError,
    call_chat_json as call_openai_chat_json,
)
from paper_claim_graph.relation_contract import (
    RELATION_AUTHORITY_LANE_DEFAULTS as SHARED_RELATION_AUTHORITY_LANE_DEFAULTS,
    build_claim_record as shared_build_claim_record,
    claim_has_population_profile_surface as shared_claim_has_population_profile_surface,
    extract_relation_semantics as shared_extract_relation_semantics,
)

VALID_RELATIONS = {"AGREE", "CONTRADICT", "REFINE", "INDEPENDENT"}
RELATION_AUTHORITY_LANE_DEFAULTS = {
    "authoritative_included": {
        "relation_authority_included": True,
        "relation_authority_phase2_reviewable": True,
        "relation_authority_category": "authoritative_included",
    },
    "triage_reviewable": {
        "relation_authority_included": False,
        "relation_authority_phase2_reviewable": True,
        "relation_authority_category": "needs_authoritative_triage",
    },
    "excluded": {
        "relation_authority_included": False,
        "relation_authority_phase2_reviewable": False,
        "relation_authority_category": "excluded",
    },
}
DEFAULT_L2_RELATION_PARALLELISM = max(
    1, int(os.environ.get("PAPER_CLAIM_GRAPH_L2_RELATION_PARALLELISM") or 64)
)
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "been",
    "by",
    "for",
    "from",
    "has",
    "have",
    "in",
    "into",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "than",
    "that",
    "the",
    "their",
    "these",
    "this",
    "those",
    "to",
    "vs",
    "versus",
    "was",
    "were",
    "with",
}
GENERIC_TOKENS = {
    "agent",
    "agents",
    "clinical",
    "compared",
    "comparison",
    "confidence",
    "demonstrated",
    "drug",
    "drugs",
    "effective",
    "effectiveness",
    "efficacy",
    "group",
    "groups",
    "higher",
    "improved",
    "improves",
    "improving",
    "increase",
    "increased",
    "increases",
    "likelihood",
    "loss",
    "lower",
    "management",
    "medication",
    "medications",
    "meta",
    "odds",
    "outcome",
    "participants",
    "placebo",
    "positive",
    "probability",
    "ratio",
    "ranked",
    "receptor",
    "reduced",
    "reducing",
    "reduction",
    "result",
    "results",
    "review",
    "score",
    "significant",
    "significantly",
    "study",
    "surface",
    "systematic",
    "therapeutic",
    "therapy",
    "treatment",
    "trials",
    "used",
    "using",
    "weight",
}
DRUG_ALIASES = {
    "anti obesity medications": "anti-obesity medications",
    "anti-obesity medications": "anti-obesity medications",
    "anti-obesity medicine": "anti-obesity medications",
    "bupropion": "bupropion",
    "bupropion-naltrexone": "bupropion/naltrexone",
    "bupropion plus naltrexone": "bupropion/naltrexone",
    "dapaglifozin": "dapagliflozin",
    "dapagliflozin": "dapagliflozin",
    "dulaglutide": "dulaglutide",
    "empagliflozine": "empagliflozin",
    "empagliflozin": "empagliflozin",
    "glp-1": "GLP-1 receptor agonists",
    "glp-1 agonists": "GLP-1 receptor agonists",
    "glp-1 based agents": "GLP-1 receptor agonists",
    "glp-1-based agents": "GLP-1 receptor agonists",
    "glp-1 ras": "GLP-1 receptor agonists",
    "glp-1 ra": "GLP-1 receptor agonists",
    "glp-1 receptor agonist": "GLP-1 receptor agonists",
    "glp-1 receptor agonists": "GLP-1 receptor agonists",
    "liraglutide": "liraglutide",
    "mazdutide": "mazdutide",
    "naltrexone": "naltrexone",
    "naltrexone plus bupropion": "bupropion/naltrexone",
    "obesity medications": "anti-obesity medications",
    "obesity medicine": "anti-obesity medications",
    "semaglutide": "semaglutide",
    "setmelanotide": "setmelanotide",
    "sglt2": "SGLT2 inhibitors",
    "sglt2 inhibitor": "SGLT2 inhibitors",
    "sglt2 inhibitors": "SGLT2 inhibitors",
    "tirzepatide": "tirzepatide",
}
DRUG_TEXT_PATTERNS = {
    "anti-obesity medications": re.compile(
        r"\b(?:anti[\s\-]?obesity|obesity) medications?\b", re.IGNORECASE
    ),
    "bupropion": re.compile(r"\bbupropion\b", re.IGNORECASE),
    "bupropion/naltrexone": re.compile(
        r"\b(?:naltrexone\s*(?:plus|/|with|-)?\s*bupropion|bupropion\s*(?:plus|/|with|-)?\s*naltrexone)\b",
        re.IGNORECASE,
    ),
    "dapagliflozin": re.compile(r"\bdapagliflozin\b", re.IGNORECASE),
    "dulaglutide": re.compile(r"\bdulaglutide\b", re.IGNORECASE),
    "empagliflozin": re.compile(r"\bempagliflozin\b", re.IGNORECASE),
    "SGLT2 inhibitors": re.compile(r"\bsglt2(?:[\s\-]?inhibitors?)?\b", re.IGNORECASE),
    "GLP-1 receptor agonists": re.compile(
        r"\bglp[\s\-]?1(?:\s+receptor\s+agonists?|\s+ras?|\s+based\s+agents?)?\b",
        re.IGNORECASE,
    ),
    "liraglutide": re.compile(r"\bliraglutide\b", re.IGNORECASE),
    "mazdutide": re.compile(r"\bmazdutide\b", re.IGNORECASE),
    "naltrexone": re.compile(r"\bnaltrexone\b", re.IGNORECASE),
    "placebo": re.compile(r"\bplacebo\b", re.IGNORECASE),
    "semaglutide": re.compile(r"\bsemaglutide\b", re.IGNORECASE),
    "setmelanotide": re.compile(r"\bsetmelanotide\b", re.IGNORECASE),
    "tirzepatide": re.compile(r"\btirzepatide\b", re.IGNORECASE),
}
THERAPY_CLASS_EXPANSIONS = {
    "anti-obesity medications": ["anti-obesity medications"],
    "bupropion": ["anti-obesity medications"],
    "bupropion/naltrexone": ["anti-obesity medications"],
    "dapagliflozin": ["SGLT2 inhibitors"],
    "dulaglutide": ["GLP-1 receptor agonists", "anti-obesity medications"],
    "empagliflozin": ["SGLT2 inhibitors"],
    "liraglutide": ["GLP-1 receptor agonists", "anti-obesity medications"],
    "mazdutide": ["anti-obesity medications"],
    "naltrexone": ["anti-obesity medications"],
    "semaglutide": ["GLP-1 receptor agonists", "anti-obesity medications"],
    "setmelanotide": ["anti-obesity medications"],
    "tirzepatide": ["anti-obesity medications"],
}
THEME_BUCKETS = {
    "agent_superiority",
    "blood_pressure_control",
    "cardiac_structure",
    "cardiometabolic_benefit",
    "cardiovascular_events",
    "diabetes_remission",
    "hepatic_response",
    "functional_capacity",
    "glycemic_control",
    "infection_outcomes",
    "limitation_signal",
    "mechanism",
    "medication_adherence",
    "medication_beliefs",
    "quality_of_life",
    "safety_signal",
    "stroke_outcomes",
    "weight_loss_effect",
    "weight_loss_vs_placebo",
}
GENERIC_THEME_BUCKETS = {
    "among",
    "after",
    "according",
    "across",
    "all",
    "analysis",
    "analyses",
    "between",
    "efficacy",
    "results",
    "study",
}
GENERIC_REVIEW_TOPICS = {
    "heart_failure",
    "diabetes",
    "chronic_kidney_disease",
    "cardiovascular_disease",
    "obesity",
}
OUTCOME_ANCHOR_PATTERNS = {
    "adherence": re.compile(r"\badherence\b", re.IGNORECASE),
    "adverse_events": re.compile(
        r"adverse events?|adverse effects?|tolerability|treatment-emergent adverse|\bteae\b|\btrae\b|\bae\b|discontinuation due to adverse|withdrawn due to|withdrew due to|liver enzyme elevations?|nausea|vomiting|ectopic pregnancy",
        re.IGNORECASE,
    ),
    "blood_pressure": re.compile(
        r"systolic blood pressure|diastolic blood pressure|\bsbp\b|\bdbp\b|blood pressure",
        re.IGNORECASE,
    ),
    "cardiovascular_events": re.compile(
        r"major adverse cardiovascular events|\bmace\b|cardiovascular events?|cardiovascular death|myocardial infarction",
        re.IGNORECASE,
    ),
    "diabetes_remission": re.compile(r"\bremission\b", re.IGNORECASE),
    "fibrosis": re.compile(
        r"\bfibrosis\b|steatohepatitis|\bmash\b|\bnash\b", re.IGNORECASE
    ),
    "medication_beliefs": re.compile(
        r"medication (?:concerns?|beliefs?|necessity)", re.IGNORECASE
    ),
    "heart_rate": re.compile(r"heart rate|\bhr\b", re.IGNORECASE),
    "lipids": re.compile(
        r"\bldl\b|ldl-c|cholesterol|triglycerides?|lipid", re.IGNORECASE
    ),
    "stroke": re.compile(r"\bstroke\b|\btia\b", re.IGNORECASE),
    "bleeding": re.compile(
        r"\bbleeding\b|\bhaemorrhage\b|\bhemorrhage\b", re.IGNORECASE
    ),
    "infection": re.compile(r"\binfection\b|\bfungal\b", re.IGNORECASE),
    "functional_capacity": re.compile(
        r"\b6mwt\b|6-minute walk|walk distance", re.IGNORECASE
    ),
    "quality_of_life": re.compile(r"\bkccq\b|quality of life", re.IGNORECASE),
    "cardiac_structure": re.compile(
        r"\blvmi\b|\blv-gls\b|left ventricular mass|global longitudinal strain",
        re.IGNORECASE,
    ),
    "insulin_resistance": re.compile(r"insulin resistance", re.IGNORECASE),
    "glycemic_control": re.compile(
        r"\bhba1c\b|\bglycemic\b|\bglucose\b", re.IGNORECASE
    ),
    "weight_loss": re.compile(
        r"weight loss|weight reduction|reduce weight|reduced weight|lost(?:\s+\w+){0,3}\s+weight|body weight|\bbmi\b|obesity",
        re.IGNORECASE,
    ),
}
TOPIC_TERM_PATTERNS = {
    "heart_failure": re.compile(
        r"heart failure|hf\b|preserved-hf|define-hf", re.IGNORECASE
    ),
    "chronic_kidney_disease": re.compile(
        r"\bckd\b|chronic kidney disease|kidney failure|hemodialysis|peritoneal dialysis",
        re.IGNORECASE,
    ),
    "cardiovascular_disease": re.compile(
        r"cardiovascular disease|\bcvd\b|cardiometabolic|atherosclerotic",
        re.IGNORECASE,
    ),
    "diabetes": re.compile(r"type 2 diabetes|\bt2d\b|diabetes", re.IGNORECASE),
    "obesity": re.compile(r"overweight|obesity|body mass index|\bbmi\b", re.IGNORECASE),
    "stroke": re.compile(
        r"minor stroke|ischemic stroke|\btia\b|transient ischemic", re.IGNORECASE
    ),
    "insulin_resistance": re.compile(r"insulin resistance", re.IGNORECASE),
    "antiplatelet_therapy": re.compile(
        r"ticagrelor|clopidogrel|dual antiplatelet", re.IGNORECASE
    ),
    "kidney_transplant": re.compile(
        r"kidney transplantation|transplant", re.IGNORECASE
    ),
    "mash": re.compile(r"\bmash\b|\bnash\b|steatohepatitis|fibrosis", re.IGNORECASE),
    "medication_adherence": re.compile(
        r"adherence|medication adherence", re.IGNORECASE
    ),
    "quality_of_life": re.compile(r"\bkccq\b|quality of life", re.IGNORECASE),
    "cardiac_structure": re.compile(
        r"\blvmi\b|\blv-gls\b|left ventricular mass|global longitudinal strain",
        re.IGNORECASE,
    ),
}
OUTCOME_THEME_MAP = {
    "adherence": "medication_adherence",
    "adverse_events": "safety_signal",
    "blood_pressure": "blood_pressure_control",
    "medication_beliefs": "medication_beliefs",
    "stroke": "stroke_outcomes",
    "bleeding": "safety_signal",
    "cardiovascular_events": "cardiovascular_events",
    "diabetes_remission": "diabetes_remission",
    "fibrosis": "hepatic_response",
    "infection": "infection_outcomes",
    "functional_capacity": "functional_capacity",
    "heart_rate": "blood_pressure_control",
    "lipids": "cardiometabolic_benefit",
    "quality_of_life": "quality_of_life",
    "cardiac_structure": "cardiac_structure",
    "glycemic_control": "glycemic_control",
    "weight_loss": "weight_loss_effect",
}
MIN_RELATION_TOKEN_OVERLAP = float(
    os.environ.get("PAPER_CLAIM_GRAPH_MIN_RELATION_TOKEN_OVERLAP") or 0.12
)
MIN_RELATION_SEQUENCE_SCORE = float(
    os.environ.get("PAPER_CLAIM_GRAPH_MIN_RELATION_SEQUENCE_SCORE") or 0.35
)
MIN_CANDIDATE_SIMILARITY = float(
    os.environ.get("PAPER_CLAIM_GRAPH_MIN_CANDIDATE_SIMILARITY") or 0.7
)
MIN_SHARED_DRUG_CANDIDATE_SIMILARITY = float(
    os.environ.get("PAPER_CLAIM_GRAPH_MIN_SHARED_DRUG_CANDIDATE_SIMILARITY") or 0.06
)
DRUG_ONLY_MIN_TOKEN_OVERLAP = float(
    os.environ.get("PAPER_CLAIM_GRAPH_DRUG_ONLY_MIN_TOKEN_OVERLAP") or 0.2
)
DRUG_ONLY_MIN_SEQUENCE_SCORE = float(
    os.environ.get("PAPER_CLAIM_GRAPH_DRUG_ONLY_MIN_SEQUENCE_SCORE") or 0.45
)
RECOMMENDATION_CLAIM_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"\brecommend(?:ed|ation|ations)?\b",
        r"\bstrong(?:ly)? recommended\b",
        r"\bguideline\b",
    ]
]
METHOD_CLAIM_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"\bestimated sample size\b",
        r"\bsample size\b",
        r"\bprespecified secondary outcomes?\b",
        r"\bprimary endpoint\b",
        r"\bsecondary outcomes? include\b",
        r"\bmeta-analysis included\b",
        r"\bincluded randomized\b",
        r"\bdouble-blind\b",
        r"\bsingle-blind\b",
        r"\bparallel-group\b",
        r"\bclinical trials?\b",
        r"\bevaluating the efficacy and safety\b",
        r"\bstandard of care\b",
        r"\bdefined as\b",
        r"\bdraft guidance\b",
        r"\bresponder definitions?\b",
    ]
]
POPULATION_PROFILE_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"\bpopulations? (?:with|are|were) described as\b",
        r"\bbody mass\b",
        r"\babdominal adiposity\b",
        r"\blower muscle mass\b",
        r"\blean fat\b",
        r"\bphenotypes?\b",
        r"\basian-indian\b",
        r"\bsouth asian\b",
    ]
]


def normalize_drug_name(name: str) -> str:
    normalized = re.sub(r"\s+", " ", str(name or "")).strip()
    lowered = normalized.lower()
    if not lowered:
        return ""
    return DRUG_ALIASES.get(lowered, normalized)


def _normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9%]+", " ", str(text or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _tokenize(text: str) -> set[str]:
    tokens = set(re.findall(r"[a-z0-9][a-z0-9\-]{2,}", _normalize_text(text)))
    return {
        token
        for token in tokens
        if token not in STOPWORDS
        and token not in GENERIC_TOKENS
        and not token.isdigit()
    }


def _extract_outcome_anchors(text: str) -> set[str]:
    return {
        anchor
        for anchor, pattern in OUTCOME_ANCHOR_PATTERNS.items()
        if pattern.search(text)
    }


def _extract_topic_terms(text: str) -> set[str]:
    return {
        topic for topic, pattern in TOPIC_TERM_PATTERNS.items() if pattern.search(text)
    }


def _infer_topic_terms(
    *,
    normalized_drugs: list[str],
    outcome_anchors: list[str],
    relation_semantics: dict[str, Any],
    claim: dict[str, Any],
) -> set[str]:
    inferred: set[str] = {
        str(item)
        for item in relation_semantics.get("topic_terms", [])
        if str(item).strip()
    }
    normalized_drug_set = {
        str(item).lower() for item in normalized_drugs if str(item).strip()
    }
    text = _relation_surface_text(claim).lower()
    if (
        "anti-obesity medications" in normalized_drug_set
        or "glp-1 receptor agonists" in normalized_drug_set
        or "obesity" in text
        or "weight loss" in text
        or "weight reduction" in text
        or "lost weight" in text
        or "weight_loss" in outcome_anchors
    ):
        inferred.add("obesity")
    if (
        "sglt2 inhibitors" in normalized_drug_set
        or "glp-1 receptor agonists" in normalized_drug_set
        or "hba1c" in text
        or "glycemic" in text
        or "glucose" in text
        or "glycemic_control" in outcome_anchors
    ):
        inferred.add("diabetes")
    if (
        "cardiac_structure" in outcome_anchors
        or "cardiovascular_events" in outcome_anchors
        or "heart failure" in text
        or "lvmi" in text
    ):
        inferred.add("cardiovascular_disease")
    return inferred


def _outcome_aliases(values: list[Any]) -> set[str]:
    aliases: set[str] = set()
    for raw_value in values:
        value = str(raw_value or "").strip().lower()
        if not value:
            continue
        normalized = value.replace(" ", "_")
        aliases.add(normalized)
        if normalized in OUTCOME_THEME_MAP.values():
            for anchor, theme in OUTCOME_THEME_MAP.items():
                if theme == normalized:
                    aliases.add(anchor)
    return aliases


def _infer_semantic_families(
    *,
    theme_bucket: str,
    outcome_anchors: set[str],
    topic_terms: set[str],
    normalized_drugs: set[str],
) -> set[str]:
    families: set[str] = set()
    if theme_bucket in {"weight_loss_effect", "glycemic_control", "agent_superiority"}:
        families.add("metabolic_result")
    if outcome_anchors & {"weight_loss", "glycemic_control"}:
        families.add("metabolic_result")
    if topic_terms & {"diabetes", "obesity"}:
        families.add("metabolic_result")
    if normalized_drugs & {"anti-obesity medications", "GLP-1 receptor agonists"}:
        families.add("metabolic_result")
    if theme_bucket == "safety_signal" or "adverse_events" in outcome_anchors:
        families.add("safety_result")
    if theme_bucket == "cardiac_structure" or "cardiac_structure" in outcome_anchors:
        families.add("cardiac_result")
    return families


def claim_has_population_profile_surface(claim: dict[str, Any]) -> bool:
    text = _relation_surface_text(claim).lower()
    return any(pattern.search(text) for pattern in POPULATION_PROFILE_PATTERNS)


def _choose_theme_bucket(
    *,
    requested_theme_bucket: str,
    inferred_theme_bucket: str,
    normalized_text: str,
    outcome_anchors: list[str],
    topic_terms: list[str],
) -> str:
    requested = requested_theme_bucket.strip()
    if not requested:
        return inferred_theme_bucket
    if requested in GENERIC_THEME_BUCKETS:
        return inferred_theme_bucket
    if requested.replace("_", " ") not in normalized_text:
        return inferred_theme_bucket
    stable_surface_present = bool(outcome_anchors or topic_terms)
    if stable_surface_present and requested not in THEME_BUCKETS:
        return inferred_theme_bucket
    if inferred_theme_bucket in THEME_BUCKETS and requested != inferred_theme_bucket:
        return inferred_theme_bucket
    return requested


def _extract_relation_semantic_drugs(
    claim: dict[str, Any],
) -> tuple[list[str], list[str]]:
    relation_semantics = claim.get("relation_semantics") or {}
    explicit_candidates: list[str] = []
    for source in (
        claim.get("drugs", []),
        claim.get("canonical_drugs", []),
        relation_semantics.get("canonical_drugs", []),
    ):
        explicit_candidates.extend(str(item) for item in source if str(item).strip())

    canonical_drugs = {
        canonical
        for canonical in (normalize_drug_name(item) for item in explicit_candidates)
        if canonical
    }
    therapy_classes = {
        normalize_drug_name(item)
        for item in relation_semantics.get("therapy_classes", [])
        if normalize_drug_name(item)
    }

    text = str(claim.get("claim_text") or "")
    for canonical_name, pattern in DRUG_TEXT_PATTERNS.items():
        if pattern.search(text):
            canonical_drugs.add(canonical_name)

    lower_text = text.lower()
    for drug_name in list(canonical_drugs):
        for therapy_class in THERAPY_CLASS_EXPANSIONS.get(drug_name, []):
            therapy_classes.add(therapy_class)
            if therapy_class.lower() in lower_text:
                therapy_classes.add(therapy_class)

    return sorted(canonical_drugs), sorted(therapy_classes - canonical_drugs)


def _relation_surface_text(claim: dict[str, Any]) -> str:
    return " ".join(
        str(fragment)
        for fragment in (claim.get("claim_text") or "", claim.get("exact_quote") or "")
        if str(fragment).strip()
    )


def _claim_surface_role(claim: dict[str, Any], text: str) -> str:
    lowered = text.lower()
    claim_type = str(claim.get("claim_type") or "")
    claim_role = str(claim.get("claim_role") or "")
    if claim_role in {
        "paper_method_design",
        "paper_objective",
        "paper_hypothesis",
        "paper_statistical_plan",
    }:
        return "method"
    if claim_type in {"methodological", "limitation", "gap"}:
        return "method"
    if any(pattern.search(lowered) for pattern in METHOD_CLAIM_PATTERNS):
        return "method"
    if any(pattern.search(lowered) for pattern in RECOMMENDATION_CLAIM_PATTERNS):
        return "recommendation"
    return "outcome"


def extract_relation_semantics(claim: dict[str, Any]) -> dict[str, Any]:
    relation_semantics = claim.get("relation_semantics") or {}
    canonical_drugs, therapy_classes = _extract_relation_semantic_drugs(claim)
    semantic_drugs = sorted(set(canonical_drugs) | set(therapy_classes))
    surface_text = _relation_surface_text(claim)
    normalized_text = _normalize_text(f"{surface_text} {' '.join(semantic_drugs)}")
    tokens = _tokenize(normalized_text)
    outcome_anchors = sorted(
        set(_extract_outcome_anchors(surface_text))
        | _outcome_aliases(claim.get("outcomes", []))
        | {
            str(item)
            for item in relation_semantics.get("outcome_anchors", [])
            if str(item).strip()
        }
    )
    inferred_topic_terms = _infer_topic_terms(
        normalized_drugs=semantic_drugs,
        outcome_anchors=outcome_anchors,
        relation_semantics=relation_semantics,
        claim=claim,
    )
    topic_terms = sorted(
        set(_extract_topic_terms(surface_text))
        | inferred_topic_terms
        | {
            str(item)
            for item in relation_semantics.get("topic_terms", [])
            if str(item).strip()
        }
    )
    requested_theme_bucket = str(relation_semantics.get("theme_bucket") or "").strip()
    inferred_theme_bucket = _theme_bucket(
        claim, tokens, semantic_drugs, outcome_anchors, topic_terms
    )
    theme_bucket = _choose_theme_bucket(
        requested_theme_bucket=requested_theme_bucket,
        inferred_theme_bucket=inferred_theme_bucket,
        normalized_text=normalized_text,
        outcome_anchors=outcome_anchors,
        topic_terms=topic_terms,
    )
    semantic_families = sorted(
        _infer_semantic_families(
            theme_bucket=theme_bucket,
            outcome_anchors=set(outcome_anchors),
            topic_terms=set(topic_terms),
            normalized_drugs=set(semantic_drugs),
        )
    )
    return {
        "canonical_drugs": canonical_drugs,
        "therapy_classes": therapy_classes,
        "normalized_drugs": semantic_drugs,
        "outcome_anchors": outcome_anchors,
        "topic_terms": topic_terms,
        "normalized_text": normalized_text,
        "token_set": sorted(tokens),
        "theme_bucket": theme_bucket,
        "surface_role": _claim_surface_role(claim, surface_text),
        "semantic_families": semantic_families,
    }


def claim_is_eligible_for_cross_paper(
    claim: dict[str, Any], semantics: dict[str, Any] | None = None
) -> bool:
    if claim.get("phase2_relation_contract_valid") is False:
        return False
    authority_lane = str(claim.get("relation_authority_lane") or "").strip()
    if authority_lane not in RELATION_AUTHORITY_LANE_DEFAULTS:
        return False
    if authority_lane == "excluded":
        return False
    phase2_reviewable_raw = claim.get("relation_authority_phase2_reviewable")
    if isinstance(phase2_reviewable_raw, bool):
        phase2_reviewable = phase2_reviewable_raw
    else:
        phase2_reviewable = bool(
            RELATION_AUTHORITY_LANE_DEFAULTS[authority_lane][
                "relation_authority_phase2_reviewable"
            ]
        )
    if not phase2_reviewable:
        return False
    section_type = str(claim.get("section_type") or "OTHER").upper()
    semantics = semantics or extract_relation_semantics(claim)
    section_is_relation_facing = section_type in {
        "ABSTRACT",
        "RESULTS",
        "DISCUSSION",
        "CONCLUSION",
    }
    if not section_is_relation_facing and not (
        semantics.get("normalized_drugs") or semantics.get("outcome_anchors")
    ):
        return False
    if claim.get("claim_type") not in ALLOWED_CLAIM_TYPES:
        return False
    if float(claim.get("score", 0.0) or 0.0) < 0.55 and claim.get("degraded"):
        return False
    drugs = semantics.get("normalized_drugs", [])
    stats = claim.get("stats", [])
    text = f"{claim.get('claim_text', '')} {claim.get('exact_quote', '')}"
    return bool(
        drugs
        or semantics.get("outcome_anchors")
        or stats
        or "weight loss" in text.lower()
        or "obesity" in text.lower()
    )


def _preserve_relation_authority_fields(claim: dict[str, Any]) -> dict[str, Any]:
    lane = str(claim.get("relation_authority_lane") or "").strip()
    category = str(claim.get("relation_authority_category") or "").strip()
    contract_issues: list[str] = []
    contract_warnings: list[str] = []
    lane_defaults = RELATION_AUTHORITY_LANE_DEFAULTS.get(lane)
    if lane_defaults is None:
        contract_issues.append("missing_or_invalid_relation_authority_lane")
        lane_defaults = RELATION_AUTHORITY_LANE_DEFAULTS["excluded"]
    included_raw = claim.get("relation_authority_included")
    if isinstance(included_raw, bool):
        included = included_raw
    else:
        included = bool(lane_defaults["relation_authority_included"])
        contract_warnings.append("missing_relation_authority_included")
    phase2_reviewable_raw = claim.get("relation_authority_phase2_reviewable")
    if isinstance(phase2_reviewable_raw, bool):
        phase2_reviewable = phase2_reviewable_raw
    else:
        phase2_reviewable = bool(lane_defaults["relation_authority_phase2_reviewable"])
        contract_warnings.append("missing_relation_authority_phase2_reviewable")
    if not category:
        category = str(lane_defaults["relation_authority_category"])
        contract_warnings.append("missing_relation_authority_category")
    expected_included = bool(lane_defaults["relation_authority_included"])
    expected_reviewable = bool(lane_defaults["relation_authority_phase2_reviewable"])
    expected_category = str(lane_defaults["relation_authority_category"])
    if lane in RELATION_AUTHORITY_LANE_DEFAULTS and included != expected_included:
        contract_issues.append("relation_authority_lane_included_mismatch")
    if (
        lane in RELATION_AUTHORITY_LANE_DEFAULTS
        and phase2_reviewable != expected_reviewable
    ):
        contract_issues.append("relation_authority_lane_reviewable_mismatch")
    if (
        lane in {"authoritative_included", "triage_reviewable"}
        and category != expected_category
    ):
        contract_issues.append("relation_authority_lane_category_mismatch")
    return {
        "relation_authority_included": included,
        "relation_authority_lane": lane,
        "relation_authority_phase2_reviewable": phase2_reviewable,
        "relation_authority_category": category,
        "relation_authority_reason": str(claim.get("relation_authority_reason") or ""),
        "relation_authority_explanation": str(
            claim.get("relation_authority_explanation") or ""
        ),
        "phase2_relation_contract_valid": not contract_issues,
        "phase2_relation_contract_issues": contract_issues,
        "phase2_relation_contract_warnings": contract_warnings,
    }


def _build_phase2_relation_diagnostics(
    claim: dict[str, Any], semantics: dict[str, Any]
) -> dict[str, Any]:
    extraction_method = str(claim.get("extraction_method") or "")
    section_type = str(claim.get("section_type") or "OTHER").upper()
    claim_type = str(claim.get("claim_type") or "")
    score = float(claim.get("score", 0.0) or 0.0)
    normalized_drugs = semantics.get("normalized_drugs", [])
    outcome_anchors = semantics.get("outcome_anchors", [])
    topic_terms = semantics.get("topic_terms", [])
    text = " ".join(
        str(item)
        for item in (claim.get("claim_text") or "", claim.get("exact_quote") or "")
        if str(item).strip()
    ).lower()
    relation_facing_section = section_type in {
        "ABSTRACT",
        "RESULTS",
        "DISCUSSION",
        "CONCLUSION",
    }
    summary_surface_section = section_type in {"METADATA", "OTHER"}
    has_relation_surface = bool(normalized_drugs or outcome_anchors)
    has_stable_relation_surface = bool(
        (normalized_drugs and outcome_anchors)
        or (outcome_anchors and topic_terms)
        or (normalized_drugs and topic_terms)
    )
    observed_result_signal = any(
        fragment in text
        for fragment in {
            "associated with",
            "compared with",
            "compared to",
            "versus",
            "showed",
            "improved",
            "reduced",
            "increased",
            "lower",
            "higher",
            "benefit",
            "effective",
            "significant",
            "reported",
            "found",
        }
    )
    protocol_or_background_signal = any(
        fragment in text
        for fragment in {
            "are randomized",
            "will receive",
            "will be initiated",
            "therapeutic goal",
            "recommended in",
            "guideline",
            "resource",
            "administrative burden",
        }
    )
    report_facing_surface = relation_facing_section or (
        summary_surface_section
        and observed_result_signal
        and not protocol_or_background_signal
    )
    strong_authoritative_surface = (
        report_facing_surface
        and has_relation_surface
        and has_stable_relation_surface
        and claim_type not in {"limitation", "gap", "methodological"}
        and score >= 0.7
    )
    extraction_family = (
        "authoritative_live_or_reviewed_claim"
        if extraction_method
        not in {
            "posthoc-heuristic",
            "summary-findings-heuristic",
            "auditable-empty-live-fallback",
        }
        else "supplementary_route"
    )
    surface_flags = {
        "extraction_family": extraction_family,
        "relation_facing_section": relation_facing_section,
        "report_facing_surface": report_facing_surface,
        "has_relation_surface": has_relation_surface,
        "has_stable_relation_surface": has_stable_relation_surface,
        "observed_result_signal": observed_result_signal,
        "protocol_or_background_signal": protocol_or_background_signal,
    }
    if (
        claim_type in {"limitation", "gap", "methodological"}
        or not has_relation_surface
    ):
        return {
            "phase2_relation_diagnostic_bucket": "safe_to_exclude_from_cross_paper",
            "phase2_relation_diagnostic_reason": "supplementary_method_safe_local_or_background",
            "phase2_relation_diagnostic_explanation": "This claim is background, limitation, methodological, or lacks a stable drug/outcome relation surface, so Phase2 should not expect it to seed authoritative cross-paper synthesis.",
            "phase2_relation_surface_flags": surface_flags,
        }
    if strong_authoritative_surface:
        return {
            "phase2_relation_diagnostic_bucket": "strong_relation_surface",
            "phase2_relation_diagnostic_reason": "supplementary_method_strong_relation_surface",
            "phase2_relation_diagnostic_explanation": "This claim still exposes a strong report-facing drug/outcome surface, so Phase2 should expect it to compare well if Phase1 already marked it authoritative.",
            "phase2_relation_surface_flags": surface_flags,
        }
    if relation_facing_section and claim_type in {"efficacy", "comparison", "safety"}:
        return {
            "phase2_relation_diagnostic_bucket": "needs_authoritative_triage",
            "phase2_relation_diagnostic_reason": "supplementary_method_relation_facing_claim_requires_triage",
            "phase2_relation_diagnostic_explanation": f"This claim stays report-worthy and relation-facing (section={section_type}, drugs={len(normalized_drugs)}, anchors={len(outcome_anchors)}, topics={len(topic_terms)}), so Phase2 should expect authoritative triage rather than silent promotion.",
            "phase2_relation_surface_flags": surface_flags,
        }
    if report_facing_surface and has_relation_surface:
        return {
            "phase2_relation_diagnostic_bucket": "needs_authoritative_triage",
            "phase2_relation_diagnostic_reason": "supplementary_method_report_facing_surface_requires_triage",
            "phase2_relation_diagnostic_explanation": "This claim contributes a report-facing drug/outcome surface, but its semantics are still partial enough that Phase2 should treat it as triage-only unless Phase1 already promoted it.",
            "phase2_relation_surface_flags": surface_flags,
        }
    return {
        "phase2_relation_diagnostic_bucket": "needs_contract_change",
        "phase2_relation_diagnostic_reason": "supplementary_method_reportable_but_not_authoritative_relation_unit",
        "phase2_relation_diagnostic_explanation": "This claim is substantive enough to remain on the PRD-facing FinalClaims/report surface, but Phase2 should not reinterpret it as authoritative when Phase1 left it outside the cross-paper relation contract.",
        "phase2_relation_surface_flags": surface_flags,
    }


def _theme_bucket(
    claim: dict[str, Any],
    tokens: set[str],
    drugs: list[str],
    outcome_anchors: list[str],
    topic_terms: list[str],
) -> str:
    lower = _normalize_text(
        f"{claim.get('claim_text', '')} {claim.get('exact_quote', '')} {' '.join(drugs)}"
    )
    for anchor in outcome_anchors:
        mapped = OUTCOME_THEME_MAP.get(anchor)
        if mapped:
            return mapped
    if claim.get("claim_type") == "safety" or any(
        token in lower for token in ["adverse", "safety", "tolerability", "harm"]
    ):
        return "safety_signal"
    if claim.get("claim_type") == "limitation" or any(
        token in lower for token in ["heterogeneity", "not significant", "limitation"]
    ):
        return "limitation_signal"
    if claim.get("claim_type") == "mechanism":
        return "mechanism"
    if claim.get("claim_type") == "comparison" or any(
        token in lower for token in ["rank", "ranking", "sucra", "best"]
    ):
        return "agent_superiority"
    if "placebo" in {item.lower() for item in drugs}:
        return "weight_loss_vs_placebo"
    if any(
        token in lower
        for token in [
            "major adverse cardiovascular",
            "mace",
            "cardiovascular event",
            "myocardial infarction",
        ]
    ):
        return "cardiovascular_events"
    if any(
        token in lower
        for token in ["blood pressure", "systolic", "diastolic", "heart rate"]
    ):
        return "blood_pressure_control"
    if any(token in lower for token in ["hba1c", "glucose", "glycemic"]):
        return "glycemic_control"
    if any(token in lower for token in ["kccq", "quality of life"]):
        return "quality_of_life"
    if any(token in lower for token in ["fibrosis", "steatohepatitis", "mash", "nash"]):
        return "hepatic_response"
    if any(token in lower for token in ["remission"]):
        return "diabetes_remission"
    if any(
        token in lower for token in ["weight loss", "obesity", "body weight", "bmi"]
    ):
        return "weight_loss_effect"
    for topic in topic_terms:
        if topic in THEME_BUCKETS:
            return topic
    fallback_token = next(
        iter(sorted(tokens)), claim.get("claim_type", "epidemiological")
    )
    if fallback_token in GENERIC_THEME_BUCKETS or not re.search(
        r"[a-z]", fallback_token
    ):
        return claim.get("claim_type", "epidemiological")
    return fallback_token


def build_claim_record(paper_id: str, claim: dict[str, Any]) -> dict[str, Any]:
    semantics = extract_relation_semantics(claim)
    authority_fields = _preserve_relation_authority_fields(claim)
    phase2_diagnostics = _build_phase2_relation_diagnostics(claim, semantics)
    authoritative_claim = {**claim, **authority_fields}
    normalized_drugs = semantics["normalized_drugs"]
    normalized_text = semantics["normalized_text"]
    tokens = set(semantics["token_set"])
    outcome_anchors = set(semantics["outcome_anchors"])
    topic_terms = set(semantics.get("topic_terms", []))
    theme_bucket = semantics["theme_bucket"]
    return {
        "claim_id": claim["claim_id"],
        "paper_id": paper_id,
        "claim": claim,
        "phase1b_cluster_id": str(
            claim.get("phase1b_cluster_id") or claim.get("merged_claim_id") or ""
        ),
        "canonical_drugs": semantics["canonical_drugs"],
        "therapy_classes": semantics["therapy_classes"],
        "normalized_drugs": normalized_drugs,
        "token_set": tokens,
        "outcome_anchors": sorted(outcome_anchors),
        "topic_terms": sorted(topic_terms),
        "semantic_families": list(semantics.get("semantic_families", [])),
        "normalized_text": normalized_text,
        "theme_bucket": theme_bucket,
        "surface_role": str(semantics.get("surface_role") or "outcome"),
        "relation_authority_included": bool(
            authority_fields.get("relation_authority_included", False)
        ),
        "relation_authority_lane": str(
            authority_fields.get("relation_authority_lane") or "excluded"
        ),
        "relation_authority_phase2_reviewable": bool(
            authority_fields.get("relation_authority_phase2_reviewable", False)
        ),
        "relation_authority_category": str(
            authority_fields.get("relation_authority_category") or "excluded"
        ),
        "relation_authority_reason": str(
            authority_fields.get("relation_authority_reason") or ""
        ),
        "relation_authority_explanation": str(
            authority_fields.get("relation_authority_explanation") or ""
        ),
        "phase2_relation_contract_valid": bool(
            authority_fields.get("phase2_relation_contract_valid", False)
        ),
        "phase2_relation_contract_issues": list(
            authority_fields.get("phase2_relation_contract_issues") or []
        ),
        "phase2_relation_contract_warnings": list(
            authority_fields.get("phase2_relation_contract_warnings") or []
        ),
        "phase2_relation_diagnostic_bucket": str(
            phase2_diagnostics.get("phase2_relation_diagnostic_bucket") or ""
        ),
        "phase2_relation_diagnostic_reason": str(
            phase2_diagnostics.get("phase2_relation_diagnostic_reason") or ""
        ),
        "phase2_relation_diagnostic_explanation": str(
            phase2_diagnostics.get("phase2_relation_diagnostic_explanation") or ""
        ),
        "phase2_relation_surface_flags": dict(
            phase2_diagnostics.get("phase2_relation_surface_flags") or {}
        ),
        "eligible": claim_is_eligible_for_cross_paper(authoritative_claim, semantics),
    }


RELATION_AUTHORITY_LANE_DEFAULTS = SHARED_RELATION_AUTHORITY_LANE_DEFAULTS
claim_has_population_profile_surface = shared_claim_has_population_profile_surface
extract_relation_semantics = shared_extract_relation_semantics
build_claim_record = shared_build_claim_record


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 0.0
    union = left | right
    if not union:
        return 0.0
    return len(left & right) / len(union)


def _shared_drug_score(left: list[str], right: list[str]) -> float:
    if not left and not right:
        return 0.0
    union = set(left) | set(right)
    if not union:
        return 0.0
    return len(set(left) & set(right)) / len(union)


def _shared_anchor_score(left: list[str], right: list[str]) -> float:
    if not left and not right:
        return 0.0
    union = set(left) | set(right)
    if not union:
        return 0.0
    return len(set(left) & set(right)) / len(union)


def explain_relation_viability(
    left: dict[str, Any], right: dict[str, Any]
) -> tuple[bool, dict[str, Any]]:
    shared_drugs = sorted(
        set(left["normalized_drugs"]) & set(right["normalized_drugs"])
    )
    shared_anchors = sorted(
        set(left["outcome_anchors"]) & set(right["outcome_anchors"])
    )
    token_overlap = _jaccard(left["token_set"], right["token_set"])
    topic_overlap = _jaccard(
        set(left.get("topic_terms", [])), set(right.get("topic_terms", []))
    )
    sequence_score = SequenceMatcher(
        None, left["normalized_text"], right["normalized_text"]
    ).ratio()
    same_theme = left["theme_bucket"] == right["theme_bucket"]
    both_have_drugs = bool(left["normalized_drugs"]) and bool(right["normalized_drugs"])
    both_have_anchors = bool(left["outcome_anchors"]) and bool(right["outcome_anchors"])
    left_role = str(left.get("surface_role") or "outcome")
    right_role = str(right.get("surface_role") or "outcome")
    blocked_reason = ""
    if left_role != right_role and (
        "method" in {left_role, right_role}
        or "recommendation" in {left_role, right_role}
    ):
        blocked_reason = "claim_surface_role_mismatch"
    elif (
        both_have_drugs
        and not shared_drugs
        and not (shared_anchors or same_theme or topic_overlap >= 0.2)
    ):
        blocked_reason = "disjoint_drugs"
    elif both_have_anchors and not shared_anchors:
        blocked_reason = "disjoint_outcomes"
    elif not same_theme and not shared_drugs and not shared_anchors:
        blocked_reason = "theme_mismatch"
    elif (
        shared_drugs
        and not shared_anchors
        and (
            not same_theme
            or token_overlap < DRUG_ONLY_MIN_TOKEN_OVERLAP
            or sequence_score < DRUG_ONLY_MIN_SEQUENCE_SCORE
        )
    ):
        blocked_reason = "drug_only_without_outcome_alignment"
    elif (
        not shared_drugs
        and not shared_anchors
        and token_overlap < MIN_RELATION_TOKEN_OVERLAP
        and sequence_score < MIN_RELATION_SEQUENCE_SCORE
    ):
        blocked_reason = "insufficient_semantic_overlap"
    return (
        not blocked_reason,
        {
            "shared_drugs": shared_drugs,
            "shared_anchors": shared_anchors,
            "shared_topics": sorted(
                set(left.get("topic_terms", [])) & set(right.get("topic_terms", []))
            ),
            "token_overlap": round(token_overlap, 3),
            "topic_overlap": round(topic_overlap, 3),
            "sequence_score": round(sequence_score, 3),
            "same_theme": same_theme,
            "left_surface_role": left_role,
            "right_surface_role": right_role,
            "blocked_reason": blocked_reason,
        },
    )


def explain_candidate_seed(
    left: dict[str, Any], right: dict[str, Any]
) -> tuple[bool, dict[str, Any]]:
    shared_drugs = sorted(
        set(left["normalized_drugs"]) & set(right["normalized_drugs"])
    )
    shared_anchors = sorted(
        set(left["outcome_anchors"]) & set(right["outcome_anchors"])
    )
    shared_topics = sorted(
        set(left.get("topic_terms", [])) & set(right.get("topic_terms", []))
    )
    token_overlap = _jaccard(left["token_set"], right["token_set"])
    sequence_score = SequenceMatcher(
        None, left["normalized_text"], right["normalized_text"]
    ).ratio()
    same_theme = left["theme_bucket"] == right["theme_bucket"]
    shared_semantic_families = sorted(
        set(left.get("semantic_families", [])) & set(right.get("semantic_families", []))
    )
    left_role = str(left.get("surface_role") or "outcome")
    right_role = str(right.get("surface_role") or "outcome")
    specific_shared_topics = [
        topic for topic in shared_topics if topic not in GENERIC_REVIEW_TOPICS
    ]
    generic_shared_topics = [
        topic for topic in shared_topics if topic in GENERIC_REVIEW_TOPICS
    ]
    blocked_reason = ""
    if left["paper_id"] == right["paper_id"]:
        blocked_reason = "same_paper"
    elif left_role != right_role and (
        "method" in {left_role, right_role}
        or "recommendation" in {left_role, right_role}
    ):
        blocked_reason = "claim_surface_role_mismatch"
    elif left.get("phase1b_cluster_id") and left.get("phase1b_cluster_id") == right.get(
        "phase1b_cluster_id"
    ):
        blocked_reason = ""
    elif shared_anchors:
        blocked_reason = ""
    elif shared_drugs and specific_shared_topics:
        blocked_reason = ""
    elif (
        shared_drugs
        and generic_shared_topics
        and (token_overlap >= 0.14 or sequence_score >= 0.05)
    ):
        blocked_reason = ""
    elif (
        shared_drugs
        and same_theme
        and (token_overlap >= 0.08 or sequence_score >= 0.28)
    ):
        blocked_reason = ""
    elif specific_shared_topics and (
        same_theme or token_overlap >= 0.12 or sequence_score >= 0.3
    ):
        blocked_reason = ""
    elif (
        left_role == right_role == "outcome"
        and shared_semantic_families
        and (
            shared_drugs
            or shared_topics
            or token_overlap >= 0.08
            or sequence_score >= 0.12
        )
    ):
        blocked_reason = ""
    elif (
        left_role == right_role == "outcome"
        and same_theme
        and (shared_drugs or sequence_score >= 0.4 or token_overlap >= 0.08)
    ):
        blocked_reason = ""
    elif shared_anchors and (
        same_theme or token_overlap >= 0.08 or sequence_score >= 0.15
    ):
        blocked_reason = ""
    elif (
        shared_topics
        and same_theme
        and (token_overlap >= 0.08 or sequence_score >= 0.15)
    ):
        blocked_reason = ""
    elif shared_drugs:
        blocked_reason = "shared_drug_without_comparable_outcome"
    else:
        blocked_reason = "no_reviewable_domain_overlap"
    return (
        not blocked_reason,
        {
            "shared_drugs": shared_drugs,
            "shared_anchors": shared_anchors,
            "shared_topics": shared_topics,
            "specific_shared_topics": specific_shared_topics,
            "generic_shared_topics": generic_shared_topics,
            "shared_semantic_families": shared_semantic_families,
            "token_overlap": round(token_overlap, 3),
            "sequence_score": round(sequence_score, 3),
            "same_theme": same_theme,
            "left_surface_role": left_role,
            "right_surface_role": right_role,
            "blocked_reason": blocked_reason,
        },
    )


def _pair_audit_surface(
    left: dict[str, Any],
    right: dict[str, Any],
    *,
    similarity: float,
    seed_detail: dict[str, Any],
    viability_detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "pair_id": " <-> ".join(sorted((left["claim_id"], right["claim_id"]))),
        "paper_pair": _paper_pair_key(left["paper_id"], right["paper_id"]),
        "source": {
            "claim_id": left["claim_id"],
            "paper_id": left["paper_id"],
            "claim_type": left["claim"].get("claim_type"),
            "surface_role": left.get("surface_role", "outcome"),
            "direction": left["claim"].get("direction"),
            "authority_lane": left.get("relation_authority_lane", ""),
            "authority_category": left.get("relation_authority_category", ""),
            "text": left["claim"].get("claim_text"),
            "normalized_drugs": left["normalized_drugs"],
            "outcome_anchors": left["outcome_anchors"],
            "topic_terms": left.get("topic_terms", []),
            "theme_bucket": left["theme_bucket"],
        },
        "target": {
            "claim_id": right["claim_id"],
            "paper_id": right["paper_id"],
            "claim_type": right["claim"].get("claim_type"),
            "surface_role": right.get("surface_role", "outcome"),
            "direction": right["claim"].get("direction"),
            "authority_lane": right.get("relation_authority_lane", ""),
            "authority_category": right.get("relation_authority_category", ""),
            "text": right["claim"].get("claim_text"),
            "normalized_drugs": right["normalized_drugs"],
            "outcome_anchors": right["outcome_anchors"],
            "topic_terms": right.get("topic_terms", []),
            "theme_bucket": right["theme_bucket"],
        },
        "shared_surface": {
            "shared_drugs": seed_detail.get("shared_drugs", []),
            "shared_anchors": seed_detail.get("shared_anchors", []),
            "shared_topics": seed_detail.get("shared_topics", []),
            "specific_shared_topics": seed_detail.get("specific_shared_topics", []),
            "generic_shared_topics": seed_detail.get("generic_shared_topics", []),
            "shared_semantic_families": seed_detail.get("shared_semantic_families", []),
            "same_theme": bool(seed_detail.get("same_theme")),
            "token_overlap": float(seed_detail.get("token_overlap") or 0.0),
            "sequence_score": float(seed_detail.get("sequence_score") or 0.0),
            "similarity": round(similarity, 3),
        },
        "viability": viability_detail or {},
    }


def relation_supports_cluster_link(
    left: dict[str, Any], right: dict[str, Any], relation: str
) -> bool:
    if relation not in {"AGREE", "REFINE"}:
        return False
    if left.get("surface_role") != right.get("surface_role"):
        return False
    viable, detail = explain_relation_viability(left, right)
    if not viable:
        return False
    return bool(
        detail["shared_drugs"]
        or detail["shared_anchors"]
        or (
            bool(detail.get("same_theme"))
            and left.get("surface_role") == right.get("surface_role") == "outcome"
            and (
                float(detail.get("sequence_score") or 0.0) >= 0.4
                or float(detail.get("topic_overlap") or 0.0) >= 0.1
            )
        )
    )


def score_claim_pair(left: dict[str, Any], right: dict[str, Any]) -> float:
    if left["paper_id"] == right["paper_id"]:
        return 0.0
    if not left["eligible"] or not right["eligible"]:
        return 0.0
    if left.get("phase1b_cluster_id") and left.get("phase1b_cluster_id") == right.get(
        "phase1b_cluster_id"
    ):
        return 0.98
    drug_score = _shared_drug_score(left["normalized_drugs"], right["normalized_drugs"])
    anchor_score = _shared_anchor_score(
        left["outcome_anchors"], right["outcome_anchors"]
    )
    token_score = _jaccard(left["token_set"], right["token_set"])
    topic_score = _jaccard(
        set(left.get("topic_terms", [])), set(right.get("topic_terms", []))
    )
    sequence_score = SequenceMatcher(
        None, left["normalized_text"], right["normalized_text"]
    ).ratio()
    theme_score = 1.0 if left["theme_bucket"] == right["theme_bucket"] else 0.0
    type_score = (
        1.0 if left["claim"]["claim_type"] == right["claim"]["claim_type"] else 0.0
    )
    direction_adj = (
        0.05
        if left["claim"].get("direction") == right["claim"].get("direction")
        else -0.05
    )
    similarity = (
        0.22 * theme_score
        + 0.25 * drug_score
        + 0.20 * anchor_score
        + 0.08 * topic_score
        + 0.10 * token_score
        + 0.10 * sequence_score
        + 0.05 * type_score
        + direction_adj
    )
    if (
        drug_score == 0.0
        and anchor_score == 0.0
        and topic_score == 0.0
        and token_score < 0.18
    ):
        similarity = min(similarity, 0.45)
    elif (
        drug_score == 0.0
        and theme_score == 0.0
        and topic_score == 0.0
        and token_score < 0.15
    ):
        similarity *= 0.5
    if left["normalized_text"] == right["normalized_text"]:
        similarity = max(similarity, 0.97)
    return round(max(0.0, min(1.0, similarity)), 3)


def _heuristic_relation(
    left: dict[str, Any], right: dict[str, Any], similarity: float
) -> tuple[str, str, float]:
    left_claim = left["claim"]
    right_claim = right["claim"]
    left_direction = str(left_claim.get("direction") or "neutral")
    right_direction = str(right_claim.get("direction") or "neutral")
    shared_drugs = sorted(
        set(left["normalized_drugs"]) & set(right["normalized_drugs"])
    )
    shared_anchors = sorted(
        set(left["outcome_anchors"]) & set(right["outcome_anchors"])
    )
    shared_tokens = sorted(left["token_set"] & right["token_set"])
    viable, viability_detail = explain_relation_viability(left, right)
    token_overlap = float(viability_detail["token_overlap"])
    sequence_score = float(viability_detail["sequence_score"])
    same_theme = bool(viability_detail["same_theme"])
    left_type = left_claim.get("claim_type")
    right_type = right_claim.get("claim_type")
    semantic_anchor = (
        bool(shared_drugs)
        or bool(shared_anchors)
        or token_overlap >= 0.12
        or sequence_score >= 0.35
    )
    if left.get("phase1b_cluster_id") and left.get("phase1b_cluster_id") == right.get(
        "phase1b_cluster_id"
    ):
        relation = "AGREE" if left_direction == right_direction else "REFINE"
        explanation = f"Both final claims were projected from Phase1 cluster {left.get('phase1b_cluster_id')} and remained aligned after Phase1D review."
        confidence = round(max(0.82, min(0.98, 0.7 + similarity * 0.25)), 3)
        return relation, explanation, confidence
    strong_semantic_alignment = (
        bool(shared_drugs)
        or bool(shared_anchors)
        or token_overlap >= 0.22
        or sequence_score >= 0.55
        or similarity >= 0.9
    )
    if not viable:
        relation = "INDEPENDENT"
    elif not shared_drugs and not shared_anchors and token_overlap < 0.18:
        relation = "INDEPENDENT"
    elif similarity >= 0.9 and left_direction == right_direction:
        relation = "AGREE"
    elif shared_drugs and left_direction != right_direction and same_theme:
        relation = "CONTRADICT"
    elif (left_type == "ranking" or right_type == "ranking") and semantic_anchor:
        relation = "REFINE"
    elif left_type != right_type and same_theme and semantic_anchor:
        relation = "REFINE"
    elif same_theme and left_direction == right_direction and strong_semantic_alignment:
        relation = "AGREE"
    else:
        relation = "INDEPENDENT"
    if not viable:
        explanation = (
            f"The claims were kept independent because semantic-viability checks failed: {viability_detail['blocked_reason']} "
            f"(shared_drugs={shared_drugs}, shared_anchors={shared_anchors}, token_overlap={token_overlap:.3f}, sequence={sequence_score:.3f})."
        )
    elif relation == "INDEPENDENT" and same_theme and not semantic_anchor:
        explanation = (
            f"Theme bucket '{left['theme_bucket']}' matched heuristically, but the claims share no drugs or salient tokens "
            f"(token_overlap={token_overlap:.3f}, sequence={sequence_score:.3f}) and discuss different outcomes."
        )
    else:
        explanation = (
            f"Shared theme '{left['theme_bucket']}' with shared drugs {shared_drugs} "
            f"anchors {shared_anchors[:4]} and shared tokens {shared_tokens[:6]} at token_overlap={token_overlap:.3f}, sequence={sequence_score:.3f}, "
            f"directions {left_direction}/{right_direction}."
        )
    confidence = round(
        max(
            0.55,
            min(
                0.96,
                0.52 + similarity * 0.35 + (0.05 if relation != "INDEPENDENT" else 0.0),
            ),
        ),
        3,
    )
    return relation, explanation, confidence


def _relation_system_prompt() -> str:
    return (
        "You compare scientific claims across papers. "
        "Return exactly one JSON object and no extra text."
    )


def _relation_prompt(
    left: dict[str, Any], right: dict[str, Any], similarity: float
) -> str:
    return (
        "Decide the cross-paper relation between two claims. "
        'Return JSON only: {"relation": "AGREE|CONTRADICT|REFINE|INDEPENDENT", "explanation": string, "confidence": float}. '
        "Use AGREE when the scientific conclusion is materially aligned, CONTRADICT when the claims materially disagree, "
        "REFINE when one claim narrows, qualifies, or ranks the other, and INDEPENDENT only when they are about different conclusions. "
        "The explanation must be at least 20 characters.\n\n"
        f"similarity={similarity}\n"
        f"claim_a={{paper_id: {left['paper_id']}, claim_type: {left['claim'].get('claim_type')}, direction: {left['claim'].get('direction')}, drugs: {left['normalized_drugs']}, text: {left['claim'].get('claim_text')}, quote: {left['claim'].get('exact_quote')}}}\n"
        f"claim_b={{paper_id: {right['paper_id']}, claim_type: {right['claim'].get('claim_type')}, direction: {right['claim'].get('direction')}, drugs: {right['normalized_drugs']}, text: {right['claim'].get('claim_text')}, quote: {right['claim'].get('exact_quote')}}}"
    )


def _contradiction_system_prompt() -> str:
    return (
        "You analyze contradictions between scientific claims. "
        "Return exactly one JSON object and no extra text."
    )


def _contradiction_prompt(item: dict[str, Any]) -> str:
    return (
        "Return JSON only with keys: contradiction_type, root_cause, possible_reasons, resolution, conditions. "
        "contradiction_type must be direct, conditional, or methodological. "
        "resolution must be a_stronger, b_stronger, unresolved, or conditional. "
        "root_cause length >= 50. possible_reasons must contain at least one item.\n\n"
        f"claim_a={item['claim_a']}\n"
        f"claim_b={item['claim_b']}\n"
        f"explanation={item['explanation']}"
    )


def _call_live_json(
    route: dict[str, Any],
    provider_group: dict[str, Any],
    prompt: str,
    expected_keys: tuple[str, ...],
    *,
    timeout_sec: int,
) -> tuple[Any, dict[str, Any]]:
    if route.get("sdk_family") == "gemini-native":
        return call_gemini_chat_json(
            provider_group,
            system_prompt=_relation_system_prompt(),
            user_content=prompt,
            json_mode=True,
            temperature=0.0,
            max_tokens=512,
            timeout=timeout_sec,
        )
    return call_openai_chat_json(
        provider_group,
        system_prompt=_relation_system_prompt(),
        user_content=prompt,
        expected_json_keys=expected_keys,
        json_mode=True,
        temperature=0.0,
        max_tokens=512,
        timeout=timeout_sec,
    )


def _call_live_contradiction_json(
    route: dict[str, Any],
    provider_group: dict[str, Any],
    prompt: str,
    *,
    timeout_sec: int,
) -> tuple[Any, dict[str, Any]]:
    if route.get("sdk_family") == "gemini-native":
        return call_gemini_chat_json(
            provider_group,
            system_prompt=_contradiction_system_prompt(),
            user_content=prompt,
            json_mode=True,
            temperature=0.0,
            max_tokens=900,
            timeout=timeout_sec,
        )
    return call_openai_chat_json(
        provider_group,
        system_prompt=_contradiction_system_prompt(),
        user_content=prompt,
        expected_json_keys=(
            "contradiction_type",
            "root_cause",
            "possible_reasons",
            "resolution",
        ),
        json_mode=True,
        temperature=0.0,
        max_tokens=900,
        timeout=timeout_sec,
    )


def _normalize_relation_payload(
    payload: Any,
    fallback_relation: str,
    fallback_explanation: str,
    fallback_confidence: float,
) -> tuple[str, str, float]:
    relation = str((payload or {}).get("relation") or fallback_relation).strip().upper()
    if relation not in VALID_RELATIONS:
        relation = fallback_relation
    explanation = re.sub(
        r"\s+", " ", str((payload or {}).get("explanation") or fallback_explanation)
    ).strip()
    if len(explanation) < 20:
        explanation = fallback_explanation
    try:
        confidence = float((payload or {}).get("confidence", fallback_confidence))
    except (TypeError, ValueError):
        confidence = fallback_confidence
    return relation, explanation, round(max(0.0, min(1.0, confidence)), 3)


def _paper_pair_key(left_paper_id: str, right_paper_id: str) -> str:
    return " <-> ".join(sorted((left_paper_id, right_paper_id)))


def _build_candidate_pairs(
    records: list[dict[str, Any]],
) -> tuple[list[tuple[dict[str, Any], dict[str, Any], float]], dict[str, Any]]:
    selected: dict[
        tuple[str, str], tuple[dict[str, Any], dict[str, Any], float, dict[str, Any]]
    ] = {}
    reviewable_counts: Counter[str] = Counter()
    selected_counts: Counter[str] = Counter()
    blocked_reasons: defaultdict[str, Counter[str]] = defaultdict(Counter)
    target_claim_counts: Counter[str] = Counter()
    blocked_examples: defaultdict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    selected_examples: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for index, left in enumerate(records):
        for right in records[index + 1 :]:
            if left["paper_id"] == right["paper_id"]:
                continue
            paper_pair_key = _paper_pair_key(left["paper_id"], right["paper_id"])
            if not left.get("eligible") or not right.get("eligible"):
                blocked_reason = "relation_authority_excluded"
                blocked_reasons[paper_pair_key][blocked_reason] += 1
                examples = blocked_examples[paper_pair_key][blocked_reason]
                if len(examples) < 3:
                    examples.append(
                        {
                            **_pair_audit_surface(
                                left,
                                right,
                                similarity=0.0,
                                seed_detail={
                                    "shared_drugs": [],
                                    "shared_anchors": [],
                                    "shared_topics": [],
                                    "specific_shared_topics": [],
                                    "generic_shared_topics": [],
                                    "token_overlap": 0.0,
                                    "sequence_score": 0.0,
                                    "same_theme": left["theme_bucket"]
                                    == right["theme_bucket"],
                                },
                            ),
                            "eligibility": {
                                "source": {
                                    "included": bool(left.get("eligible")),
                                    "reason": left.get("relation_authority_reason", ""),
                                },
                                "target": {
                                    "included": bool(right.get("eligible")),
                                    "reason": right.get(
                                        "relation_authority_reason", ""
                                    ),
                                },
                            },
                        }
                    )
                continue
            if left.get("phase1b_cluster_id") and left.get(
                "phase1b_cluster_id"
            ) == right.get("phase1b_cluster_id"):
                similarity = max(score_claim_pair(left, right), 0.98)
                detail = {
                    "shared_drugs": sorted(
                        set(left["normalized_drugs"]) & set(right["normalized_drugs"])
                    ),
                    "shared_anchors": sorted(
                        set(left["outcome_anchors"]) & set(right["outcome_anchors"])
                    ),
                    "shared_topics": sorted(
                        set(left.get("topic_terms", []))
                        & set(right.get("topic_terms", []))
                    ),
                    "generic_shared_topics": sorted(
                        topic
                        for topic in (
                            set(left.get("topic_terms", []))
                            & set(right.get("topic_terms", []))
                        )
                        if topic in GENERIC_REVIEW_TOPICS
                    ),
                    "same_theme": left["theme_bucket"] == right["theme_bucket"],
                    "blocked_reason": "",
                }
                reviewable_counts[paper_pair_key] += 1
                key = tuple(sorted((left["claim_id"], right["claim_id"])))
                selected[key] = (left, right, similarity, detail)
                continue
            similarity = score_claim_pair(left, right)
            reviewable, detail = explain_candidate_seed(left, right)
            if not reviewable:
                blocked_reason = str(detail.get("blocked_reason") or "unreviewable")
                blocked_reasons[paper_pair_key][blocked_reason] += 1
                examples = blocked_examples[paper_pair_key][blocked_reason]
                if len(examples) < 3:
                    examples.append(
                        _pair_audit_surface(
                            left,
                            right,
                            similarity=similarity,
                            seed_detail=detail,
                        )
                    )
                continue
            relaxed_candidate = (
                bool(detail["shared_anchors"])
                or (
                    bool(detail["shared_drugs"])
                    and (
                        bool(detail["shared_topics"])
                        or bool(detail.get("generic_shared_topics"))
                        or (
                            bool(detail["same_theme"])
                            and float(detail["token_overlap"])
                            >= DRUG_ONLY_MIN_TOKEN_OVERLAP
                        )
                        or float(detail["sequence_score"])
                        >= DRUG_ONLY_MIN_SEQUENCE_SCORE
                    )
                )
                or (
                    bool(detail.get("shared_semantic_families"))
                    and (
                        bool(detail["shared_drugs"])
                        or bool(detail["shared_topics"])
                        or float(detail["token_overlap"]) >= 0.08
                        or float(detail["sequence_score"]) >= 0.12
                    )
                )
            )
            semantically_reviewable_shared_drug_pair = bool(
                detail["shared_drugs"]
            ) and (
                bool(detail["shared_topics"])
                or bool(detail.get("shared_semantic_families"))
                or float(detail["token_overlap"]) >= 0.06
            )
            if similarity < MIN_CANDIDATE_SIMILARITY and not (
                (relaxed_candidate and similarity >= 0.18)
                or (
                    semantically_reviewable_shared_drug_pair
                    and similarity >= MIN_SHARED_DRUG_CANDIDATE_SIMILARITY
                )
            ):
                blocked_reasons[paper_pair_key]["below_similarity_threshold"] += 1
                continue
            reviewable_counts[paper_pair_key] += 1
            key = tuple(sorted((left["claim_id"], right["claim_id"])))
            existing = selected.get(key)
            if existing is None or similarity > existing[2]:
                selected[key] = (left, right, similarity, detail)
    ordered_pairs = sorted(
        selected.values(),
        key=lambda item: (-item[2], item[0]["claim_id"], item[1]["claim_id"]),
    )
    for left, right, _similarity, _detail in ordered_pairs:
        paper_pair_key = _paper_pair_key(left["paper_id"], right["paper_id"])
        selected_counts[paper_pair_key] += 1
        target_claim_counts[right["claim_id"]] += 1
        target_claim_counts[left["claim_id"]] += 1
        if len(selected_examples[paper_pair_key]) < 5:
            selected_examples[paper_pair_key].append(
                _pair_audit_surface(
                    left,
                    right,
                    similarity=_similarity,
                    seed_detail=_detail,
                )
            )
    coverage = {
        "paper_pairs": [
            {
                "paper_pair": paper_pair,
                "reviewable_candidate_count": int(reviewable_counts.get(paper_pair, 0)),
                "selected_candidate_count": int(selected_counts.get(paper_pair, 0)),
                "blocked_reasons": dict(
                    sorted(blocked_reasons.get(paper_pair, {}).items())
                ),
                "blocked_examples": {
                    reason: examples
                    for reason, examples in sorted(
                        blocked_examples.get(paper_pair, {}).items()
                    )
                },
                "selected_examples": selected_examples.get(paper_pair, []),
            }
            for paper_pair in sorted(
                set(reviewable_counts) | set(selected_counts) | set(blocked_reasons)
            )
        ],
        "selected_target_claim_counts": dict(
            sorted(target_claim_counts.items(), key=lambda item: (-item[1], item[0]))
        ),
    }
    return [
        (left, right, similarity) for left, right, similarity, _detail in ordered_pairs
    ], coverage


def _heuristic_contradiction_analysis(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "claim_a": item["claim_a"],
        "claim_b": item["claim_b"],
        "contradiction_type": "direct",
        "root_cause": "The two claims discuss the same treatment theme with opposing directions or materially conflicting rankings, so the contradiction most likely comes from different study populations, comparator choices, or statistical uncertainty.",
        "possible_reasons": [
            "The underlying populations or baseline risk profiles differ across the two source papers.",
            "The conflicting conclusion may depend on different comparators, effect sizes, or non-significant intervals.",
        ],
        "resolution": "unresolved",
        "conditions": [],
        "degraded": True,
    }


def _resolve_l2_parallelism(
    requested_limit: int | None,
    work_count: int,
    live_ready: bool,
) -> int:
    if work_count <= 0:
        return 0
    if not live_ready:
        return 1
    if requested_limit is None:
        return min(work_count, DEFAULT_L2_RELATION_PARALLELISM)
    return max(1, min(requested_limit, work_count))


def _classify_candidate_pair(
    index: int,
    left: dict[str, Any],
    right: dict[str, Any],
    similarity: float,
    *,
    live_l2: dict[str, Any],
    relation_timeout_sec: int,
) -> dict[str, Any]:
    edge_type = "EQUIVALENT" if similarity > 0.9 else "SIMILAR"
    viability_passed, viability_detail = explain_relation_viability(left, right)
    relation, explanation, confidence = _heuristic_relation(left, right, similarity)
    heuristic_relation = relation
    heuristic_explanation = explanation
    heuristic_confidence = confidence
    used_live = False
    live_relation_payload: dict[str, Any] | None = None
    attempted_live_calls = 0
    successful_live_calls = 0
    failed_live_calls = 0
    provider_tiers_used: list[str] = []
    if edge_type == "SIMILAR" and live_l2.get("live_ready"):
        route = build_llm_tier_route("L2", live_l2)
        attempted_live_calls += 1
        provider_tiers_used.append("L2")
        try:
            payload_json, _meta = _call_live_json(
                route,
                live_l2,
                _relation_prompt(left, right, similarity),
                ("relation", "explanation", "confidence"),
                timeout_sec=relation_timeout_sec,
            )
            live_relation, live_explanation, live_confidence = (
                _normalize_relation_payload(
                    payload_json, relation, explanation, confidence
                )
            )
            relation = live_relation
            explanation = live_explanation
            confidence = live_confidence
            live_relation_payload = {
                "relation": live_relation,
                "explanation": live_explanation,
                "confidence": live_confidence,
            }
            successful_live_calls += 1
            used_live = True
        except Exception:
            failed_live_calls += 1
    if (
        relation == "INDEPENDENT"
        and heuristic_relation in {"AGREE", "REFINE"}
        and viability_passed
        and (
            viability_detail.get("shared_anchors")
            or (
                viability_detail.get("same_theme")
                and (
                    viability_detail.get("shared_topics")
                    or float(viability_detail.get("token_overlap") or 0.0) >= 0.08
                    or float(viability_detail.get("sequence_score") or 0.0) >= 0.25
                )
            )
        )
    ):
        relation = heuristic_relation
        explanation = heuristic_explanation
        confidence = max(confidence, heuristic_confidence)
        quality_flags = ["live_independent_overridden_by_semantic_anchor"]
    else:
        quality_flags = []
    if similarity > 0.85 and relation == "INDEPENDENT":
        quality_flags.append("suspicious_independent")
    item = {
        "relation_id": f"relation:{index + 1:03d}",
        "source_claim_id": left["claim_id"],
        "target_claim_id": right["claim_id"],
        "source_paper_id": left["paper_id"],
        "target_paper_id": right["paper_id"],
        "edge_type": edge_type,
        "relation": relation,
        "similarity": similarity,
        "confidence": confidence,
        "explanation": explanation,
        "quality_flags": quality_flags,
        "used_live_route": used_live,
        "theme_bucket": left["theme_bucket"],
        "authoritative_relation_source": "live_l2" if used_live else "heuristic",
        "classification_basis": {
            "seed": _pair_audit_surface(
                left,
                right,
                similarity=similarity,
                seed_detail=explain_candidate_seed(left, right)[1],
                viability_detail=viability_detail,
            ),
            "heuristic": {
                "relation": heuristic_relation,
                "explanation": heuristic_explanation,
                "confidence": heuristic_confidence,
                "viability_passed": viability_passed,
            },
            "live_suggestion": live_relation_payload,
        },
    }
    contradiction_input = None
    if relation == "CONTRADICT":
        contradiction_input = {
            "claim_a": {
                "id": left["claim_id"],
                "text": left["claim"].get("claim_text"),
                "paper_id": left["paper_id"],
            },
            "claim_b": {
                "id": right["claim_id"],
                "text": right["claim"].get("claim_text"),
                "paper_id": right["paper_id"],
            },
            "explanation": explanation,
        }
    return {
        "index": index,
        "item": item,
        "contradiction_input": contradiction_input,
        "attempted_live_calls": attempted_live_calls,
        "successful_live_calls": successful_live_calls,
        "failed_live_calls": failed_live_calls,
        "provider_tiers_used": provider_tiers_used,
    }


def _analyze_contradiction(
    contradiction: dict[str, Any],
    *,
    live_l2: dict[str, Any],
    feedback_timeout_sec: int,
) -> dict[str, Any]:
    analysis = _heuristic_contradiction_analysis(contradiction)
    attempted_feedback_calls = 0
    successful_feedback_calls = 0
    failed_live_calls = 0
    provider_tiers_used: list[str] = []
    if live_l2.get("live_ready"):
        route = build_llm_tier_route("L2", live_l2)
        attempted_feedback_calls += 1
        provider_tiers_used.append("L2")
        try:
            payload_json, _meta = _call_live_contradiction_json(
                route,
                live_l2,
                _contradiction_prompt(contradiction),
                timeout_sec=feedback_timeout_sec,
            )
            analysis = {
                "claim_a": contradiction["claim_a"],
                "claim_b": contradiction["claim_b"],
                "contradiction_type": str(
                    payload_json.get("contradiction_type") or "direct"
                ),
                "root_cause": re.sub(
                    r"\s+", " ", str(payload_json.get("root_cause") or "")
                ).strip()
                or analysis["root_cause"],
                "possible_reasons": [
                    re.sub(r"\s+", " ", str(item)).strip()
                    for item in payload_json.get("possible_reasons", [])
                    if str(item).strip()
                ]
                or analysis["possible_reasons"],
                "resolution": str(payload_json.get("resolution") or "unresolved"),
                "conditions": [
                    re.sub(r"\s+", " ", str(item)).strip()
                    for item in payload_json.get("conditions", [])
                    if str(item).strip()
                ],
                "degraded": False,
            }
            successful_feedback_calls += 1
        except Exception:
            failed_live_calls += 1
    return {
        "analysis": analysis,
        "attempted_feedback_calls": attempted_feedback_calls,
        "successful_feedback_calls": successful_feedback_calls,
        "failed_live_calls": failed_live_calls,
        "provider_tiers_used": provider_tiers_used,
    }


def resolve_cross_paper_relations(
    run_id: str,
    generated_at: str,
    claims_by_paper: dict[str, dict[str, Any]],
    config_groups: dict[str, dict[str, Any]] | None = None,
    relation_timeout_sec: int = 90,
    feedback_timeout_sec: int = 90,
    l2_concurrency_limit: int | None = None,
) -> dict[str, Any]:
    records = [
        build_claim_record(paper_id, claim)
        for paper_id, claims in claims_by_paper.items()
        for claim in claims["items"]
    ]
    candidate_pairs, candidate_coverage = _build_candidate_pairs(records)
    route_summary = {
        "provider_tier": "heuristic",
        "mode": "heuristic-fallback",
        "degraded": True,
        "attempted_live_calls": 0,
        "successful_live_calls": 0,
        "failed_live_calls": 0,
        "attempted_feedback_calls": 0,
        "successful_feedback_calls": 0,
        "provider_tiers_used": [],
        "quality_flags": [],
        "relation_timeout_sec": relation_timeout_sec,
        "feedback_timeout_sec": feedback_timeout_sec,
    }
    live_l2 = (config_groups or {}).get("L2", {})
    resolved_l2_concurrency_limit = _resolve_l2_parallelism(
        l2_concurrency_limit,
        len(candidate_pairs),
        bool(live_l2.get("live_ready")),
    )
    route_summary["l2_concurrency_limit"] = resolved_l2_concurrency_limit
    relation_results: list[dict[str, Any]] = []
    candidate_inputs = [
        (index, left, right, similarity)
        for index, (left, right, similarity) in enumerate(candidate_pairs)
    ]
    if resolved_l2_concurrency_limit <= 1:
        relation_results = [
            _classify_candidate_pair(
                index,
                left,
                right,
                similarity,
                live_l2=live_l2,
                relation_timeout_sec=relation_timeout_sec,
            )
            for index, left, right, similarity in candidate_inputs
        ]
    else:
        with ThreadPoolExecutor(max_workers=resolved_l2_concurrency_limit) as executor:
            relation_results = list(
                executor.map(
                    lambda payload: _classify_candidate_pair(
                        payload[0],
                        payload[1],
                        payload[2],
                        payload[3],
                        live_l2=live_l2,
                        relation_timeout_sec=relation_timeout_sec,
                    ),
                    candidate_inputs,
                )
            )
    relation_results.sort(key=lambda item: item["index"])
    items = [result["item"] for result in relation_results]
    contradiction_inputs = [
        result["contradiction_input"]
        for result in relation_results
        if result.get("contradiction_input")
    ]
    route_summary["attempted_live_calls"] = sum(
        int(result.get("attempted_live_calls", 0)) for result in relation_results
    )
    route_summary["successful_live_calls"] = sum(
        int(result.get("successful_live_calls", 0)) for result in relation_results
    )
    route_summary["failed_live_calls"] = sum(
        int(result.get("failed_live_calls", 0)) for result in relation_results
    )
    route_summary["provider_tiers_used"] = sorted(
        {
            tier
            for result in relation_results
            for tier in result.get("provider_tiers_used", [])
        }
    )
    contradiction_analyses: list[dict[str, Any]] = []
    contradiction_inputs = contradiction_inputs[:4]
    resolved_feedback_concurrency_limit = _resolve_l2_parallelism(
        l2_concurrency_limit,
        len(contradiction_inputs),
        bool(live_l2.get("live_ready")),
    )
    route_summary["feedback_l2_concurrency_limit"] = resolved_feedback_concurrency_limit
    contradiction_results: list[dict[str, Any]] = []
    if resolved_feedback_concurrency_limit <= 1:
        contradiction_results = [
            _analyze_contradiction(
                contradiction,
                live_l2=live_l2,
                feedback_timeout_sec=feedback_timeout_sec,
            )
            for contradiction in contradiction_inputs
        ]
    else:
        with ThreadPoolExecutor(
            max_workers=resolved_feedback_concurrency_limit
        ) as executor:
            contradiction_results = list(
                executor.map(
                    lambda contradiction: _analyze_contradiction(
                        contradiction,
                        live_l2=live_l2,
                        feedback_timeout_sec=feedback_timeout_sec,
                    ),
                    contradiction_inputs,
                )
            )
    contradiction_analyses = [result["analysis"] for result in contradiction_results]
    route_summary["attempted_feedback_calls"] = sum(
        int(result.get("attempted_feedback_calls", 0))
        for result in contradiction_results
    )
    route_summary["successful_feedback_calls"] = sum(
        int(result.get("successful_feedback_calls", 0))
        for result in contradiction_results
    )
    route_summary["failed_live_calls"] += sum(
        int(result.get("failed_live_calls", 0)) for result in contradiction_results
    )
    route_summary["provider_tiers_used"] = sorted(
        set(route_summary["provider_tiers_used"])
        | {
            tier
            for result in contradiction_results
            for tier in result.get("provider_tiers_used", [])
        }
    )
    route_summary["provider_tier"] = (
        route_summary["provider_tiers_used"][0]
        if route_summary["provider_tiers_used"]
        else "heuristic"
    )
    route_summary["degraded"] = (
        route_summary["successful_live_calls"] == 0
        and route_summary["successful_feedback_calls"] == 0
    )
    route_summary["mode"] = (
        "live-llm" if not route_summary["degraded"] else "heuristic-fallback"
    )
    if items and not any(item["edge_type"] == "SIMILAR" for item in items):
        route_summary["quality_flags"].append("equivalent_only")
    if contradiction_inputs and route_summary["successful_feedback_calls"] == 0:
        route_summary["quality_flags"].append(
            "degraded_feedback_contradiction_analysis"
        )
    relation_counts = Counter(item["relation"] for item in items)
    edge_type_counts = Counter(item["edge_type"] for item in items)
    return {
        "run_id": run_id,
        "phase": "phase2",
        "generated_at": generated_at,
        "items": items,
        "contradiction_analyses": contradiction_analyses,
        "candidate_coverage": candidate_coverage,
        "route": route_summary,
        "summary": {
            "relation_count": len(items),
            "relation_counts": dict(relation_counts),
            "edge_type_counts": dict(edge_type_counts),
            "candidate_pair_count": len(candidate_pairs),
            "contradiction_count": len(contradiction_inputs),
        },
        "quality_flags": sorted(
            {flag for item in items for flag in item.get("quality_flags", [])}
            | set(route_summary["quality_flags"])
        ),
    }
