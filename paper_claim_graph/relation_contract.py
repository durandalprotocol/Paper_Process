from __future__ import annotations

import re
from typing import Any

from paper_claim_graph.controlled_enums import ALLOWED_CLAIM_TYPES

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


def _relation_surface_text(claim: dict[str, Any]) -> str:
    return " ".join(
        str(fragment)
        for fragment in (claim.get("claim_text") or "", claim.get("exact_quote") or "")
        if str(fragment).strip()
    )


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
            "lost",
            "weight reduction",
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
        "strong_authoritative_surface": strong_authoritative_surface,
        "normalized_drug_count": len(normalized_drugs),
        "outcome_anchor_count": len(outcome_anchors),
        "topic_term_count": len(topic_terms),
        "claim_type": claim_type,
        "section_type": section_type,
    }
    if extraction_family == "authoritative_live_or_reviewed_claim":
        return {
            "phase2_relation_diagnostic_bucket": "phase1_promoted_or_reviewed_claim",
            "phase2_relation_diagnostic_reason": "phase1_claim_record_contract_present",
            "phase2_relation_diagnostic_explanation": "This claim already carries a Phase1 relation-authority contract, so Phase2 should preserve that contract rather than retyping it.",
            "phase2_relation_surface_flags": surface_flags,
        }
    if strong_authoritative_surface:
        return {
            "phase2_relation_diagnostic_bucket": "needs_authoritative_triage",
            "phase2_relation_diagnostic_reason": "supplementary_method_claim_looks_authoritative_but_requires_phase1_contract",
            "phase2_relation_diagnostic_explanation": "This claim looks semantically strong enough for cross-paper work, but because it came from a supplementary route, Phase2 should keep it triage-only unless Phase1 already promoted it.",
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


def build_claim_record(paper_id: str, claim: dict[str, Any]) -> dict[str, Any]:
    semantics = extract_relation_semantics(claim)
    authority_fields = _preserve_relation_authority_fields(claim)
    phase2_diagnostics = _build_phase2_relation_diagnostics(claim, semantics)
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
            authority_fields.get("phase2_relation_contract_issues", [])
        ),
        "phase2_relation_contract_warnings": list(
            authority_fields.get("phase2_relation_contract_warnings", [])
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
        "eligible": claim_is_eligible_for_cross_paper(
            {**claim, **authority_fields}, semantics
        ),
        "score": float(claim.get("score", 0.0) or 0.0),
        "direction": str(claim.get("direction") or ""),
        "section_type": str(claim.get("section_type") or "OTHER").upper(),
        "claim_type": str(claim.get("claim_type") or ""),
    }
