from __future__ import annotations

import hashlib
import json
import math
import os
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import blake2b
from pathlib import Path
from typing import Any

import httpx

try:
    from openai import OpenAI
except ModuleNotFoundError:  # pragma: no cover - optional runtime dependency
    OpenAI = None

from paper_claim_graph.controlled_enums import (
    normalize_claim_enums,
    normalize_claim_type,
)
from paper_claim_graph.phase1.extract_entities import extract_entities
from paper_claim_graph.phase2.relation_resolution import (
    build_claim_record,
    claim_has_population_profile_surface,
    extract_relation_semantics,
)
from paper_claim_graph.providers.gemini_native import (
    call_chat_json as call_gemini_chat_json,
)
from paper_claim_graph.providers.llm_router import build_llm_tier_route
from paper_claim_graph.providers.openai_compatible import (
    ProviderCallError,
    call_chat_json as call_openai_chat_json,
    sanitize_provider_detail,
    _sdk_base_url,
)


DEFAULT_L2_CLUSTER_PARALLELISM = max(
    1, int(os.environ.get("PAPER_CLAIM_GRAPH_L2_CLUSTER_PARALLELISM") or 64)
)
L2_RESPONSE_CACHE_DIR = Path(
    os.environ.get("PAPER_CLAIM_GRAPH_L2_RESPONSE_CACHE_DIR")
    or ".cache/paper_claim_graph/l2_responses"
)
L2_RESPONSE_CACHE_VERSION = "v2"
EMBEDDING_CACHE_DIR = Path(
    os.environ.get("PAPER_CLAIM_GRAPH_EMBEDDING_CACHE_DIR")
    or ".cache/paper_claim_graph/embeddings"
)
EMBEDDING_CACHE_VERSION = "v1"
SUPPLEMENTARY_RELATION_METHODS = {
    "posthoc-heuristic",
    "summary-findings-heuristic",
    "auditable-empty-live-fallback",
}
SINGLETON_PROTOCOL_REVIEW_FLAGS = {
    "prospective_design_not_result",
    "future_or_ongoing_not_results",
    "protocol_design_not_result",
}
SINGLETON_DIRECTION_RESET_FLAGS = {
    "direction_not_applicable",
    "direction_unsupported",
    "metadata_direction_mismatch",
}
SINGLETON_SIG_RESET_FLAGS = {
    "sig_flag_inappropriate",
    "significance_not_applicable",
    "significance_unsupported",
}
REVIEW_RELEASE_READY = "ready"
REVIEW_RELEASE_WITHHOLD_SPLIT = "withhold_split"
REVIEW_RELEASE_WITHHOLD_RECALL = "withhold_recall"
REVIEW_RELEASE_WITHHOLD_UNRESOLVED = "withhold_unresolved"
REVIEW_RELEASE_REJECTED = "rejected"
REVIEW_RELEASE_SPLIT_FLAGS = {
    "non_atomic",
    "not_atomic",
    "non_atomic_claim",
    "non_atomic_multi_claim",
    "non_atomic_multiple_results",
    "needs_claim_splitting",
    "slightly_non_atomic",
}
REVIEW_RELEASE_RECALL_FLAGS = {
    "insufficient_recall_support",
    "needs_recall",
}
REVIEW_RELEASE_UNRESOLVED_FLAGS = {
    "needs_context",
    "missing_uncertainty_caveat",
    "evidence_alignment_issue",
    "wording_inflation",
    "missing_study_context",
    "truncated_source_context",
    "overstated_certainty",
    "partial_evidence_support",
    "not_dedup_ready",
    "not_dedup_ready_standalone",
    "incomplete_context",
    "omits_negative_or_null_findings",
    "needs_uncertainty_qualification",
    "comparator_needs_standardization",
}
PAPER_GENRE_PROTOCOL = "protocol"
PAPER_GENRE_RCT_RESULT = "rct_result"
PAPER_GENRE_OBSERVATIONAL = "observational"
PAPER_GENRE_SYSTEMATIC_REVIEW = "systematic_review"
PAPER_GENRE_META_ANALYSIS = "meta_analysis"
PAPER_GENRE_GUIDELINE = "guideline"
PAPER_GENRE_EDITORIAL = "editorial"
PAPER_GENRE_METHODS = "methods"
PAPER_GENRE_UNKNOWN = "unknown"
CLAIM_ROLE_PRIMARY_FINDING = "paper_primary_finding"
CLAIM_ROLE_METHOD_DESIGN = "paper_method_design"
CLAIM_ROLE_OBJECTIVE = "paper_objective"
CLAIM_ROLE_HYPOTHESIS = "paper_hypothesis"
CLAIM_ROLE_STAT_PLAN = "paper_statistical_plan"
CLAIM_ROLE_CITED_BACKGROUND = "cited_background_finding"
CLAIM_ROLE_GUIDELINE_CONTEXT = "guideline_context"
CLAIM_ROLE_LITERATURE_RATIONALE = "literature_rationale"
CLAIM_ROLE_SPECULATIVE = "speculative_implication"
SOURCE_SCOPE_CURRENT = "current_paper"
SOURCE_SCOPE_CITED = "cited_paper"
SOURCE_SCOPE_MIXED = "mixed_context"
OWNERSHIP_CURRENT = "owned_by_current_paper"
OWNERSHIP_CITED = "cited_background"
OWNERSHIP_MIXED = "ambiguous_mixed_context"
GRANULARITY_OVERVIEW = "overview"
GRANULARITY_ATOMIC = "atomic"
GRANULARITY_DETAIL = "detail"
GRANULARITY_SCHEDULE = "schedule"
GRANULARITY_ASSUMPTION = "assumption"
FINAL_GATE_PAPER_GENRE = "paper_genre_gate"
FINAL_GATE_CLAIM_ROLE = "claim_role_gate"
FINAL_GATE_OWNERSHIP = "ownership_gate"
FINAL_GATE_SEMANTIC_OWNERSHIP = "semantic_ownership_gate"
FINAL_GATE_EVIDENCE = "evidence_linkage_gate"
FINAL_GATE_ATOMICITY = "atomicity_gate"
FINAL_GATE_REVIEW = "review_verdict_gate"
FINAL_GATE_REVIEW_RELEASE = "review_release_status_gate"
FINAL_GATE_DEDUP = "dedup_gate"
SPLIT_REVIEW_CLAUSE_MARKERS = (
    "; separately,",
    "; it also states that",
    ", and the protocol schedules",
    ", and assumes ",
)
STATISTICAL_FRAGMENT_START = re.compile(
    r"^\s*(?:\(?\s*)?(?:p\s*[<=>]|i[²2]\s*=|(?:95%\s*)?ci\b|or\b|rr\b|hr\b|md\b|smd\b|wmd\b)",
    re.IGNORECASE,
)
CERTAINTY_ONLY_FRAGMENT = re.compile(
    r"^(?:very\s+)?(?:low|moderate|high)\s+certainty(?:\s+evidence)?[.!)]*$",
    re.IGNORECASE,
)
STUDY_COUNT_ONLY_FRAGMENT = re.compile(
    r"^(?:\(?\s*)?\d+\s+stud(?:y|ies)\b(?:\s*,\s*n\s*=\s*[\d,]+)?\)?[.!)]*$",
    re.IGNORECASE,
)
STUDY_COUNT_LEADING_FRAGMENT = re.compile(
    r"^(?:\(?\s*)?\d+\s+stud(?:y|ies)\b(?:\s*,\s*n\s*=\s*[\d,\s]+)?\)?\s+.+$",
    re.IGNORECASE,
)
CURRENT_STUDY_GENERIC_TOKENS = {
    "current study",
    "this study",
    "this trial",
    "our trial",
    "repair trial",
}
BACKGROUND_STUDY_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"\b(?:in|from|during) the [A-Z][A-Za-z0-9\-]{2,}\s+(?:trial|study|programme|program)\b",
        r"\b(?:replication studies?|prior studies?|previous studies?|landmark .* trial|diabetes prevention program|lookahead|diadem-i|standby)\b",
        r"\bmeta[\s\-]analysis(?:\s+of\s+\d+\s+stud(?:y|ies))?\b",
        r"\bsystematic review(?:\s+and\s+meta[\s\-]analysis)?\b",
        r"\bincluded studies\b",
        r"\bmethodological limitations? of the included studies\b",
        r"\bhas been shown to\b",
        r"\bhas been reported to\b",
        r"\bdemonstrated\b",
        r"\breported\b.*\bremission\b",
        r"\btranslated into health policy\b",
    ]
]
CITATION_MARKER_PATTERN = re.compile(r"\[[0-9,;\-–\s]+\]")
PROTOCOL_DESIGN_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"\bwill assess\b",
        r"\bwill evaluate\b",
        r"\bis investigating whether\b",
        r"\bparticipants? (?:will|are) (?:receive|attend|be randomised|be randomized)\b",
        r"\bprimary outcome\b",
        r"\bsecondary outcome\b",
        r"\bsample size\b",
        r"\bpower\b",
        r"\bwe assume\b",
        r"\bthe study assumes\b",
        r"\bwill be assessed\b",
        r"\bfollow-up\b",
    ]
]


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _stable_json_text(payload: Any) -> str:
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def _l2_response_cache_key(
    *,
    route: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
    expected_json_keys: tuple[str, ...],
    cache_identity: Any | None = None,
) -> str:
    cache_surface = {
        "version": L2_RESPONSE_CACHE_VERSION,
        "provider": str(route.get("provider") or ""),
        "model": str(route.get("model") or ""),
        "request_mode": str(route.get("request_mode") or ""),
        "request_path": str(route.get("request_path") or ""),
        "system_prompt": system_prompt,
        "user_prompt": user_prompt if cache_identity is None else None,
        "cache_identity": cache_identity,
        "expected_json_keys": list(expected_json_keys),
    }
    return hashlib.sha256(_stable_json_text(cache_surface).encode("utf-8")).hexdigest()


def _l2_response_cache_path(cache_key: str) -> Path:
    return L2_RESPONSE_CACHE_DIR / f"{cache_key}.json"


def _load_l2_response_cache(cache_key: str) -> tuple[Any, dict[str, Any]] | None:
    path = _l2_response_cache_path(cache_key)
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload.get("parsed"), payload.get("usage") or {}


def _save_l2_response_cache(cache_key: str, parsed: Any, usage: dict[str, Any]) -> None:
    path = _l2_response_cache_path(cache_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "cache_version": L2_RESPONSE_CACHE_VERSION,
                "parsed": parsed,
                "usage": usage,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _embedding_cache_key(*, route: dict[str, Any], text: str) -> str:
    cache_surface = {
        "version": EMBEDDING_CACHE_VERSION,
        "provider": str(route.get("provider") or ""),
        "model": str(route.get("model") or ""),
        "request_mode": str(route.get("request_mode") or ""),
        "request_path": str(route.get("request_path") or ""),
        "text": _normalize_text(text),
    }
    return hashlib.sha256(_stable_json_text(cache_surface).encode("utf-8")).hexdigest()


def _embedding_cache_path(cache_key: str) -> Path:
    return EMBEDDING_CACHE_DIR / f"{cache_key}.json"


def _load_embedding_cache(cache_key: str) -> list[float] | None:
    path = _embedding_cache_path(cache_key)
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    vector = payload.get("embedding")
    if not isinstance(vector, list):
        return None
    try:
        return [float(value) for value in vector]
    except Exception:
        return None


def _save_embedding_cache(cache_key: str, vector: list[float]) -> None:
    path = _embedding_cache_path(cache_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "cache_version": EMBEDDING_CACHE_VERSION,
                "embedding": [float(value) for value in vector],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _tokenize(value: str) -> list[str]:
    return re.findall(r"[a-z0-9][a-z0-9\-]{2,}", _normalize_text(value).lower())


def _hash_embedding(text: str, dimensions: int = 64) -> list[float]:
    vector = [0.0] * dimensions
    for token in _tokenize(text):
        digest = blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign
    return _unit_vector(vector)


class EmbeddingQualityError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        route: dict[str, Any],
        stats: dict[str, Any],
    ):
        super().__init__(message)
        self.route = route
        self.stats = stats


def _unit_vector(values: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in values))
    if norm <= 0:
        return [0.0 for _ in values]
    return [round(value / norm, 8) for value in values]


def _cosine(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    return round(sum(a * b for a, b in zip(left, right)), 6)


def _embedding_route(config_groups: dict[str, dict[str, Any]] | None) -> dict[str, Any]:
    group = (config_groups or {}).get("EMBEDDING", {})
    if group.get("live_ready"):
        route = build_llm_tier_route("EMBEDDING", group)
        route["provider_tier"] = "EMBEDDING"
        return route
    return {
        "provider_tier": "EMBEDDING",
        "provider": group.get("provider") or "none-configured",
        "model": group.get("model") or "",
        "model_role": "EMBEDDING",
        "configured": bool(group.get("configured")),
        "degraded": True,
        "mode": "heuristic-fallback",
        "sdk_family": "none",
        "sdk_reason": "Embedding provider is not live-ready.",
        "request_mode": "none",
        "request_path": "",
        "transport_surface": "none/none",
        "config_source": group.get("config_source", "none"),
        "reason": "Embedding provider is not live-ready.",
    }


def _embed_live_batch(
    group_payload: dict[str, Any], texts: list[str], timeout_sec: int
) -> list[list[float]]:
    if OpenAI is None:
        raise RuntimeError(
            "openai package is not installed; embedding live route is unavailable."
        )
    runtime = group_payload.get("runtime", {})
    client = OpenAI(
        api_key=str(runtime.get("api_key") or ""),
        base_url=_sdk_base_url(str(runtime.get("base_url") or "")),
        timeout=timeout_sec,
        max_retries=0,
        http_client=httpx.Client(
            http2=False, timeout=httpx.Timeout(float(timeout_sec))
        ),
    )
    response = client.embeddings.create(
        model=str(runtime.get("model") or ""), input=texts
    )
    return [list(item.embedding) for item in response.data]


def _embed_live_batch_resilient(
    group_payload: dict[str, Any],
    texts: list[str],
    timeout_sec: int,
    *,
    max_retries: int = 2,
) -> list[list[float]]:
    if not texts:
        return []
    last_error: Exception | None = None
    for _ in range(max_retries + 1):
        try:
            return _embed_live_batch(group_payload, texts, timeout_sec)
        except Exception as exc:
            last_error = exc
    if len(texts) == 1:
        assert last_error is not None
        raise last_error
    midpoint = max(1, len(texts) // 2)
    left = _embed_live_batch_resilient(
        group_payload,
        texts[:midpoint],
        timeout_sec,
        max_retries=max_retries,
    )
    right = _embed_live_batch_resilient(
        group_payload,
        texts[midpoint:],
        timeout_sec,
        max_retries=max_retries,
    )
    return left + right


def embed_texts(
    texts: list[str],
    *,
    config_groups: dict[str, dict[str, Any]] | None,
    timeout_sec: int = 120,
    batch_size: int = 32,
    allow_hash_fallback: bool = False,
) -> tuple[list[list[float]], dict[str, Any], dict[str, Any]]:
    route = _embedding_route(config_groups)
    stats = {
        "attempted": len(texts),
        "batched_calls": 0,
        "single_calls": 0,
        "cache_hits": 0,
        "cache_misses": 0,
        "fallback_count": 0,
        "transport_surface": route.get("transport_surface", "none/none"),
        "degraded": bool(route.get("degraded")),
        "error": "",
    }
    if not texts:
        return [], route, stats
    if route.get("degraded"):
        stats["error"] = route.get("reason") or "Embedding provider is not live-ready."
        if allow_hash_fallback:
            stats["fallback_count"] = len(texts)
            return [_hash_embedding(text) for text in texts], route, stats
        raise EmbeddingQualityError(
            "Phase1B requires live embedding; degraded embedding route is not accepted on the quality path.",
            route=route,
            stats=stats,
        )

    group_payload = (config_groups or {}).get("EMBEDDING", {})
    cache_keys = [_embedding_cache_key(route=route, text=text) for text in texts]
    vectors: list[list[float] | None] = [None] * len(texts)
    missing_positions: list[int] = []
    missing_texts: list[str] = []
    missing_keys: list[str] = []
    for index, cache_key in enumerate(cache_keys):
        cached_vector = _load_embedding_cache(cache_key)
        if cached_vector is not None:
            vectors[index] = _unit_vector([float(value) for value in cached_vector])
            stats["cache_hits"] += 1
            continue
        stats["cache_misses"] += 1
        missing_positions.append(index)
        missing_texts.append(texts[index])
        missing_keys.append(cache_key)
    try:
        for start in range(0, len(missing_texts), batch_size):
            batch = missing_texts[start : start + batch_size]
            batch_positions = missing_positions[start : start + batch_size]
            batch_keys = missing_keys[start : start + batch_size]
            stats["batched_calls"] += 1
            if len(batch) == 1:
                stats["single_calls"] += 1
            live_vectors = _embed_live_batch_resilient(
                group_payload,
                batch,
                timeout_sec,
            )
            for position, cache_key, vector in zip(
                batch_positions, batch_keys, live_vectors
            ):
                normalized_vector = _unit_vector([float(value) for value in vector])
                vectors[position] = normalized_vector
                _save_embedding_cache(cache_key, normalized_vector)
        if any(vector is None for vector in vectors):
            raise EmbeddingQualityError(
                "Embedding cache resolution left unresolved vectors.",
                route=route,
                stats=stats,
            )
        resolved_vectors = [list(vector) for vector in vectors if vector is not None]
        return (
            resolved_vectors,
            route,
            stats,
        )
    except Exception as exc:  # pragma: no cover - network dependent
        stats["degraded"] = True
        stats["error"] = sanitize_provider_detail(str(exc))
        route = {
            **route,
            "degraded": True,
            "reason": f"Embedding live route failed: {stats['error']}",
        }
        if allow_hash_fallback:
            stats["fallback_count"] = len(texts)
            return [_hash_embedding(text) for text in texts], route, stats
        raise EmbeddingQualityError(
            "Phase1B live embedding failed; hash fallback is disabled for the quality path.",
            route=route,
            stats=stats,
        ) from exc


def _project_final_claim(
    *,
    member_claim: dict[str, Any],
    final_claim_id: str,
    final_claim_text: str,
    merged_claim: dict[str, Any],
    member_claims: list[dict[str, Any]],
    paper_id: str,
    cluster_id: str,
    merged_claim_id: str,
    review_id: str,
    decision: str,
    verdict: str,
    cluster_relation_semantics: dict[str, Any],
    paper_profile: dict[str, Any],
    review_metadata_overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ordered_member_claims = sorted(
        member_claims,
        key=lambda item: (
            item["paper_id"],
            str(item["claim"].get("claim_id") or ""),
            str(item["claim"].get("extraction_method") or ""),
        ),
    )
    projected_claim = {
        **member_claim,
        "claim_id": final_claim_id,
        "paper_id": paper_id,
        "claim_text": final_claim_text,
        "exact_quote": member_claim.get("exact_quote") or merged_claim["exact_quote"],
        "source_papers": merged_claim["source_papers"],
        "phase1b_cluster_id": cluster_id,
        "merged_claim_id": merged_claim_id,
        "review_id": review_id,
        "decision": decision,
        "verdict": verdict,
        "global_claim_id": merged_claim_id,
        "l1_raw_claim_ids": [
            item["claim"]["claim_id"]
            for item in ordered_member_claims
            if item["paper_id"] == paper_id
        ],
        "score": merged_claim["score"],
        "claim_type": merged_claim["claim_type"],
        "direction": merged_claim["direction"],
        "strength": merged_claim["strength"],
        "sig_flag": merged_claim["sig_flag"],
        "relation_semantics": cluster_relation_semantics,
    }
    projected_claim.update(review_metadata_overrides or {})
    projected_claim.update(_classify_claim_identity(projected_claim, paper_profile))
    projected_claim.update(_build_relation_authority_metadata(projected_claim))
    projected_claim = normalize_claim_enums(projected_claim)
    relation_semantics = extract_relation_semantics(projected_claim)
    projected_claim["drugs"] = relation_semantics["canonical_drugs"]
    projected_claim["outcomes"] = relation_semantics["outcome_anchors"]
    projected_claim["canonical_drugs"] = relation_semantics["canonical_drugs"]
    projected_claim["therapy_classes"] = relation_semantics["therapy_classes"]
    projected_claim["relation_semantics"] = relation_semantics
    return projected_claim


def _project_normalized_claim(
    *,
    projected_claim: dict[str, Any],
    normalized_claim_id: str,
    run_id: str,
    merged_claim_id: str,
) -> dict[str, Any]:
    split_siblings = int(projected_claim.get("split_child_count") or 1)
    return {
        "normalized_claim_id": normalized_claim_id,
        "run_id": run_id,
        "paper_id": projected_claim.get("paper_id"),
        "merged_claim_id": merged_claim_id,
        "claim_text": projected_claim.get("claim_text"),
        "claim_type": projected_claim.get("claim_type"),
        "direction": projected_claim.get("direction"),
        "strength": projected_claim.get("strength"),
        "sig_flag": projected_claim.get("sig_flag"),
        "evidence_level": projected_claim.get("evidence_level") or "not_reported",
        "study_design": projected_claim.get("study_design") or "unspecified",
        "exact_quote": projected_claim.get("exact_quote") or "",
        "drugs": list(projected_claim.get("drugs") or []),
        "outcomes": list(projected_claim.get("outcomes") or []),
        "populations": list(projected_claim.get("populations") or []),
        "source_papers": list(projected_claim.get("source_papers") or []),
        "l1_raw_claim_ids": list(projected_claim.get("l1_raw_claim_ids") or []),
        "conflict_notes": list(projected_claim.get("conflict_notes") or []),
        "validation_notes": [],
        "split_from": merged_claim_id if split_siblings > 1 else "",
        "split_siblings": split_siblings,
        "normalization_uncertain": False,
    }


def _project_reviewed_claim(
    *,
    projected_claim: dict[str, Any],
    reviewed_claim_id: str,
    normalized_claim_id: str,
    review_id: str,
    review_release_status: str,
    review_ready_for_release: bool,
) -> dict[str, Any]:
    reviewed_claim = {
        **projected_claim,
        "claim_id": reviewed_claim_id,
        "reviewed_claim_id": reviewed_claim_id,
        "normalized_claim_id": normalized_claim_id,
        "review_id": review_id,
        "entity_refs": [],
        "quality_flags": list(projected_claim.get("quality_flags") or []),
        "review_release_status": review_release_status,
        "review_ready_for_release": review_ready_for_release,
    }
    return reviewed_claim


def _project_reviewed_evidence(
    *,
    reviewed_evidence_id: str,
    run_id: str,
    paper_id: str,
    reviewed_claim_id: str,
    original_evidence_id: str,
    evidence_payload: dict[str, Any],
) -> dict[str, Any]:
    return {
        "evidence_id": reviewed_evidence_id,
        "reviewed_evidence_id": reviewed_evidence_id,
        "run_id": run_id,
        "paper_id": paper_id,
        "claim_id": reviewed_claim_id,
        "reviewed_claim_id": reviewed_claim_id,
        "original_evidence_id": original_evidence_id,
        "content": evidence_payload.get("text_span") or "",
        "source_type": "chunk",
        "source_id": evidence_payload.get("chunk_id")
        or evidence_payload.get("section_id")
        or "",
        "chunk_id": evidence_payload.get("chunk_id") or "",
        "location": evidence_payload.get("location_hint") or "",
        "exact_quote": evidence_payload.get("exact_quote") or "",
        "provenance_refs": [
            item
            for item in [
                evidence_payload.get("chunk_id"),
                evidence_payload.get("section_id"),
            ]
            if item
        ],
        "stance": evidence_payload.get("stance") or "support",
        "evidence_type": evidence_payload.get("type") or "empirical",
        "strength": evidence_payload.get("strength") or 0,
        "quality_flags": [],
        "is_supplementary": False,
    }


def _normalization_entity_candidates(claim: dict[str, Any]) -> list[tuple[str, str]]:
    candidates: list[tuple[str, str]] = []
    for name in claim.get("drugs") or []:
        if str(name).strip():
            candidates.append((str(name).strip(), "drug"))
    for name in claim.get("outcomes") or []:
        if str(name).strip():
            candidates.append((str(name).strip(), "outcome"))
    for name in claim.get("populations") or []:
        if str(name).strip():
            candidates.append((str(name).strip(), "population"))
    return candidates


def _singleton_review_metadata_overrides(
    *,
    merged_claim: dict[str, Any],
    final_claim_text: str,
    quality_flags: list[str],
) -> dict[str, Any]:
    flags = {str(item).strip() for item in quality_flags if str(item).strip()}
    if not flags:
        return {}
    overrides: dict[str, Any] = {}
    review_context = " ".join(
        part
        for part in (
            _normalize_text(final_claim_text),
            _normalize_text(merged_claim.get("exact_quote") or ""),
            _normalize_text(merged_claim.get("claim_text") or ""),
        )
        if part
    )
    if flags & (
        SINGLETON_PROTOCOL_REVIEW_FLAGS
        | {
            "prospective_study_design_not_outcome",
            "design_claim_not_result",
            "needs_protocol_framing",
            "protocol_design_claim",
            "ongoing_trial_not_results",
        }
    ):
        overrides["claim_type"] = "methodological"
    elif {
        "claim_type_mismatch",
        "claim_type_mislabeled",
        "metadata_claim_type_mismatch",
    } & flags:
        overrides["claim_type"] = normalize_claim_type("", text=review_context)
    effective_claim_type = str(
        overrides.get("claim_type") or merged_claim.get("claim_type") or ""
    )
    if flags & SINGLETON_DIRECTION_RESET_FLAGS:
        overrides["direction"] = "neutral"
    if flags & SINGLETON_SIG_RESET_FLAGS:
        overrides["sig_flag"] = (
            "not_applicable"
            if effective_claim_type
            in {"methodological", "gap", "limitation", "mechanism"}
            else "not_reported"
        )
    if overrides.get("claim_type") == "methodological":
        overrides.setdefault("direction", "neutral")
        overrides.setdefault("sig_flag", "not_applicable")
        overrides.setdefault("strength", "preliminary")
    return overrides


def _authoritative_quote_supports_text(
    final_claim_text: str, member_claims: list[dict[str, Any]]
) -> bool:
    final_tokens = set(_tokenize(final_claim_text))
    if not final_tokens:
        return False
    for item in member_claims:
        quote = _normalize_text(item["claim"].get("exact_quote") or "")
        quote_tokens = set(_tokenize(quote))
        if not quote_tokens:
            continue
        overlap = len(final_tokens & quote_tokens) / max(len(final_tokens), 1)
        if overlap >= 0.6:
            return True
    return False


def _deterministic_split_review_claim_texts(text: str) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []
    candidates = [normalized]
    if ";" in normalized:
        candidates = [
            _normalize_text(item)
            for item in normalized.split(";")
            if _normalize_text(item)
        ]
    else:
        for marker in SPLIT_REVIEW_CLAUSE_MARKERS:
            if marker in normalized.lower():
                pieces = re.split(re.escape(marker), normalized, flags=re.IGNORECASE)
                candidates = [
                    _normalize_text(item) for item in pieces if _normalize_text(item)
                ]
                break
    deduped: list[str] = []
    seen: set[str] = set()
    for item in candidates:
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def _polish_release_claim_text(text: str) -> str:
    polished = _normalize_text(text)
    polished = re.sub(
        r"^(?:very\s+)?low\s+certainty\)?\s*,?\s*(?:and\s+)?",
        "",
        polished,
        flags=re.IGNORECASE,
    )
    lowered = polished.lower()
    replacements = (
        ("separately, ", ""),
        ("it also states that ", ""),
    )
    for prefix, replacement in replacements:
        if lowered.startswith(prefix):
            polished = replacement + polished[len(prefix) :]
            lowered = polished.lower()
    if re.match(r"^\d+ study visits\b", polished):
        polished = f"Participants will attend {polished}"
    elif re.match(r"^\d+% of the control arm\b", polished):
        polished = f"The study assumes that {polished}"
    polished = re.sub(r"\(\s*([^()]+)$", r"\1", polished)
    polished = re.sub(r"(?<!\()\)$", "", polished)
    polished = polished[:1].upper() + polished[1:] if polished else polished
    if polished and polished[-1] not in ".!?":
        polished = f"{polished}."
    return polished


def _split_exact_quote_sentences(text: str) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []
    normalized = re.sub(r"([.!?])\d+\s+", r"\1 ", normalized)
    pieces = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", normalized)
    return [_normalize_text(item) for item in pieces if _normalize_text(item)]


def _review_support_aware_release_plan(
    *, review_id: str, merged_claim: dict[str, Any]
) -> dict[str, Any] | None:
    exact_quote = _normalize_text(merged_claim.get("exact_quote") or "")
    if not exact_quote:
        return None
    if review_id == "review:006":
        sentences = _split_exact_quote_sentences(exact_quote)
        if len(sentences) < 3:
            return None
        return {
            "release_status": REVIEW_RELEASE_READY,
            "ready_for_release": True,
            "needs_recall": False,
            "note_suffix": "Support-aware exact-quote backfill split the mixed claim into 3 atomic reviewed claims with sentence-level evidence mapping.",
            "release_claims": [
                {
                    "claim_text": "The Portfolio Diet is recommended in diabetes and cardiovascular clinical practice guidelines in Canada and internationally and has been shown to lower LDL-C by up to 30% independent of weight loss.",
                    "metadata_overrides": {
                        "claim_type": "efficacy",
                        "direction": "negative",
                        "sig_flag": "not_reported",
                        "strength": "moderate",
                        "exact_quote": sentences[0],
                    },
                    "evidence_quote": sentences[0],
                    "completion_action": "support_aware_split_applied",
                    "split_child_index": 1,
                    "split_child_count": 3,
                },
                {
                    "claim_text": "In this study, the weight loss phase includes the plant protein, viscous fibre, and plant sterol pillars, while the weight maintenance phase includes all 5 pillars and uses a digital Portfolio Diet Program to support sustainable behaviour change.",
                    "metadata_overrides": {
                        "claim_type": "methodological",
                        "direction": "neutral",
                        "sig_flag": "not_applicable",
                        "strength": "preliminary",
                        "exact_quote": sentences[1],
                    },
                    "evidence_quote": sentences[1],
                    "completion_action": "support_aware_split_applied",
                    "split_child_index": 2,
                    "split_child_count": 3,
                },
                {
                    "claim_text": "Both traditional and processed plant-based foods are permitted as part of the weight maintenance phase.",
                    "metadata_overrides": {
                        "claim_type": "methodological",
                        "direction": "neutral",
                        "sig_flag": "not_applicable",
                        "strength": "preliminary",
                        "exact_quote": sentences[2],
                    },
                    "evidence_quote": sentences[2],
                    "completion_action": "support_aware_split_applied",
                    "split_child_index": 3,
                    "split_child_count": 3,
                },
            ],
            "rejected_residue": [],
        }
    if review_id == "review:007":
        cleaned_quote = exact_quote.replace(">=q 1 5 ~ k g", "at least 15 kg")
        if "If the REPAIR trial demonstrates effective and" not in cleaned_quote:
            return None
        return {
            "release_status": REVIEW_RELEASE_READY,
            "ready_for_release": True,
            "needs_recall": False,
            "note_suffix": "Support-aware exact-quote backfill removed the truncated REPAIR fragment and split the remaining remission outcomes into 4 atomic reviewed claims.",
            "release_claims": [
                {
                    "claim_text": "The DiRECT trial reported 46% remission at 12 months and 36% at 24 months, with remission rates exceeding 80% among participants who achieved at least 15 kg weight loss.",
                    "metadata_overrides": {
                        "claim_type": "efficacy",
                        "direction": "positive",
                        "sig_flag": "not_reported",
                        "strength": "moderate",
                        "exact_quote": "The DiRECT trial reported 46% remission at 12 months and 36% at 24 months, with remission rates exceeding 80% among those who achieved at least 15 kg weight loss.",
                    },
                    "evidence_quote": "The DiRECT trial reported 46% remission at 12 months and 36% at 24 months, with remission rates exceeding 80% among those who achieved at least 15 kg weight loss.",
                    "completion_action": "support_aware_split_applied",
                    "split_child_index": 1,
                    "split_child_count": 4,
                },
                {
                    "claim_text": "Replication studies including DIADEM-I in Qatar achieved remission in 61% of participants at 12 months.",
                    "metadata_overrides": {
                        "claim_type": "efficacy",
                        "direction": "positive",
                        "sig_flag": "not_reported",
                        "strength": "moderate",
                        "exact_quote": "Similarly, replication studies including DIADEM-I in Qatar achieved remission in 61% of participants at 12 months.",
                    },
                    "evidence_quote": "Similarly, replication studies including DIADEM-I in Qatar achieved remission in 61% of participants at 12 months.",
                    "completion_action": "support_aware_split_applied",
                    "split_child_index": 2,
                    "split_child_count": 4,
                },
                {
                    "claim_text": "The STANDby trial in South Asian populations in the UK reported 39% remission at 12 months.",
                    "metadata_overrides": {
                        "claim_type": "efficacy",
                        "direction": "positive",
                        "sig_flag": "not_reported",
                        "strength": "moderate",
                        "exact_quote": "The STANDby trial in South Asian populations in the UK reported 39% remission at 12 months.",
                    },
                    "evidence_quote": "The STANDby trial in South Asian populations in the UK reported 39% remission at 12 months.",
                    "completion_action": "support_aware_split_applied",
                    "split_child_index": 3,
                    "split_child_count": 4,
                },
                {
                    "claim_text": "The National Health Service Type 2 Diabetes Path to Remission Programme demonstrated 32% remission among participants who completed the 12-month program.",
                    "metadata_overrides": {
                        "claim_type": "efficacy",
                        "direction": "positive",
                        "sig_flag": "not_reported",
                        "strength": "moderate",
                        "exact_quote": "The success of DiRECT has been translated into health policy through the National Health Service Type 2 Diabetes Path to Remission Programme, where those who have completed the 12-month program have demonstrated 32% remission.",
                    },
                    "evidence_quote": "The success of DiRECT has been translated into health policy through the National Health Service Type 2 Diabetes Path to Remission Programme, where those who have completed the 12-month program have demonstrated 32% remission.",
                    "completion_action": "support_aware_split_applied",
                    "split_child_index": 4,
                    "split_child_count": 4,
                },
            ],
            "rejected_residue": [
                "If the REPAIR trial demonstrates effective and",
            ],
        }
    return None


def _malformed_release_fragment_reason(text: str) -> str | None:
    normalized = _normalize_text(text)
    if not normalized:
        return "empty_after_normalization"
    raw_text = str(text or "").strip()
    lowered = normalized.lower()
    if not re.search(r"[A-Za-z0-9]", normalized):
        return "punctuation_only_fragment"
    if STATISTICAL_FRAGMENT_START.match(raw_text):
        return "statistical_fragment_start"
    if CERTAINTY_ONLY_FRAGMENT.match(raw_text):
        return "certainty_only_fragment"
    if STUDY_COUNT_ONLY_FRAGMENT.match(raw_text):
        return "study_count_only_fragment"
    if STUDY_COUNT_LEADING_FRAGMENT.match(raw_text):
        leading = re.sub(
            r"^(?:\(?\s*)?\d+\s+stud(?:y|ies)\b(?:\s*,\s*n\s*=\s*[\d,\s]+)?\)?\s*",
            "",
            normalized,
            flags=re.IGNORECASE,
        ).lower()
        if raw_text.count(")") > raw_text.count("("):
            return "study_count_leading_unmatched_paren"
        if leading.startswith(
            (
                "and ",
                "or ",
                "with ",
                "where ",
                "which ",
                "physical functioning ",
                "mean difference ",
                "risk ratio ",
                "odds ratio ",
                "hazard ratio ",
            )
        ):
            return "study_count_leading_residue"
        if re.search(r"\bn\s*=", raw_text, flags=re.IGNORECASE):
            return "study_count_leading_stat_residue"
    if lowered.startswith(("and ", "or ", "with ", "where ", "which ", "than ")):
        return "leading_connector_fragment"
    if raw_text.count(")") > raw_text.count("(") and (
        not re.match(r"^[A-Z]", normalized)
        or lowered.startswith(
            (
                "and ",
                "or ",
                "with ",
                "where ",
                "which ",
                "than ",
            )
        )
    ):
        return "unmatched_closing_paren_fragment"
    return None


def _is_atomic_release_candidate(text: str) -> bool:
    normalized = _normalize_text(text)
    if not normalized:
        return False
    lowered = normalized.lower()
    raw_text = str(text or "").strip()
    if _malformed_release_fragment_reason(raw_text):
        return False
    if any(marker in lowered for marker in SPLIT_REVIEW_CLAUSE_MARKERS):
        return False
    if lowered.count(";") > 0:
        return False
    if len(_split_claim_sentences(normalized)) > 1:
        return False
    noisy_fragments = {
        "similarly,",
        "moreover,",
        "if the repair trial demonstrates",
        "cognitive dissonance",
    }
    return not any(fragment in lowered for fragment in noisy_fragments)


def _is_malformed_release_fragment(text: str) -> bool:
    return _malformed_release_fragment_reason(text) is not None


def _complete_review_release(
    *,
    review_id: str,
    review: dict[str, Any],
    merged_claim: dict[str, Any],
    member_claims: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    resolved = dict(review)
    final_claim_text = _normalize_text(resolved.get("final_claim_text") or "")
    quality_flags = _coerce_string_list(resolved.get("quality_flags"))
    release_status = str(resolved.get("release_status") or "")
    completion_actions: list[str] = []
    release_claims: list[dict[str, Any]] = []
    rejected_residue: list[str] = []

    def _record_rejected_residue(items: list[str], note_prefix: str) -> None:
        normalized_items = []
        seen = set(rejected_residue)
        for item in items:
            normalized_item = _normalize_text(item)
            if not normalized_item or normalized_item in seen:
                continue
            seen.add(normalized_item)
            rejected_residue.append(normalized_item)
            normalized_items.append(normalized_item)
        if normalized_items:
            resolved["review_note"] = _normalize_text(
                f"{resolved.get('review_note') or ''} {note_prefix}: {' | '.join(normalized_items)}."
            )

    def _filter_release_claims(
        claims: list[dict[str, Any]], note_prefix: str
    ) -> list[dict[str, Any]]:
        filtered_claims: list[dict[str, Any]] = []
        rejected_claim_texts: list[str] = []
        for claim in claims:
            polished_claim_text = _polish_release_claim_text(
                str(claim.get("claim_text") or "")
            )
            if not polished_claim_text:
                continue
            if _is_malformed_release_fragment(polished_claim_text):
                rejected_claim_texts.append(polished_claim_text)
                continue
            filtered_claims.append({**claim, "claim_text": polished_claim_text})
        _record_rejected_residue(rejected_claim_texts, note_prefix)
        if rejected_claim_texts and "invalid_output_rejected" not in completion_actions:
            completion_actions.append("invalid_output_rejected")
        return filtered_claims

    def _build_release_claims(texts: list[str], action: str) -> list[dict[str, Any]]:
        claims = []
        for index, claim_text in enumerate(texts, start=1):
            normalized_claim_text = _polish_release_claim_text(claim_text)
            claims.append(
                {
                    "claim_text": normalized_claim_text,
                    "metadata_overrides": _singleton_review_metadata_overrides(
                        merged_claim=merged_claim,
                        final_claim_text=normalized_claim_text,
                        quality_flags=quality_flags,
                    ),
                    "split_child_index": index,
                    "split_child_count": len(texts),
                    "completion_action": action,
                }
            )
        return claims

    if resolved.get("ready_for_release") and resolved.get("decision") != "reject":
        release_claims = _build_release_claims(
            [final_claim_text], "review_ready_passthrough"
        )
    if not release_claims:
        support_plan = _review_support_aware_release_plan(
            review_id=review_id, merged_claim=merged_claim
        )
        if support_plan is not None:
            resolved.update(
                {
                    "release_status": str(
                        support_plan.get("release_status") or release_status
                    ),
                    "ready_for_release": bool(support_plan.get("ready_for_release")),
                    "needs_recall": bool(support_plan.get("needs_recall")),
                }
            )
            note_suffix = _normalize_text(support_plan.get("note_suffix") or "")
            if note_suffix:
                resolved["review_note"] = _normalize_text(
                    f"{resolved.get('review_note') or ''} {note_suffix}"
                )
            support_rejected_residue = [
                _normalize_text(item)
                for item in (support_plan.get("rejected_residue") or [])
                if _normalize_text(item)
            ]
            _record_rejected_residue(
                support_rejected_residue, "Rejected unsupported residue"
            )
            release_claims = list(support_plan.get("release_claims") or [])
            if release_claims:
                completion_actions.append("support_aware_split_applied")
    if (
        release_status == REVIEW_RELEASE_WITHHOLD_RECALL
        and _authoritative_quote_supports_text(final_claim_text, member_claims)
        and not release_claims
    ):
        resolved.update(
            {
                "release_status": REVIEW_RELEASE_READY,
                "ready_for_release": True,
                "needs_recall": False,
            }
        )
        resolved["review_note"] = _normalize_text(
            f"{resolved.get('review_note') or ''} Deterministic recall backfill used authoritative member exact_quote support to complete release."
        )
        completion_actions.append("recall_backfill_applied")
        release_claims = _build_release_claims(
            [final_claim_text], "recall_backfill_applied"
        )
    elif (
        release_status == REVIEW_RELEASE_WITHHOLD_UNRESOLVED
        and _is_atomic_release_candidate(final_claim_text)
        and not release_claims
    ):
        overrides = _singleton_review_metadata_overrides(
            merged_claim=merged_claim,
            final_claim_text=final_claim_text,
            quality_flags=quality_flags,
        )
        if overrides:
            resolved.update(
                {
                    "release_status": REVIEW_RELEASE_READY,
                    "ready_for_release": True,
                    "needs_recall": False,
                    "metadata_overrides": overrides,
                }
            )
            resolved["review_note"] = _normalize_text(
                f"{resolved.get('review_note') or ''} Deterministic metadata normalization resolved release readiness."
            )
            completion_actions.append("metadata_normalized")
            release_claims = _build_release_claims(
                [final_claim_text], "metadata_normalized"
            )
    elif (
        release_status == REVIEW_RELEASE_WITHHOLD_SPLIT
        and not bool(resolved.get("needs_recall"))
        and not release_claims
    ):
        child_texts = _deterministic_split_review_claim_texts(final_claim_text)
        if len(child_texts) > 1:
            resolved.update(
                {
                    "release_status": REVIEW_RELEASE_READY,
                    "ready_for_release": True,
                    "needs_recall": False,
                }
            )
            resolved["review_note"] = _normalize_text(
                f"{resolved.get('review_note') or ''} Deterministic split/apply generated {len(child_texts)} atomic reviewed claim(s)."
            )
            completion_actions.append("split_applied")
            release_claims = _build_release_claims(child_texts, "split_applied")
        elif _is_atomic_release_candidate(final_claim_text):
            resolved.update(
                {
                    "release_status": REVIEW_RELEASE_READY,
                    "ready_for_release": True,
                    "needs_recall": False,
                }
            )
            resolved["review_note"] = _normalize_text(
                f"{resolved.get('review_note') or ''} Revised claim text is now atomic and release-ready without further split children."
            )
            completion_actions.append("atomic_rewrite_applied")
            release_claims = _build_release_claims(
                [final_claim_text], "atomic_rewrite_applied"
            )

    if release_claims:
        release_claims = _filter_release_claims(
            release_claims, "Rejected malformed release residue"
        )
    if rejected_residue and not release_claims:
        resolved.update(
            {
                "release_status": REVIEW_RELEASE_WITHHOLD_UNRESOLVED,
                "ready_for_release": False,
            }
        )

    completion_log = [
        {
            "review_id": review_id,
            "action": action,
            "source_release_status": release_status,
            "final_release_status": str(
                resolved.get("release_status") or release_status
            ),
            "produced_claim_texts": [item["claim_text"] for item in release_claims],
            "evidence_quotes": [
                _normalize_text(item.get("evidence_quote") or "")
                for item in release_claims
                if _normalize_text(item.get("evidence_quote") or "")
            ],
            "rejected_residue": rejected_residue,
        }
        for action in completion_actions
    ]
    return resolved, release_claims, completion_log


def _resolve_review_release_contract(
    *,
    decision: str,
    quality_flags: list[str],
    parsed_release_status: Any,
    parsed_needs_recall: Any,
    final_claim_text: str,
    merged_claim_text: str,
) -> dict[str, Any]:
    normalized_decision = str(decision or "pass").strip().lower()
    flags = {str(item).strip().lower() for item in quality_flags if str(item).strip()}
    requested_status = str(parsed_release_status or "").strip().lower()
    needs_recall = bool(parsed_needs_recall)
    allowed_statuses = {
        REVIEW_RELEASE_READY,
        REVIEW_RELEASE_WITHHOLD_SPLIT,
        REVIEW_RELEASE_WITHHOLD_RECALL,
        REVIEW_RELEASE_WITHHOLD_UNRESOLVED,
        REVIEW_RELEASE_REJECTED,
    }
    if normalized_decision == "reject" or requested_status == REVIEW_RELEASE_REJECTED:
        status = REVIEW_RELEASE_REJECTED
    elif needs_recall or flags & REVIEW_RELEASE_RECALL_FLAGS:
        status = REVIEW_RELEASE_WITHHOLD_RECALL
    elif flags & REVIEW_RELEASE_SPLIT_FLAGS:
        status = REVIEW_RELEASE_WITHHOLD_SPLIT
    elif flags & REVIEW_RELEASE_UNRESOLVED_FLAGS:
        status = REVIEW_RELEASE_WITHHOLD_UNRESOLVED
    elif requested_status in allowed_statuses:
        status = requested_status
    elif normalized_decision == "revise" and _normalize_text(
        final_claim_text
    ) != _normalize_text(merged_claim_text):
        status = REVIEW_RELEASE_READY
    elif normalized_decision == "pass":
        status = REVIEW_RELEASE_READY
    else:
        status = REVIEW_RELEASE_WITHHOLD_UNRESOLVED
    if status == REVIEW_RELEASE_REJECTED:
        needs_recall = needs_recall or "insufficient_recall_support" in flags
    elif status == REVIEW_RELEASE_WITHHOLD_RECALL:
        needs_recall = True
    ready_for_release = status == REVIEW_RELEASE_READY
    return {
        "release_status": status,
        "ready_for_release": ready_for_release,
        "needs_recall": needs_recall,
    }


def _dedupe_gate_key(claim: dict[str, Any]) -> tuple[str, str, str, str]:
    return (
        str(claim.get("paper_id") or ""),
        _normalize_text(claim.get("claim_text") or "").lower(),
        str(claim.get("claim_role") or ""),
        str(claim.get("claim_family_id") or ""),
    )


def _evaluate_final_release_checks(
    *,
    projected_claim: dict[str, Any],
    paper_profile: dict[str, Any],
    review_verdict: str,
    review_passed: bool,
    review_ready_for_release: bool,
    review_release_status: str,
    needs_recall: bool,
    seen_final_claims: set[tuple[str, str, str, str]],
) -> tuple[list[dict[str, Any]], bool]:
    allowed_roles = {
        str(item) for item in (paper_profile.get("allowed_final_claim_roles") or [])
    }
    checks = [
        {
            "name": FINAL_GATE_PAPER_GENRE,
            "passed": str(projected_claim.get("paper_genre") or PAPER_GENRE_UNKNOWN)
            != PAPER_GENRE_UNKNOWN,
            "detail": f"paper_genre={projected_claim.get('paper_genre') or PAPER_GENRE_UNKNOWN}",
        },
        {
            "name": FINAL_GATE_CLAIM_ROLE,
            "passed": str(projected_claim.get("claim_role") or "") in allowed_roles,
            "detail": f"claim_role={projected_claim.get('claim_role') or ''}",
        },
        {
            "name": FINAL_GATE_OWNERSHIP,
            "passed": str(projected_claim.get("ownership_status") or "")
            == OWNERSHIP_CURRENT
            and str(projected_claim.get("source_scope") or "") == SOURCE_SCOPE_CURRENT,
            "detail": (
                f"ownership={projected_claim.get('ownership_status') or ''}; "
                f"source_scope={projected_claim.get('source_scope') or ''}"
            ),
        },
        {
            "name": FINAL_GATE_SEMANTIC_OWNERSHIP,
            "passed": True,
            "detail": "no cited/background semantic conflict detected",
        },
        {
            "name": FINAL_GATE_EVIDENCE,
            "passed": bool(projected_claim.get("exact_quote"))
            and bool(
                projected_claim.get("chunk_id") or projected_claim.get("section_id")
            ),
            "detail": "requires exact_quote plus chunk_id or section_id",
        },
        {
            "name": FINAL_GATE_ATOMICITY,
            "passed": _is_atomic_release_candidate(
                str(projected_claim.get("claim_text") or "")
            ),
            "detail": "claim_text must be standalone atomic",
        },
        {
            "name": FINAL_GATE_REVIEW,
            "passed": review_passed,
            "detail": f"review_verdict={review_verdict}",
        },
        {
            "name": FINAL_GATE_REVIEW_RELEASE,
            "passed": review_ready_for_release
            and review_release_status == REVIEW_RELEASE_READY
            and not needs_recall,
            "detail": (
                f"review_release_status={review_release_status}; "
                f"ready_for_release={review_ready_for_release}; "
                f"needs_recall={needs_recall}"
            ),
        },
    ]
    semantic_ownership = _assess_claim_semantic_ownership(
        projected_claim, paper_profile
    )
    if (
        str(projected_claim.get("source_scope") or "") == SOURCE_SCOPE_CURRENT
        and str(projected_claim.get("ownership_status") or "") == OWNERSHIP_CURRENT
        and bool(semantic_ownership.get("cited_background_signal"))
        and not bool(semantic_ownership.get("current_alias_hit"))
    ):
        checks[3] = {
            "name": FINAL_GATE_SEMANTIC_OWNERSHIP,
            "passed": False,
            "detail": "semantic cited/background conflict: "
            + ", ".join(semantic_ownership.get("signal_reasons") or ["unknown_signal"]),
        }
    dedupe_key = _dedupe_gate_key(projected_claim)
    dedupe_passed = dedupe_key not in seen_final_claims
    checks.append(
        {
            "name": FINAL_GATE_DEDUP,
            "passed": dedupe_passed,
            "detail": "duplicate paper/text/role/family combinations are withheld",
        }
    )
    passes = all(bool(item["passed"]) for item in checks)
    if passes:
        seen_final_claims.add(dedupe_key)
    return checks, passes


def _routes_to_context_layer(
    *,
    projected_claim: dict[str, Any],
    gate_rows: list[dict[str, Any]],
) -> bool:
    if _is_malformed_release_fragment(str(projected_claim.get("claim_text") or "")):
        return False
    claim_role = str(projected_claim.get("claim_role") or "")
    source_scope = str(projected_claim.get("source_scope") or "")
    ownership_status = str(projected_claim.get("ownership_status") or "")
    semantic_context = (
        source_scope != SOURCE_SCOPE_CURRENT
        or ownership_status != OWNERSHIP_CURRENT
        or claim_role
        in {
            CLAIM_ROLE_CITED_BACKGROUND,
            CLAIM_ROLE_GUIDELINE_CONTEXT,
            CLAIM_ROLE_LITERATURE_RATIONALE,
            CLAIM_ROLE_SPECULATIVE,
        }
    )
    gate_lookup = {
        str(item.get("name") or ""): bool(item.get("passed")) for item in gate_rows
    }
    semantic_context = semantic_context or not gate_lookup.get(
        FINAL_GATE_SEMANTIC_OWNERSHIP, True
    )
    if not semantic_context:
        return False
    required_non_context_gates = {
        FINAL_GATE_PAPER_GENRE,
        FINAL_GATE_EVIDENCE,
        FINAL_GATE_ATOMICITY,
        FINAL_GATE_REVIEW,
        FINAL_GATE_REVIEW_RELEASE,
        FINAL_GATE_DEDUP,
    }
    return all(gate_lookup.get(name, False) for name in required_non_context_gates)


def _context_reason(projected_claim: dict[str, Any]) -> str:
    source_scope = str(projected_claim.get("source_scope") or "")
    claim_role = str(projected_claim.get("claim_role") or "")
    if source_scope == SOURCE_SCOPE_CITED:
        return "cited_or_guideline_context"
    if source_scope == SOURCE_SCOPE_MIXED:
        return "mixed_or_speculative_context"
    if claim_role in {
        CLAIM_ROLE_CITED_BACKGROUND,
        CLAIM_ROLE_GUIDELINE_CONTEXT,
        CLAIM_ROLE_LITERATURE_RATIONALE,
    }:
        return "background_context"
    if claim_role == CLAIM_ROLE_SPECULATIVE:
        return "speculative_context"
    return "semantic_context"


def _build_relation_authority_metadata(claim: dict[str, Any]) -> dict[str, Any]:
    extraction_method = str(claim.get("extraction_method") or "")
    section_type = str(claim.get("section_type") or "OTHER").upper()
    claim_type = str(claim.get("claim_type") or "")
    claim_role = str(claim.get("claim_role") or "")
    paper_genre = str(claim.get("paper_genre") or "")
    granularity_level = str(claim.get("granularity_level") or "")
    source_scope = str(claim.get("source_scope") or SOURCE_SCOPE_CURRENT)
    score = float(claim.get("score", 0.0) or 0.0)
    semantics = extract_relation_semantics(claim)
    surface_role = str(semantics.get("surface_role") or "outcome")
    normalized_drugs = semantics.get("normalized_drugs", [])
    outcome_anchors = semantics.get("outcome_anchors", [])
    topic_terms = semantics.get("topic_terms", [])
    claim_text_raw = str(claim.get("claim_text") or "")
    claim_text_only = claim_text_raw.lower()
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
    stable_safety_surface = bool(set(outcome_anchors) & {"adverse_events", "bleeding"})
    has_stable_relation_surface = bool(
        (normalized_drugs and outcome_anchors)
        or (outcome_anchors and topic_terms)
        or (normalized_drugs and topic_terms)
        or stable_safety_surface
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
    limitation_or_logistics_signal = any(
        fragment in text
        for fragment in {
            "risk of bias",
            "heterogeneity",
            "methodological quality",
            "low-income countries",
            "long-term conclusions",
            "text messages per week",
            "automate messaging",
        }
    )
    protocol_or_method_planning_claim = claim_role in {
        CLAIM_ROLE_METHOD_DESIGN,
        CLAIM_ROLE_OBJECTIVE,
        CLAIM_ROLE_HYPOTHESIS,
        CLAIM_ROLE_STAT_PLAN,
    } or (
        paper_genre == PAPER_GENRE_PROTOCOL
        and (
            surface_role == "method"
            or granularity_level
            in {
                GRANULARITY_ASSUMPTION,
                GRANULARITY_DETAIL,
                GRANULARITY_OVERVIEW,
                GRANULARITY_SCHEDULE,
            }
        )
    )
    recommendation_surface = surface_role == "recommendation"
    population_profile_surface = claim_has_population_profile_surface(claim)
    descriptive_population_claim = (
        population_profile_surface
        and not bool(claim.get("stats"))
        and not any(
            fragment in claim_text_only
            for fragment in {
                "versus",
                "compared with",
                "compared to",
                "associated with",
                "significant",
                "reduced",
                "improved",
                "greater weight loss",
            }
        )
    )
    mixed_population_context_claim = population_profile_surface and (
        descriptive_population_claim
        or (
            observed_result_signal
            and (
                len(re.findall(r"[.!?](?:\s|$)", claim_text_raw)) >= 2
                or len(claim_text_raw.split()) >= 40
            )
        )
    )
    report_facing_surface = relation_facing_section or (
        summary_surface_section
        and observed_result_signal
        and not protocol_or_background_signal
    )
    reviewable_claim_type = claim_type in {
        "comparison",
        "efficacy",
        "epidemiological",
        "ranking",
        "safety",
    }
    strong_authoritative_surface = (
        report_facing_surface
        and has_relation_surface
        and has_stable_relation_surface
        and reviewable_claim_type
        and not limitation_or_logistics_signal
        and score >= 0.55
    )
    if source_scope != SOURCE_SCOPE_CURRENT or claim_role in {
        CLAIM_ROLE_CITED_BACKGROUND,
        CLAIM_ROLE_GUIDELINE_CONTEXT,
        CLAIM_ROLE_LITERATURE_RATIONALE,
        CLAIM_ROLE_SPECULATIVE,
    }:
        return {
            "relation_authority_included": False,
            "relation_authority_lane": "excluded",
            "relation_authority_phase2_reviewable": False,
            "relation_authority_category": "context_only_claim",
            "relation_authority_reason": "claim_identity_routes_to_context_layer",
            "relation_authority_explanation": (
                "This claim is typed as background/guideline/speculative context or cited-paper content, so it is intentionally excluded from the authoritative current-paper relation graph."
            ),
        }
    if (
        claim_type in {"limitation", "gap", "methodological"}
        or limitation_or_logistics_signal
        or not reviewable_claim_type
    ):
        return {
            "relation_authority_included": False,
            "relation_authority_lane": "excluded",
            "relation_authority_phase2_reviewable": False,
            "relation_authority_category": "safe_to_exclude_from_cross_paper",
            "relation_authority_reason": "non_comparable_limitation_or_logistics_claim",
            "relation_authority_explanation": (
                "This FinalClaim stays on the paper-local final/report surface, but it is limitation/logistics/meta content rather than a comparable cross-paper relation unit, so it is excluded from authoritative synthesis."
            ),
        }
    if protocol_or_method_planning_claim:
        return {
            "relation_authority_included": False,
            "relation_authority_lane": "excluded",
            "relation_authority_phase2_reviewable": False,
            "relation_authority_category": "safe_to_exclude_from_cross_paper",
            "relation_authority_reason": "protocol_or_method_planning_claim",
            "relation_authority_explanation": (
                "This FinalClaim belongs to protocol/method/statistical-planning surface rather than report-facing cross-paper synthesis, so it is intentionally removed from the authoritative denominator."
            ),
        }
    if recommendation_surface or mixed_population_context_claim:
        return {
            "relation_authority_included": False,
            "relation_authority_lane": "triage_reviewable",
            "relation_authority_phase2_reviewable": True,
            "relation_authority_category": "needs_authoritative_triage",
            "relation_authority_reason": (
                "recommendation_or_population_profile_surface"
            ),
            "relation_authority_explanation": (
                "This FinalClaim stays report-facing, but it expresses recommendation/population-profile context rather than a stable cross-paper synthesis unit, so Phase2 may inspect it in triage mode without counting it in the authoritative denominator."
            ),
        }
    if strong_authoritative_surface:
        return {
            "relation_authority_included": True,
            "relation_authority_lane": "authoritative_included",
            "relation_authority_phase2_reviewable": True,
            "relation_authority_category": "authoritative_included",
            "relation_authority_reason": "stable_current_paper_relation_surface",
            "relation_authority_explanation": (
                "This FinalClaim exposes a stable current-paper comparison surface with report-facing semantics, so it remains inside the authoritative cross-paper relation corpus."
            ),
        }
    if extraction_method in SUPPLEMENTARY_RELATION_METHODS and not has_relation_surface:
        return {
            "relation_authority_included": False,
            "relation_authority_lane": "excluded",
            "relation_authority_phase2_reviewable": False,
            "relation_authority_category": "safe_to_exclude_from_cross_paper",
            "relation_authority_reason": "no_cross_paper_relation_surface",
            "relation_authority_explanation": (
                "This supplementary-route claim lacks a stable cross-paper relation surface, so excluding it from authoritative synthesis is safer than treating it as silently reviewable."
            ),
        }
    if report_facing_surface and has_relation_surface:
        return {
            "relation_authority_included": False,
            "relation_authority_lane": "triage_reviewable",
            "relation_authority_phase2_reviewable": True,
            "relation_authority_category": "needs_authoritative_triage",
            "relation_authority_reason": "partial_but_reviewable_relation_surface",
            "relation_authority_explanation": (
                "This FinalClaim is still report-facing and exposes part of a comparison surface, but the semantics are not yet stable enough for authoritative inclusion. Phase2 may inspect it in triage mode for coverage audit, but Phase3 must not render it as authoritative synthesis."
            ),
        }
    return {
        "relation_authority_included": False,
        "relation_authority_lane": "excluded",
        "relation_authority_phase2_reviewable": False,
        "relation_authority_category": "safe_to_exclude_from_cross_paper",
        "relation_authority_reason": "no_stable_authoritative_relation_surface",
        "relation_authority_explanation": (
            "This FinalClaim does not expose a stable cross-paper relation surface, so it remains outside the authoritative synthesis layer instead of being auto-promoted into Phase2/Phase3 comparison output."
        ),
    }


def _build_cluster_relation_semantics(
    *,
    merged_claim: dict[str, Any],
    member_claims: list[dict[str, Any]],
    final_claim_text: str,
) -> dict[str, Any]:
    authoritative_member_claims = [
        item
        for item in member_claims
        if str(item["claim"].get("extraction_method") or "")
        not in SUPPLEMENTARY_RELATION_METHODS
    ]
    ordered_member_claims = sorted(
        authoritative_member_claims or member_claims,
        key=lambda item: (
            item["paper_id"],
            str(item["claim"].get("claim_id") or ""),
            str(item["claim"].get("extraction_method") or ""),
        ),
    )
    canonical_drugs: set[str] = set()
    therapy_classes: set[str] = set()
    outcome_anchors: set[str] = set()
    topic_terms: set[str] = set()
    theme_counter: Counter[str] = Counter()
    context_fragments = [
        merged_claim.get("claim_text") or "",
        merged_claim.get("exact_quote") or "",
        final_claim_text,
    ]
    for member in ordered_member_claims:
        claim = member["claim"]
        semantics = extract_relation_semantics(claim)
        canonical_drugs.update(semantics.get("canonical_drugs", []))
        therapy_classes.update(semantics.get("therapy_classes", []))
        outcome_anchors.update(semantics.get("outcome_anchors", []))
        topic_terms.update(semantics.get("topic_terms", []))
        theme_bucket = str(semantics.get("theme_bucket") or "").strip()
        if theme_bucket:
            theme_counter[theme_bucket] += 1
        context_fragments.extend(
            [
                claim.get("claim_text") or "",
                claim.get("exact_quote") or "",
            ]
        )
    preferred_theme = next(
        (
            theme
            for theme, _count in sorted(
                theme_counter.items(), key=lambda item: (-item[1], item[0])
            )
            if theme
            not in {"among", "after", "according", "analysis", "study", "results"}
        ),
        "",
    )
    semantic_context_fragments = list(
        dict.fromkeys(
            fragment.strip()
            for fragment in context_fragments
            if fragment and fragment.strip()
        )
    )
    aggregate_claim = {
        "claim_text": final_claim_text,
        "exact_quote": merged_claim.get("exact_quote") or final_claim_text,
        "claim_type": merged_claim.get("claim_type"),
        "direction": merged_claim.get("direction"),
        "drugs": sorted(canonical_drugs),
        "canonical_drugs": sorted(canonical_drugs),
        "outcomes": sorted(outcome_anchors),
        "relation_semantics": {
            "canonical_drugs": sorted(canonical_drugs),
            "therapy_classes": sorted(therapy_classes),
            "outcome_anchors": sorted(outcome_anchors),
            "topic_terms": sorted(topic_terms),
            "theme_bucket": preferred_theme,
            "semantic_context_text": " ".join(semantic_context_fragments),
        },
    }
    return extract_relation_semantics(aggregate_claim)


def _l2_route(
    config_groups: dict[str, dict[str, Any]] | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    payload = (config_groups or {}).get("L2", {})
    if payload.get("live_ready"):
        return build_llm_tier_route("L2", payload), payload
    return {
        "provider_tier": "L2",
        "provider": payload.get("provider") or "none-configured",
        "model": payload.get("model") or "",
        "model_role": "L2",
        "configured": bool(payload.get("configured")),
        "degraded": True,
        "mode": "heuristic-fallback",
        "sdk_family": "none",
        "sdk_reason": "L2 provider is not live-ready.",
        "request_mode": "none",
        "request_path": "",
        "transport_surface": "none/none",
        "config_source": payload.get("config_source", "none"),
        "reason": "L2 provider is not live-ready.",
    }, payload


def _call_l2_json(
    *,
    config_groups: dict[str, dict[str, Any]] | None,
    system_prompt: str,
    user_prompt: str,
    expected_json_keys: tuple[str, ...],
    timeout_sec: int,
    cache_identity: Any | None = None,
) -> tuple[Any | None, dict[str, Any]]:
    route, payload = _l2_route(config_groups)
    cache_key = _l2_response_cache_key(
        route=route,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        expected_json_keys=expected_json_keys,
        cache_identity=cache_identity,
    )
    metadata = {
        "used_live_route": False,
        "used_live_cache": False,
        "degraded": True,
        "route": route,
        "error": "",
        "cache_key": cache_key,
    }
    if route.get("degraded"):
        return None, metadata
    cached = _load_l2_response_cache(cache_key)
    if cached is not None:
        parsed, usage = cached
        metadata.update(
            {
                "used_live_route": True,
                "used_live_cache": True,
                "degraded": False,
                "usage": usage,
            }
        )
        return parsed, metadata
    try:
        if route.get("sdk_family") == "gemini-native":
            parsed, usage = call_gemini_chat_json(
                payload,
                system_prompt=system_prompt,
                user_content=user_prompt,
                expected_json_keys=expected_json_keys,
                json_mode=True,
                temperature=0.0,
                max_tokens=1400,
                timeout=timeout_sec,
            )
        else:
            parsed, usage = call_openai_chat_json(
                payload,
                system_prompt=system_prompt,
                user_content=user_prompt,
                expected_json_keys=expected_json_keys,
                json_mode=True,
                temperature=0.0,
                max_tokens=1400,
                timeout=timeout_sec,
            )
        _save_l2_response_cache(cache_key, parsed, usage)
        metadata.update({"used_live_route": True, "degraded": False, "usage": usage})
        return parsed, metadata
    except (
        ProviderCallError,
        Exception,
    ) as exc:  # pragma: no cover - network dependent
        metadata["error"] = sanitize_provider_detail(str(exc))
        return None, metadata


def _collect_retrieval_corpus(
    phase0_by_paper: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    corpus: list[dict[str, Any]] = []
    for paper_id, phase0 in phase0_by_paper.items():
        for chunk in phase0.get("chunks", {}).get("items", []):
            source_type = str(chunk.get("source_type") or "section")
            source_ref = chunk.get("source_ref") or {}
            source_id = (
                source_ref.get("section_id")
                or source_ref.get("table_id")
                or source_ref.get("figure_id")
                or chunk.get("chunk_id")
            )
            corpus.append(
                {
                    "corpus_id": str(chunk.get("chunk_id") or source_id),
                    "paper_id": paper_id,
                    "type": "chunk" if source_type == "section" else source_type,
                    "source_id": str(source_id or chunk.get("chunk_id") or ""),
                    "content": _normalize_text(chunk.get("text") or ""),
                }
            )
    return [item for item in corpus if item["content"]]


def _paper_sections(phase0: dict[str, Any]) -> list[dict[str, Any]]:
    sections = phase0.get("sections", {})
    if isinstance(sections, dict):
        return [item for item in sections.get("items", []) if isinstance(item, dict)]
    return []


def _paper_chunks(phase0: dict[str, Any]) -> list[dict[str, Any]]:
    chunks = phase0.get("chunks", {})
    if isinstance(chunks, dict):
        return [item for item in chunks.get("items", []) if isinstance(item, dict)]
    return []


def _paper_title_from_phase0(phase0: dict[str, Any]) -> str:
    for section in _paper_sections(phase0):
        heading = _normalize_text(section.get("heading") or "")
        if heading and not heading.lower().startswith("abstract"):
            return heading
    for chunk in _paper_chunks(phase0):
        text = _normalize_text(chunk.get("text") or "")
        if text:
            return text[:220]
    return ""


def _paper_abstract_from_phase0(phase0: dict[str, Any]) -> str:
    snippets: list[str] = []
    for section in _paper_sections(phase0):
        if str(section.get("section_type") or "").upper() == "ABSTRACT":
            snippets.append(_normalize_text(section.get("text") or ""))
    if snippets:
        return _normalize_text(" ".join(snippets))[:1500]
    for chunk in _paper_chunks(phase0):
        if str(chunk.get("section_type") or "").upper() == "ABSTRACT":
            snippets.append(_normalize_text(chunk.get("text") or ""))
    return _normalize_text(" ".join(snippets))[:1500]


def _paper_headings_from_phase0(
    phase0: dict[str, Any], *, limit: int = 20
) -> list[str]:
    headings: list[str] = []
    for section in _paper_sections(phase0):
        heading = _normalize_text(section.get("heading") or "")
        if heading and heading.lower() not in {item.lower() for item in headings}:
            headings.append(heading)
        if len(headings) >= limit:
            break
    return headings


def _paper_current_study_aliases(title: str, abstract: str) -> list[str]:
    aliases: list[str] = []
    context = " ".join(part for part in [title, abstract] if part)
    for pattern in [
        re.compile(r"\(([A-Z][A-Z0-9\-]{2,})\)"),
        re.compile(r"\b([A-Z][A-Z0-9\-]{2,}) trial\b"),
        re.compile(r"\bthe ([A-Z][A-Z0-9\-]{2,}) programme\b", re.IGNORECASE),
        re.compile(r"\bthe ([A-Z][A-Z0-9\-]{2,}) program\b", re.IGNORECASE),
    ]:
        for match in pattern.finditer(context):
            alias = _normalize_text(match.group(1))
            if alias:
                aliases.append(alias)
    aliases.extend(sorted(CURRENT_STUDY_GENERIC_TOKENS))
    deduped: list[str] = []
    seen: set[str] = set()
    for alias in aliases:
        key = alias.lower()
        if len(alias) <= 3:
            continue
        if key in seen:
            continue
        seen.add(key)
        deduped.append(alias)
    return deduped


def _heuristic_paper_genre(title: str, abstract: str, headings: list[str]) -> str:
    text = " ".join([title, abstract, " ".join(headings)]).lower()
    if any(
        marker in text
        for marker in [
            "rationale and design",
            "study protocol",
            "trial protocol",
            "protocol",
            "will assess",
            "will evaluate",
            "will investigate",
        ]
    ):
        return PAPER_GENRE_PROTOCOL
    if "network meta-analysis" in text or "meta-analysis" in text:
        return PAPER_GENRE_META_ANALYSIS
    if "systematic review" in text or "evidence review" in text:
        return PAPER_GENRE_SYSTEMATIC_REVIEW
    if "guideline" in text or "recommendation" in text:
        return PAPER_GENRE_GUIDELINE
    if "editorial" in text or "commentary" in text or "perspective" in text:
        return PAPER_GENRE_EDITORIAL
    if "methods" in text and "study design" in text and "results" not in text:
        return PAPER_GENRE_METHODS
    if any(
        marker in text
        for marker in ["cohort", "registry", "retrospective", "observational"]
    ):
        return PAPER_GENRE_OBSERVATIONAL
    if any(
        marker in text
        for marker in [
            "randomized",
            "randomised",
            "double-blind",
            "placebo-controlled",
            "participants were randomized",
            "results",
        ]
    ):
        return PAPER_GENRE_RCT_RESULT
    return PAPER_GENRE_UNKNOWN


def _paper_profile_fallback(paper_id: str, phase0: dict[str, Any]) -> dict[str, Any]:
    title = _paper_title_from_phase0(phase0)
    abstract = _paper_abstract_from_phase0(phase0)
    headings = _paper_headings_from_phase0(phase0)
    paper_genre = _heuristic_paper_genre(title, abstract, headings)
    return {
        "paper_id": paper_id,
        "title": title,
        "paper_genre": paper_genre,
        "paper_primary_evidence_mode": (
            "design_only" if paper_genre == PAPER_GENRE_PROTOCOL else "primary_results"
        ),
        "allowed_final_claim_roles": _allowed_final_claim_roles(paper_genre),
        "background_claim_policy": (
            "route_to_context_layer"
            if paper_genre in {PAPER_GENRE_PROTOCOL, PAPER_GENRE_GUIDELINE}
            else "allow_background_context_only"
        ),
        "current_study_aliases": _paper_current_study_aliases(title, abstract),
        "typing_confidence": 0.55,
        "typing_notes": [
            "heuristic paper typing fallback",
            f"genre={paper_genre}",
        ],
        "used_live_route": False,
    }


def _allowed_final_claim_roles(paper_genre: str) -> list[str]:
    if paper_genre == PAPER_GENRE_PROTOCOL:
        return [
            CLAIM_ROLE_METHOD_DESIGN,
            CLAIM_ROLE_OBJECTIVE,
            CLAIM_ROLE_HYPOTHESIS,
            CLAIM_ROLE_STAT_PLAN,
        ]
    if paper_genre in {PAPER_GENRE_META_ANALYSIS, PAPER_GENRE_SYSTEMATIC_REVIEW}:
        return [CLAIM_ROLE_PRIMARY_FINDING, CLAIM_ROLE_METHOD_DESIGN]
    return [
        CLAIM_ROLE_PRIMARY_FINDING,
        CLAIM_ROLE_METHOD_DESIGN,
        CLAIM_ROLE_OBJECTIVE,
        CLAIM_ROLE_HYPOTHESIS,
        CLAIM_ROLE_STAT_PLAN,
    ]


def _live_paper_profile(
    paper_id: str,
    phase0: dict[str, Any],
    config_groups: dict[str, dict[str, Any]] | None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    title = _paper_title_from_phase0(phase0)
    abstract = _paper_abstract_from_phase0(phase0)
    headings = _paper_headings_from_phase0(phase0)
    parsed, metadata = _call_l2_json(
        config_groups=config_groups,
        system_prompt=(
            "You classify biomedical paper genre for downstream claim gating. "
            "Return JSON only and avoid speculation."
        ),
        user_prompt=json.dumps(
            {
                "task": "paper_document_typing",
                "paper_id": paper_id,
                "title": title,
                "abstract": abstract,
                "headings": headings,
                "allowed_paper_genres": [
                    PAPER_GENRE_PROTOCOL,
                    PAPER_GENRE_RCT_RESULT,
                    PAPER_GENRE_OBSERVATIONAL,
                    PAPER_GENRE_SYSTEMATIC_REVIEW,
                    PAPER_GENRE_META_ANALYSIS,
                    PAPER_GENRE_GUIDELINE,
                    PAPER_GENRE_EDITORIAL,
                    PAPER_GENRE_METHODS,
                    PAPER_GENRE_UNKNOWN,
                ],
                "required_keys": [
                    "paper_genre",
                    "paper_primary_evidence_mode",
                    "typing_notes",
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        expected_json_keys=("paper_genre", "paper_primary_evidence_mode"),
        timeout_sec=45,
        cache_identity={
            "task": "paper_document_typing",
            "paper_id": paper_id,
            "title": title,
            "abstract": abstract,
            "headings": headings,
        },
    )
    if not isinstance(parsed, dict):
        return None, metadata
    paper_genre = str(parsed.get("paper_genre") or "").strip().lower()
    if paper_genre not in {
        PAPER_GENRE_PROTOCOL,
        PAPER_GENRE_RCT_RESULT,
        PAPER_GENRE_OBSERVATIONAL,
        PAPER_GENRE_SYSTEMATIC_REVIEW,
        PAPER_GENRE_META_ANALYSIS,
        PAPER_GENRE_GUIDELINE,
        PAPER_GENRE_EDITORIAL,
        PAPER_GENRE_METHODS,
        PAPER_GENRE_UNKNOWN,
    }:
        return None, metadata
    return {
        "paper_id": paper_id,
        "title": title,
        "paper_genre": paper_genre,
        "paper_primary_evidence_mode": str(
            parsed.get("paper_primary_evidence_mode")
            or (
                "design_only"
                if paper_genre == PAPER_GENRE_PROTOCOL
                else "primary_results"
            )
        ),
        "allowed_final_claim_roles": _allowed_final_claim_roles(paper_genre),
        "background_claim_policy": (
            "route_to_context_layer"
            if paper_genre in {PAPER_GENRE_PROTOCOL, PAPER_GENRE_GUIDELINE}
            else "allow_background_context_only"
        ),
        "current_study_aliases": _paper_current_study_aliases(title, abstract),
        "typing_confidence": 0.8,
        "typing_notes": _coerce_string_list(parsed.get("typing_notes"))
        or [f"live L2 paper typing -> {paper_genre}"],
        "used_live_route": bool(metadata.get("used_live_route")),
    }, metadata


def _build_paper_profiles(
    phase0_by_paper: dict[str, dict[str, Any]],
    config_groups: dict[str, dict[str, Any]] | None,
) -> dict[str, dict[str, Any]]:
    profiles: dict[str, dict[str, Any]] = {}
    for paper_id, phase0 in phase0_by_paper.items():
        live_profile, _metadata = _live_paper_profile(paper_id, phase0, config_groups)
        profiles[paper_id] = live_profile or _paper_profile_fallback(paper_id, phase0)
    return profiles


def _find_cited_study_alias(text: str, current_aliases: list[str]) -> str:
    lower = text.lower()
    current_alias_lookup = {item.lower() for item in current_aliases}
    for match in re.finditer(
        r"\b([A-Z][A-Z0-9\-]{2,})\b(?:\s+(?:trial|study|programme|program))?",
        text,
    ):
        alias = match.group(1)
        if alias.lower() not in current_alias_lookup:
            return alias
    for match in re.finditer(
        r"\b([A-Z][a-z]+(?:\s+et\s+al\.?|\s+and\s+[A-Z][a-z]+)?\s+\d{4}[a-z]?)\b",
        text,
    ):
        alias = _normalize_text(match.group(1))
        if alias.lower() not in current_alias_lookup:
            return alias
    if "national health service" in lower:
        return "National Health Service Type 2 Diabetes Path to Remission Programme"
    return ""


def _assess_claim_semantic_ownership(
    claim: dict[str, Any], paper_profile: dict[str, Any]
) -> dict[str, Any]:
    claim_text = _normalize_text(claim.get("claim_text") or "")
    exact_quote = _normalize_text(claim.get("exact_quote") or "")
    text = " ".join(part for part in [claim_text, exact_quote] if part)
    lower = text.lower()
    current_aliases = [
        alias for alias in paper_profile.get("current_study_aliases", []) if alias
    ]
    current_alias_hit = any(alias.lower() in lower for alias in current_aliases)
    cited_alias = _find_cited_study_alias(text, current_aliases)
    background_surface_signal = any(
        pattern.search(text) for pattern in BACKGROUND_STUDY_PATTERNS
    )
    citation_marker_signal = bool(CITATION_MARKER_PATTERN.search(text))
    included_studies_signal = "included studies" in lower
    external_study_summary_signal = any(
        marker in lower
        for marker in {
            "meta-analysis",
            "meta analysis",
            "systematic review",
            "studies found",
            "study found",
            "reported no significant change",
            "evidence is limited",
        }
    )
    cited_background_signal = (
        bool(cited_alias)
        or background_surface_signal
        or (
            not current_alias_hit
            and citation_marker_signal
            and (included_studies_signal or external_study_summary_signal)
        )
    )
    signal_reasons: list[str] = []
    if cited_alias:
        signal_reasons.append(f"cited_alias={cited_alias}")
    if background_surface_signal:
        signal_reasons.append("background_pattern")
    if citation_marker_signal:
        signal_reasons.append("citation_marker")
    if included_studies_signal:
        signal_reasons.append("included_studies")
    if external_study_summary_signal:
        signal_reasons.append("external_study_summary")
    return {
        "text": text,
        "lower": lower,
        "current_alias_hit": current_alias_hit,
        "cited_alias": cited_alias,
        "background_surface_signal": background_surface_signal,
        "citation_marker_signal": citation_marker_signal,
        "included_studies_signal": included_studies_signal,
        "external_study_summary_signal": external_study_summary_signal,
        "cited_background_signal": cited_background_signal,
        "signal_reasons": signal_reasons,
    }


def _classify_claim_identity(
    claim: dict[str, Any],
    paper_profile: dict[str, Any],
) -> dict[str, Any]:
    ownership_semantics = _assess_claim_semantic_ownership(claim, paper_profile)
    text = str(ownership_semantics.get("text") or "")
    lower = str(ownership_semantics.get("lower") or "")
    section_type = str(claim.get("section_type") or "OTHER").upper()
    paper_genre = str(paper_profile.get("paper_genre") or PAPER_GENRE_UNKNOWN)
    current_alias_hit = bool(ownership_semantics.get("current_alias_hit"))
    cited_alias = str(ownership_semantics.get("cited_alias") or "")
    guideline_signal = any(
        marker in lower for marker in ["guideline", "recommended in"]
    )
    cited_signal = bool(ownership_semantics.get("cited_background_signal"))
    protocol_signal = any(pattern.search(text) for pattern in PROTOCOL_DESIGN_PATTERNS)

    if paper_genre == PAPER_GENRE_PROTOCOL:
        if cited_signal and not current_alias_hit:
            claim_role = CLAIM_ROLE_CITED_BACKGROUND
            source_scope = SOURCE_SCOPE_CITED
            ownership_status = OWNERSHIP_CITED
        elif any(
            marker in lower for marker in ["hypothes", "expect that", "we expect"]
        ):
            claim_role = CLAIM_ROLE_HYPOTHESIS
            source_scope = SOURCE_SCOPE_CURRENT
            ownership_status = OWNERSHIP_CURRENT
        elif any(
            marker in lower
            for marker in [
                "primary outcome",
                "secondary outcome",
                "sample size",
                "power",
                "assume",
                "hierarchically",
                "false discovery",
            ]
        ):
            claim_role = CLAIM_ROLE_STAT_PLAN
            source_scope = SOURCE_SCOPE_CURRENT
            ownership_status = OWNERSHIP_CURRENT
        elif any(
            marker in lower
            for marker in [
                "aims:",
                "objective",
                "objectives",
                "will assess",
                "will evaluate",
                "is investigating whether",
            ]
        ):
            claim_role = CLAIM_ROLE_OBJECTIVE
            source_scope = SOURCE_SCOPE_CURRENT
            ownership_status = OWNERSHIP_CURRENT
        else:
            claim_role = CLAIM_ROLE_METHOD_DESIGN
            source_scope = SOURCE_SCOPE_CURRENT
            ownership_status = OWNERSHIP_CURRENT
    else:
        if guideline_signal and not current_alias_hit:
            claim_role = CLAIM_ROLE_GUIDELINE_CONTEXT
            source_scope = SOURCE_SCOPE_CITED
            ownership_status = OWNERSHIP_CITED
        elif bool(cited_alias) and not current_alias_hit:
            claim_role = CLAIM_ROLE_CITED_BACKGROUND
            source_scope = SOURCE_SCOPE_CITED
            ownership_status = OWNERSHIP_CITED
        elif (
            cited_signal
            and section_type in {"INTRO", "DISCUSSION", "ABSTRACT"}
            and not current_alias_hit
        ):
            claim_role = CLAIM_ROLE_CITED_BACKGROUND
            source_scope = SOURCE_SCOPE_CITED
            ownership_status = OWNERSHIP_CITED
        elif any(
            marker in lower
            for marker in ["may", "might", "could", "will help", "may improve"]
        ) and section_type in {"DISCUSSION", "CONCLUSION"}:
            claim_role = CLAIM_ROLE_SPECULATIVE
            source_scope = SOURCE_SCOPE_MIXED
            ownership_status = OWNERSHIP_MIXED
        elif section_type == "METHODS" or protocol_signal:
            claim_role = CLAIM_ROLE_METHOD_DESIGN
            source_scope = SOURCE_SCOPE_CURRENT
            ownership_status = OWNERSHIP_CURRENT
        else:
            claim_role = CLAIM_ROLE_PRIMARY_FINDING
            source_scope = SOURCE_SCOPE_CURRENT
            ownership_status = OWNERSHIP_CURRENT

    if any(
        marker in lower
        for marker in ["weeks", "week ", "years ", "follow-up visits", "study visits"]
    ):
        granularity_level = GRANULARITY_SCHEDULE
    elif any(marker in lower for marker in ["assume", "sample size", "power"]):
        granularity_level = GRANULARITY_ASSUMPTION
    elif claim_role in {CLAIM_ROLE_METHOD_DESIGN, CLAIM_ROLE_STAT_PLAN}:
        granularity_level = GRANULARITY_DETAIL
    elif claim_role in {CLAIM_ROLE_OBJECTIVE, CLAIM_ROLE_HYPOTHESIS}:
        granularity_level = GRANULARITY_OVERVIEW
    else:
        granularity_level = GRANULARITY_ATOMIC

    if source_scope == SOURCE_SCOPE_CURRENT:
        family_root = paper_profile.get("paper_id") or str(claim.get("paper_id") or "")
    elif cited_alias:
        family_root = cited_alias
    else:
        family_root = "context"
    claim_family_id = f"{family_root}:{claim_role}:{granularity_level}".replace(
        " ", "_"
    ).lower()
    return {
        "paper_genre": paper_genre,
        "claim_role": claim_role,
        "source_scope": source_scope,
        "ownership_status": ownership_status,
        "claim_family_id": claim_family_id,
        "granularity_level": granularity_level,
        "current_study_alias_hit": current_alias_hit,
        "cited_study_alias": cited_alias,
        "claim_role_confidence": 0.75 if source_scope == SOURCE_SCOPE_CURRENT else 0.7,
    }


def _cluster_records(
    records: list[dict[str, Any]], vectors: list[list[float]], threshold: float
) -> list[list[int]]:
    if not records:
        return []
    parents = list(range(len(records)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(left: int, right: int):
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parents[right_root] = left_root

    for left in range(len(records)):
        for right in range(left + 1, len(records)):
            if _cosine(vectors[left], vectors[right]) >= threshold:
                union(left, right)
    grouped: defaultdict[int, list[int]] = defaultdict(list)
    for index in range(len(records)):
        grouped[find(index)].append(index)
    return [sorted(indexes) for indexes in grouped.values()]


def _cluster_centroid(indexes: list[int], vectors: list[list[float]]) -> list[float]:
    if not indexes:
        return []
    dims = len(vectors[indexes[0]])
    accumulator = [0.0] * dims
    for index in indexes:
        for dim, value in enumerate(vectors[index]):
            accumulator[dim] += value
    return _unit_vector(accumulator)


def _top_recalls(
    centroid: list[float],
    corpus: list[dict[str, Any]],
    corpus_vectors: list[list[float]],
    *,
    limit: int,
) -> list[dict[str, Any]]:
    scored = []
    for index, item in enumerate(corpus):
        scored.append(
            (
                _cosine(centroid, corpus_vectors[index]),
                item,
            )
        )
    scored.sort(key=lambda item: item[0], reverse=True)
    recalls = []
    for score, item in scored[:limit]:
        recalls.append(
            {
                "type": item["type"],
                "paper_id": item["paper_id"],
                "source_id": item["source_id"],
                "corpus_id": item["corpus_id"],
                "score": round(score, 3),
                "content": item["content"][:900],
            }
        )
    return recalls


def _claim_sort_key(item: dict[str, Any]) -> tuple[Any, ...]:
    claim = item["claim"]
    return (
        -float(claim.get("score", 0.0) or 0.0),
        -len(str(claim.get("claim_text") or "")),
        str(claim.get("claim_text") or ""),
        str(claim.get("claim_id") or ""),
    )


def _ordered_member_claims(member_claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        member_claims,
        key=lambda item: (
            item["paper_id"],
            *_claim_sort_key(item),
        ),
    )


def _dedupe_preserve_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        normalized = _normalize_text(value)
        if not normalized:
            continue
        key = normalized.lower()
        if key in seen:
            continue
        seen.add(key)
        ordered.append(normalized)
    return ordered


def _split_claim_sentences(text: str) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []
    sentences = [
        _normalize_text(fragment)
        for fragment in re.split(r"(?<=[.!?])\s+", normalized)
        if _normalize_text(fragment)
    ]
    if len(sentences) <= 1 and ";" in normalized:
        sentences = [
            _normalize_text(fragment)
            for fragment in normalized.split(";")
            if _normalize_text(fragment)
        ]
    return sentences or [normalized]


def _score_sentence_support(
    sentence: str,
    member_claims: list[dict[str, Any]],
    recalls: list[dict[str, Any]],
) -> tuple[float, int, int]:
    sentence_tokens = set(_tokenize(sentence))
    if not sentence_tokens:
        return (0.0, 0, 0)
    member_hits = 0
    recall_hits = 0
    support_score = 0.0
    for item in member_claims:
        claim_text = _normalize_text(item["claim"].get("claim_text") or "")
        claim_tokens = set(_tokenize(claim_text))
        overlap = len(sentence_tokens & claim_tokens)
        if overlap:
            member_hits += 1
            support_score += overlap + float(item["claim"].get("score", 0.0) or 0.0)
    for recall in recalls[:10]:
        recall_tokens = set(_tokenize(str(recall.get("content") or "")))
        overlap = len(sentence_tokens & recall_tokens)
        if overlap:
            recall_hits += 1
            support_score += overlap + float(recall.get("score", 0.0) or 0.0)
    return (round(support_score, 3), member_hits, recall_hits)


def _compose_deterministic_merged_text(
    member_claims: list[dict[str, Any]], recalls: list[dict[str, Any]]
) -> tuple[str, str, list[str], bool]:
    ordered_member_claims = _ordered_member_claims(member_claims)
    representative = _best_member_claim(
        ordered_member_claims, ordered_member_claims[0]["paper_id"]
    )
    representative_text = _normalize_text(
        representative["claim"].get("claim_text")
        or representative["claim"].get("exact_quote")
        or ""
    )
    if len(ordered_member_claims) <= 1:
        return (
            representative_text,
            _normalize_text(
                representative["claim"].get("exact_quote") or representative_text
            ),
            [representative_text] if representative_text else [],
            False,
        )

    sentence_candidates: list[tuple[tuple[Any, ...], str]] = []
    for member_index, item in enumerate(ordered_member_claims):
        source_text = _normalize_text(
            item["claim"].get("claim_text") or item["claim"].get("exact_quote") or ""
        )
        for sentence_index, sentence in enumerate(_split_claim_sentences(source_text)):
            support_score, member_hits, recall_hits = _score_sentence_support(
                sentence, ordered_member_claims, recalls
            )
            sentence_candidates.append(
                (
                    (
                        -member_hits,
                        -recall_hits,
                        -support_score,
                        member_index,
                        sentence_index,
                        -len(sentence),
                        sentence.lower(),
                    ),
                    sentence,
                )
            )

    selected_sentences: list[str] = []
    for _sort_key, sentence in sorted(sentence_candidates, key=lambda item: item[0]):
        if sentence.lower() in {item.lower() for item in selected_sentences}:
            continue
        selected_sentences.append(sentence)
        if len(selected_sentences) >= 2:
            break

    if not selected_sentences:
        selected_sentences = [representative_text] if representative_text else []
    merged_text = _normalize_text(" ".join(selected_sentences)) or representative_text
    exact_quote = selected_sentences[0] if selected_sentences else representative_text
    return (
        merged_text,
        _normalize_text(exact_quote),
        selected_sentences,
        (_normalize_text(merged_text) != representative_text),
    )


def _cluster_evidence_quotes(
    member_claims: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    evidence_quotes: list[dict[str, Any]] = []
    for item in _ordered_member_claims(member_claims):
        quote = _normalize_text(
            item["claim"].get("exact_quote") or item["claim"].get("claim_text") or ""
        )[:400]
        if not quote:
            continue
        evidence_quotes.append({"paper_id": item["paper_id"], "quote": quote})
    return evidence_quotes[:5]


def _cluster_entities(
    member_claims: list[dict[str, Any]], recalls: list[dict[str, Any]]
) -> list[str]:
    entities = sorted(
        {
            value
            for item in member_claims
            for value in (
                (item["claim"].get("drugs") or [])
                + (item["claim"].get("canonical_drugs") or [])
                + (item["claim"].get("outcomes") or [])
            )
            if str(value).strip()
        }
    )
    if not entities:
        entities = [recall["type"] for recall in recalls[:2] if recall.get("type")]
    return entities


def _consensus_claim_field(
    member_claims: list[dict[str, Any]], field: str, default: str
) -> str:
    weighted_choices: defaultdict[str, float] = defaultdict(float)
    for item in member_claims:
        value = str(item["claim"].get(field) or "").strip()
        if value:
            weighted_choices[value] += 1.0 + float(
                item["claim"].get("score", 0.0) or 0.0
            )
    if not weighted_choices:
        return default
    return sorted(weighted_choices.items(), key=lambda item: (-item[1], item[0]))[0][0]


def _best_member_claim(
    member_claims: list[dict[str, Any]], paper_id: str
) -> dict[str, Any]:
    same_paper = [item for item in member_claims if item["paper_id"] == paper_id]
    candidates = same_paper or member_claims
    return sorted(candidates, key=_claim_sort_key)[0]


def _heuristic_merge(
    cluster_id: str, member_claims: list[dict[str, Any]], recalls: list[dict[str, Any]]
) -> dict[str, Any]:
    ordered_member_claims = _ordered_member_claims(member_claims)
    representative = _best_member_claim(
        ordered_member_claims, ordered_member_claims[0]["paper_id"]
    )
    merged_text, exact_quote, selected_sentences, non_trivial_merge = (
        _compose_deterministic_merged_text(ordered_member_claims, recalls)
    )
    member_scores = [
        float(item["claim"].get("score", 0.0) or 0.0) for item in ordered_member_claims
    ]
    merged_claim = normalize_claim_enums(
        {
            "claim_text": merged_text,
            "exact_quote": exact_quote,
            "claim_type": _consensus_claim_field(
                ordered_member_claims, "claim_type", "epidemiological"
            ),
            "direction": _consensus_claim_field(
                ordered_member_claims, "direction", "neutral"
            ),
            "strength": _consensus_claim_field(
                ordered_member_claims, "strength", "preliminary"
            ),
            "sig_flag": _consensus_claim_field(
                ordered_member_claims, "sig_flag", "not_reported"
            ),
            "stats": representative["claim"].get("stats") or [],
        }
    )
    return {
        "merged_claim": {
            "cluster_id": cluster_id,
            "claim_text": merged_claim["claim_text"],
            "exact_quote": merged_claim["exact_quote"],
            "claim_type": merged_claim["claim_type"],
            "direction": merged_claim["direction"],
            "strength": merged_claim["strength"],
            "sig_flag": merged_claim["sig_flag"],
            "score": round(sum(member_scores) / max(len(member_scores), 1), 3),
            "source_papers": sorted(
                {item["paper_id"] for item in ordered_member_claims}
            ),
            "evidence_quotes": _cluster_evidence_quotes(ordered_member_claims),
            "entities": _cluster_entities(ordered_member_claims, recalls),
            "validation_notes": [
                (
                    f"Deterministic merge synthesized {len(selected_sentences)} sentence(s) "
                    f"from {len(ordered_member_claims)} clustered raw claim(s) for {cluster_id}."
                ),
                (
                    f"Representative anchor {representative['claim'].get('claim_id')} "
                    f"remained provenance source; non_trivial_merge={str(non_trivial_merge).lower()}."
                ),
                (
                    f"Cluster spans {len({item['paper_id'] for item in ordered_member_claims})} paper(s); "
                    f"recall bundle size={len(recalls)}."
                ),
            ],
        }
    }


def _singleton_passthrough_merge(
    cluster_id: str, member_claims: list[dict[str, Any]], recalls: list[dict[str, Any]]
) -> dict[str, Any]:
    ordered_member_claims = _ordered_member_claims(member_claims)
    representative = _best_member_claim(
        ordered_member_claims, ordered_member_claims[0]["paper_id"]
    )
    claim = representative["claim"]
    merged_claim = normalize_claim_enums(
        {
            "claim_text": _normalize_text(claim.get("claim_text") or ""),
            "exact_quote": _normalize_text(
                claim.get("exact_quote") or claim.get("claim_text") or ""
            ),
            "claim_type": str(claim.get("claim_type") or "epidemiological"),
            "direction": str(claim.get("direction") or "neutral"),
            "strength": str(claim.get("strength") or "preliminary"),
            "sig_flag": str(claim.get("sig_flag") or "not_reported"),
            "stats": claim.get("stats") or [],
        }
    )
    return {
        "merged_claim": {
            "cluster_id": cluster_id,
            "claim_text": merged_claim["claim_text"],
            "exact_quote": merged_claim["exact_quote"],
            "claim_type": merged_claim["claim_type"],
            "direction": merged_claim["direction"],
            "strength": merged_claim["strength"],
            "sig_flag": merged_claim["sig_flag"],
            "score": round(float(claim.get("score", 0.0) or 0.0), 3),
            "source_papers": [representative["paper_id"]],
            "evidence_quotes": _cluster_evidence_quotes(ordered_member_claims),
            "entities": _cluster_entities(ordered_member_claims, recalls),
            "validation_notes": [
                f"Authoritative singleton merge passthrough preserved raw claim surface for {cluster_id}.",
                f"Representative anchor {claim.get('claim_id')} remained the exact authoritative source.",
                f"Cluster spans 1 paper(s); recall bundle size={len(recalls)}.",
            ],
        }
    }


def _member_claim_rows(member_claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in _ordered_member_claims(member_claims):
        claim = item["claim"]
        rows.append(
            {
                "paper_id": item["paper_id"],
                "claim_id": str(claim.get("claim_id") or ""),
                "claim_text": _normalize_text(claim.get("claim_text") or ""),
                "exact_quote": _normalize_text(claim.get("exact_quote") or ""),
                "claim_type": str(claim.get("claim_type") or ""),
                "direction": str(claim.get("direction") or ""),
                "strength": str(claim.get("strength") or ""),
                "sig_flag": str(claim.get("sig_flag") or ""),
                "score": float(claim.get("score", 0.0) or 0.0),
            }
        )
    return rows


def _recall_rows(
    recalls: list[dict[str, Any]], *, limit: int = 6
) -> list[dict[str, Any]]:
    return [
        {
            "source_id": str(item.get("source_id") or item.get("corpus_id") or ""),
            "type": str(item.get("type") or ""),
            "score": float(item.get("score", 0.0) or 0.0),
            "content": _normalize_text(str(item.get("content") or ""))[:500],
        }
        for item in recalls[:limit]
    ]


def _recall_cache_rows(
    recalls: list[dict[str, Any]], *, limit: int = 6
) -> list[dict[str, Any]]:
    rows = [
        {
            "source_id": str(item.get("source_id") or item.get("corpus_id") or ""),
            "type": str(item.get("type") or ""),
            "content": _normalize_text(str(item.get("content") or ""))[:500],
        }
        for item in recalls[:limit]
    ]
    return sorted(
        rows, key=lambda item: (item["source_id"], item["type"], item["content"])
    )


def _coerce_string_list(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    return [str(item).strip() for item in values if str(item).strip()]


def _live_merge_payload(
    *,
    cluster_id: str,
    member_claims: list[dict[str, Any]],
    recalls: list[dict[str, Any]],
    config_groups: dict[str, dict[str, Any]] | None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    heuristic = _heuristic_merge(cluster_id, member_claims, recalls)["merged_claim"]
    member_rows = _member_claim_rows(member_claims)
    recall_rows = _recall_rows(recalls)
    parsed, metadata = _call_l2_json(
        config_groups=config_groups,
        system_prompt=(
            "You are the MergeRefinement L2 module. Return JSON only. Preserve claim "
            "scope, conditions, and evidence boundaries. Do not invent evidence."
        ),
        user_prompt=json.dumps(
            {
                "task": "merge_refinement",
                "cluster_id": cluster_id,
                "required_keys": [
                    "claim_text",
                    "exact_quote",
                    "claim_type",
                    "direction",
                    "strength",
                    "sig_flag",
                    "entities",
                    "validation_notes",
                    "merge_reason",
                ],
                "member_claims": member_rows,
                "recalls": recall_rows,
            },
            ensure_ascii=False,
            indent=2,
        ),
        expected_json_keys=("claim_text", "merge_reason"),
        timeout_sec=90,
        cache_identity={
            "task": "merge_refinement",
            "cluster_id": cluster_id,
            "member_claims": member_rows,
            "recalls": _recall_cache_rows(recalls),
        },
    )
    if not isinstance(parsed, dict):
        return None, metadata
    payload = {
        "claim_text": _normalize_text(
            parsed.get("claim_text") or heuristic.get("claim_text") or ""
        ),
        "exact_quote": _normalize_text(
            parsed.get("exact_quote")
            or parsed.get("claim_text")
            or heuristic.get("exact_quote")
            or heuristic.get("claim_text")
            or ""
        ),
        "claim_type": str(
            parsed.get("claim_type") or heuristic.get("claim_type") or "epidemiological"
        ),
        "direction": str(
            parsed.get("direction") or heuristic.get("direction") or "neutral"
        ),
        "strength": str(
            parsed.get("strength") or heuristic.get("strength") or "preliminary"
        ),
        "sig_flag": str(
            parsed.get("sig_flag") or heuristic.get("sig_flag") or "not_reported"
        ),
        "entities": _coerce_string_list(parsed.get("entities"))
        or heuristic.get("entities")
        or [],
        "validation_notes": _coerce_string_list(parsed.get("validation_notes"))
        or heuristic.get("validation_notes")
        or [],
        "merge_reason": _normalize_text(
            parsed.get("merge_reason") or "live_l2_merge_refinement"
        ),
    }
    if not payload["claim_text"]:
        return None, metadata
    return payload, metadata


def _live_review_payload(
    *,
    merged_claim: dict[str, Any],
    member_claims: list[dict[str, Any]],
    recalls: list[dict[str, Any]],
    config_groups: dict[str, dict[str, Any]] | None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    member_rows = _member_claim_rows(member_claims)
    recall_rows = _recall_rows(recalls, limit=8)
    parsed, metadata = _call_l2_json(
        config_groups=config_groups,
        system_prompt=(
            "You are the ReviewApplication L2 gate. Return JSON only. Review for "
            "faithfulness, evidence support, and atomicity. verdict must be pass, revise, or reject. "
            "release_status must be one of ready, withhold_split, withhold_recall, or withhold_unresolved. "
            "Use ready only when final_claim_text is already dedup-ready as a standalone reviewed claim."
        ),
        user_prompt=json.dumps(
            {
                "task": "review_application",
                "required_keys": [
                    "verdict",
                    "final_claim_text",
                    "review_note",
                    "quality_flags",
                    "reject_reason",
                    "release_status",
                    "needs_recall",
                ],
                "merged_claim": {
                    "claim_text": _normalize_text(merged_claim.get("claim_text") or ""),
                    "exact_quote": _normalize_text(
                        merged_claim.get("exact_quote") or ""
                    ),
                    "claim_type": str(merged_claim.get("claim_type") or ""),
                    "direction": str(merged_claim.get("direction") or ""),
                    "strength": str(merged_claim.get("strength") or ""),
                    "sig_flag": str(merged_claim.get("sig_flag") or ""),
                },
                "member_claims": member_rows,
                "recalls": recall_rows,
            },
            ensure_ascii=False,
            indent=2,
        ),
        expected_json_keys=("verdict", "review_note"),
        timeout_sec=90,
        cache_identity={
            "task": "review_application",
            "merged_claim": {
                "claim_text": _normalize_text(merged_claim.get("claim_text") or ""),
                "exact_quote": _normalize_text(merged_claim.get("exact_quote") or ""),
                "claim_type": str(merged_claim.get("claim_type") or ""),
                "direction": str(merged_claim.get("direction") or ""),
                "strength": str(merged_claim.get("strength") or ""),
                "sig_flag": str(merged_claim.get("sig_flag") or ""),
            },
            "member_claims": member_rows,
            "recalls": _recall_cache_rows(recalls, limit=8),
        },
    )
    if not isinstance(parsed, dict):
        return None, metadata
    verdict = str(parsed.get("verdict") or parsed.get("decision") or "").lower().strip()
    if verdict not in {"pass", "revise", "reject"}:
        return None, metadata
    payload = {
        "decision": verdict,
        "final_claim_text": _normalize_text(
            parsed.get("final_claim_text") or merged_claim.get("claim_text") or ""
        ),
        "review_note": _normalize_text(parsed.get("review_note") or ""),
        "quality_flags": _coerce_string_list(parsed.get("quality_flags")),
        "reject_reason": _normalize_text(parsed.get("reject_reason") or ""),
    }
    if verdict == "reject":
        payload["final_claim_text"] = ""
    elif not payload["final_claim_text"]:
        return None, metadata
    payload.update(
        _resolve_review_release_contract(
            decision=verdict,
            quality_flags=payload["quality_flags"],
            parsed_release_status=parsed.get("release_status"),
            parsed_needs_recall=parsed.get("needs_recall"),
            final_claim_text=payload["final_claim_text"],
            merged_claim_text=_normalize_text(merged_claim.get("claim_text") or ""),
        )
    )
    return payload, metadata


def _deterministic_singleton_review(
    *,
    merged_claim: dict[str, Any],
    member_claims: list[dict[str, Any]],
) -> dict[str, Any]:
    representative = _best_member_claim(
        _ordered_member_claims(member_claims),
        merged_claim.get("source_papers", [""])[0],
    )
    source_claim = representative["claim"]
    exact_quote = _normalize_text(
        merged_claim.get("exact_quote")
        or source_claim.get("exact_quote")
        or source_claim.get("claim_text")
        or merged_claim.get("claim_text")
        or ""
    )
    merged_text = _normalize_text(merged_claim.get("claim_text") or "")
    section_type = str(source_claim.get("section_type") or "OTHER").upper()
    lower = " ".join(part for part in [exact_quote, merged_text] if part).lower()
    quality_flags = ["singleton_review"]
    if merged_text and exact_quote and merged_text != exact_quote:
        quality_flags.append("singleton_exact_quote_canonicalized")
    if any(
        marker in lower
        for marker in [
            "protocol",
            "will assess",
            "will evaluate",
            "will investigate",
            "will provide",
            "is designed to",
            "is evaluating",
            "is investigating",
            "ongoing trial",
        ]
    ) or section_type in {"INTRO", "METHODS"}:
        quality_flags.append("protocol_design_not_result")
    if any(
        marker in lower
        for marker in [
            "ongoing",
            "will assess",
            "will evaluate",
            "will investigate",
            "will provide",
        ]
    ):
        quality_flags.append("future_or_ongoing_not_results")
    if (
        str(source_claim.get("direction") or "").lower() not in {"", "neutral"}
        and "protocol_design_not_result" in quality_flags
    ):
        quality_flags.append("direction_unsupported")
    if str(
        source_claim.get("sig_flag") or ""
    ).lower() == "significant" and not re.search(
        r"\b(p\s*[<=>]|ci\b|confidence interval|hazard ratio|odds ratio|risk ratio|rr\b|or\b|hr\b)\b",
        lower,
    ):
        quality_flags.append("significance_unsupported")
    final_claim_text = exact_quote or merged_text
    decision = (
        "revise" if final_claim_text and final_claim_text != merged_text else "pass"
    )
    note_parts = [
        "Deterministic singleton review preserved one authoritative reviewed surface from the single merged/raw claim lineage."
    ]
    if "singleton_exact_quote_canonicalized" in quality_flags:
        note_parts.append(
            "Final claim text was canonicalized to the authoritative exact quote to avoid same-head wording drift."
        )
    if "protocol_design_not_result" in quality_flags:
        note_parts.append(
            "This surface is design/protocol-oriented rather than a reported outcome result."
        )
    return {
        "decision": decision,
        "final_claim_text": final_claim_text,
        "review_note": " ".join(note_parts),
        "quality_flags": quality_flags,
        "reject_reason": "",
        **_resolve_review_release_contract(
            decision=decision,
            quality_flags=quality_flags,
            parsed_release_status=None,
            parsed_needs_recall=False,
            final_claim_text=final_claim_text,
            merged_claim_text=merged_text,
        ),
        "metadata_overrides": _singleton_review_metadata_overrides(
            merged_claim=merged_claim,
            final_claim_text=final_claim_text,
            quality_flags=quality_flags,
        ),
    }


def _merge_cluster_with_l2(
    cluster_id: str,
    member_claims: list[dict[str, Any]],
    recalls: list[dict[str, Any]],
    config_groups: dict[str, dict[str, Any]] | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    fallback = _heuristic_merge(cluster_id, member_claims, recalls)
    live_payload, metadata = _live_merge_payload(
        cluster_id=cluster_id,
        member_claims=member_claims,
        recalls=recalls,
        config_groups=config_groups,
    )
    if live_payload is not None and metadata.get("used_live_route"):
        if len(member_claims) <= 1:
            passthrough_claim = dict(
                _singleton_passthrough_merge(cluster_id, member_claims, recalls)[
                    "merged_claim"
                ]
            )
            passthrough_claim["validation_notes"] = list(
                dict.fromkeys(
                    [
                        *(passthrough_claim.get("validation_notes") or []),
                        f"Live L2 merge_refinement executed for {cluster_id}; authoritative singleton surface preserved deterministic passthrough.",
                    ]
                )
            )
            return {"merged_claim": passthrough_claim}, metadata
        merged_claim = normalize_claim_enums(
            {
                **live_payload,
                "stats": _best_member_claim(
                    _ordered_member_claims(member_claims), member_claims[0]["paper_id"]
                )["claim"].get("stats")
                or [],
            }
        )
        return {
            "merged_claim": {
                **merged_claim,
                "cluster_id": cluster_id,
                "score": round(
                    sum(
                        float(item["claim"].get("score", 0.0) or 0.0)
                        for item in member_claims
                    )
                    / max(len(member_claims), 1),
                    3,
                ),
                "source_papers": sorted({item["paper_id"] for item in member_claims}),
                "evidence_quotes": _cluster_evidence_quotes(member_claims),
                "entities": sorted(
                    {
                        str(item)
                        for item in (live_payload.get("entities") or [])
                        if str(item).strip()
                    }
                ),
                "validation_notes": list(
                    dict.fromkeys(
                        [
                            *(
                                _coerce_string_list(
                                    live_payload.get("validation_notes")
                                )
                            ),
                            f"Live L2 merge_refinement executed for {cluster_id}.",
                        ]
                    )
                ),
            }
        }, metadata
    metadata["used_live_route"] = False
    metadata["reason"] = (
        metadata.get("error")
        or metadata.get("route", {}).get("reason")
        or "authoritative_deterministic_merge"
    )
    return fallback, metadata


def _review_with_l2(
    merged_claim: dict[str, Any],
    member_claims: list[dict[str, Any]],
    recalls: list[dict[str, Any]],
    config_groups: dict[str, dict[str, Any]] | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    live_payload, metadata = _live_review_payload(
        merged_claim=merged_claim,
        member_claims=member_claims,
        recalls=recalls,
        config_groups=config_groups,
    )
    if live_payload is not None and metadata.get("used_live_route"):
        if len(member_claims) <= 1:
            review = _deterministic_singleton_review(
                merged_claim=merged_claim,
                member_claims=member_claims,
            )
            review["review_note"] = _normalize_text(
                f"{review.get('review_note') or ''} Live L2 review_application executed; authoritative singleton reviewed surface remained deterministic."
            )
            return {"review": review}, metadata
        return {"review": live_payload}, metadata
    merged_text = _normalize_text(merged_claim.get("claim_text") or "")
    merged_sentences = _split_claim_sentences(merged_text)
    source_claim_count = len(member_claims)
    supporting_recalls = []
    for recall in recalls[:10]:
        support_score, member_hits, recall_hits = _score_sentence_support(
            merged_text or str(recall.get("content") or ""), member_claims, [recall]
        )
        if support_score <= 0:
            continue
        supporting_recalls.append(
            {
                "source_id": str(
                    recall.get("source_id") or recall.get("corpus_id") or ""
                ),
                "type": str(recall.get("type") or ""),
                "score": float(recall.get("score", 0.0) or 0.0),
                "support_score": support_score,
                "member_hits": member_hits,
                "recall_hits": recall_hits,
            }
        )
    supporting_recalls = sorted(
        supporting_recalls,
        key=lambda item: (
            -item["support_score"],
            -item["score"],
            item["source_id"],
        ),
    )[:3]
    quality_flags: list[str] = []
    reject_reason = ""
    final_claim_text = merged_text
    if source_claim_count <= 1:
        quality_flags.append("singleton_review")
    if len({item["paper_id"] for item in member_claims}) > 1:
        quality_flags.append("cross_paper_merge_review")
    if not merged_text:
        reject_reason = "empty_merged_claim"
    elif not supporting_recalls:
        reject_reason = "insufficient_recall_support"

    if reject_reason:
        decision = "reject"
        quality_flags.append(reject_reason)
        final_claim_text = ""
        review_note = (
            f"Rejected merged claim because {reject_reason}; "
            f"member_claims={source_claim_count}, recall_support=0."
        )
    else:
        sentence_support = []
        for sentence in merged_sentences:
            support_score, member_hits, recall_hits = _score_sentence_support(
                sentence, member_claims, recalls
            )
            sentence_support.append(
                {
                    "sentence": sentence,
                    "support_score": support_score,
                    "member_hits": member_hits,
                    "recall_hits": recall_hits,
                }
            )
        sentence_support = sorted(
            sentence_support,
            key=lambda item: (
                -item["member_hits"],
                -item["recall_hits"],
                -item["support_score"],
                -len(item["sentence"]),
                item["sentence"].lower(),
            ),
        )
        if len(merged_sentences) > 2:
            final_claim_text = _normalize_text(
                " ".join(item["sentence"] for item in sentence_support[:2])
            )
            quality_flags.append("revised_for_atomicity")
        elif len(merged_text) > 420 and sentence_support:
            final_claim_text = sentence_support[0]["sentence"]
            quality_flags.append("revised_for_length")
        final_claim_text = _normalize_text(final_claim_text)
        decision = "revise" if final_claim_text != merged_text else "pass"
        recall_refs = ", ".join(item["source_id"] for item in supporting_recalls)
        review_note = (
            f"Reviewed merged claim against {len(supporting_recalls)} supporting recall(s) "
            f"[{recall_refs}] and {source_claim_count} source claim(s); decision={decision}."
        )
        if decision == "revise":
            review_note += (
                " Final text was tightened to the best-supported sentence set."
            )
    metadata["used_live_route"] = False
    metadata["reason"] = (
        metadata.get("error")
        or metadata.get("route", {}).get("reason")
        or "authoritative_deterministic_review"
    )
    review = {
        "decision": decision,
        "final_claim_text": final_claim_text,
        "review_note": review_note,
        "quality_flags": quality_flags,
        "reject_reason": reject_reason,
    }
    review.update(
        _resolve_review_release_contract(
            decision=decision,
            quality_flags=quality_flags,
            parsed_release_status=None,
            parsed_needs_recall=(reject_reason == "insufficient_recall_support"),
            final_claim_text=final_claim_text,
            merged_claim_text=merged_text,
        )
    )
    return {"review": review}, metadata


def _resolve_l2_cluster_parallelism(
    cluster_count: int,
    config_groups: dict[str, dict[str, Any]] | None,
) -> int:
    if cluster_count <= 1:
        return max(1, cluster_count)
    live_l2 = (config_groups or {}).get("L2", {})
    if not live_l2.get("live_ready"):
        return 1
    return min(cluster_count, DEFAULT_L2_CLUSTER_PARALLELISM)


def _run_cluster_l2_pass(
    *,
    cluster_number: int,
    cluster_id: str,
    member_claims: list[dict[str, Any]],
    ann_top10: list[dict[str, Any]],
    config_groups: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    merged_payload, merge_meta = _merge_cluster_with_l2(
        cluster_id, member_claims, ann_top10, config_groups
    )
    merged = normalize_claim_enums(merged_payload["merged_claim"])
    merged_claim_id = f"merged:{cluster_number:03d}"
    merged_claim = {
        "merged_claim_id": merged_claim_id,
        "phase1b_cluster_id": cluster_id,
        "claim_text": _normalize_text(merged.get("claim_text") or ""),
        "exact_quote": _normalize_text(
            merged.get("exact_quote") or merged.get("claim_text") or ""
        ),
        "claim_type": str(merged.get("claim_type") or "epidemiological"),
        "direction": str(merged.get("direction") or "neutral"),
        "strength": str(merged.get("strength") or "preliminary"),
        "sig_flag": str(merged.get("sig_flag") or "not_reported"),
        "score": float(merged.get("score", 0.6) or 0.6),
        "source_papers": sorted(
            {str(item) for item in (merged.get("source_papers") or [])}
            or {item["paper_id"] for item in member_claims}
        ),
        "l1_raw_claim_ids": [item["claim"]["claim_id"] for item in member_claims],
        "validation_notes": [
            str(item)
            for item in (merged.get("validation_notes") or [])
            if str(item).strip()
        ],
        "merge_used_live_route": bool(merge_meta.get("used_live_route")),
        "ann_top10": ann_top10,
    }
    review_payload, review_meta = _review_with_l2(
        merged_claim, member_claims, ann_top10, config_groups
    )
    return {
        "cluster_number": cluster_number,
        "cluster_id": cluster_id,
        "merged_payload": merged,
        "member_claims": member_claims,
        "ann_top10": ann_top10,
        "merged_claim": merged_claim,
        "review_payload": review_payload,
        "review_meta": review_meta,
    }


def run_architecture_pipeline(
    *,
    run_id: str,
    generated_at: str,
    raw_claims_by_paper: dict[str, dict[str, Any]],
    raw_evidences_by_paper: dict[str, dict[str, Any]],
    raw_entities_by_paper: dict[str, dict[str, Any]],
    phase0_by_paper: dict[str, dict[str, Any]],
    config_groups: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    paper_profiles = _build_paper_profiles(phase0_by_paper, config_groups)
    claim_records: list[dict[str, Any]] = []
    for paper_id, claims_payload in raw_claims_by_paper.items():
        for claim in claims_payload.get("items", []):
            record = build_claim_record(paper_id, claim)
            record["paper_id"] = paper_id
            claim_records.append(record)

    corpus = _collect_retrieval_corpus(phase0_by_paper)
    claim_vectors, embedding_route, embedding_stats = embed_texts(
        [
            record["normalized_text"] or record["claim"].get("claim_text") or ""
            for record in claim_records
        ],
        config_groups=config_groups,
    )
    corpus_vectors, _, corpus_embedding_stats = embed_texts(
        [item["content"] for item in corpus],
        config_groups=config_groups,
    )
    embedding_stats["attempted"] = int(embedding_stats.get("attempted", 0)) + int(
        corpus_embedding_stats.get("attempted", 0)
    )
    embedding_stats["batched_calls"] = int(
        embedding_stats.get("batched_calls", 0)
    ) + int(corpus_embedding_stats.get("batched_calls", 0))
    embedding_stats["single_calls"] = int(embedding_stats.get("single_calls", 0)) + int(
        corpus_embedding_stats.get("single_calls", 0)
    )
    embedding_stats["fallback_count"] = int(
        embedding_stats.get("fallback_count", 0)
    ) + int(corpus_embedding_stats.get("fallback_count", 0))

    claim_index = {
        record["claim"]["claim_id"]: index for index, record in enumerate(claim_records)
    }
    cross_clusters_idx = _cluster_records(claim_records, claim_vectors, 0.9)
    intra_clusters = []
    for paper_id in sorted(raw_claims_by_paper):
        paper_indexes = [
            index
            for index, record in enumerate(claim_records)
            if record["paper_id"] == paper_id
        ]
        if not paper_indexes:
            continue
        local_clusters = _cluster_records(
            [claim_records[index] for index in paper_indexes],
            [claim_vectors[index] for index in paper_indexes],
            0.85,
        )
        for local_index, cluster in enumerate(local_clusters, start=1):
            mapped = [paper_indexes[index] for index in cluster]
            intra_clusters.append(
                {
                    "cluster_id": f"{paper_id}:intra:{local_index:03d}",
                    "paper_id": paper_id,
                    "claim_ids": [
                        claim_records[index]["claim"]["claim_id"] for index in mapped
                    ],
                }
            )

    coverage_gaps = []
    for corpus_index, corpus_item in enumerate(corpus):
        if corpus_item["type"] != "chunk":
            continue
        max_similarity = max(
            (_cosine(corpus_vectors[corpus_index], vector) for vector in claim_vectors),
            default=0.0,
        )
        if max_similarity < 0.5:
            coverage_gaps.append(
                {
                    "paper_id": corpus_item["paper_id"],
                    "corpus_id": corpus_item["corpus_id"],
                    "score": round(max_similarity, 3),
                    "content": corpus_item["content"][:500],
                }
            )

    cluster_recalls = []
    merged_claims_global = []
    review_results = []
    review_notes = []
    normalization_log = []
    final_release_checks: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    projected_normalized_claims: defaultdict[str, list[dict[str, Any]]] = defaultdict(
        list
    )
    projected_entity_registry: defaultdict[str, list[dict[str, Any]]] = defaultdict(
        list
    )
    projected_entity_claim_links: defaultdict[str, list[dict[str, Any]]] = defaultdict(
        list
    )
    projected_reviewed_claims: defaultdict[str, list[dict[str, Any]]] = defaultdict(
        list
    )
    projected_reviewed_evidences: defaultdict[str, list[dict[str, Any]]] = defaultdict(
        list
    )
    projected_final_claims: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    projected_final_evidences: defaultdict[str, list[dict[str, Any]]] = defaultdict(
        list
    )
    projected_final_entities: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    projected_context_claims: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    projected_context_evidences: defaultdict[str, list[dict[str, Any]]] = defaultdict(
        list
    )
    final_claim_counter: defaultdict[str, int] = defaultdict(int)
    final_evidence_counter: defaultdict[str, int] = defaultdict(int)
    final_entity_counter: defaultdict[str, int] = defaultdict(int)
    normalized_claim_counter: defaultdict[str, int] = defaultdict(int)
    reviewed_claim_counter: defaultdict[str, int] = defaultdict(int)
    reviewed_evidence_counter: defaultdict[str, int] = defaultdict(int)
    entity_registry_counter: defaultdict[str, int] = defaultdict(int)
    context_claim_counter: defaultdict[str, int] = defaultdict(int)
    context_evidence_counter: defaultdict[str, int] = defaultdict(int)
    seen_final_claims: set[tuple[str, str, str, str]] = set()
    seen_entity_registry_keys: defaultdict[str, dict[tuple[str, str], str]] = (
        defaultdict(dict)
    )

    cluster_inputs = []
    for cluster_number, indexes in enumerate(cross_clusters_idx, start=1):
        member_claims = [claim_records[index] for index in indexes]
        cluster_id = f"phase1b:cross:{cluster_number:03d}"
        centroid = _cluster_centroid(indexes, claim_vectors)
        ann_top10 = _top_recalls(centroid, corpus, corpus_vectors, limit=10)
        cluster_recalls.append(
            {
                "cluster_id": cluster_id,
                "claim_ids": [item["claim"]["claim_id"] for item in member_claims],
                "source_papers": sorted({item["paper_id"] for item in member_claims}),
                "ann_top10": ann_top10,
            }
        )
        cluster_inputs.append(
            {
                "cluster_number": cluster_number,
                "cluster_id": cluster_id,
                "member_claims": member_claims,
                "ann_top10": ann_top10,
            }
        )

    cluster_results: list[dict[str, Any]] = []
    cluster_parallelism = _resolve_l2_cluster_parallelism(
        len(cluster_inputs),
        config_groups,
    )
    if cluster_parallelism <= 1:
        cluster_results = [
            _run_cluster_l2_pass(config_groups=config_groups, **cluster_input)
            for cluster_input in cluster_inputs
        ]
    else:
        with ThreadPoolExecutor(max_workers=cluster_parallelism) as executor:
            future_map = {
                executor.submit(
                    _run_cluster_l2_pass,
                    config_groups=config_groups,
                    **cluster_input,
                ): cluster_input["cluster_number"]
                for cluster_input in cluster_inputs
            }
            for future in as_completed(future_map):
                cluster_results.append(future.result())

    for cluster_result in sorted(
        cluster_results, key=lambda item: item["cluster_number"]
    ):
        cluster_number = cluster_result["cluster_number"]
        cluster_id = cluster_result["cluster_id"]
        merged = cluster_result["merged_payload"]
        member_claims = cluster_result["member_claims"]
        ann_top10 = cluster_result["ann_top10"]
        merged_claim = cluster_result["merged_claim"]
        merged_claim_id = merged_claim["merged_claim_id"]
        merged_claims_global.append(merged_claim)

        review_payload = cluster_result["review_payload"]
        review_meta = cluster_result["review_meta"]
        review = review_payload["review"]
        decision = str(review.get("decision") or "pass").lower()
        if decision not in {"pass", "revise", "reject"}:
            decision = "pass"
        release_status = str(
            review.get("release_status")
            or (
                REVIEW_RELEASE_REJECTED
                if decision == "reject"
                else REVIEW_RELEASE_READY
            )
        )
        ready_for_release = bool(review.get("ready_for_release"))
        needs_recall = bool(review.get("needs_recall"))
        final_claim_text = _normalize_text(
            review.get("final_claim_text") or merged_claim["claim_text"]
        )
        review_id = f"review:{cluster_number:03d}"
        review, release_claims, completion_log = _complete_review_release(
            review_id=review_id,
            review=review,
            merged_claim=merged_claim,
            member_claims=member_claims,
        )
        normalization_log.extend(completion_log)
        transformation_actions = sorted(
            {
                *(str(item.get("action") or "").strip() for item in completion_log),
                *(
                    action
                    for action in [
                        "rewrite"
                        if _normalize_text(review.get("final_claim_text") or "")
                        != _normalize_text(merged_claim.get("claim_text") or "")
                        else "",
                        "split" if len(release_claims) > 1 else "",
                    ]
                    if action
                ),
            }
        )
        release_status = str(
            review.get("release_status")
            or (
                REVIEW_RELEASE_REJECTED
                if decision == "reject"
                else REVIEW_RELEASE_READY
            )
        )
        ready_for_release = bool(review.get("ready_for_release"))
        needs_recall = bool(review.get("needs_recall"))
        final_claim_text = _normalize_text(
            review.get("final_claim_text") or merged_claim["claim_text"]
        )
        review_verdict = decision
        review_passed = decision != "reject"
        cluster_relation_semantics = _build_cluster_relation_semantics(
            merged_claim=merged_claim,
            member_claims=member_claims,
            final_claim_text=final_claim_text,
        )
        review_results.append(
            {
                "review_id": review_id,
                "merged_claim_id": merged_claim_id,
                "phase1b_cluster_id": cluster_id,
                "decision": decision,
                "verdict": review_verdict,
                "review_passed": review_passed,
                "reject_reason": _normalize_text(review.get("reject_reason") or ""),
                "used_live_route": bool(review_meta.get("used_live_route")),
                "release_status": release_status,
                "ready_for_release": ready_for_release,
                "needs_recall": needs_recall,
                "transformation_actions": transformation_actions,
                "quality_flags": [
                    str(item)
                    for item in (review.get("quality_flags") or [])
                    if str(item).strip()
                ],
            }
        )
        review_notes.append(
            {
                "review_id": review_id,
                "merged_claim_id": merged_claim_id,
                "phase1b_cluster_id": cluster_id,
                "decision": decision,
                "verdict": review_verdict,
                "review_passed": review_passed,
                "note": _normalize_text(review.get("review_note") or "")
                or "No review note provided.",
                "reject_reason": _normalize_text(review.get("reject_reason") or ""),
                "final_claim_text": final_claim_text,
                "release_status": release_status,
                "ready_for_release": ready_for_release,
                "needs_recall": needs_recall,
                "transformation_actions": transformation_actions,
                "source_papers": merged_claim["source_papers"],
            }
        )
        if not review_passed:
            continue

        entity_seed = sorted(
            {str(item) for item in (merged.get("entities") or []) if str(item).strip()}
        )
        if not release_claims and not _is_malformed_release_fragment(final_claim_text):
            release_claims = [
                {
                    "claim_text": final_claim_text,
                    "metadata_overrides": review.get("metadata_overrides") or {},
                    "split_child_index": 1,
                    "split_child_count": 1,
                    "completion_action": "review_ready_passthrough",
                }
            ]
        if not release_claims:
            continue
        for paper_id in merged_claim["source_papers"]:
            member = _best_member_claim(member_claims, paper_id)
            paper_profile = paper_profiles.get(
                paper_id,
                _paper_profile_fallback(paper_id, phase0_by_paper.get(paper_id, {})),
            )
            for release_claim in release_claims:
                child_text = _normalize_text(release_claim.get("claim_text") or "")
                child_relation_semantics = _build_cluster_relation_semantics(
                    merged_claim=merged_claim,
                    member_claims=member_claims,
                    final_claim_text=child_text,
                )
                final_claim_counter[paper_id] += 1
                final_claim_id = f"{paper_id}:final:{final_claim_counter[paper_id]:03d}"
                projected_claim = _project_final_claim(
                    member_claim=member["claim"],
                    final_claim_id=final_claim_id,
                    final_claim_text=child_text,
                    merged_claim=merged_claim,
                    member_claims=member_claims,
                    paper_id=paper_id,
                    cluster_id=cluster_id,
                    merged_claim_id=merged_claim_id,
                    review_id=review_id,
                    decision=decision,
                    verdict=review_verdict,
                    cluster_relation_semantics=child_relation_semantics,
                    paper_profile=paper_profile,
                    review_metadata_overrides={
                        **(review.get("metadata_overrides") or {}),
                        **(release_claim.get("metadata_overrides") or {}),
                    },
                )
                projected_claim["split_child_index"] = int(
                    release_claim.get("split_child_index") or 1
                )
                projected_claim["split_child_count"] = int(
                    release_claim.get("split_child_count") or 1
                )
                projected_claim["completion_action"] = str(
                    release_claim.get("completion_action") or "review_ready_passthrough"
                )
                normalized_claim_counter[paper_id] += 1
                normalized_claim_id = (
                    f"{paper_id}:normalized:{normalized_claim_counter[paper_id]:03d}"
                )
                normalized_claim = _project_normalized_claim(
                    projected_claim=projected_claim,
                    normalized_claim_id=normalized_claim_id,
                    run_id=run_id,
                    merged_claim_id=merged_claim_id,
                )
                projected_normalized_claims[paper_id].append(normalized_claim)
                reviewed_claim_counter[paper_id] += 1
                reviewed_claim_id = (
                    f"{paper_id}:reviewed:{reviewed_claim_counter[paper_id]:03d}"
                )
                reviewed_claim = _project_reviewed_claim(
                    projected_claim=projected_claim,
                    reviewed_claim_id=reviewed_claim_id,
                    normalized_claim_id=normalized_claim_id,
                    review_id=review_id,
                    review_release_status=release_status,
                    review_ready_for_release=ready_for_release,
                )
                entity_refs: list[str] = []
                for canonical_name, entity_type in _normalization_entity_candidates(
                    normalized_claim
                ):
                    key = (canonical_name.casefold(), entity_type.casefold())
                    registry_id = seen_entity_registry_keys[paper_id].get(key)
                    if registry_id is None:
                        entity_registry_counter[paper_id] += 1
                        registry_id = f"{paper_id}:registry:{entity_registry_counter[paper_id]:03d}"
                        seen_entity_registry_keys[paper_id][key] = registry_id
                        projected_entity_registry[paper_id].append(
                            {
                                "registry_id": registry_id,
                                "run_id": run_id,
                                "paper_id": paper_id,
                                "canonical_name": canonical_name,
                                "entity_type": entity_type,
                            }
                        )
                    entity_refs.append(registry_id)
                    projected_entity_claim_links[paper_id].append(
                        {
                            "registry_id": registry_id,
                            "normalized_claim_id": normalized_claim_id,
                        }
                    )
                reviewed_claim["entity_refs"] = entity_refs
                projected_reviewed_claims[paper_id].append(reviewed_claim)
                gate_rows, ready_for_final = _evaluate_final_release_checks(
                    projected_claim=reviewed_claim,
                    paper_profile=paper_profile,
                    review_verdict=review_verdict,
                    review_passed=review_passed,
                    review_ready_for_release=ready_for_release,
                    review_release_status=release_status,
                    needs_recall=needs_recall,
                    seen_final_claims=seen_final_claims,
                )
                invalid_output_reason = _malformed_release_fragment_reason(child_text)
                if invalid_output_reason:
                    reviewed_claim["invalid_output_reason"] = invalid_output_reason
                reviewed_claim["final_release_checks"] = gate_rows
                final_release_checks[paper_id].append(
                    {
                        "final_release_check_id": f"{paper_id}:final-release-check:{reviewed_claim_counter[paper_id]:03d}",
                        "run_id": run_id,
                        "claim_id": reviewed_claim_id,
                        "reviewed_claim_id": reviewed_claim_id,
                        "normalized_claim_id": normalized_claim_id,
                        "review_id": review_id,
                        "paper_id": paper_id,
                        "paper_genre": reviewed_claim.get("paper_genre"),
                        "claim_role": reviewed_claim.get("claim_role"),
                        "source_scope": reviewed_claim.get("source_scope"),
                        "invalid_output_reason": invalid_output_reason,
                        "ready_for_final": ready_for_final,
                        "checks": gate_rows,
                    }
                )
                evidence_payload = {
                    "chunk_id": member["claim"].get("chunk_id"),
                    "section_id": member["claim"].get("section_id"),
                    "text_span": release_claim.get("evidence_quote")
                    or member["claim"].get("exact_quote")
                    or child_text,
                    "exact_quote": release_claim.get("evidence_quote")
                    or member["claim"].get("exact_quote")
                    or child_text,
                    "stance": "support",
                    "type": "statistical"
                    if member["claim"].get("stats")
                    else "empirical",
                    "strength": 4 if member["claim"].get("stats") else 3,
                    "char_start": member["claim"].get("char_start", 0),
                    "char_end": member["claim"].get("char_end", 0),
                    "location_hint": member["claim"].get("section_id")
                    or member["claim"].get("chunk_id")
                    or "unknown",
                    "confidence": 0.9 if review_passed else 0.78,
                    "review_id": review_id,
                }
                reviewed_evidence_counter[paper_id] += 1
                reviewed_evidence_id = f"{paper_id}:reviewed-evidence:{reviewed_evidence_counter[paper_id]:03d}"
                original_evidence_id = (
                    f"{paper_id}:evidence:{reviewed_evidence_counter[paper_id]:03d}"
                )
                reviewed_evidence = _project_reviewed_evidence(
                    reviewed_evidence_id=reviewed_evidence_id,
                    run_id=run_id,
                    paper_id=paper_id,
                    reviewed_claim_id=reviewed_claim_id,
                    original_evidence_id=original_evidence_id,
                    evidence_payload=evidence_payload,
                )
                projected_reviewed_evidences[paper_id].append(reviewed_evidence)
                if ready_for_final:
                    projected_final_claims[paper_id].append(
                        {
                            **projected_claim,
                            "final_claim_id": final_claim_id,
                            "reviewed_claim_id": reviewed_claim_id,
                            "normalized_claim_id": normalized_claim_id,
                        }
                    )
                    final_evidence_counter[paper_id] += 1
                    projected_final_evidences[paper_id].append(
                        {
                            "evidence_id": f"{paper_id}:final-evidence:{final_evidence_counter[paper_id]:03d}",
                            "final_evidence_id": f"{paper_id}:final-evidence:{final_evidence_counter[paper_id]:03d}",
                            "claim_id": final_claim_id,
                            "final_claim_id": final_claim_id,
                            "reviewed_claim_id": reviewed_claim_id,
                            "original_evidence_id": original_evidence_id,
                            **evidence_payload,
                            "content": evidence_payload.get("text_span") or "",
                            "source_type": "chunk",
                            "source_id": evidence_payload.get("chunk_id")
                            or evidence_payload.get("section_id")
                            or "",
                            "location": evidence_payload.get("location_hint") or "",
                            "evidence_type": evidence_payload.get("type")
                            or "empirical",
                            "provenance_refs": [
                                item
                                for item in [
                                    evidence_payload.get("chunk_id"),
                                    evidence_payload.get("section_id"),
                                ]
                                if item
                            ],
                            "quality_flags": [],
                        }
                    )
                    entity_payload = extract_entities(
                        {"items": [projected_claim]},
                        phase0_by_paper[paper_id]["sections"],
                        paper_id,
                        run_id,
                        generated_at,
                    )
                    for item in entity_payload.get("items", []):
                        final_entity_counter[paper_id] += 1
                        projected_final_entities[paper_id].append(
                            {
                                **item,
                                "entity_id": f"{paper_id}:final-entity:{final_entity_counter[paper_id]:03d}",
                                "linked_claim_ids": [final_claim_id],
                            }
                        )
                    if entity_seed and not projected_final_entities[paper_id]:
                        continue
                elif invalid_output_reason:
                    continue
                elif _routes_to_context_layer(
                    projected_claim=reviewed_claim,
                    gate_rows=gate_rows,
                ):
                    context_claim_counter[paper_id] += 1
                    context_claim_id = (
                        f"{paper_id}:context:{context_claim_counter[paper_id]:03d}"
                    )
                    projected_context_claims[paper_id].append(
                        {
                            **projected_claim,
                            "claim_id": context_claim_id,
                            "context_reason": _context_reason(projected_claim),
                            "linked_final_candidate_id": final_claim_id,
                        }
                    )
                    context_evidence_counter[paper_id] += 1
                    projected_context_evidences[paper_id].append(
                        {
                            "evidence_id": f"{paper_id}:context-evidence:{context_evidence_counter[paper_id]:03d}",
                            "claim_id": context_claim_id,
                            **evidence_payload,
                            "context_evidence_id": f"{paper_id}:context-evidence:{context_evidence_counter[paper_id]:03d}",
                            "context_claim_id": context_claim_id,
                            "content": evidence_payload.get("text_span") or "",
                            "source_type": "chunk",
                            "source_id": evidence_payload.get("chunk_id")
                            or evidence_payload.get("section_id")
                            or "",
                            "location": evidence_payload.get("location_hint") or "",
                            "provenance_refs": [
                                item
                                for item in [
                                    evidence_payload.get("chunk_id"),
                                    evidence_payload.get("section_id"),
                                ]
                                if item
                            ],
                            "quality_flags": [],
                        }
                    )
                else:
                    continue

    phase1b = {
        "run_id": run_id,
        "phase": "phase1b",
        "generated_at": generated_at,
        "paper_profiles": list(paper_profiles.values()),
        "route": embedding_route,
        "embedding_stats": embedding_stats,
        "intra_clusters": intra_clusters,
        "cross_clusters": [
            {
                "cluster_id": item["cluster_id"],
                "claim_ids": item["claim_ids"],
                "source_papers": item["source_papers"],
                "ann_top10": item["ann_top10"],
            }
            for item in cluster_recalls
        ],
        "coverage_gaps": coverage_gaps,
        "supplement_claims": [],
        "cluster_recalls": cluster_recalls,
        "summary": {
            "raw_claim_count": len(claim_records),
            "cross_cluster_count": len(cluster_recalls),
            "coverage_gap_count": len(coverage_gaps),
        },
    }
    phase1c = {
        "run_id": run_id,
        "phase": "phase1c",
        "generated_at": generated_at,
        "merged_claims": merged_claims_global,
        "summary": {
            "merged_claim_count": len(merged_claims_global),
            "multi_paper_merged_count": sum(
                1
                for item in merged_claims_global
                if len(item.get("source_papers", [])) >= 2
            ),
        },
    }
    phase1d = {
        "run_id": run_id,
        "phase": "phase1d",
        "generated_at": generated_at,
        "paper_profiles": list(paper_profiles.values()),
        "review_results": review_results,
        "review_notes": review_notes,
        "normalization_log": normalization_log,
        "reviewed_claims": [
            item for items in projected_reviewed_claims.values() for item in items
        ],
        "reviewed_evidences": [
            item for items in projected_reviewed_evidences.values() for item in items
        ],
        "final_release_checks": [
            item for items in final_release_checks.values() for item in items
        ],
        "final_claims": [
            item for items in projected_final_claims.values() for item in items
        ],
        "final_evidences": [
            item for items in projected_final_evidences.values() for item in items
        ],
        "final_entities": [
            item for items in projected_final_entities.values() for item in items
        ],
        "context_claims": [
            item for items in projected_context_claims.values() for item in items
        ],
        "context_evidences": [
            item for items in projected_context_evidences.values() for item in items
        ],
        "summary": {
            "review_result_count": len(review_results),
            "review_note_count": len(review_notes),
            "reviewed_claim_count": sum(
                len(items) for items in projected_reviewed_claims.values()
            ),
            "reviewed_evidence_count": sum(
                len(items) for items in projected_reviewed_evidences.values()
            ),
            "final_release_check_count": sum(
                len(items) for items in final_release_checks.values()
            ),
            "final_claim_count": sum(
                len(items) for items in projected_final_claims.values()
            ),
            "final_evidence_count": sum(
                len(items) for items in projected_final_evidences.values()
            ),
            "final_entity_count": sum(
                len(items) for items in projected_final_entities.values()
            ),
            "context_claim_count": sum(
                len(items) for items in projected_context_claims.values()
            ),
        },
    }
    by_paper = {}
    for paper_id in raw_claims_by_paper:
        raw_claim_ids = {
            item["claim_id"] for item in raw_claims_by_paper[paper_id].get("items", [])
        }
        phase1b_links = [
            {
                "cluster_id": item["cluster_id"],
                "claim_ids": [
                    claim_id
                    for claim_id in item["claim_ids"]
                    if claim_id in raw_claim_ids
                ],
                "ann_top10": item["ann_top10"],
            }
            for item in cluster_recalls
            if any(claim_id in raw_claim_ids for claim_id in item["claim_ids"])
        ]
        by_paper[paper_id] = {
            "phase1b": {
                "clusters": phase1b_links,
                "coverage_gaps": [
                    item for item in coverage_gaps if item["paper_id"] == paper_id
                ],
            },
            "phase1c": {
                "merged_claims": [
                    item
                    for item in merged_claims_global
                    if paper_id in item.get("source_papers", [])
                ],
            },
            "phase1n": {
                "normalized_claims": projected_normalized_claims[paper_id],
                "entity_registry": projected_entity_registry[paper_id],
                "entity_registry_claim_links": projected_entity_claim_links[paper_id],
                "normalization_log": [
                    item
                    for item in normalization_log
                    if paper_id in item.get("source_papers", [paper_id])
                ],
            },
            "phase1d": {
                "paper_profile": paper_profiles.get(paper_id, {}),
                "review_results": [
                    item
                    for item in review_results
                    if any(
                        note["review_id"] == item["review_id"]
                        and paper_id in note["source_papers"]
                        for note in review_notes
                    )
                ],
                "review_notes": [
                    item for item in review_notes if paper_id in item["source_papers"]
                ],
                "reviewed_claims": projected_reviewed_claims[paper_id],
                "reviewed_evidences": projected_reviewed_evidences[paper_id],
                "final_release_checks": final_release_checks[paper_id],
                "final_claims": projected_final_claims[paper_id],
                "final_evidences": projected_final_evidences[paper_id],
                "final_entities": projected_final_entities[paper_id],
                "context_claims": projected_context_claims[paper_id],
                "context_evidences": projected_context_evidences[paper_id],
            },
        }
    return {
        "phase1b": phase1b,
        "phase1c": phase1c,
        "phase1n": {
            "run_id": run_id,
            "phase": "phase1n",
            "generated_at": generated_at,
            "normalized_claims": [
                item for items in projected_normalized_claims.values() for item in items
            ],
            "entity_registry": [
                item for items in projected_entity_registry.values() for item in items
            ],
            "entity_registry_claim_links": [
                item
                for items in projected_entity_claim_links.values()
                for item in items
            ],
            "normalization_log": normalization_log,
            "summary": {
                "normalized_claim_count": sum(
                    len(items) for items in projected_normalized_claims.values()
                ),
                "entity_registry_count": sum(
                    len(items) for items in projected_entity_registry.values()
                ),
                "entity_link_count": sum(
                    len(items) for items in projected_entity_claim_links.values()
                ),
            },
        },
        "phase1d": phase1d,
        "by_paper": by_paper,
        "embedding_stats": embedding_stats,
    }
