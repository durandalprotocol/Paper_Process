from __future__ import annotations

import re
from typing import Any

from server.stages.final_claim_extract.claim_normalization import (
    assess_claim_text_publishability,
    detect_parallel_claim_bundle,
)
from server.stages.final_claim_extract.claim_semantics import generic_claim_family_id


_CONTEXT_CLAIM_ROLES = {
    "cited_background",
    "guideline_context",
    "method_design",
    "objective",
    "hypothesis",
    "statistical_plan",
    "speculative_implication",
}

_OWNERSHIP_CONTEXT_MARKERS = (
    "external guideline",
    "guideline context",
    "not current paper finding",
    "not a current paper finding",
    "prior literature",
    "prior study",
    "prior studies",
    "previous study",
    "previous studies",
    "external study summary",
    "external studies",
    "cited background",
    "background context",
    "ownership uncertain",
    "ownership mismatch",
    "topic drift",
    "review_article_context",
    "paper_title_suggests_review_or_commentary",
    "external_study_summary",
)

_BLOCKING_FINAL_QUALITY_MARKERS = (
    "boilerplate_contamination",
    "fragmentary_quote",
    "garbled_quote",
    "incomplete_statement",
    "weak_claim_integrity",
    "not_a_primary_finding",
    "not_a_direct_result_statement",
    "external_study_design_description",
    "review_or_contextual_summary",
    "likely_review_or_evidence_synthesis_context",
    "needs_full_statement_recall",
    "needs_full_text_result_confirmation",
    "missing_evidence",
    "missing_provenance",
    "missing_exact_quote",
    "missing_split_lineage",
    "non_atomic_claim",
    "claim_abstract_only",
    "heuristic_context_scope",
    "ownership_context_blocked",
    "ownership_is_background_synthesis",
    "not_current_paper_primary_finding",
    "current-paper_ownership_for_primary_finding_not_established",
)

_BLOCKING_FINAL_QUALITY_PREFIXES = (
    "topic_drift_risk:",
    "ownership_risk:",
    "claim_role_blocked:",
)

_FREE_TEXT_BLOCKING_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bnot[_ -]?current[_ -]?paper\b", "ownership_context_blocked"),
    (
        r"\bnot[_ -]?current[_ -]?paper[_ -]?primary[_ -]?finding\b",
        "not_current_paper_primary_finding",
    ),
    (r"\bownership[_ -]?(?:not[_ -]?current|uncertain)\b", "ownership_context_blocked"),
    (
        r"\bcurrent[_ -]?paper[_ -]?ownership[_ -]?for[_ -]?primary[_ -]?finding[_ -]?not[_ -]?established\b",
        "current-paper_ownership_for_primary_finding_not_established",
    ),
    (r"\bextern(?:al|ally)[_ -]", "ownership_context_blocked"),
    (r"\bcites?[_ -]?external|external[_ -]?citation\b", "ownership_context_blocked"),
    (
        r"\bprior[_ -]literature|prior[_ -]trial|previous[_ -]stud|recent[_ -]clinical[_ -]trials\b",
        "ownership_context_blocked",
    ),
    (
        r"\breview[_ -]like|review[_ -]or[_ -]contextual|narrative[_ -]context\b",
        "review_or_contextual_summary",
    ),
    (
        r"\blikely[_ -]?review[_ -]?or[_ -]?evidence[_ -]?synthesis[_ -]?context\b",
        "likely_review_or_evidence_synthesis_context",
    ),
    (
        r"\bbackground[_ -]statement|intro[_ -]section|context[_ -]only|ownership[_ -]?not[_ -]?authoritative\b",
        "review_or_contextual_summary",
    ),
    (
        r"\bownership[_ -]?is[_ -]?background[_ -]?synthesis\b",
        "ownership_is_background_synthesis",
    ),
    (
        r"\babstract[_ -]?only|abstract[_ -]section|abstract[_ -]statement\b",
        "claim_abstract_only",
    ),
    (
        r"\b(?:the[_ -]?authors|authors|we)[_ -]?assume[_ -]?that\b",
        "interpretive_practice_implication",
    ),
    (
        r"\bmay[_ -]?even[_ -]?have[_ -]?(?:beneficial|harmful)[_ -]?effects[_ -]?beyond[_ -]?(?:their|its)[_ -]?effect[_ -]?on[_ -]?a[_ -]?risk[_ -]?factor\b",
        "interpretive_practice_implication",
    ),
    (
        r"\bon[_ -]?the[_ -]?basis[_ -]?of[_ -]?the[_ -]?data[_ -]?presented.*\bspecial[_ -]?consideration\b",
        "claim_role_blocked:recommendation",
    ),
    (
        r"\bspecial[_ -]?consideration[_ -]?(?:may[_ -]?(?:now[_ -]?)?need|needs?)[_ -]?to[_ -]?be[_ -]?given\b",
        "claim_role_blocked:recommendation",
    ),
    (
        r"\bdiscussion[_ -]based[_ -]claim|hedged[_ -]language|speculative[_ -]wording|may[_ -]be[_ -]appropriate\b",
        "not_a_primary_finding",
    ),
    (
        r"\bnot[_ -]?a[_ -]?primary|not[_ -]?primary|not[_ -]?direct[_ -]?outcome|not[_ -]?an[_ -]?outcome\b",
        "not_a_primary_finding",
    ),
    (
        r"\bnot[_ -]?a[_ -]?direct[_ -]?result[_ -]?statement\b",
        "not_a_direct_result_statement",
    ),
    (
        r"\bpractice[_ -]recommendation[_ -]not[_ -]result|not[_ -]eligible[_ -]for[_ -]final[_ -]release\b",
        "not_a_primary_finding",
    ),
    (
        r"\brole[_ -]mismatch|claim[_ -]role[_ -]mismatch|mismatch[_ -]with[_ -]allowed[_ -]final[_ -]claim[_ -]roles\b",
        "not_a_primary_finding",
    ),
    (
        r"\bnot[_ -]authoritative[_ -]finding|evidence[_ -]present[_ -]but[_ -]not[_ -]authoritative[_ -]finding\b",
        "not_a_primary_finding",
    ),
    (
        r"\bpractice[_ -]?implication|recommendation[_ -]?based[_ -]?on[_ -]?limited[_ -]?evidence\b",
        "not_a_primary_finding",
    ),
    (
        r"\bstudy[_ -]?design|analysis[_ -]?detail|baseline[_ -]balance|grouped[_ -]into|grouping[_ -]definition[_ -]not[_ -]outcome|not[_ -]?an[_ -]?outcome[_ -]?conclusion\b",
        "external_study_design_description",
    ),
    (
        r"\bprimary[_ -]?outcome[_ -]?endpoint|primary[_ -]?endpoint\b",
        "external_study_design_description",
    ),
    (
        r"\bgeneral[_ -]background|general[_ -]disease[_ -]risk\b",
        "review_or_contextual_summary",
    ),
)

_CONTEXT_PRESERVABLE_FLAGS = {
    "claim_role_blocked:recommendation",
    "ownership_context_blocked",
    "heuristic_context_scope",
    "review_or_contextual_summary",
    "likely_review_or_evidence_synthesis_context",
    "claim_abstract_only",
    "not_a_primary_finding",
    "not_a_direct_result_statement",
    "interpretive_practice_implication",
    "ownership_is_background_synthesis",
    "not_current_paper_primary_finding",
    "current-paper_ownership_for_primary_finding_not_established",
}

_CANONICAL_SIGNAL_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bbackground[_ -]?synthesis\b", "ownership_is_background_synthesis"),
    (
        r"\blikely[_ -]?review[_ -]?or[_ -]?evidence[_ -]?synthesis[_ -]?context\b",
        "likely_review_or_evidence_synthesis_context",
    ),
    (
        r"\bnot[_ -]?a[_ -]?direct[_ -]?result[_ -]?statement\b",
        "not_a_direct_result_statement",
    ),
    (
        r"\bnot[_ -]?current[_ -]?paper[_ -]?primary[_ -]?finding\b",
        "not_current_paper_primary_finding",
    ),
    (
        r"\bcurrent[_ -]?paper[_ -]?ownership[_ -]?for[_ -]?primary[_ -]?finding[_ -]?not[_ -]?established\b",
        "current-paper_ownership_for_primary_finding_not_established",
    ),
)


_STRUCTURED_SIGNAL_CODE_RE = re.compile(r"^[a-z0-9][a-z0-9_:-]{2,}$")


def dedupe_list(values: list[Any]) -> list[str]:
    ordered: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        ordered.append(text)
    return ordered


def compact_evidence_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "content": str(row.get("content") or "")[:280],
        "exact_quote": str(row.get("exact_quote") or "")[:280],
        "source_type": row.get("source_type"),
        "stance": row.get("stance"),
        "strength": row.get("strength"),
        "provenance_refs": row.get("provenance_refs") or [],
        "quality_flags": row.get("quality_flags") or [],
    }


def compact_recall_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "source_type": row.get("source_type"),
        "source_id": row.get("source_id"),
        "recall_type": row.get("recall_type"),
        "score": row.get("score"),
        "content_snapshot": row.get("content_snapshot") or {},
    }


def compact_gap_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "gap_type": row.get("gap_type"),
        "target_area": row.get("target_area"),
        "severity": row.get("severity"),
    }


def compact_cross_source_flag(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "data_point": row.get("data_point"),
        "status": row.get("status"),
        "note": row.get("note"),
    }


def compact_chunk_context(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "chunk_type": row.get("chunk_type"),
        "section_type": row.get("section_type"),
        "chunk_text": str(row.get("chunk_text") or "")[:500],
    }


def compact_table_or_image_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "summary": row.get("summary") or row.get("description") or row.get("caption"),
        "key_datapoints": row.get("key_datapoints") or [],
        "structured_data": row.get("structured_data") or {},
    }


def claim_role(*, normalized: dict[str, Any], paper_genre: str) -> str:
    claim_text = str(normalized.get("claim_text") or "")
    section_type = str(normalized.get("section_type") or "").lower()
    lowered = claim_text.lower()
    if re.search(r"\b(?:the authors|authors|we)\s+assume\s+that\b", lowered):
        return "speculative_implication"
    if re.search(
        r"\bmay\s+even\s+have\s+(?:beneficial|harmful)\s+effects\s+beyond\s+(?:their|its)\s+effect\s+on\s+a\s+risk\s+factor\b",
        lowered,
    ):
        return "speculative_implication"
    if re.search(
        r"\bon\s+the\s+basis\s+of\s+the\s+data\s+presented\b",
        lowered,
    ) and re.search(r"\bspecial\s+consideration\b", lowered):
        return "recommendation"
    if re.search(
        r"\bspecial\s+consideration\s+(?:may\s+(?:now\s+)?need|needs?)\s+to\s+be\s+given\b",
        lowered,
    ):
        return "recommendation"
    if speculative_surface(lowered):
        return "speculative_implication"
    if background_risk_surface(lowered):
        return "cited_background"
    if _is_recommendation_like_surface(lowered):
        return "recommendation"
    if paper_genre == "meta_analysis" and section_type in {
        "abstract",
        "results",
        "discussion",
        "conclusion",
        "body",
        "other",
    }:
        if any(
            token in lowered
            for token in (
                "results showed",
                "our data support",
                "analysis suggest",
                "meta-analysis",
                "meta analysis",
                "benefits and harms",
                "should be considered",
                "may be a better",
                "should be included",
            )
        ):
            if any(
                token in lowered
                for token in (
                    "should",
                    "recommended",
                    "recommend",
                    "may be a better",
                    "should be included",
                    "should be considered",
                )
            ):
                return "recommendation"
            return "primary_finding"
    if any(
        token in lowered
        for token in (
            "previous studies",
            "earlier studies",
            "other studies",
            "historically",
            "prior trials",
            "prior evidence",
        )
    ):
        return "cited_background"
    if section_type in {"methods", "method", "materials", "protocol", "appendix"}:
        return "method_design"
    if any(
        token in lowered
        for token in (
            "we searched",
            "we did a meta-analysis",
            "methods and results",
            "trial registration",
            "current controlled trials number",
            "clinicaltrials.gov",
            "registered",
        )
    ):
        return "method_design"
    if paper_genre == "guideline":
        if any(
            token in lowered
            for token in (
                "should",
                "recommended",
                "recommend",
                "less stringent",
                "individualized",
                "personalized",
                "target of",
                "goals should",
            )
        ):
            return "recommendation"
        return "guideline_context"
    if any(
        token in lowered
        for token in (
            "guidelines recommend",
            "guideline recommends",
            "current recommendations indicate",
            "ada has advised",
            "medical societies",
            "skyler et al",
        )
    ):
        return "guideline_context"
    if any(
        token in lowered
        for token in (
            "should",
            "recommended",
            "recommend",
            "must",
            "consideration should",
            "clinicians should",
            "future research should",
            "appropriate for patients",
            "goals should",
            "targets should",
        )
    ):
        return "recommendation"
    if any(
        token in lowered
        for token in (
            "objective",
            "aim",
            "purpose",
            "to guide clinicians",
            "to provide clinicians",
            "guidance statement to",
        )
    ):
        return "objective"
    if any(token in lowered for token in ("hypothesis", "hypothesized")):
        return "hypothesis"
    if any(token in lowered for token in ("statistical analysis", "power calculation")):
        return "statistical_plan"
    if any(
        token in lowered
        for token in (
            "drug and device developers",
            "serve as an incentive",
            "promulgation of those strategies",
        )
    ):
        return "speculative_implication"
    if any(token in lowered for token in ("blood pressure", " bp ", "bp targets")):
        return "cited_background"
    if any(
        token in lowered
        for token in (
            "background",
            "prior",
            "historical",
            "previous studies",
            "earlier studies",
            "other studies",
            "guidelines recommend",
        )
    ):
        return "cited_background"
    if section_type in {"introduction", "background"}:
        return "cited_background"
    if authoritative_factual_surface(claim_text=claim_text, section_type=section_type):
        return "primary_finding"
    return "cited_background"


def source_scope(*, claim_text: str, claim_role: str, paper_genre: str) -> str:
    if claim_role in _CONTEXT_CLAIM_ROLES:
        return "context_only"
    if paper_genre == "clinical_discussion":
        return "context_only"
    lowered = claim_text.lower()
    if speculative_surface(lowered) or background_risk_surface(lowered):
        return "context_only"
    if references_external_ownership(lowered) and paper_genre != "meta_analysis":
        return "context_only"
    if paper_genre == "guideline" and claim_role != "recommendation":
        return "context_only"
    return "current_paper"


def claim_evidence_ready_for_final(
    *,
    normalized: dict[str, Any],
    paper_primary_evidence_mode: str,
    has_evidence: bool,
    has_provenance: bool,
    has_exact_quote: bool,
) -> bool:
    if paper_primary_evidence_mode in {"full_text_blocked", "abstract_only"}:
        return False
    return bool(has_evidence and has_provenance and has_exact_quote)


def needs_recall_for_final(
    *,
    candidate: dict[str, Any],
    l2_result: dict[str, Any],
    has_evidence: bool,
    has_provenance: bool,
    has_exact_quote: bool,
    blocking_quality_flags: list[str] | None = None,
) -> bool:
    if not has_evidence or not has_provenance or not has_exact_quote:
        return True
    if blocking_quality_flags:
        return True
    if str(l2_result.get("review_status") or "") != "completed":
        return True
    if not bool(l2_result.get("needs_recall")):
        return False
    blocking_markers = (
        "provider_unavailable",
        "review_incomplete",
        "missing_evidence",
        "missing_provenance",
        "missing_exact_quote",
        "needs_full_text_result_confirmation",
        "composite_endpoint_definition_needs_verification",
    )
    flags = [
        str(item)
        for item in [
            *(candidate.get("candidate_flags") or []),
            *(l2_result.get("quality_flags") or []),
        ]
    ]
    return any(any(marker in flag for marker in blocking_markers) for flag in flags)


def blocking_final_quality_flags(*, flags: list[str], claim_text: str) -> list[str]:
    normalized_flags: list[str] = []
    seen: set[str] = set()
    for raw_flag in flags:
        flag = str(raw_flag or "").strip()
        lowered = flag.lower()
        if not lowered:
            continue
        if lowered in _BLOCKING_FINAL_QUALITY_MARKERS or lowered.startswith(
            _BLOCKING_FINAL_QUALITY_PREFIXES
        ):
            if flag not in seen:
                normalized_flags.append(flag)
                seen.add(flag)
        normalized_free_text = re.sub(r"[^a-z0-9]+", "_", lowered).strip("_")
        for pattern, derived_flag in _FREE_TEXT_BLOCKING_PATTERNS:
            if re.search(pattern, normalized_free_text):
                if derived_flag not in seen:
                    normalized_flags.append(derived_flag)
                    seen.add(derived_flag)
    lowered_claim = claim_text.lower()
    if re.search(r"\b(?:the authors|authors|we)\s+assume\s+that\b", lowered_claim):
        for marker in ("interpretive_practice_implication", "not_a_primary_finding"):
            if marker not in seen:
                normalized_flags.append(marker)
                seen.add(marker)
    if re.search(
        r"\bmay\s+even\s+have\s+(?:beneficial|harmful)\s+effects\s+beyond\s+(?:their|its)\s+effect\s+on\s+a\s+risk\s+factor\b",
        lowered_claim,
    ):
        if "interpretive_practice_implication" not in seen:
            normalized_flags.append("interpretive_practice_implication")
            seen.add("interpretive_practice_implication")
    if re.search(
        r"\bon\s+the\s+basis\s+of\s+the\s+data\s+presented\b",
        lowered_claim,
    ) and re.search(r"\bspecial\s+consideration\b", lowered_claim):
        if "claim_role_blocked:recommendation" not in seen:
            normalized_flags.append("claim_role_blocked:recommendation")
            seen.add("claim_role_blocked:recommendation")
    if re.search(
        r"\bspecial\s+consideration\s+(?:may\s+(?:now\s+)?need|needs?)\s+to\s+be\s+given\b",
        lowered_claim,
    ):
        if "claim_role_blocked:recommendation" not in seen:
            normalized_flags.append("claim_role_blocked:recommendation")
            seen.add("claim_role_blocked:recommendation")
    if _is_recommendation_like_surface(lowered_claim):
        for marker in (
            "claim_role_blocked:recommendation",
            "not_a_primary_finding",
        ):
            if marker not in seen:
                normalized_flags.append(marker)
                seen.add(marker)
    if speculative_surface(lowered_claim):
        for marker in (
            "interpretive_practice_implication",
            "not_a_primary_finding",
        ):
            if marker not in seen:
                normalized_flags.append(marker)
                seen.add(marker)
    if background_risk_surface(lowered_claim):
        for marker in (
            "review_or_contextual_summary",
            "not_a_primary_finding",
        ):
            if marker not in seen:
                normalized_flags.append(marker)
                seen.add(marker)
    if lowered_claim.startswith("abstract:") and "claim_abstract_only" not in seen:
        normalized_flags.append("claim_abstract_only")
        seen.add("claim_abstract_only")
    if (
        "submit your manuscript here" in lowered_claim
        and "boilerplate_contamination" not in seen
    ):
        normalized_flags.append("boilerplate_contamination")
        seen.add("boilerplate_contamination")
    if re.search(
        r"\beach\s+(?:study|trial)\s+was\s+designed\s+to\s+evaluate\b",
        lowered_claim,
    ):
        for marker in (
            "external_study_design_description",
            "not_a_primary_finding",
        ):
            if marker not in seen:
                normalized_flags.append(marker)
                seen.add(marker)
    if re.match(r"^(?:we\s+)?recommend\s+particularly\b", lowered_claim):
        if "fragmentary_quote" not in seen:
            normalized_flags.append("fragmentary_quote")
            seen.add("fragmentary_quote")
    return normalized_flags


def normalize_signal_codes(
    *, flags: list[str], notes: list[str], claim_text: str
) -> list[str]:
    signal_codes = dedupe_list(
        [
            *flags,
            *blocking_final_quality_flags(flags=flags, claim_text=claim_text),
        ]
    )
    seen = set(signal_codes)
    for raw_note in notes:
        lowered = str(raw_note or "").strip().lower()
        if not lowered or not _STRUCTURED_SIGNAL_CODE_RE.fullmatch(lowered):
            continue
        if lowered not in seen:
            signal_codes.append(lowered)
            seen.add(lowered)
    return signal_codes


def _is_recommendation_like_surface(lowered_claim: str) -> bool:
    compact = " ".join(str(lowered_claim or "").split())
    if not compact:
        return False
    if re.search(r"\bmay\s+be\s+appropriate\b", compact):
        return True
    if re.search(r"\breasonable\s+goal\b", compact):
        return True
    if re.search(
        r"\b(?:target|hba1c\s+level|hemoglobin\s+a1c\s+level).{0,80}\bmay\s+be\s+appropriate\b",
        compact,
    ):
        return True
    if re.search(r"\bbased\s+on\s+individualized\s+assessment\b", compact):
        return True
    if re.search(
        r"\bshould\s+be\s+based\s+on\s+a\s+discussion\s+of\s+the\s+benefits\s+and\s+harms\b",
        compact,
    ):
        return True
    if re.search(r"\b(?:is|are)\s+suggested\s+to\b", compact):
        return True
    if re.search(r"\b(?:is|are)\s+advised\s+to\b", compact):
        return True
    return False


def speculative_surface(lowered_claim: str) -> bool:
    compact = " ".join(str(lowered_claim or "").split())
    if not compact:
        return False
    return bool(
        re.search(r"\bit is likely that\b", compact)
        or re.search(r"\blikely that\b", compact)
        or re.search(r"\beven if it could be proven\b", compact)
        or re.search(r"\bmay be modest\b", compact)
        or re.search(r"\bcould be modest\b", compact)
    )


def background_risk_surface(lowered_claim: str) -> bool:
    compact = " ".join(str(lowered_claim or "").split())
    if not compact:
        return False
    return bool(
        re.search(r"\bis associated with a high risk of\b", compact)
        and re.search(
            r"\b(complication|complications|macrovascular|microvascular|cardiovascular events|cvd)\b",
            compact,
        )
    )


def authoritative_factual_surface(*, claim_text: str, section_type: str) -> bool:
    compact = " ".join(str(claim_text or "").lower().split())
    normalized_section = str(section_type or "").lower()
    if not compact:
        return False
    if normalized_section in {
        "introduction",
        "background",
        "methods",
        "method",
        "materials",
        "protocol",
        "appendix",
    }:
        return False
    if (
        _is_recommendation_like_surface(compact)
        or speculative_surface(compact)
        or background_risk_surface(compact)
        or references_external_ownership(compact)
    ):
        return False
    quantitative_result = bool(
        re.search(
            r"\b(p\s*[<=>]|hazard ratio|odds ratio|risk ratio|relative risk|confidence interval|ci\b|%|mmol/l|mg/dl|hb?a1c\s*[<=>])",
            compact,
        )
    )
    result_language = bool(
        re.search(
            r"\b(results? (?:show|showed|demonstrate|demonstrated|found)|we found|compared with|versus|vs\.?|reduced?|decreased?|increased?|improved?|lower(?:ed)?|higher|no significant difference|significant(?:ly)?|was observed|were observed)\b",
            compact,
        )
    )
    return quantitative_result or result_language


def context_preservable_only(*, flags: list[str], claim_text: str) -> bool:
    derived = blocking_final_quality_flags(flags=flags, claim_text=claim_text)
    return bool(derived) and all(flag in _CONTEXT_PRESERVABLE_FLAGS for flag in derived)


def has_blocking_authoritative_quality_flags(
    *, flags: list[str], claim_text: str
) -> bool:
    return bool(blocking_final_quality_flags(flags=flags, claim_text=claim_text))


def topic_relevance_ready(candidate: dict[str, Any]) -> bool:
    normalized_text = str(candidate["normalized"].get("claim_text") or "").lower()
    if any(
        flag.startswith("topic_drift_risk:")
        for flag in (candidate.get("candidate_flags") or [])
    ):
        return False
    if any(
        token in normalized_text
        for token in (
            "blood pressure",
            "hypertension",
            " bp ",
            "serve as an incentive",
            "drug and device developers",
            "promulgation of those strategies",
        )
    ):
        return False
    return True


def has_contextual_ownership_signals(
    *, claim_text: str, claim_role: str, notes: list[str]
) -> bool:
    lowered_claim = claim_text.lower()
    lowered_notes = [str(note or "").lower().replace("_", " ") for note in notes]
    if claim_role in _CONTEXT_CLAIM_ROLES:
        return True
    if any(marker in lowered_claim for marker in _OWNERSHIP_CONTEXT_MARKERS):
        return True
    if any(
        marker in note
        for note in lowered_notes
        for marker in _OWNERSHIP_CONTEXT_MARKERS
    ):
        return True
    return references_external_ownership(lowered_claim)


def references_external_ownership(lowered_claim_text: str) -> bool:
    compact = " ".join(str(lowered_claim_text or "").split())
    if re.search(r"\[[0-9,\-\s]+\]", compact):
        return True
    if any(
        token in compact
        for token in (
            "previous studies",
            "earlier studies",
            "other studies",
            "prior trials",
            "historically",
            "according to",
            "as reported by",
            "x et al",
            "et al.",
            "several studies demonstrated",
            "many guidelines suggest",
            "has been shown",
            "have shown",
            "randomized controlled trials",
            "randomised controlled trials",
        )
    ):
        return True
    if any(
        token in compact
        for token in (
            "guidelines recommend",
            "the guideline recommends",
            "consensus recommends",
            "prior evidence suggests",
            "meta-analysis showed",
            "meta analysis showed",
        )
    ):
        return True
    return False


def claim_family_id(claim_text: str) -> str:
    return generic_claim_family_id(claim_text=claim_text)


def atomicity_check(normalized: dict[str, Any]) -> dict[str, Any]:
    claim_text = str(normalized.get("claim_text") or "")
    publishability = assess_claim_text_publishability(claim_text)
    sentence_boundary_count = sentence_boundary_count_for_text(claim_text)
    citation_marker_count = claim_text.count("[") + claim_text.count(") ")
    heuristic_non_atomic = (
        (len(claim_text) > 320 and sentence_boundary_count > 1)
        or sentence_boundary_count > 2
        or citation_marker_count > 3
    )
    split_from = normalized.get("split_from")
    split_siblings = list(normalized.get("split_siblings") or [])
    has_split_lineage = bool(split_from or split_siblings)
    candidate_fragments = [publishability["cleaned_text"] or claim_text.strip()]
    bundle_detected = (
        detect_parallel_claim_bundle(claim_text)
        or publishability["multiple_assertions"]
        or heuristic_non_atomic
        or bool(
            re.search(
                r"\b(?:but|however|whereas)\s+there\s+(?:is|are|was|were)\b",
                claim_text,
                flags=re.IGNORECASE,
            )
        )
    )
    is_atomic = publishability["publishable"] and not bundle_detected
    requires_split_lineage = bundle_detected
    return {
        "is_atomic": is_atomic,
        "ready_for_final": is_atomic,
        "requires_split_lineage": requires_split_lineage,
        "has_split_lineage": has_split_lineage,
        "detail": {
            "candidate_fragments": candidate_fragments,
            "sentence_boundary_count": sentence_boundary_count,
            "citation_marker_count": citation_marker_count,
            "split_from": split_from,
            "split_siblings": split_siblings,
            "bundle_detected": bundle_detected,
            "publishability": publishability,
        },
    }


def sentence_boundary_count_for_text(claim_text: str) -> int:
    text = " ".join(str(claim_text or "").split())
    if not text:
        return 0
    boundaries = [
        item for item in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if item.strip()
    ]
    return max(1, len(boundaries))


def transformation_actions(normalized: dict[str, Any]) -> list[dict[str, Any]]:
    split_from = normalized.get("split_from")
    split_siblings = list(normalized.get("split_siblings") or [])
    if not split_from and not split_siblings:
        return []
    child_claim_ids = [split_from] if split_from else []
    child_claim_ids.extend(
        [normalized.get("normalized_claim_id")]
        if normalized.get("normalized_claim_id")
        else []
    )
    child_claim_ids.extend(split_siblings)
    return [
        {
            "action": "split",
            "split_from": split_from,
            "split_siblings": split_siblings,
            "child_claim_ids": [item for item in child_claim_ids if item != split_from],
        }
    ]
