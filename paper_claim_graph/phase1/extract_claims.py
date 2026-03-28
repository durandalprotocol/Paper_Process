from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from logs import log_warning

from paper_claim_graph.providers.gemini_native import (
    call_chat_json as call_gemini_chat_json,
)
from paper_claim_graph.providers.llm_router import build_llm_tier_route
from paper_claim_graph.providers.openai_compatible import (
    ProviderCallError,
    call_chat_json as call_openai_chat_json,
)

from .dedupe import dedupe_claim_items


CLAIM_TYPES = {
    "efficacy",
    "comparison",
    "safety",
    "ranking",
    "limitation",
    "mechanism",
    "observation",
}
VALID_DIRECTIONS = {"positive", "negative", "neutral"}
VALID_STRENGTHS = {"strong", "moderate", "weak"}
VALID_SIG_FLAGS = {"significant", "not_significant", "no_stats"}
SECTION_CLAIM_LIMITS = {
    "ABSTRACT": 2,
    "RESULTS": 2,
    "CONCLUSION": 1,
    "DISCUSSION": 2,
    "INTRO": 1,
    "OTHER": 1,
}
SECTION_TIER_MAP = {
    "ABSTRACT": "L2",
    "RESULTS": "L2",
    "CONCLUSION": "L2",
    "INTRO": "L1",
    "DISCUSSION": "L1",
    "OTHER": "L1",
}
STAT_RE = re.compile(
    r"(P\s*[<=>]\s*\.?\d+(?:\.\d+)?)|(OR\s*[:=]\s*\d+(?:\.\d+)?)|(CI\s*[:=]\s*\d+(?:\.\d+)?\s*[-–]\s*\d+(?:\.\d+)?)|(I²\s*=\s*\d+(?:\.\d+)?%)|(SUCRA\s*(?:score\s*was)?\s*\d+(?:\.\d+)?%)|(n\s*=\s*\d+)|((?:\d+(?:\.\d+)?)%)",
    re.IGNORECASE,
)
REJECT_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"\bwe searched\b",
        r"\bwas performed\b",
        r"\bwere included\b",
        r"\bwas conducted\b",
        r"\bwere extracted\b",
        r"\bwas registered\b",
        r"\bethics approval\b",
        r"\binformed consent\b",
        r"\bno conflict\b",
        r"\bfunding\b",
        r"\bafter removing duplicates\b",
        r"\bfull text review\b",
        r"\beligible for inclusion\b",
        r"\bfunnel plot\b",
        r"\bforest plot\b",
        r"\bopen access\b",
        r"\bcreative commons\b",
        r"\bcorresponding author\b",
        r"\bhighlights\b",
        r"\bis defined as\b",
        r"\brefers to\b",
        r"\bis characterized by\b",
    ]
]
BACKGROUND_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"\brisk factor\b",
        r"\bhave been linked to\b",
        r"\bin prior studies\b",
        r"\bhas been suggested\b",
        r"\bcan enhance patient outcomes\b",
        r"\bserve as a catalyst\b",
        r"\bincreasing data indicate\b",
        r"\btend to develop\b",
        r"\bwidely beneficial\b",
        r"\bwell-established\b",
        r"\bcan result in\b",
        r"\bmore than routine care\b",
        r"\bevidence gap\b",
        r"\bno previous synthesis\b",
        r"\bclinical relevance\b",
        r"\bnovelty\b",
    ]
]
DRUG_PATTERNS = {
    "GLP-1 receptor agonists": re.compile(
        r"\bGLP-1(?: receptor agonists?| RAs?)?\b", re.IGNORECASE
    ),
    "tirzepatide": re.compile(r"\btirzepatide\b", re.IGNORECASE),
    "semaglutide": re.compile(r"\bsemaglutide\b", re.IGNORECASE),
    "liraglutide": re.compile(r"\bliraglutide\b", re.IGNORECASE),
    "retatrutide": re.compile(r"\bretatrutide\b", re.IGNORECASE),
    "mazdutide": re.compile(r"\bmazdutide\b", re.IGNORECASE),
    "dulaglutide": re.compile(r"\bdulaglutide\b", re.IGNORECASE),
    "placebo": re.compile(r"\bplacebo\b", re.IGNORECASE),
    "empagliflozin": re.compile(r"\bempagliflozin\b", re.IGNORECASE),
    "sitagliptin": re.compile(r"\bsitagliptin\b", re.IGNORECASE),
}


def _collect_priority_chunks(
    chunks: dict[str, Any], sections: dict[str, Any]
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    section_lookup = {item["section_id"]: item for item in sections["items"]}
    candidates: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for chunk in chunks["items"]:
        if chunk["source_type"] != "section":
            continue
        section = section_lookup.get(chunk.get("section_id") or "")
        if not section or section.get("priority", 0) <= 0:
            continue
        if len(re.sub(r"\s+", " ", chunk["text"]).strip()) < 40:
            continue
        candidates.append((chunk, section))
    return candidates


def _split_sentences(text: str) -> list[str]:
    sentences = [
        re.sub(r"\s+", " ", item).strip()
        for item in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text)
    ]
    return [sentence for sentence in sentences if sentence]


def _extract_stats(text: str) -> list[str]:
    stats = []
    for match in STAT_RE.finditer(text):
        value = re.sub(r"\s+", " ", match.group(0)).strip()
        if value and value not in stats:
            stats.append(value)
    return stats


def _extract_drugs(text: str) -> list[str]:
    found = [name for name, pattern in DRUG_PATTERNS.items() if pattern.search(text)]
    return sorted(found)


def _infer_claim_type(text: str) -> str:
    lower = text.lower()
    if "sucra" in lower or "rank" in lower:
        return "ranking"
    if any(token in lower for token in ["adverse", "safety", "harm"]):
        return "safety"
    if any(
        token in lower for token in ["heterogeneity", "not significant", "limitation"]
    ):
        return "limitation"
    if any(token in lower for token in ["versus", "compared with", "than "]):
        return "comparison"
    if any(token in lower for token in ["mechanism", "receptor", "pathway"]):
        return "mechanism"
    if any(
        token in lower
        for token in ["effective", "increase", "reduced", "higher", "weight loss"]
    ):
        return "efficacy"
    return "observation"


def _infer_direction(text: str) -> str:
    lower = text.lower()
    if any(
        token in lower
        for token in ["less effective", "lower", "decrease", "reduced compared"]
    ):
        return "negative"
    if any(
        token in lower
        for token in ["not significant", "heterogeneity", "uncertain", "no difference"]
    ):
        return "neutral"
    return "positive"


def _infer_sig_flag(stats: list[str]) -> str:
    if not stats:
        return "no_stats"
    joined = " ".join(stats)
    p_match = re.search(r"P\s*[<=>]\s*(\.?\d+(?:\.\d+)?)", joined, re.IGNORECASE)
    if p_match:
        raw = p_match.group(1)
        try:
            value = float(
                raw
                if raw.startswith("0")
                else f"0{raw}"
                if raw.startswith(".")
                else raw
            )
        except ValueError:
            value = None
        if value is not None:
            return "significant" if value < 0.05 else "not_significant"
    return (
        "significant"
        if any(token in joined for token in ["OR", "CI", "%", "n="])
        else "no_stats"
    )


def _infer_strength(sig_flag: str, stats: list[str], claim_type: str) -> str:
    joined = " ".join(stats)
    if sig_flag == "not_significant":
        return "weak"
    if re.search(r"P\s*[<]\s*\.?(?:0001|001|01)", joined, re.IGNORECASE):
        return "strong"
    if sig_flag == "significant" and claim_type in {
        "efficacy",
        "comparison",
        "ranking",
    }:
        return "moderate"
    return "weak" if sig_flag == "no_stats" else "moderate"


def _section_claim_limit(section: dict[str, Any]) -> int:
    return SECTION_CLAIM_LIMITS.get(section.get("section_type", "OTHER"), 1)


def _claim_salience(
    text: str, section: dict[str, Any], *, stats: list[str], drugs: list[str]
) -> int:
    lower = text.lower()
    score = 0
    if stats:
        score += 3
    if drugs:
        score += 2
    if any(
        token in lower
        for token in [
            "compared",
            "versus",
            "relative to",
            "significant",
            "significantly",
            "reduced",
            "reduction",
            "reduced",
            "increase",
            "improved",
            "lowered",
            "higher",
            "lower",
            "ranked",
            "sucra",
        ]
    ):
        score += 2
    if section.get("section_type") in {"ABSTRACT", "RESULTS", "CONCLUSION"}:
        score += 1
    if any(pattern.search(text) for pattern in BACKGROUND_PATTERNS):
        score -= 3
    return score


def _is_background_like(
    text: str, section: dict[str, Any], *, stats: list[str], drugs: list[str]
) -> bool:
    section_type = section.get("section_type", "OTHER")
    if section_type not in {"INTRO", "DISCUSSION", "OTHER"}:
        return False
    lower = text.lower()
    if any(pattern.search(text) for pattern in BACKGROUND_PATTERNS):
        return True
    if stats:
        return False
    comparator_tokens = ["compared", "versus", "than ", "relative to"]
    has_comparator = any(token in lower for token in comparator_tokens)
    if section_type == "INTRO":
        return _claim_salience(text, section, stats=stats, drugs=drugs) < 3 or (
            not has_comparator and len(drugs) < 1
        )
    return (
        _claim_salience(text, section, stats=stats, drugs=drugs) < 2
        and not has_comparator
    )


def _reject_reason(text: str, section: dict[str, Any], paper_title: str) -> str | None:
    normalized = re.sub(r"\s+", " ", text).strip()
    if len(normalized) < 20:
        return "too_short"
    lower = normalized.lower()
    if lower == section.get("heading_norm", ""):
        return "section_heading"
    if paper_title and lower == paper_title.lower():
        return "paper_title"
    if any(pattern.search(normalized) for pattern in REJECT_PATTERNS):
        return "negative_filter"
    stats = _extract_stats(normalized)
    drugs = _extract_drugs(normalized)
    if _is_background_like(normalized, section, stats=stats, drugs=drugs):
        return "background_low_salience"
    return None


def _build_claim_item(
    *,
    chunk: dict[str, Any],
    section: dict[str, Any],
    quote: str,
    claim_text: str,
    claim_type: str,
    direction: str,
    drugs: list[str],
    stats: list[str],
    strength: str,
    sig_flag: str,
    extraction_method: str,
    provider_tier: str,
    degraded: bool,
    score: float,
) -> dict[str, Any] | None:
    if claim_type not in CLAIM_TYPES or direction not in VALID_DIRECTIONS:
        return None
    if strength not in VALID_STRENGTHS or sig_flag not in VALID_SIG_FLAGS:
        return None
    source_text = chunk["text"]
    start = source_text.find(quote)
    if start < 0:
        start = source_text.find(claim_text)
        quote = claim_text if start >= 0 else quote
    if start < 0:
        return None
    end = start + len(quote)
    return {
        "claim_id": "",
        "chunk_id": chunk["chunk_id"],
        "section_id": chunk.get("section_id"),
        "claim_text": claim_text,
        "claim_type": claim_type,
        "direction": direction,
        "exact_quote": quote,
        "drugs": drugs,
        "stats": stats,
        "strength": strength,
        "sig_flag": sig_flag,
        "extraction_method": extraction_method,
        "provider_tier": provider_tier,
        "degraded": degraded,
        "char_start": start,
        "char_end": end,
        "score": round(score, 3),
        "section_type": section.get("section_type", "OTHER"),
    }


def _select_live_candidate_sentences(
    chunk: dict[str, Any], section: dict[str, Any]
) -> list[str]:
    section_type = section.get("section_type", "OTHER")
    min_score = 1 if section_type in {"ABSTRACT", "RESULTS", "CONCLUSION"} else 2
    ranked: list[tuple[int, int, str]] = []
    for index, sentence in enumerate(_split_sentences(chunk["text"])):
        reason = _reject_reason(sentence, section, section.get("paper_title", ""))
        if reason:
            continue
        stats = _extract_stats(sentence)
        drugs = _extract_drugs(sentence)
        score = _claim_salience(sentence, section, stats=stats, drugs=drugs)
        if score < min_score:
            continue
        ranked.append((index, score, sentence))
    if not ranked:
        return []
    selected_indexes = {
        item[0]
        for item in sorted(ranked, key=lambda item: (-item[1], -len(item[2])))[:8]
    }
    return [sentence for index, _, sentence in ranked if index in selected_indexes][:8]


def _heuristic_chunk_claims(
    chunk: dict[str, Any],
    section: dict[str, Any],
    provider_tier: str,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    sentences = _split_sentences(chunk["text"])
    items: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    ranked: list[tuple[int, str]] = []
    for sentence in sentences:
        reason = _reject_reason(sentence, section, section.get("paper_title", ""))
        if reason:
            rejected.append({"quote": sentence[:160], "reason": reason})
            continue
        score = 1
        stats = _extract_stats(sentence)
        drugs = _extract_drugs(sentence)
        score += _claim_salience(sentence, section, stats=stats, drugs=drugs)
        ranked.append((score, sentence))
    ranked.sort(key=lambda item: (-item[0], -len(item[1])))
    limit = _section_claim_limit(section)
    for score, sentence in ranked[:limit]:
        stats = _extract_stats(sentence)
        claim_type = _infer_claim_type(sentence)
        sig_flag = _infer_sig_flag(stats)
        item = _build_claim_item(
            chunk=chunk,
            section=section,
            quote=sentence,
            claim_text=sentence,
            claim_type=claim_type,
            direction=_infer_direction(sentence),
            drugs=_extract_drugs(sentence),
            stats=stats,
            strength=_infer_strength(sig_flag, stats, claim_type),
            sig_flag=sig_flag,
            extraction_method="degraded",
            provider_tier=provider_tier,
            degraded=True,
            score=min(0.95, 0.55 + (score * 0.08)),
        )
        if item:
            items.append(item)
    return items, rejected


def _normalize_live_chunk_claims(
    payload: Any,
    *,
    chunk: dict[str, Any],
    section: dict[str, Any],
    provider_tier: str,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("claims"), list):
        raise ProviderCallError("Live claim response did not contain a claims array.")
    items: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    ranked_items: list[tuple[int, float, dict[str, Any]]] = []
    for claim in payload["claims"]:
        if not isinstance(claim, dict):
            continue
        claim_text = re.sub(r"\s+", " ", str(claim.get("claim_text") or "")).strip()
        exact_quote = re.sub(
            r"\s+", " ", str(claim.get("exact_quote") or claim_text)
        ).strip()
        reason = _reject_reason(
            exact_quote or claim_text, section, section.get("paper_title", "")
        )
        if reason:
            rejected.append(
                {"quote": (exact_quote or claim_text)[:160], "reason": reason}
            )
            continue
        claim_type = (
            str(claim.get("claim_type") or _infer_claim_type(claim_text))
            .strip()
            .lower()
        )
        direction = (
            str(claim.get("direction") or _infer_direction(claim_text)).strip().lower()
        )
        drugs = [
            str(item).strip() for item in claim.get("drugs", []) if str(item).strip()
        ]
        if not drugs:
            drugs = _extract_drugs(claim_text)
        stats = [
            str(item).strip() for item in claim.get("stats", []) if str(item).strip()
        ]
        if not stats:
            stats = _extract_stats(exact_quote or claim_text)
        sig_flag = str(claim.get("sig_flag") or _infer_sig_flag(stats)).strip().lower()
        strength = (
            str(claim.get("strength") or _infer_strength(sig_flag, stats, claim_type))
            .strip()
            .lower()
        )
        score = claim.get("score", 0.8)
        try:
            normalized_score = max(0.0, min(1.0, float(score)))
        except (TypeError, ValueError):
            normalized_score = 0.8
        item = _build_claim_item(
            chunk=chunk,
            section=section,
            quote=exact_quote or claim_text,
            claim_text=claim_text or exact_quote,
            claim_type=claim_type
            if claim_type in CLAIM_TYPES
            else _infer_claim_type(claim_text),
            direction=direction
            if direction in VALID_DIRECTIONS
            else _infer_direction(claim_text),
            drugs=drugs,
            stats=stats,
            strength=strength
            if strength in VALID_STRENGTHS
            else _infer_strength(sig_flag, stats, claim_type),
            sig_flag=sig_flag
            if sig_flag in VALID_SIG_FLAGS
            else _infer_sig_flag(stats),
            extraction_method="live-llm",
            provider_tier=provider_tier,
            degraded=False,
            score=normalized_score,
        )
        if item:
            ranked_items.append(
                (
                    _claim_salience(
                        item["claim_text"],
                        section,
                        stats=item["stats"],
                        drugs=item["drugs"],
                    ),
                    float(item.get("score") or 0.0),
                    item,
                )
            )
    ranked_items.sort(
        key=lambda entry: (-entry[0], -entry[1], -len(entry[2]["claim_text"]))
    )
    limit = _section_claim_limit(section)
    items.extend(entry[2] for entry in ranked_items[:limit])
    return items, rejected


def _live_claim_prompt(chunk: dict[str, Any], section: dict[str, Any]) -> str:
    limit = _section_claim_limit(section)
    candidate_sentences = _select_live_candidate_sentences(chunk, section)
    candidate_block = "(none)"
    if candidate_sentences:
        candidate_block = "\n".join(f"- {sentence}" for sentence in candidate_sentences)
    return (
        "Extract scientific claims from the single chunk below. "
        'Return JSON only in the form {"claims": [{"claim_text": ..., "exact_quote": ..., "claim_type": ..., "direction": ..., "drugs": [...], "stats": [...], "strength": ..., "sig_flag": ..., "score": ...}]}. '
        "claim_type must be one of efficacy, comparison, safety, ranking, limitation, mechanism, observation. "
        "direction must be positive, negative, or neutral. strength must be strong, moderate, or weak. "
        "sig_flag must be significant, not_significant, or no_stats. "
        "Reject method descriptions, ethics, metadata, headings, title-like text, disease background, prevalence statements, or generic prior-knowledge claims. "
        "Only use the candidate sentences below; do not invent claims from omitted context. "
        'If the candidate list is empty or weak, return {"claims": []}. '
        "For INTRO / DISCUSSION / OTHER sections, prefer zero claims over weak narrative summaries. "
        "Prefer study findings, comparative outcomes, or statistically grounded conclusions that are close to acceptance authority. "
        f"Return at most {limit} claims for this section. "
        "Do not include markdown fences, commentary, analysis, or <think> tags before or after the JSON. "
        'If no claim is suitable, return {"claims": []}.\n\n'
        f"section_type={section.get('section_type', 'OTHER')}\n"
        f"heading={section.get('heading', '')}\n"
        f"max_claims={limit}\n"
        f"chunk_id={chunk['chunk_id']}\n"
        f"candidate_sentence_count={len(candidate_sentences)}\n"
        f"candidate_sentences=\n{candidate_block}"
    )


def _claim_system_prompt() -> str:
    return (
        "You are a scientific claim extraction assistant. "
        "Reason privately if needed, but return exactly one valid JSON object and nothing else."
    )


def _claim_max_tokens(route: dict[str, Any]) -> int:
    model_name = str(route.get("model") or "").lower()
    if route.get("sdk_family") == "openai-compatible" and "reasoner" in model_name:
        return 900
    return 700


def _claim_timeout(route: dict[str, Any]) -> int:
    model_name = str(route.get("model") or "").lower()
    if route.get("sdk_family") == "openai-compatible" and "reasoner" in model_name:
        return 75
    return 45


def _call_live_claim_json(
    route: dict[str, Any], provider_group: dict[str, Any], prompt: str
) -> tuple[Any, dict[str, Any]]:
    if route.get("sdk_family") == "gemini-native":
        return call_gemini_chat_json(
            provider_group,
            system_prompt=_claim_system_prompt(),
            user_content=prompt,
            json_mode=True,
            temperature=0.0,
            max_tokens=_claim_max_tokens(route),
            timeout=_claim_timeout(route),
        )
    return call_openai_chat_json(
        provider_group,
        system_prompt=_claim_system_prompt(),
        user_content=prompt,
        expected_json_keys=("claims",),
        json_mode=True,
        temperature=0.0,
        max_tokens=_claim_max_tokens(route),
        timeout=_claim_timeout(route),
    )


def _extract_chunk_claims(
    *,
    chunk: dict[str, Any],
    section: dict[str, Any],
    paper_id: str,
    route: dict[str, Any],
    config_groups: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    provider_tier = SECTION_TIER_MAP.get(section.get("section_type", "OTHER"), "L1")
    attempts: list[tuple[str, dict[str, Any], bool]] = []
    primary_group = (config_groups or {}).get(provider_tier, {})
    if primary_group.get("live_ready"):
        attempts.append((provider_tier, primary_group, False))
    if provider_tier == "L1":
        upgraded_group = (config_groups or {}).get("L2", {})
        if upgraded_group.get("live_ready"):
            attempts.append(("L2", upgraded_group, True))

    result = {
        "chunk_index": None,
        "chunk_id": chunk["chunk_id"],
        "items": [],
        "rejected": [],
        "attempted_live_calls": 0,
        "successful_live_calls": 0,
        "failed_live_calls": 0,
        "api_attempt_count": 0,
        "api_success_count": 0,
        "api_failed_count": 0,
        "provider_tiers_used": [],
        "quality_flags": [],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        "live_success": False,
        "skipped": False,
    }

    chunk_items: list[dict[str, Any]] = []
    for attempt_tier, provider_group, downgraded in attempts:
        live_route = build_llm_tier_route(attempt_tier, provider_group)
        for retry_index in range(2):
            result["api_attempt_count"] += 1
            result["provider_tiers_used"].append(attempt_tier)
            try:
                payload, meta = _call_live_claim_json(
                    live_route, provider_group, _live_claim_prompt(chunk, section)
                )
                chunk_items, rejected = _normalize_live_chunk_claims(
                    payload,
                    chunk=chunk,
                    section=section,
                    provider_tier=attempt_tier,
                )
                result["rejected"].extend(rejected)
                result["api_success_count"] += 1
                usage = meta.get("usage", {}) if isinstance(meta, dict) else {}
                for key in ["prompt_tokens", "completion_tokens", "total_tokens"]:
                    result["usage"][key] += int(usage.get(key, 0) or 0)
                result["live_success"] = True
                if chunk_items:
                    if downgraded:
                        result["quality_flags"].append("chunk_upgraded_to_l2")
                    break
                if retry_index == 0:
                    continue
                break
            except Exception as exc:  # pragma: no cover - network dependent
                result["api_failed_count"] += 1
                log_warning(
                    "phase1:live_claims_failed",
                    paper_id=paper_id,
                    chunk_id=chunk["chunk_id"],
                    provider_tier=attempt_tier,
                    degraded=True,
                    error_code="live_claims_failed",
                    detail=str(exc)[:160],
                )
                if retry_index == 0:
                    continue
            break
        if chunk_items:
            break

    if attempts:
        result["attempted_live_calls"] = 1
        result["successful_live_calls"] = 1 if result["live_success"] else 0
        result["failed_live_calls"] = 0 if result["live_success"] else 1

    if not chunk_items:
        heuristic_items, rejected = _heuristic_chunk_claims(
            chunk, section, provider_tier
        )
        result["rejected"].extend(rejected)
        if heuristic_items:
            chunk_items = heuristic_items
        else:
            result["skipped"] = True

    result["items"] = chunk_items
    return result


def extract_claims(
    chunks: dict[str, Any],
    sections: dict[str, Any],
    paper_id: str,
    run_id: str,
    generated_at: str,
    route: dict[str, Any],
    config_groups: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if sections["items"]:
        title = sections["items"][0].get("heading", "")
        for section in sections["items"]:
            section["paper_title"] = title
    priority_chunks = _collect_priority_chunks(chunks, sections)
    route_result = {
        **route,
        "attempted_live_calls": 0,
        "successful_live_calls": 0,
        "failed_live_calls": 0,
        "api_attempt_count": 0,
        "api_success_count": 0,
        "api_failed_count": 0,
        "skipped_chunk_ids": [],
        "provider_tiers_used": [],
        "quality_flags": [],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }
    raw_items: list[dict[str, Any]] = []
    rejected_claims: list[dict[str, str]] = []
    live_success = False

    chunk_results: list[tuple[int, dict[str, Any]]] = []
    if priority_chunks:
        with ThreadPoolExecutor(max_workers=min(3, len(priority_chunks))) as executor:
            future_map = {
                executor.submit(
                    _extract_chunk_claims,
                    chunk=chunk,
                    section=section,
                    paper_id=paper_id,
                    route=route,
                    config_groups=config_groups,
                ): index
                for index, (chunk, section) in enumerate(priority_chunks)
            }
            for future in as_completed(future_map):
                chunk_results.append((future_map[future], future.result()))

    for _, chunk_result in sorted(chunk_results, key=lambda item: item[0]):
        route_result["attempted_live_calls"] += chunk_result["attempted_live_calls"]
        route_result["successful_live_calls"] += chunk_result["successful_live_calls"]
        route_result["failed_live_calls"] += chunk_result["failed_live_calls"]
        route_result["api_attempt_count"] += chunk_result["api_attempt_count"]
        route_result["api_success_count"] += chunk_result["api_success_count"]
        route_result["api_failed_count"] += chunk_result["api_failed_count"]
        route_result["provider_tiers_used"].extend(chunk_result["provider_tiers_used"])
        route_result["quality_flags"].extend(chunk_result["quality_flags"])
        for key in ["prompt_tokens", "completion_tokens", "total_tokens"]:
            route_result["usage"][key] += chunk_result["usage"][key]
        rejected_claims.extend(chunk_result["rejected"])
        if chunk_result["live_success"]:
            live_success = True
        if chunk_result["skipped"]:
            route_result["skipped_chunk_ids"].append(chunk_result["chunk_id"])
        raw_items.extend(chunk_result["items"])

    unique_rejections: dict[tuple[str, str], dict[str, str]] = {}
    for item in rejected_claims:
        key = (
            re.sub(r"\s+", " ", str(item.get("quote") or "")).strip().lower(),
            str(item.get("reason") or "").strip().lower(),
        )
        if key not in unique_rejections:
            unique_rejections[key] = {
                "quote": str(item.get("quote") or "")[:160],
                "reason": str(item.get("reason") or ""),
            }
    rejected_claims = list(unique_rejections.values())

    ordered_items = dedupe_claim_items(raw_items)
    for index, item in enumerate(ordered_items, start=1):
        item["claim_id"] = f"{paper_id}:claim:{index:03d}"
    route_result["provider_tiers_used"] = sorted(
        set(route_result["provider_tiers_used"])
    )
    route_result["mode"] = "live-llm" if live_success else "heuristic-fallback"
    route_result["degraded"] = (
        bool(route_result["skipped_chunk_ids"]) or not live_success
    )
    if live_success:
        route_result["reason"] = (
            "Per-chunk claim extraction completed with live coverage and heuristic repair where needed."
        )
    else:
        route_result["reason"] = (
            "No live LLM route succeeded; degraded heuristic claim extraction applied."
        )
    if len(ordered_items) < 8:
        route_result["quality_flags"].append("insufficient_claims")
    if (
        priority_chunks
        and len(route_result["skipped_chunk_ids"]) / len(priority_chunks) > 0.2
    ):
        route_result["quality_flags"].append("chunk_skipped")

    return {
        "run_id": run_id,
        "paper_id": paper_id,
        "phase": "phase1",
        "generated_at": generated_at,
        "route": route_result,
        "items": ordered_items,
        "summary": {
            "claim_count": len(ordered_items),
            "degraded": route_result["degraded"],
            "priority_chunk_count": len(priority_chunks),
            "skipped_chunk_count": len(route_result["skipped_chunk_ids"]),
            "rejected_claim_count": len(rejected_claims),
        },
        "rejected_claims": rejected_claims,
    }
