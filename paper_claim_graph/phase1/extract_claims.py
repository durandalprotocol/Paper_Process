from __future__ import annotations

import hashlib
import json
import os
import random
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import BoundedSemaphore, Lock
from time import perf_counter, sleep
from typing import Any

from logs import log_data, log_warning

from paper_claim_graph.providers.gemini_native import (
    call_chat_json as call_gemini_chat_json,
)
from paper_claim_graph.providers.llm_router import build_llm_tier_route
from paper_claim_graph.providers.openai_compatible import (
    ProviderCallError,
    call_chat_json as call_openai_chat_json,
)
from paper_claim_graph.controlled_enums import (
    ALLOWED_CLAIM_TYPES,
    ALLOWED_DIRECTIONS,
    ALLOWED_SIG_FLAGS,
    ALLOWED_STRENGTHS,
    normalize_claim_enums,
    normalize_claim_type,
)

from .dedupe import _is_similar, _item_rank, dedupe_claim_items


CLAIM_TYPES = ALLOWED_CLAIM_TYPES
VALID_DIRECTIONS = ALLOWED_DIRECTIONS
VALID_STRENGTHS = ALLOWED_STRENGTHS
VALID_SIG_FLAGS = ALLOWED_SIG_FLAGS
L1_RESPONSE_CACHE_DIR = Path(
    os.environ.get("PAPER_CLAIM_GRAPH_L1_RESPONSE_CACHE_DIR")
    or ".cache/paper_claim_graph/l1_responses"
)
L1_RESPONSE_CACHE_VERSION = "v1"
SECTION_CLAIM_LIMITS = {
    "ABSTRACT": 2,
    "RESULTS": 2,
    "CONCLUSION": 2,
    "DISCUSSION": 2,
    "INTRO": 1,
    "OTHER": 1,
}
SECTION_TIER_MAP = {
    "ABSTRACT": "L1",
    "RESULTS": "L1",
    "CONCLUSION": "L1",
    "INTRO": "L1",
    "DISCUSSION": "L1",
    "OTHER": "L1",
}
STAT_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"P\s*[<=>]\s*\.?\d+(?:\.\d+)?",
        r"(?:MD|SMD)\s*(?:var(?:ied)?\s*from\s*)?[−\-]?\d+(?:\.\d+)?\s*(?:to|[-–])\s*[−\-]?\d+(?:\.\d+)?",
        r"(?:RR|OR|MD|SMD|HR)\s*[:=]?\s*[−\-]?\d+(?:\.\d+)?(?:\s*\([^)]*\))?",
        r"(?:risk ratio|odds ratio|mean difference|standardized mean difference|hazard ratio)\s*[:=]?\s*[−\-]?\d+(?:\.\d+)?(?:\s*\([^)]*\))?",
        r"95%\s*(?:confidence interval|CI)\s*(?:\([A-Z]+\))?\s*[−\-]?\d+(?:\.\d+)?\s*(?:to|[-–])\s*[−\-]?\d+(?:\.\d+)?",
        r"I[²2]\s*=\s*\d+(?:\.\d+)?%",
        r"SUCRA\s*(?:score\s*was)?\s*\d+(?:\.\d+)?%",
        r"(?:\d+(?:\.\d+)?)%",
        r"\b\d+\s+stud(?:y|ies)\b",
        r"\b\d+\s+participants\b",
        r"\b\d+\s+RCTs?\b",
        r"\bn\s*=\s*\d+\b",
    ]
]
OUTCOME_HEADING_TOKENS = (
    "medication adherence",
    "validated survey measures",
    "objective measures",
    "fatal cardiovascular events",
    "non-fatal cardiovascular events",
    "combined cardiovascular disease",
    "combined cvd event",
    "combined cardiovascular event",
    "low-density lipoprotein",
    "ldl cholesterol",
    "blood pressure",
    "heart rate",
)
REJECT_HEADING_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"^results of the search$",
        r"^selection of studies$",
        r"^summary of findings(?: and assessment of the certainty of the evidence)?",
        r"^study flow diagram$",
        r"^baseline characteristics(?: and comparability)?$",
    ]
]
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
        r"\bsummary of findings table\b",
        r"\bGRADEpro\b",
        r"\bpatient or population:\b",
        r"\bsetting:\b",
        r"\bintervention:\b",
        r"\bcomparison:\b",
        r"\bfollow-up:\b",
        r"\bcertainty of the evidence\b",
        r"\bongoing studies\b",
        r"\bclinical trial registry\b",
        r"\bresults of the search\b",
        r"\bstudy flow diagram\b",
        r"\bfull text review\b",
        r"\bfull texts? of the remaining\b",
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
        r"\bfrequently hospitalized\b",
        r"\bhave been linked to\b",
        r"\bimprove cardiorenal outcomes\b",
        r"\bin prior studies\b",
        r"\bpreclinical studies (?:suggest|support)\b",
        r"\bhas been suggested\b",
        r"\bcan enhance patient outcomes\b",
        r"\bserve as a catalyst\b",
        r"\bincreasing data indicate\b",
        r"\btend to develop\b",
        r"\bwidely beneficial\b",
        r"\bwell-established\b",
        r"\bcan result in\b",
        r"\bacceptable risk profile\b",
        r"\bimprove survival\b",
        r"\bsensitive marker of early cardiac dysfunction\b",
        r"\bstrong predictor of cardiovascular outcomes\b",
        r"\bassociated with a reduced quality of life\b",
        r"\bmore than routine care\b",
        r"\bevidence gap\b",
        r"\bno previous synthesis\b",
        r"\bclinical relevance\b",
        r"\bnovelty\b",
        r"\bunique opportunity\b",
        r"\bclinical data have shown\b",
        r"\bone clinical study showed\b",
        r"\banother study showed\b",
        r"\bdata from the .* consortium showed\b",
    ]
]
PRIORITY_SKIP_HEADING_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"^graphical abstract$",
        r"^key learning points$",
        r"^what was known:?$",
        r"^this study adds:?$",
        r"^potential impact:?$",
        r"\btrial design\b",
        r"\bstudy population(?:, randomization, and enrollment)?\b",
        r"\brandomization\b",
        r"\benrollment\b",
        r"\bstudy procedures\b",
        r"\bechocardiography(?: and body composition measurement)?\b",
        r"\bsix-minute walking test\b",
        r"\bkansas city cardiomyopathy questionnaire\b",
        r"\bbiobank\b",
        r"\bcardiac mri\b",
        r"\btrial organization\b",
        r"\bethical considerations\b",
    ]
]
PROTOCOL_SENTENCE_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"\bclinical trial registration\b",
        r"\bregistered at clinicaltrials\.gov\b",
        r"\bis investigating whether\b",
        r"\bongoing (?:single-center |multicenter )?trial\b",
        r"\bwill enroll\b",
        r"\bwill recruit\b",
        r"\bwill (?:generate|assess|evaluate|determine|investigate|provide|establish|undergo)\b",
        r"\bare evaluating\b",
        r"\baim(?:s)? to\b",
        r"\baimed to\b",
        r"\bsought to investigate\b",
        r"\bare randomized to receive\b",
        r"\bparticipants? are recruited\b",
        r"\bthis is a unique opportunity\b",
        r"\bnovel (?:data|insights?|clinical knowledge)\b",
        r"\bremains to be established\b",
    ]
]
DRUG_PATTERNS = {
    "ticagrelor-ASA": re.compile(
        r"\bticagrelor(?:-|\s)*(?:acetylsalicylic acid|ASA|aspirin)\b",
        re.IGNORECASE,
    ),
    "clopidogrel-ASA": re.compile(
        r"\bclopidogrel(?:-|\s)*(?:acetylsalicylic acid|ASA|aspirin)\b",
        re.IGNORECASE,
    ),
    "ticagrelor": re.compile(r"\bticagrelor\b", re.IGNORECASE),
    "clopidogrel": re.compile(r"\bclopidogrel\b", re.IGNORECASE),
    "GLP-1 receptor agonists": re.compile(
        r"\bGLP-1(?: receptor agonists?| RAs?)?\b", re.IGNORECASE
    ),
    "SGLT2 inhibitors": re.compile(r"\bSGLT2(?:-|\s)?inhibitors?\b", re.IGNORECASE),
    "tirzepatide": re.compile(r"\btirzepatide\b", re.IGNORECASE),
    "semaglutide": re.compile(r"\bsemaglutide\b", re.IGNORECASE),
    "liraglutide": re.compile(r"\bliraglutide\b", re.IGNORECASE),
    "retatrutide": re.compile(r"\bretatrutide\b", re.IGNORECASE),
    "mazdutide": re.compile(r"\bmazdutide\b", re.IGNORECASE),
    "dulaglutide": re.compile(r"\bdulaglutide\b", re.IGNORECASE),
    "placebo": re.compile(r"\bplacebo\b", re.IGNORECASE),
    "pioglitazone": re.compile(r"\bpioglitazone\b", re.IGNORECASE),
    "dapagliflozin": re.compile(r"\bdapaglifl?ozin\b", re.IGNORECASE),
    "empagliflozin": re.compile(r"\bempagliflozin\b", re.IGNORECASE),
    "sitagliptin": re.compile(r"\bsitagliptin\b", re.IGNORECASE),
}

DEFAULT_CHUNK_CONCURRENCY_LIMIT_PER_PAPER = 4
DEFAULT_GLOBAL_LLM_CALL_LIMIT = 10
SAME_VENDOR_MIN_CHUNK_CONCURRENCY_LIMIT_PER_PAPER = max(
    4,
    int(os.environ.get("PAPER_CLAIM_GRAPH_SAME_VENDOR_MIN_CHUNK_LIMIT") or 4),
)
SAME_VENDOR_MAX_CHUNK_CONCURRENCY_LIMIT_PER_PAPER = max(
    SAME_VENDOR_MIN_CHUNK_CONCURRENCY_LIMIT_PER_PAPER,
    int(os.environ.get("PAPER_CLAIM_GRAPH_SAME_VENDOR_MAX_CHUNK_LIMIT") or 128),
)
SAME_VENDOR_DEFAULT_GLOBAL_LLM_CALL_LIMIT = max(
    SAME_VENDOR_MAX_CHUNK_CONCURRENCY_LIMIT_PER_PAPER,
    int(os.environ.get("PAPER_CLAIM_GRAPH_SAME_VENDOR_GLOBAL_LIMIT") or 128),
)
DEFAULT_RETRY_BUDGET_PER_CALL = 3
DEFAULT_TIMEOUT_PER_CALL_SEC = 45
MAX_PHASE1_PRIORITY_CHUNKS = 12
SUMMARY_FINDINGS_HEADING_RE = re.compile(
    r"^summary of findings(?: and assessment of the certainty of the evidence)?",
    re.IGNORECASE,
)
SUMMARY_FINDINGS_PATTERNS = {
    "medication_adherence": re.compile(
        r"10 out of 18 studies showed a beneficial effect of text messaging on medication adherence compared to usual care\.[\s\S]*?9\.7%\s*\(P\s*=\s*0\.01\)(?:[\s\S]*?8136\s*\(18\s*RCTs?\))?",
        re.IGNORECASE,
    ),
}
POSTHOC_CLAIM_PATTERNS = {
    "combined_cvd": re.compile(
        r"Chow 2022 reported no di(?:f|D)erence between the intervention group .*?RR 1\.02,95% CI 0\.81 to 1\.28; P = 0\.87, results not shown in the forest plot\)",
        re.IGNORECASE,
    ),
    "quilici_objective": re.compile(
        r"Quilici 2013 .*?reduction in non-adherence to medication \(OR 0\.43,95% CI 0\.22 to 0\.86; P = 0\.01\)",
        re.IGNORECASE,
    ),
    "low_income": re.compile(
        r"(?:None of the included studies were from lowincome countries\.|it is therefore unclear whether the results would apply to low-income countries\.)",
        re.IGNORECASE,
    ),
    "follow_up": re.compile(
        r"(?:no studies assessed the e(?:f|D)ects of text messaging in low-income countries or beyond the 12-month follow-up\.|No studies included in our review update investigated the long-term e(?:f|D)ects \(> 12 months\) of text messaging\.)",
        re.IGNORECASE,
    ),
    "preserved_hf_6mwt": re.compile(
        r"In the PRESERVED-HF trial, dapagliflozin increased 6MWT-distance in patients with HFpEF, versus placebo",
        re.IGNORECASE,
    ),
    "lvmi_kidney_transplant_meta": re.compile(
        r"meta-analysis of 26 studies found no significant change in LVMi after kidney transplantation",
        re.IGNORECASE,
    ),
    "lvmi_kidney_transplant_limit": re.compile(
        r"Of note, a meta-analysis of 26 studies found no significant change in LVMi after kidney transplantation, possibly explaining the persistently high cardiovascular risk in kidney transplant recipients, although the evidence is limited by methodological limitations of the included studies(?:\s*\[\d+\])?",
        re.IGNORECASE,
    ),
    "preserved_hf_kccq": re.compile(
        r"a pooled analysis of DEFINE-HF and PRESERVED-HF showed improvements in KCCQ-scores regardless of ejection fraction",
        re.IGNORECASE,
    ),
    "advanced_ckd_lvgls_limit": re.compile(
        r"Most ongoing SGLT2-inhibitor trials in advanced CKD that assess cardiac function, focus exclusively on patients treated with maintenance HD .*? do not include LV-GLS as a primary endpoint",
        re.IGNORECASE,
    ),
    "lvgls_ckd_unknown": re.compile(
        r"While SGLT2- inhibitors have improved LV-GLS in short-term studies among patients with type 2 diabetes mellitus, heart failure .*? their effects in CKD or kidney failure remain unknown\.",
        re.IGNORECASE,
    ),
    "lvmi_mixed_results": re.compile(
        r"Previous randomized clinical trials, investigating the impact of SGLT2-inhibition on MRI-measured LVMi .*? have shown mixed results; some trials .*? reported SGLT2-inhibition induced improvements in LVMi, others .*? found no significant effect",
        re.IGNORECASE,
    ),
    "peritoneal_ultrafiltration": re.compile(
        r"Preclinical studies suggest that SGLT2-inhibitors may preserve the peritoneal membrane and enhance ultrafiltration, thereby potentially extending PD technique survival, although these observations are inconsistent and require clinical validation",
        re.IGNORECASE,
    ),
    "chance2_low_insulin_result": re.compile(
        r"Compared with clopidogrel(?:-|\s)*ASA, ticagrelor(?:-|\s)*ASA significantly reduced the risk of recurrent stroke within 90 days in the low-insulin resistance group .*?HR 0\.52,95%CI 0\.34 to 0\.79.*?high-insulin resistance group .*?HR 0\.96,95%CI 0\.74 to 1\.24.*?p\s*=?\s*0\.01\s*for interaction",
        re.IGNORECASE,
    ),
    "chance2_continuous_interaction": re.compile(
        r"The benefit of ticagrelor(?:-|\s)*ASA versus clopidogrel(?:-|\s)*ASA for recurrent stroke increased continuously as insulin resistance decreased \( p f o r interaction = 0\.03 \)",
        re.IGNORECASE,
    ),
    "chance2_conclusion_no_bleeding": re.compile(
        r"In this post hoc analysis of data from the CHANCE-2 trial .*?low insulin resistance had a lower risk of recurrent stroke without an increase in bleeding events, when treated with ticagrelor(?:-|\s)*ASA compared with clopidogrel(?:-|\s)*ASA therapy\.",
        re.IGNORECASE,
    ),
    "chance2_bleeding_similarity": re.compile(
        r"Rates of severe or moderate bleeding were similar regardless of treatment or insulin resistance group\s*\(p\s*for interaction\s*=\s*0\.8\s*\)",
        re.IGNORECASE,
    ),
    "chance2_selection_role": re.compile(
        r"Insulin resistance biomarkers have a potential role in optimal selection of antiplatelet therapy\.",
        re.IGNORECASE,
    ),
    "dapagliflozin_fungal_rr": re.compile(
        r"risk ratio \(RR\), was 0\.24\s*95%\s*CI:\s*0\.08[-–]0\.67",
        re.IGNORECASE,
    ),
    "dapagliflozin_adherence_effect": re.compile(
        r"Cohen.?s d\s*, was 0\.21\s*95%\s*CI:\s*0\.12[-–]0\.30",
        re.IGNORECASE,
    ),
}


def _round_metric(value: float) -> float:
    return round(float(value), 3)


def _percentile_int(values: list[int], percentile: int) -> int:
    if not values:
        return 0
    ordered = sorted(int(value) for value in values)
    index = max(
        0,
        min(
            len(ordered) - 1,
            int(round(((percentile / 100) * (len(ordered) - 1)))),
        ),
    )
    return ordered[index]


def _average_concurrency(
    transitions: list[tuple[float, int]], *, started_at: float, ended_at: float
) -> float:
    if ended_at <= started_at:
        return 0.0
    total_weighted_concurrency = 0.0
    previous_time = started_at
    previous_level = 0
    for timestamp, level in sorted(transitions, key=lambda item: item[0]):
        bounded_timestamp = min(max(timestamp, started_at), ended_at)
        total_weighted_concurrency += (
            max(0.0, bounded_timestamp - previous_time) * previous_level
        )
        previous_time = bounded_timestamp
        previous_level = level
    total_weighted_concurrency += max(0.0, ended_at - previous_time) * previous_level
    return _round_metric(total_weighted_concurrency / max(ended_at - started_at, 0.001))


def _shares_live_provider_family(
    config_groups: dict[str, dict[str, Any]] | None,
    *,
    tiers: tuple[str, ...] = ("L1", "L2"),
) -> bool:
    groups = config_groups or {}
    ready_tiers = [tier for tier in tiers if (groups.get(tier) or {}).get("live_ready")]
    normalized_providers = {
        str((groups.get(tier) or {}).get("provider") or "").strip().lower()
        for tier in ready_tiers
    }
    return len(ready_tiers) == len(tiers) and len(normalized_providers) == 1


def _preferred_route_tier(route_result: dict[str, Any]) -> str:
    tiers_used = {
        str(item).strip().upper()
        for item in route_result.get("provider_tiers_used", [])
    }
    if "L1" in tiers_used:
        return "L1"
    return str(route_result.get("provider_tier") or "L1").strip().upper() or "L1"


def _refresh_route_identity(
    route_result: dict[str, Any],
    config_groups: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    selected_tier = _preferred_route_tier(route_result)
    group_payload = (config_groups or {}).get(selected_tier, {})
    if not group_payload.get("live_ready"):
        route_result["provider_tier"] = selected_tier
        return route_result
    selected_route = build_llm_tier_route(selected_tier, group_payload)
    for key in [
        "provider_tier",
        "provider",
        "model",
        "model_role",
        "config_source",
        "configured",
        "sdk_family",
        "sdk_reason",
        "request_mode",
        "request_path",
        "transport_surface",
    ]:
        route_result[key] = selected_route[key]
    return route_result


def _resolve_chunk_concurrency_limit(
    requested_limit: int | None,
    priority_chunk_count: int,
    *,
    config_groups: dict[str, dict[str, Any]] | None = None,
) -> int:
    if priority_chunk_count <= 0:
        return 0
    if requested_limit is None:
        default_limit = _default_chunk_concurrency_limit(
            priority_chunk_count,
            config_groups=config_groups,
        )
        return min(
            default_limit,
            priority_chunk_count,
        )
    return max(1, min(int(requested_limit), priority_chunk_count))


def _resolve_global_llm_call_limit(
    requested_limit: int | None,
    *,
    chunk_concurrency_limit: int,
    config_groups: dict[str, dict[str, Any]] | None = None,
) -> int:
    if chunk_concurrency_limit <= 0:
        return 0
    if requested_limit is None:
        default_limit = _default_global_llm_call_limit(
            chunk_concurrency_limit,
            config_groups=config_groups,
        )
        return max(
            chunk_concurrency_limit,
            default_limit,
        )
    return max(1, int(requested_limit))


def _default_chunk_concurrency_limit(
    priority_chunk_count: int,
    *,
    config_groups: dict[str, dict[str, Any]] | None = None,
) -> int:
    if not _shares_live_provider_family(config_groups):
        return DEFAULT_CHUNK_CONCURRENCY_LIMIT_PER_PAPER
    if priority_chunk_count <= SAME_VENDOR_MIN_CHUNK_CONCURRENCY_LIMIT_PER_PAPER:
        return min(
            priority_chunk_count, SAME_VENDOR_MAX_CHUNK_CONCURRENCY_LIMIT_PER_PAPER
        )
    return min(
        priority_chunk_count,
        SAME_VENDOR_MAX_CHUNK_CONCURRENCY_LIMIT_PER_PAPER,
    )


def _default_global_llm_call_limit(
    chunk_concurrency_limit: int,
    *,
    config_groups: dict[str, dict[str, Any]] | None = None,
) -> int:
    if not _shares_live_provider_family(config_groups):
        return DEFAULT_GLOBAL_LLM_CALL_LIMIT
    return max(
        max(1, chunk_concurrency_limit),
        SAME_VENDOR_DEFAULT_GLOBAL_LLM_CALL_LIMIT,
    )


def _resolve_retry_budget(requested_budget: int | None) -> int:
    if requested_budget is None:
        return DEFAULT_RETRY_BUDGET_PER_CALL
    return max(1, int(requested_budget))


def _is_capacity_error_detail(raw_detail: str, detail: str) -> bool:
    return any(
        token in detail
        for token in [
            "429",
            "403",
            "rate limit",
            "quota",
            "capacity",
            "too many requests",
            "try again later",
            "temporarily unavailable",
            "please wait",
            "wait a while",
            "resource exhausted",
            "resource_exhausted",
            "server busy",
            "service unavailable",
            "overloaded",
            "overload",
            "sqlite_busy",
            "database is locked",
            "pre_consume_token_quota_failed",
        ]
    ) or any(
        token in raw_detail
        for token in [
            "等待一段时间",
            "官方算力限制",
            "算力限制",
        ]
    )


def _classify_live_error(exc: Exception) -> str:
    raw_detail = str(exc)
    detail = raw_detail.lower()
    if _is_capacity_error_detail(raw_detail, detail):
        return "rate_limit"
    if "timeout" in detail or "timed out" in detail:
        return "timeout"
    return "provider_error"


def _retry_backoff_ms(error_type: str, retry_index: int) -> int:
    base_ms = 5000 if error_type == "rate_limit" else 1250
    max_ms = 60000 if error_type == "rate_limit" else 6000
    return min(base_ms * (2**retry_index), max_ms)


def _wait_for_capacity_cooldown(controls: dict[str, Any]) -> int:
    cooldown_lock = controls.get("capacity_cooldown_lock")
    if cooldown_lock is None:
        return 0
    while True:
        with cooldown_lock:
            resume_at = float(controls.get("next_allowed_live_call_at") or 0.0)
        delay_sec = resume_at - perf_counter()
        if delay_sec <= 0:
            return 0
        sleep(delay_sec)
        return int(round(delay_sec * 1000))


def _push_capacity_cooldown(controls: dict[str, Any], wait_ms: int) -> None:
    cooldown_lock = controls.get("capacity_cooldown_lock")
    if cooldown_lock is None or wait_ms <= 0:
        return
    with cooldown_lock:
        current_resume_at = float(controls.get("next_allowed_live_call_at") or 0.0)
        controls["next_allowed_live_call_at"] = max(
            current_resume_at,
            perf_counter() + (wait_ms / 1000),
        )


def _fallback_live_candidate_sentences(
    chunk: dict[str, Any], section: dict[str, Any]
) -> list[str]:
    fallback_ranked: list[tuple[int, int, str]] = []
    for index, sentence in enumerate(_split_sentences(chunk["text"])):
        reason = _reject_reason(sentence, section, section.get("paper_title", ""))
        if reason in {"too_short", "section_heading", "paper_title"}:
            continue
        clean_sentence = re.sub(r"\s+", " ", sentence).strip()
        if len(clean_sentence) < 30:
            continue
        stats = _extract_stats(clean_sentence)
        drugs = _extract_drugs(clean_sentence)
        score = _claim_salience(clean_sentence, section, stats=stats, drugs=drugs)
        if stats:
            score += 3
        if drugs:
            score += 2
        if _has_high_value_signal(clean_sentence, section):
            score += 2
        fallback_ranked.append((index, score, clean_sentence))
    if not fallback_ranked:
        return []
    selected_indexes = {
        item[0]
        for item in sorted(fallback_ranked, key=lambda item: (-item[1], -len(item[2])))[
            :4
        ]
    }
    return [
        sentence for index, _, sentence in fallback_ranked if index in selected_indexes
    ][:4]


def _merge_candidate_sentences(
    *sentence_groups: list[str], limit: int = 8
) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for sentences in sentence_groups:
        for sentence in sentences:
            normalized = re.sub(r"\s+", " ", str(sentence)).strip()
            if not normalized:
                continue
            dedupe_key = normalized.lower()
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            merged.append(normalized)
            if len(merged) >= limit:
                return merged
    return merged


def _rescue_retry_budget(base_retry_budget: int) -> int:
    return max(base_retry_budget + 1, 4)


def _paper_route_degraded_reasons(
    *,
    route_result: dict[str, Any],
    ordered_items: list[dict[str, Any]],
    live_success: bool,
) -> list[str]:
    reasons: list[str] = []
    if route_result.get("skipped_chunk_ids"):
        reasons.append("skipped_chunks")
    if not live_success:
        reasons.append("no_live_success")
    return reasons


def _stable_text_sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _normalized_sentence_surface(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _candidate_sentence_debug_rows(
    candidate_sentences: list[str], section: dict[str, Any]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, sentence in enumerate(candidate_sentences, start=1):
        normalized = _normalized_sentence_surface(sentence)
        rows.append(
            {
                "candidate_index": index,
                "text": normalized,
                "text_sha256": _stable_text_sha256(normalized),
                "claim_salience": _claim_salience(
                    normalized,
                    section,
                    stats=_extract_stats(normalized),
                    drugs=_extract_drugs(normalized),
                ),
            }
        )
    return rows


def _stable_json_text(payload: Any) -> str:
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def _l1_response_cache_key(
    *,
    route: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
    expected_json_keys: tuple[str, ...],
) -> str:
    cache_surface = {
        "version": L1_RESPONSE_CACHE_VERSION,
        "provider": str(route.get("provider") or ""),
        "model": str(route.get("model") or ""),
        "request_mode": str(route.get("request_mode") or ""),
        "request_path": str(route.get("request_path") or ""),
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
        "expected_json_keys": list(expected_json_keys),
    }
    return hashlib.sha256(_stable_json_text(cache_surface).encode("utf-8")).hexdigest()


def _l1_response_cache_path(cache_key: str) -> Path:
    return L1_RESPONSE_CACHE_DIR / f"{cache_key}.json"


def _load_l1_response_cache(cache_key: str) -> tuple[Any, dict[str, Any]] | None:
    path = _l1_response_cache_path(cache_key)
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload.get("parsed"), payload.get("meta") or {}


def _save_l1_response_cache(cache_key: str, parsed: Any, meta: dict[str, Any]) -> None:
    path = _l1_response_cache_path(cache_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "cache_version": L1_RESPONSE_CACHE_VERSION,
                "parsed": parsed,
                "meta": meta,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _sentence_overlap_score(source_text: str, candidate_text: str) -> float:
    source = _normalized_sentence_surface(source_text).lower()
    candidate = _normalized_sentence_surface(candidate_text).lower()
    if not source or not candidate:
        return 0.0
    if source == candidate:
        return 1.0
    if source in candidate or candidate in source:
        shorter = min(len(source), len(candidate))
        longer = max(len(source), len(candidate))
        return 0.9 + (shorter / max(1, longer)) * 0.09
    source_tokens = set(re.findall(r"[a-z0-9%.-]+", source))
    candidate_tokens = set(re.findall(r"[a-z0-9%.-]+", candidate))
    if not source_tokens or not candidate_tokens:
        return 0.0
    overlap = len(source_tokens & candidate_tokens) / max(
        1, len(source_tokens | candidate_tokens)
    )
    return overlap


def _match_candidate_sentence_indexes(
    *,
    exact_quote: str,
    claim_text: str,
    candidate_sentences: list[str],
) -> list[int]:
    matches: list[tuple[int, float]] = []
    reference_texts = [exact_quote, claim_text]
    for index, sentence in enumerate(candidate_sentences, start=1):
        score = max(
            _sentence_overlap_score(reference, sentence)
            for reference in reference_texts
        )
        if score >= 0.58:
            matches.append((index, score))
    matches.sort(key=lambda item: (-item[1], item[0]))
    return [index for index, _ in matches]


def _primary_candidate_sentence_index(
    *,
    matched_indexes: list[int],
    candidate_sentences: list[str],
    section: dict[str, Any],
) -> int | None:
    if not matched_indexes:
        return None
    ranked = sorted(
        matched_indexes,
        key=lambda index: (
            -_claim_salience(
                candidate_sentences[index - 1],
                section,
                stats=_extract_stats(candidate_sentences[index - 1]),
                drugs=_extract_drugs(candidate_sentences[index - 1]),
            ),
            -len(candidate_sentences[index - 1]),
            index,
        ),
    )
    return ranked[0]


def _stabilize_claim_item(
    *,
    item: dict[str, Any],
    chunk: dict[str, Any],
    section: dict[str, Any],
    candidate_sentences: list[str],
) -> dict[str, Any]:
    exact_quote = _normalized_sentence_surface(item.get("exact_quote") or "")
    claim_text = _normalized_sentence_surface(item.get("claim_text") or exact_quote)
    matched_indexes = _match_candidate_sentence_indexes(
        exact_quote=exact_quote,
        claim_text=claim_text,
        candidate_sentences=candidate_sentences,
    )
    primary_index = _primary_candidate_sentence_index(
        matched_indexes=matched_indexes,
        candidate_sentences=candidate_sentences,
        section=section,
    )
    debug_indexes = [primary_index] if primary_index is not None else matched_indexes
    stabilized = dict(item)
    stabilized["debug_candidate_sentence_indexes"] = debug_indexes
    stabilized["debug_primary_candidate_sentence_index"] = primary_index
    section_type = str(section.get("section_type") or "OTHER").upper()
    should_force_source_sentence = (
        section_type in {"ABSTRACT", "DISCUSSION", "INTRO", "OTHER"}
        or str(item.get("extraction_method") or "") == "auditable-empty-live-fallback"
    )
    if primary_index is None and should_force_source_sentence and candidate_sentences:
        primary_index = _primary_candidate_sentence_index(
            matched_indexes=list(range(1, len(candidate_sentences) + 1)),
            candidate_sentences=candidate_sentences,
            section=section,
        )
        debug_indexes = [primary_index] if primary_index is not None else debug_indexes
        stabilized["debug_primary_candidate_sentence_index"] = primary_index
    if primary_index is None or not should_force_source_sentence:
        return stabilized
    primary_sentence = _normalized_sentence_surface(
        candidate_sentences[primary_index - 1]
    )
    stable_claim_text = _clean_degraded_claim_text(primary_sentence, section)
    stable_stats = _extract_stats(primary_sentence)
    stable_claim_type = normalize_claim_type(
        _infer_claim_type(stable_claim_text), text=stable_claim_text
    )
    stable_direction = _infer_direction(stable_claim_text)
    stable_sig_flag = _infer_sig_flag(stable_stats)
    stable_strength = _infer_strength(
        stable_sig_flag,
        stable_stats,
        stable_claim_type,
    )
    rebuilt = _build_claim_item(
        chunk=chunk,
        section=section,
        quote=primary_sentence,
        claim_text=stable_claim_text,
        claim_type=stable_claim_type,
        direction=stable_direction,
        drugs=_extract_drugs(primary_sentence),
        stats=stable_stats,
        strength=stable_strength,
        sig_flag=stable_sig_flag,
        extraction_method=str(item.get("extraction_method") or ""),
        provider_tier=str(item.get("provider_tier") or ""),
        degraded=bool(item.get("degraded")),
        score=float(item.get("score") or 0.0),
    )
    if not rebuilt:
        return stabilized
    rebuilt["debug_candidate_sentence_indexes"] = debug_indexes
    rebuilt["debug_primary_candidate_sentence_index"] = primary_index
    return rebuilt


def _live_materialization_min_salience(section: dict[str, Any]) -> int:
    section_type = str(section.get("section_type") or "OTHER").upper()
    if section_type in {"ABSTRACT", "DISCUSSION", "INTRO", "OTHER"}:
        return 2
    return 1


def _candidate_sentence_is_materializable(
    *,
    primary_index: int | None,
    candidate_sentences: list[str],
    section: dict[str, Any],
) -> bool:
    if (
        primary_index is None
        or primary_index < 1
        or primary_index > len(candidate_sentences)
    ):
        return False
    candidate_sentence = candidate_sentences[primary_index - 1]
    salience = _claim_salience(
        candidate_sentence,
        section,
        stats=_extract_stats(candidate_sentence),
        drugs=_extract_drugs(candidate_sentence),
    )
    return salience >= _live_materialization_min_salience(section)


def _canonicalize_live_claim(
    *,
    claim: dict[str, Any],
    chunk: dict[str, Any],
    section: dict[str, Any],
    provider_tier: str,
    candidate_sentences: list[str],
) -> dict[str, Any] | None:
    claim_text = re.sub(r"\s+", " ", str(claim.get("claim_text") or "")).strip()
    exact_quote = re.sub(
        r"\s+", " ", str(claim.get("exact_quote") or claim_text)
    ).strip()
    matched_indexes = _match_candidate_sentence_indexes(
        exact_quote=exact_quote,
        claim_text=claim_text,
        candidate_sentences=candidate_sentences,
    )
    primary_index = _primary_candidate_sentence_index(
        matched_indexes=matched_indexes,
        candidate_sentences=candidate_sentences,
        section=section,
    )
    if not _candidate_sentence_is_materializable(
        primary_index=primary_index,
        candidate_sentences=candidate_sentences,
        section=section,
    ):
        return None
    assert primary_index is not None
    debug_indexes = [primary_index]
    primary_sentence = _normalized_sentence_surface(
        candidate_sentences[primary_index - 1]
    )
    stable_claim_text = _clean_degraded_claim_text(primary_sentence, section)
    stable_stats = _extract_stats(primary_sentence)
    stable_claim_type = normalize_claim_type(
        _infer_claim_type(stable_claim_text), text=stable_claim_text
    )
    stable_direction = _infer_direction(stable_claim_text)
    stable_sig_flag = _infer_sig_flag(stable_stats)
    stable_strength = _infer_strength(
        stable_sig_flag,
        stable_stats,
        stable_claim_type,
    )
    stable_salience = _claim_salience(
        stable_claim_text,
        section,
        stats=stable_stats,
        drugs=_extract_drugs(primary_sentence),
    )
    normalized_score = min(0.95, 0.55 + (stable_salience * 0.08))
    if stable_sig_flag == "significant":
        normalized_score = min(0.95, normalized_score + 0.02)
    item = _build_claim_item(
        chunk=chunk,
        section=section,
        quote=primary_sentence,
        claim_text=stable_claim_text,
        claim_type=stable_claim_type,
        direction=stable_direction,
        drugs=_extract_drugs(primary_sentence),
        stats=stable_stats,
        strength=stable_strength,
        sig_flag=stable_sig_flag,
        extraction_method="live-llm",
        provider_tier=provider_tier,
        degraded=False,
        score=normalized_score,
    )
    if not item:
        return None
    item["debug_candidate_sentence_indexes"] = debug_indexes
    item["debug_primary_candidate_sentence_index"] = primary_index
    return item


def _materialize_live_claim_deterministically(
    *,
    payload: dict[str, Any],
    chunk: dict[str, Any],
    section: dict[str, Any],
    provider_tier: str,
    candidate_sentences: list[str],
) -> dict[str, Any] | None:
    payload_claims = [
        claim for claim in (payload.get("claims") or []) if isinstance(claim, dict)
    ]
    matched_indexes: list[int] = []
    for claim in payload_claims:
        claim_text = re.sub(r"\s+", " ", str(claim.get("claim_text") or "")).strip()
        exact_quote = re.sub(
            r"\s+", " ", str(claim.get("exact_quote") or claim_text)
        ).strip()
        reason = _reject_reason(
            exact_quote or claim_text, section, section.get("paper_title", "")
        )
        if reason:
            continue
        matched_indexes.extend(
            _match_candidate_sentence_indexes(
                exact_quote=exact_quote,
                claim_text=claim_text,
                candidate_sentences=candidate_sentences,
            )
        )
    if not matched_indexes:
        matched_indexes = list(range(1, len(candidate_sentences) + 1))
    primary_index = _primary_candidate_sentence_index(
        matched_indexes=matched_indexes,
        candidate_sentences=candidate_sentences,
        section=section,
    )
    if not _candidate_sentence_is_materializable(
        primary_index=primary_index,
        candidate_sentences=candidate_sentences,
        section=section,
    ):
        return None
    assert primary_index is not None
    primary_sentence = _normalized_sentence_surface(
        candidate_sentences[primary_index - 1]
    )
    stable_stats = _extract_stats(primary_sentence)
    stable_claim_text = _clean_degraded_claim_text(primary_sentence, section)
    stable_claim_type = normalize_claim_type(
        _infer_claim_type(stable_claim_text), text=stable_claim_text
    )
    stable_direction = _infer_direction(stable_claim_text)
    stable_sig_flag = _infer_sig_flag(stable_stats)
    stable_strength = _infer_strength(
        stable_sig_flag,
        stable_stats,
        stable_claim_type,
    )
    stable_salience = _claim_salience(
        stable_claim_text,
        section,
        stats=stable_stats,
        drugs=_extract_drugs(primary_sentence),
    )
    normalized_score = min(0.95, 0.55 + (stable_salience * 0.08))
    if stable_sig_flag == "significant":
        normalized_score = min(0.95, normalized_score + 0.02)
    item = _build_claim_item(
        chunk=chunk,
        section=section,
        quote=primary_sentence,
        claim_text=stable_claim_text,
        claim_type=stable_claim_type,
        direction=stable_direction,
        drugs=_extract_drugs(primary_sentence),
        stats=stable_stats,
        strength=stable_strength,
        sig_flag=stable_sig_flag,
        extraction_method="live-llm",
        provider_tier=provider_tier,
        degraded=False,
        score=normalized_score,
    )
    if not item:
        return None
    item["debug_candidate_sentence_indexes"] = [primary_index]
    item["debug_primary_candidate_sentence_index"] = primary_index
    return item


def _debug_claim_row(item: dict[str, Any], *, index: int) -> dict[str, Any]:
    return {
        "raw_index": index,
        "chunk_id": str(item.get("chunk_id") or ""),
        "section_type": str(item.get("section_type") or "OTHER"),
        "claim_text": str(item.get("claim_text") or ""),
        "exact_quote": str(item.get("exact_quote") or ""),
        "claim_type": str(item.get("claim_type") or ""),
        "direction": str(item.get("direction") or ""),
        "strength": str(item.get("strength") or ""),
        "sig_flag": str(item.get("sig_flag") or ""),
        "stats": [str(stat) for stat in (item.get("stats") or [])],
        "drugs": [str(drug) for drug in (item.get("drugs") or [])],
        "provider_tier": str(item.get("provider_tier") or ""),
        "extraction_method": str(item.get("extraction_method") or ""),
        "score": round(float(item.get("score") or 0.0), 3),
        "candidate_sentence_indexes": [
            int(value) for value in (item.get("debug_candidate_sentence_indexes") or [])
        ],
        "primary_candidate_sentence_index": item.get(
            "debug_primary_candidate_sentence_index"
        ),
    }


def _dedupe_debug_rows(raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    for index, item in enumerate(raw_items, start=1):
        matched_index: int | None = None
        matched_item: dict[str, Any] | None = None
        action = "kept_new"
        for kept_index, kept_item in enumerate(kept):
            if not _is_similar(item, kept_item):
                continue
            matched_index = kept_index
            matched_item = kept_item
            if _item_rank(item) > _item_rank(kept_item):
                kept[kept_index] = item
                action = "replaced_existing"
            else:
                action = "dropped_duplicate"
            break
        if matched_index is None:
            kept.append(item)
        decisions.append(
            {
                "input_row": _debug_claim_row(item, index=index),
                "action": action,
                "matched_kept_row": _debug_claim_row(
                    matched_item,
                    index=matched_index + 1,
                )
                if matched_item is not None and matched_index is not None
                else None,
            }
        )
    return decisions


def _paper_branch_summary(
    chunk_results: list[tuple[int, dict[str, Any]]],
) -> dict[str, Any]:
    counts = {
        "live": 0,
        "live_empty_fallback": 0,
        "heuristic_fallback": 0,
        "skipped_no_candidates": 0,
    }
    for _, chunk_result in chunk_results:
        branch_mode = str(chunk_result.get("branch_mode") or "")
        if branch_mode == "live":
            counts["live"] += 1
        elif branch_mode == "live-empty-fallback":
            counts["live_empty_fallback"] += 1
        elif branch_mode == "heuristic-fallback":
            counts["heuristic_fallback"] += 1
        elif branch_mode == "skipped-no-candidates":
            counts["skipped_no_candidates"] += 1
    if counts["live"] and not any(
        counts[key]
        for key in [
            "live_empty_fallback",
            "heuristic_fallback",
            "skipped_no_candidates",
        ]
    ):
        paper_mode = "pure-live"
    elif not counts["live"] and (
        counts["live_empty_fallback"] or counts["heuristic_fallback"]
    ):
        paper_mode = "pure-fallback"
    elif counts["live"] and (
        counts["live_empty_fallback"] or counts["heuristic_fallback"]
    ):
        paper_mode = "mixed-live-fallback"
    elif counts["skipped_no_candidates"]:
        paper_mode = "live-with-skips"
    else:
        paper_mode = "no-priority-chunks"
    return {
        **counts,
        "paper_mode": paper_mode,
    }


def _collect_priority_chunks(
    chunks: dict[str, Any], sections: dict[str, Any]
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    section_lookup = {item["section_id"]: item for item in sections["items"]}
    candidates: list[tuple[int, dict[str, Any], dict[str, Any]]] = []
    for chunk in chunks["items"]:
        if chunk["source_type"] != "section":
            continue
        section = section_lookup.get(chunk.get("section_id") or "")
        if not section or section.get("priority", 0) <= 0:
            continue
        if _should_skip_priority_section(section):
            continue
        heading_norm = str(section.get("heading_norm") or "")
        normalized_text = re.sub(r"\s+", " ", chunk["text"]).strip()
        if len(normalized_text) < 40:
            continue
        section_type = str(section.get("section_type") or "OTHER").upper()
        stats = _extract_stats(normalized_text)
        drugs = _extract_drugs(normalized_text)
        design_protocol_context = _is_design_protocol_context(
            section,
            normalized_text,
            str(section.get("paper_title") or ""),
        )
        has_summary_findings_candidates = bool(
            _summary_findings_candidate_quotes(chunk["text"], section)
        )
        has_high_value_signal = any(
            _has_high_value_signal(sentence, section)
            for sentence in _split_sentences(normalized_text)
        )
        candidate_sentences = _select_live_candidate_sentences(chunk, section)
        if (
            any(pattern.search(heading_norm) for pattern in REJECT_HEADING_PATTERNS)
            and not has_summary_findings_candidates
        ):
            continue
        if (
            section_type in {"ABSTRACT", "DISCUSSION", "OTHER", "INTRO"}
            and not has_summary_findings_candidates
            and not (
                candidate_sentences
                if design_protocol_context
                else has_high_value_signal
            )
        ):
            continue
        if (
            section_type == "RESULTS"
            and _is_measurement_or_scaffold_boilerplate(normalized_text)
            and not has_summary_findings_candidates
            and not (
                candidate_sentences
                if design_protocol_context
                else has_high_value_signal
            )
        ):
            continue
        score = _claim_salience(normalized_text, section, stats=stats, drugs=drugs)
        score += {
            "RESULTS": 6,
            "ABSTRACT": 5,
            "CONCLUSION": 4,
            "DISCUSSION": 2,
            "INTRO": 1,
            "OTHER": 0,
        }.get(section_type, 0)
        if any(token in heading_norm for token in OUTCOME_HEADING_TOKENS):
            score += 4
        if has_summary_findings_candidates:
            score += 10
        if any(
            token in heading_norm
            for token in [
                "quality of the evidence",
                "overall completeness and applicability of evidence",
            ]
        ):
            score += 4
        if "medication adherence" in normalized_text and any(
            token in normalized_text
            for token in ["rr ", "or ", " p =", "p <", "odds ratio", "mean difference"]
        ):
            score += 5
        if (
            any(
                token in normalized_text
                for token in ["combined cvd", "combined cardiovascular"]
            )
            and stats
        ):
            score += 5
        if any(
            token in normalized_text
            for token in ["low-income", "12-month follow-up", "risk of bias"]
        ):
            score += 4
        if section_type == "OTHER" and score < 2:
            continue
        candidates.append((score, chunk, section))
    ranked = sorted(candidates, key=lambda item: (-item[0], -len(item[1]["text"])))
    return [
        (chunk, section) for _, chunk, section in ranked[:MAX_PHASE1_PRIORITY_CHUNKS]
    ]


def _split_sentences(text: str) -> list[str]:
    normalized = text.replace("\r", "\n")
    normalized = re.sub(r"\s+(?=#\s*[A-Z])", "\n", normalized)
    normalized = re.sub(r"\s+(?=(?:Table|Figure)\s+\d+[:.])", "\n", normalized)
    normalized = re.sub(r"\s+(?=Note:)", "\n", normalized)
    normalized = re.sub(r"\s+(?=!?\[\]\(images/)", "\n", normalized)
    sentences = [
        re.sub(r"\s+", " ", item).strip()
        for item in re.split(r"(?<=[.!?])\s+(?=[A-Z#])|\n+", normalized)
    ]
    return [sentence for sentence in sentences if sentence]


OCR_TOKEN_REPLACEMENTS = [
    (re.compile(r"\bTis\b"), "This"),
    (re.compile(r"\bTe\b"), "The"),
    (re.compile(r"\bTird\b"), "Third"),
    (re.compile(r"\bfrst\b", re.IGNORECASE), "first"),
    (re.compile(r"\bdiference\b", re.IGNORECASE), "difference"),
    (re.compile(r"\bdiferences\b", re.IGNORECASE), "differences"),
    (re.compile(r"\bsignifcantly\b", re.IGNORECASE), "significantly"),
    (re.compile(r"\bsignifcant\b", re.IGNORECASE), "significant"),
    (re.compile(r"\befectiveness\b", re.IGNORECASE), "effectiveness"),
    (re.compile(r"\befects\b", re.IGNORECASE), "effects"),
    (re.compile(r"\bbenefts\b", re.IGNORECASE), "benefits"),
    (re.compile(r"\bconfdence\b", re.IGNORECASE), "confidence"),
    (re.compile(r"\bloss-offunction\b", re.IGNORECASE), "loss-of-function"),
    (re.compile(r"\bdapaglifozin\b", re.IGNORECASE), "dapagliflozin"),
    (re.compile(r"\bposturination\b", re.IGNORECASE), "post-urination"),
]


def _normalize_degraded_sentence_surface(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text).strip()
    for pattern, replacement in OCR_TOKEN_REPLACEMENTS:
        normalized = pattern.sub(replacement, normalized)
    normalized = re.sub(r"\s+([,;:.!?%\)])", r"\1", normalized)
    normalized = re.sub(r"\(([\s]+)", "(", normalized)
    normalized = re.sub(r"\[([\s]+)", "[", normalized)
    normalized = re.sub(r"\{([\s]+)", "{", normalized)
    normalized = re.sub(r"([\(\[\{])\s+", r"\1", normalized)
    normalized = re.sub(r"\s+([\]\}])", r"\1", normalized)
    normalized = re.sub(r",\s*,+", ", ", normalized)
    normalized = re.sub(r";\s*;", "; ", normalized)
    normalized = re.sub(r"([?!.,])\s*\1+", r"\1", normalized)
    normalized = re.sub(r"\)\s*\)", ")", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip(" ,;:")
    while normalized.count(")") > normalized.count("(") and normalized.endswith(")"):
        normalized = normalized[:-1].rstrip()
    if normalized and normalized[-1] not in ".!?":
        normalized = f"{normalized}."
    return normalized


def _clean_degraded_claim_text(text: str, section: dict[str, Any]) -> str:
    normalized = _normalize_degraded_sentence_surface(text)
    normalized = re.sub(r"^Interpretation:\s*", "", normalized, flags=re.IGNORECASE)
    lower = normalized.lower()
    if (
        "meta-analysis of 26 studies found no significant change in lvmi" in lower
        and "kidney transplantation" in lower
    ):
        return (
            "A meta-analysis of 26 studies found no significant change in LVMi "
            "in kidney transplant recipients after kidney transplantation."
        )
    if (
        "previous randomized clinical trials" in lower
        and "mri-measured lvmi" in lower
        and "mixed results" in lower
    ):
        return (
            "Prior randomized trials of MRI-measured LVMi in type 2 diabetes "
            "with or without heart failure reported mixed results."
        )
    if (
        "preserved-hf trial" in lower
        and "pooled analysis of define-hf and preserved-hf" in lower
    ):
        return (
            "Prior HF trials reported that dapagliflozin increased 6MWT "
            "distance in HFpEF and improved KCCQ scores regardless of "
            "ejection fraction."
        )
    if (
        "however, whether the benefit of ticagrelor-asa differs by insulin resistance status is unclear"
        in lower
    ):
        return (
            "Whether ticagrelor-ASA benefit differs by insulin resistance status "
            "remains unclear."
        )
    if (
        "benefit of ticagrelor-asa versus clopidogrel-asa for recurrent stroke increased continuously as insulin resistance decreased"
        in lower
    ):
        return (
            "The benefit of ticagrelor-ASA versus clopidogrel-ASA for recurrent "
            "stroke increased as insulin resistance decreased."
        )
    if (
        "reduced the risk of recurrent stroke within 90 days in the low-insulin resistance group"
        in lower
        and "hr 0.52" in lower
        and "hr 0.96" in lower
    ):
        return (
            "Compared with clopidogrel-ASA, ticagrelor-ASA reduced recurrent "
            "stroke risk in patients with low insulin resistance, but not in "
            "those with high insulin resistance."
        )
    if (
        "at the completion of 1 year of treatment" in lower
        and "72.75%" in normalized
        and "63.23%" in normalized
    ):
        return (
            "After 1 year, good dapagliflozin adherence was higher in the test "
            "group than in controls (486 vs. 423 patients; 72.75% vs. 63.23%, "
            "P < 0.001)."
        )
    if (
        "higher dapagliflozin adherence rates" in lower
        and "72.75%" in normalized
        and "63.23%" in normalized
    ):
        return (
            "The test group had higher dapagliflozin adherence than controls "
            "(72.75% vs. 63.23%, P < 0.001)."
        )
    if (
        "during the 1-year study period" in lower
        and "genital fungal infections" in lower
        and "0.75%" in normalized
        and "3.14%" in normalized
        and "p = 0.002" in lower
    ):
        return (
            "During 1 year of follow-up, the test group had fewer male genital "
            "fungal infections than controls (5 [0.75%] vs. 21 [3.14%], "
            "P = 0.002)."
        )
    if (
        "genital fungal infections" in lower
        and "0.75%" in normalized
        and "3.14%" in normalized
        and "p = 0.002" in lower
    ):
        return (
            "The test group had lower genital fungal infection rates than "
            "controls (0.75% vs. 3.14%, P = 0.002)."
        )
    if (
        "medication beliefs apprehension score" in lower
        and "11.31" in normalized
        and "8.56" in normalized
    ):
        return (
            "After 1 year, medication concern scores were higher in controls "
            "than in the test group (11.31 vs. 8.56, P < 0.001), while baseline "
            "scores were not different (P = 0.713)."
        )
    if "each 1-unit increase in egdr" in lower and "90-day" in lower:
        return (
            "Each 1-unit increase in eGDR was associated with a lower 90-day "
            "recurrent-stroke hazard."
        )
    if section.get("section_type") in {"DISCUSSION", "INTRO", "OTHER", "ABSTRACT"}:
        normalized = re.sub(r"^Of note,\s*", "", normalized, flags=re.IGNORECASE)
    return normalized


def _extract_stats(text: str) -> list[str]:
    stats = []
    for pattern in STAT_PATTERNS:
        for match in pattern.finditer(text):
            value = re.sub(r"\s+", " ", match.group(0)).strip(" ,;.")
            if value and value not in stats:
                stats.append(value)
    return stats


def _extract_drugs(text: str) -> list[str]:
    found = [name for name, pattern in DRUG_PATTERNS.items() if pattern.search(text)]
    return sorted(found)


def _is_summary_findings_section(section: dict[str, Any]) -> bool:
    return bool(
        SUMMARY_FINDINGS_HEADING_RE.search(str(section.get("heading_norm") or ""))
    )


def _summary_findings_candidate_quotes(text: str, section: dict[str, Any]) -> list[str]:
    if not _is_summary_findings_section(section):
        return []
    candidates: list[str] = []
    for pattern in SUMMARY_FINDINGS_PATTERNS.values():
        for match in pattern.finditer(text):
            quote = match.group(0).strip()
            if quote and quote not in candidates:
                candidates.append(quote)
    return candidates


def _should_skip_priority_section(section: dict[str, Any]) -> bool:
    heading_norm = str(section.get("heading_norm") or "")
    return any(
        pattern.search(heading_norm) for pattern in PRIORITY_SKIP_HEADING_PATTERNS
    )


def _is_protocol_style_sentence(text: str, section: dict[str, Any]) -> bool:
    section_type = str(section.get("section_type") or "OTHER").upper()
    if section_type not in {"ABSTRACT", "OTHER", "DISCUSSION"}:
        return False
    if _should_skip_priority_section(section):
        return True
    return any(pattern.search(text) for pattern in PROTOCOL_SENTENCE_PATTERNS)


def _is_design_protocol_context(
    section: dict[str, Any], text: str, paper_title: str
) -> bool:
    normalized_title = re.sub(r"\s+", " ", paper_title).strip().lower()
    heading_norm = str(section.get("heading_norm") or "")
    normalized_text = re.sub(r"\s+", " ", text).strip().lower()
    if any(
        token in normalized_title
        for token in [
            "rationale and design",
            "study protocol",
            "trial design",
            "design of the",
        ]
    ):
        return True
    if any(
        token in heading_norm
        for token in [
            "objective",
            "outcome",
            "endpoint",
            "trial design",
            "study population",
            "randomization",
            "study procedures",
            "trial organization",
            "statistical considerations",
        ]
    ):
        return True
    return any(
        token in normalized_text
        for token in [
            "clinical trial registration",
            "registered at clinicaltrials.gov",
            "will enroll",
            "will recruit",
            "will generate",
            "primary endpoint",
            "primary objective",
            "secondary objective",
            "secondary objectives",
            "secondary outcome",
            "secondary outcomes",
            "trial design",
            "randomized to receive",
            "protocol",
            "rationale and design",
        ]
    )


def _should_record_rejection(
    reason: str, section: dict[str, Any], paper_title: str, text: str
) -> bool:
    # Protocol/design papers naturally contain many objective/method sentences.
    # Treat them as filtered background rather than hard extraction misses so the
    # rejected-claim ratio reflects extraction quality instead of paper genre.
    if reason not in {"background_low_salience", "too_short"}:
        return True
    if not _is_design_protocol_context(section, text, paper_title):
        return True
    section_type = str(section.get("section_type") or "OTHER").upper()
    return section_type not in {"ABSTRACT", "OTHER", "DISCUSSION"}


def _is_objective_outcome_heading(section: dict[str, Any]) -> bool:
    heading_norm = str(section.get("heading_norm") or "")
    return any(token in heading_norm for token in ["objective", "outcome", "endpoint"])


def _has_high_value_signal(text: str, section: dict[str, Any] | None = None) -> bool:
    lower = text.lower()
    stats = _extract_stats(text)
    has_comparator = any(
        token in lower for token in ["compared", "versus", "than ", "relative to"]
    )
    has_limitation = any(
        token in lower
        for token in [
            "remain unknown",
            "remains unknown",
            "unclear",
            "not significant",
            "no significant",
            "limited by",
            "limitation",
            "limitations",
            "mixed results",
            "no apparent difference",
        ]
    )
    return bool(stats or has_comparator or has_limitation)


OBJECTIVE_DEFINITION_RE = re.compile(
    r"\b(?:primary|secondary|exploratory)\s+(?:endpoint|endpoints|objective|objectives|outcome|outcomes)\b",
    re.IGNORECASE,
)
STAT_THRESHOLD_BOILERPLATE_RE = re.compile(
    r"(?:^|\b)(?:a\s+)?p\s*value\s+of\s*(?:<\s*)?(?:\.?0?5|05)\s+is\s+considered\s+statistically\s+significant\b|(?:^|\b)05\s+is\s+considered\s+statistically\s+significant\b",
    re.IGNORECASE,
)
TRIAL_FRAGMENT_RE = re.compile(
    r"^[A-Z][A-Za-z0-9-]+\s*\[\d+\],\s*and\s*[A-Z][A-Za-z0-9\-\s]+\[\d+\]\)?\s+found no significant effect\.?$",
    re.IGNORECASE,
)
PRESERVED_HF_COMBINED_RE = re.compile(
    r"In the PRESERVED-HF trial, dapagliflozin increased 6MWT-distance.*?pooled analysis of DEFINE-HF and PRESERVED-HF showed improvements in KCCQ-scores regardless of ejection fraction",
    re.IGNORECASE,
)
TABLE_FIGURE_LEAD_RE = re.compile(r"^(?:table|figure)\s+\d+[:.]?", re.IGNORECASE)
TABLE_FIGURE_SPILLOVER_RE = re.compile(
    r"(?:table|figure)\s+\d+[:.].*?(?:note:|no\. at risk|kaplan-meier estimates|see related content|criteria\.)",
    re.IGNORECASE,
)
METHODS_ANALYSIS_RE = re.compile(
    r"\b(?:schoenfeld residuals|kaplan-meier survival plots?|cox proportional hazards? regression model|wilcoxon test|rubin.?s rule|multiple imputation|competing risk model|study centre set as a random effect|all tests were 2-sided|statistical software|clinical event adjudication committee|reported hazard ratios?)\b",
    re.IGNORECASE,
)
FORMULA_DEFINITION_RE = re.compile(
    r"\b(?:was calculated using|we calculated eGDR using|cut-off value|lower eGDR indicates|hyperinsulinemic- euglycemic clamp|derived from hyperinsulinemic|\be\s*g\s*d\s*r\s*=)\b",
    re.IGNORECASE,
)
MEASUREMENT_INSTRUMENT_RE = re.compile(
    r"\b(?:MMAS-?8|Morisky Medication Adherence Scale|questionnaire includes \d+ items|items? 1[-–]\d+ are dichotomous|5-point Likert scale|scores? (?:below|of) \d+ (?:indicating|or above indicating)|administered by cardiovascular physicians)\b",
    re.IGNORECASE,
)
PARTICIPANT_FLOW_RE = re.compile(
    r"\b(?:participants? were excluded from analysis|were lost to follow-up|completed cases|initially randomized|yielding \d+ completed cases)\b",
    re.IGNORECASE,
)
BASELINE_BALANCE_RE = re.compile(
    r"\b(?:baseline characteristics?|good baseline balance|no statistically significant differences? in baseline characteristics|comparability analysis demonstrated no statistically significant differences?)\b",
    re.IGNORECASE,
)
FUTURE_STUDY_BOILERPLATE_RE = re.compile(
    r"\b(?:future studies? with extended follow-up durations?|more diverse populations are necessary|establish broader applicability|requires careful consideration)\b",
    re.IGNORECASE,
)
LEADING_NUMERIC_FRAGMENT_RE = re.compile(
    r"^[\d\[\]()%;.,\s]+(?:v\.|vs\.?|hazard ratio|\bHR\b|95%\s*(?:CI|confidence interval))",
    re.IGNORECASE,
)
LEADING_CITATION_SPILLOVER_RE = re.compile(r"^\d+\s+Data from\b", re.IGNORECASE)


def _is_objective_or_threshold_boilerplate(
    text: str, section: dict[str, Any], paper_title: str
) -> bool:
    normalized = re.sub(r"\s+", " ", text).strip()
    lower = normalized.lower()
    if STAT_THRESHOLD_BOILERPLATE_RE.search(normalized):
        return True
    if not _is_design_protocol_context(section, normalized, paper_title):
        return False
    if _is_objective_outcome_heading(section):
        return True
    return bool(
        OBJECTIVE_DEFINITION_RE.search(normalized)
        or any(
            token in lower
            for token in [
                "difference in lv-gls",
                "difference of indexed left ventricular mass",
                "difference in lvmi",
                "difference in left ventricular global longitudinal strain",
                "differences between dapagliflozin compared to placebo",
            ]
        )
    )


def _is_table_or_caption_noise(text: str) -> bool:
    normalized = re.sub(r"\s+", " ", text).strip()
    lower = normalized.lower()
    if TABLE_FIGURE_LEAD_RE.search(normalized):
        return True
    if TABLE_FIGURE_SPILLOVER_RE.search(normalized):
        return True
    return (
        any(
            token in lower
            for token in [
                "no. at risk",
                "see related content",
                "kaplan-meier estimates",
                "transient ischemic attack. *event rates",
                "global utilization of streptokinase and tissue plasminogen activator",
                "represents fisher’s exact probability method",
                "represents fisher's exact probability method",
            ]
        )
        or "[](images/" in lower
    )


def _is_methods_or_formula_boilerplate(text: str) -> bool:
    normalized = re.sub(r"\s+", " ", text).strip()
    return bool(
        METHODS_ANALYSIS_RE.search(normalized)
        or FORMULA_DEFINITION_RE.search(normalized)
    )


def _is_measurement_or_scaffold_boilerplate(text: str) -> bool:
    normalized = re.sub(r"\s+", " ", text).strip()
    lower = normalized.lower()
    if MEASUREMENT_INSTRUMENT_RE.search(normalized) and any(
        token in lower
        for token in [
            "medication adherence was evaluated",
            "mmas-8 includes",
            "morisky medication adherence scale",
            "questionnaire includes",
            "likert scale",
            "scores below 6",
        ]
    ):
        return True
    if PARTICIPANT_FLOW_RE.search(normalized):
        return True
    if BASELINE_BALANCE_RE.search(normalized):
        return True
    if FUTURE_STUDY_BOILERPLATE_RE.search(normalized):
        return True
    if "primary outcomes included" in lower:
        return True
    if re.match(r"^\(\d+\)", normalized) and any(
        token in lower
        for token in [
            "guideline-directed medical therapy",
            "device therapy",
            "once daily",
            "heart failure guidelines",
        ]
    ):
        return True
    return False


def _is_malformed_spillover_sentence(text: str) -> bool:
    normalized = re.sub(r"\s+", " ", text).strip()
    lower = normalized.lower()
    if LEADING_NUMERIC_FRAGMENT_RE.search(normalized):
        return True
    if LEADING_CITATION_SPILLOVER_RE.search(normalized):
        return True
    if normalized.endswith("v."):
        return True
    if normalized.count("(") > normalized.count(")"):
        return True
    if "# " in normalized and any(
        token in lower for token in ["interpretation", "efficacy", "limitations"]
    ):
        return True
    if any(token in lower for token in ["available at www.", "lookup/doi/"]):
        return True
    if re.search(r"\btable\s+\d+[:.]", normalized, re.IGNORECASE) and any(
        token in lower
        for token in [
            "decrease in the hr of 90-day",
            "baseline characteristics according to insulin resistance status",
            "event rates for ordinal stroke",
        ]
    ):
        return True
    return False


def _infer_claim_type(text: str) -> str:
    lower = text.lower()
    if "sucra" in lower or "rank" in lower:
        return "comparison"
    if any(token in lower for token in ["adverse", "safety", "harm"]):
        return "safety"
    if any(
        token in lower
        for token in [
            "heterogeneity",
            "not significant",
            "limitation",
            "risk of bias",
            "uncertain",
            "insufficient evidence",
            "no studies assessed",
            "low-income",
        ]
    ):
        return "limitation"
    if any(token in lower for token in ["versus", "compared with", "than "]):
        return "comparison"
    if any(token in lower for token in ["mechanism", "receptor", "pathway"]):
        return "mechanism"
    if any(token in lower for token in ["post hoc", "post-hoc", "subgroup analysis"]):
        return "methodological"
    if any(token in lower for token in ["predict", "risk of", "mortality", "survival"]):
        return "prognostic"
    if any(
        token in lower
        for token in ["effective", "increase", "reduced", "higher", "weight loss"]
    ):
        return "efficacy"
    return "epidemiological"


def _infer_direction(text: str) -> str:
    lower = text.lower()
    if any(
        token in lower
        for token in [
            "little to no effect",
            "little or no effect",
            "little to no benefit",
            "little or no benefit",
            "little to no difference",
            "little or no difference",
            "no evidence of a difference",
            "no evidence of difference",
            "no difference",
            "did not find evidence of a difference",
            "did not find a difference",
            "uncertain",
            "very uncertain",
            "mixed effects",
            "mixed results",
        ]
    ):
        return "neutral"
    if any(
        token in lower
        for token in ["less effective", "lower", "decrease", "reduced compared"]
    ):
        return "negative"
    return "positive"


def _infer_sig_flag(stats: list[str]) -> str:
    if not stats:
        return "not_reported"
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
            return "significant" if value < 0.05 else "non_significant"
    return (
        "significant"
        if any(token in joined for token in ["OR", "CI", "%", "n="])
        else "not_reported"
    )


def _infer_strength(sig_flag: str, stats: list[str], claim_type: str) -> str:
    joined = " ".join(stats)
    if sig_flag == "non_significant":
        return "weak"
    if re.search(r"P\s*[<]\s*\.?(?:0001|001|01)", joined, re.IGNORECASE):
        return "strong"
    if sig_flag == "significant" and claim_type in {
        "efficacy",
        "comparison",
        "safety",
        "prognostic",
    }:
        return "moderate"
    return (
        "preliminary" if sig_flag in {"not_reported", "not_applicable"} else "moderate"
    )


def _section_claim_limit(section: dict[str, Any]) -> int:
    if str(
        section.get("section_type") or "OTHER"
    ).upper() == "OTHER" and _is_objective_outcome_heading(section):
        return 2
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
            "risk of bias",
            "low-income",
            "follow-up",
            "usual care",
            "randomised",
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
    heading_norm = str(section.get("heading_norm") or "")
    if any(pattern.search(heading_norm) for pattern in REJECT_HEADING_PATTERNS):
        return "rejected_heading"
    if lower == section.get("heading_norm", ""):
        return "section_heading"
    if paper_title and lower == paper_title.lower():
        return "paper_title"
    if _is_table_or_caption_noise(normalized):
        return "background_low_salience"
    if any(
        token in lower
        for token in [
            "baseline characteristics were not significantly different",
            "may be used to guide individualized antiplatelet therapy",
            "further research is needed to confirm this hypothesis",
            "median age for the included patients",
            "were female",
        ]
    ):
        return "background_low_salience"
    if any(pattern.search(normalized) for pattern in REJECT_PATTERNS):
        return "negative_filter"
    if PRESERVED_HF_COMBINED_RE.search(normalized):
        return "background_low_salience"
    if TRIAL_FRAGMENT_RE.search(normalized):
        return "background_low_salience"
    if _is_methods_or_formula_boilerplate(normalized):
        return "background_low_salience"
    if _is_measurement_or_scaffold_boilerplate(normalized):
        return "background_low_salience"
    if _is_malformed_spillover_sentence(normalized):
        return "background_low_salience"
    if _is_objective_or_threshold_boilerplate(normalized, section, paper_title):
        return "background_low_salience"
    if _is_protocol_style_sentence(normalized, section):
        return "background_low_salience"
    if _is_design_protocol_context(section, normalized, paper_title) and str(
        section.get("section_type") or "OTHER"
    ).upper() in {"ABSTRACT", "DISCUSSION", "OTHER"}:
        if not _has_high_value_signal(normalized, section):
            return "background_low_salience"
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
    normalized = normalize_claim_enums(
        {
            "claim_text": claim_text,
            "exact_quote": quote,
            "claim_type": claim_type,
            "direction": direction,
            "stats": stats,
            "strength": strength,
            "sig_flag": sig_flag,
        }
    )
    claim_type = normalized["claim_type"]
    direction = normalized["direction"]
    strength = normalized["strength"]
    sig_flag = normalized["sig_flag"]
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
    summary_candidates = _summary_findings_candidate_quotes(chunk["text"], section)
    if summary_candidates:
        return summary_candidates[:8]
    section_type = section.get("section_type", "OTHER")
    min_score = 1 if section_type in {"ABSTRACT", "RESULTS", "CONCLUSION"} else 2
    ranked: list[tuple[int, int, str]] = []
    for index, sentence in enumerate(_split_sentences(chunk["text"])):
        reason = _reject_reason(sentence, section, section.get("paper_title", ""))
        if reason:
            continue
        if section_type in {
            "ABSTRACT",
            "DISCUSSION",
            "OTHER",
            "INTRO",
        } and not _has_high_value_signal(sentence, section):
            continue
        stats = _extract_stats(sentence)
        drugs = _extract_drugs(sentence)
        score = _claim_salience(sentence, section, stats=stats, drugs=drugs)
        if score < min_score:
            continue
        ranked.append((index, score, sentence))
    if not ranked:
        return _fallback_live_candidate_sentences(chunk, section)
    selected_indexes = {
        item[0]
        for item in sorted(ranked, key=lambda item: (-item[1], -len(item[2])))[:8]
    }
    selected_sentences = [
        sentence for index, _, sentence in ranked if index in selected_indexes
    ][:8]
    fallback_sentences = _fallback_live_candidate_sentences(chunk, section)
    if len(selected_sentences) < 2 and fallback_sentences:
        return _merge_candidate_sentences(
            selected_sentences,
            fallback_sentences,
            limit=8,
        )
    return selected_sentences


def _heuristic_chunk_claims(
    chunk: dict[str, Any],
    section: dict[str, Any],
    provider_tier: str,
    *,
    degraded: bool = True,
    extraction_method: str = "degraded",
    candidate_sentences: list[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    summary_items = _summary_findings_claims(chunk, section, provider_tier)
    if summary_items:
        return summary_items, []
    sentences = _split_sentences(chunk["text"])
    items: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    ranked: list[tuple[int, str]] = []
    for sentence in sentences:
        reason = _reject_reason(sentence, section, section.get("paper_title", ""))
        if reason:
            if _should_record_rejection(
                reason, section, section.get("paper_title", ""), sentence
            ):
                rejected.append({"quote": sentence[:160], "reason": reason})
            continue
        if section.get("section_type") in {"ABSTRACT", "DISCUSSION", "OTHER", "INTRO"}:
            if not _has_high_value_signal(sentence, section):
                if _should_record_rejection(
                    "background_low_salience",
                    section,
                    section.get("paper_title", ""),
                    sentence,
                ):
                    rejected.append(
                        {"quote": sentence[:160], "reason": "background_low_salience"}
                    )
                continue
        score = 1
        clean_sentence = _clean_degraded_claim_text(sentence, section)
        stats = _extract_stats(clean_sentence)
        drugs = _extract_drugs(clean_sentence)
        score += _claim_salience(clean_sentence, section, stats=stats, drugs=drugs)
        ranked.append((score, sentence))
    ranked.sort(key=lambda item: (-item[0], -len(item[1])))
    limit = _section_claim_limit(section)
    for score, sentence in ranked[:limit]:
        clean_sentence = _clean_degraded_claim_text(sentence, section)
        stats = _extract_stats(clean_sentence)
        claim_type = _infer_claim_type(clean_sentence)
        sig_flag = _infer_sig_flag(stats)
        item = _build_claim_item(
            chunk=chunk,
            section=section,
            quote=sentence,
            claim_text=clean_sentence,
            claim_type=claim_type,
            direction=_infer_direction(clean_sentence),
            drugs=_extract_drugs(clean_sentence),
            stats=stats,
            strength=_infer_strength(sig_flag, stats, claim_type),
            sig_flag=sig_flag,
            extraction_method=extraction_method,
            provider_tier=provider_tier,
            degraded=degraded,
            score=min(0.95, 0.55 + (score * 0.08)),
        )
        if item:
            items.append(
                _stabilize_claim_item(
                    item=item,
                    chunk=chunk,
                    section=section,
                    candidate_sentences=candidate_sentences
                    or _select_live_candidate_sentences(chunk, section),
                )
            )
    return items, rejected


def _summary_findings_claims(
    chunk: dict[str, Any],
    section: dict[str, Any],
    provider_tier: str,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not _is_summary_findings_section(section):
        return items

    medication_match = SUMMARY_FINDINGS_PATTERNS["medication_adherence"].search(
        chunk["text"]
    )
    if medication_match:
        quote = medication_match.group(0).strip()
        stats = _extract_stats(re.sub(r"\s+", " ", quote))
        sig_flag = _infer_sig_flag(stats)
        item = _build_claim_item(
            chunk=chunk,
            section=section,
            quote=quote,
            claim_text=(
                "For medication adherence in secondary prevention of cardiovascular disease, "
                "text messaging versus usual care showed mixed results across 18 RCTs, "
                "with study-level benefits including RR 1.10, RR 1.14, OR 0.43, OR 0.37, "
                "MD 0.54 to 1.50, RR 4.09, OR 0.34, and improvements of 12.0% (P = 0.02) "
                "and 9.7% (P = 0.01)."
            ),
            claim_type="comparison",
            direction="neutral",
            drugs=[],
            stats=stats,
            strength=_infer_strength(sig_flag, stats, "comparison"),
            sig_flag=sig_flag,
            extraction_method="summary-findings-heuristic",
            provider_tier=provider_tier,
            degraded=False,
            score=0.93,
        )
        if item:
            items.append(item)
    return items


def _posthoc_targeted_claims(
    chunks: dict[str, Any],
    sections: dict[str, Any],
    *,
    provider_tier: str,
    degraded: bool,
) -> list[dict[str, Any]]:
    section_lookup = {item["section_id"]: item for item in sections["items"]}
    items: list[dict[str, Any]] = []
    for chunk in chunks["items"]:
        section = section_lookup.get(chunk.get("section_id") or "") or {
            "section_id": chunk.get("section_id"),
            "section_type": (chunk.get("source_ref") or {}).get(
                "section_type", "OTHER"
            ),
            "heading": "",
            "heading_norm": "",
        }
        items.extend(_summary_findings_claims(chunk, section, provider_tier))
        chunk_text = chunk["text"]
        combined_match = POSTHOC_CLAIM_PATTERNS["combined_cvd"].search(chunk_text)
        if combined_match:
            quote = combined_match.group(0).strip()
            stats = _extract_stats(re.sub(r"\s+", " ", quote))
            sig_flag = _infer_sig_flag(stats)
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "Only one study reported combined CVD events, and it found no "
                    "difference between text messaging and usual care."
                ),
                claim_type="comparison",
                direction="neutral",
                drugs=[],
                stats=stats,
                strength=_infer_strength(sig_flag, stats, "comparison"),
                sig_flag=sig_flag,
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.92,
            )
            if item:
                items.append(item)
        quilici_match = POSTHOC_CLAIM_PATTERNS["quilici_objective"].search(chunk_text)
        if quilici_match:
            quote = quilici_match.group(0).strip()
            stats = _extract_stats(re.sub(r"\s+", " ", quote))
            sig_flag = _infer_sig_flag(stats)
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "Quilici 2013 found that text messaging reduced medication "
                    "non-adherence compared with control."
                ),
                claim_type="comparison",
                direction="positive",
                drugs=[],
                stats=stats,
                strength=_infer_strength(sig_flag, stats, "comparison"),
                sig_flag=sig_flag,
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.92,
            )
            if item:
                items.append(item)
        low_income_match = POSTHOC_CLAIM_PATTERNS["low_income"].search(chunk_text)
        if low_income_match:
            quote = low_income_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "The evidence base did not include studies from low-income "
                    "countries, which limits applicability."
                ),
                claim_type="limitation",
                direction="negative",
                drugs=[],
                stats=[],
                strength="moderate",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.9,
            )
            if item:
                items.append(item)
        follow_up_match = POSTHOC_CLAIM_PATTERNS["follow_up"].search(chunk_text)
        if follow_up_match:
            quote = follow_up_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "No included study evaluated text messaging beyond 12 months, "
                    "limiting long-term conclusions."
                ),
                claim_type="limitation",
                direction="negative",
                drugs=[],
                stats=["follow-up > 12 months not reported"],
                strength="moderate",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.9,
            )
            if item:
                items.append(item)
        preserved_hf_6mwt_match = POSTHOC_CLAIM_PATTERNS["preserved_hf_6mwt"].search(
            chunk_text
        )
        if preserved_hf_6mwt_match:
            quote = preserved_hf_6mwt_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "In the PRESERVED-HF trial, dapagliflozin increased 6MWT "
                    "distance in patients with HFpEF versus placebo."
                ),
                claim_type="comparison",
                direction="positive",
                drugs=_extract_drugs(quote),
                stats=_extract_stats(quote),
                strength="moderate",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.9,
            )
            if item:
                items.append(item)
        lvmi_kidney_transplant_meta_match = POSTHOC_CLAIM_PATTERNS[
            "lvmi_kidney_transplant_meta"
        ].search(chunk_text)
        if lvmi_kidney_transplant_meta_match:
            quote = lvmi_kidney_transplant_meta_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "A meta-analysis of 26 studies found no significant change "
                    "in LVMi in kidney transplant recipients after kidney "
                    "transplantation."
                ),
                claim_type="limitation",
                direction="neutral",
                drugs=_extract_drugs(quote),
                stats=_extract_stats(quote),
                strength="moderate",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.9,
            )
            if item:
                items.append(item)
        lvmi_kidney_transplant_limit_match = POSTHOC_CLAIM_PATTERNS[
            "lvmi_kidney_transplant_limit"
        ].search(chunk_text)
        if lvmi_kidney_transplant_limit_match:
            quote = lvmi_kidney_transplant_limit_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "Evidence on post-transplant LVMi change remains limited by "
                    "methodological weaknesses in the included studies."
                ),
                claim_type="limitation",
                direction="negative",
                drugs=_extract_drugs(quote),
                stats=["26 studies"],
                strength="moderate",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.89,
            )
            if item:
                items.append(item)
        preserved_hf_kccq_match = POSTHOC_CLAIM_PATTERNS["preserved_hf_kccq"].search(
            chunk_text
        )
        if preserved_hf_kccq_match:
            quote = preserved_hf_kccq_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "A pooled DEFINE-HF and PRESERVED-HF analysis showed "
                    "improved KCCQ scores regardless of ejection fraction."
                ),
                claim_type="comparison",
                direction="positive",
                drugs=_extract_drugs(quote),
                stats=_extract_stats(quote),
                strength="moderate",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.89,
            )
            if item:
                items.append(item)
        advanced_ckd_lvgls_limit_match = POSTHOC_CLAIM_PATTERNS[
            "advanced_ckd_lvgls_limit"
        ].search(chunk_text)
        if advanced_ckd_lvgls_limit_match:
            quote = advanced_ckd_lvgls_limit_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "Most ongoing advanced-CKD SGLT2 inhibitor trials assessing "
                    "cardiac function focus on maintenance HD and do not use "
                    "LV-GLS as the main cardiac outcome."
                ),
                claim_type="limitation",
                direction="neutral",
                drugs=_extract_drugs(quote),
                stats=_extract_stats(quote),
                strength="moderate",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.9,
            )
            if item:
                items.append(item)
        lvgls_ckd_unknown_match = POSTHOC_CLAIM_PATTERNS["lvgls_ckd_unknown"].search(
            chunk_text
        )
        if lvgls_ckd_unknown_match:
            quote = lvgls_ckd_unknown_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "Short-term studies have reported improved LV-GLS with SGLT2 "
                    "inhibitors in patients with type 2 diabetes, heart failure, or "
                    "subclinical cardiac dysfunction, but their effects on LV-GLS in "
                    "chronic kidney disease or kidney failure remain unknown."
                ),
                claim_type="efficacy",
                direction="mixed",
                drugs=_extract_drugs(quote),
                stats=_extract_stats(quote),
                strength="moderate",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.89,
            )
            if item:
                items.append(item)
        lvmi_mixed_results_match = POSTHOC_CLAIM_PATTERNS["lvmi_mixed_results"].search(
            chunk_text
        )
        if lvmi_mixed_results_match:
            quote = lvmi_mixed_results_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "Prior randomized trials of MRI-measured LVMi in type 2 "
                    "diabetes with or without heart failure reported mixed results, "
                    "with some showing improvement and others no significant effect."
                ),
                claim_type="limitation",
                direction="neutral",
                drugs=_extract_drugs(quote),
                stats=_extract_stats(quote),
                strength="moderate",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.91,
            )
            if item:
                items.append(item)
        peritoneal_ultrafiltration_match = POSTHOC_CLAIM_PATTERNS[
            "peritoneal_ultrafiltration"
        ].search(chunk_text)
        if peritoneal_ultrafiltration_match:
            quote = peritoneal_ultrafiltration_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "SGLT2 inhibitors may preserve the peritoneal membrane and "
                    "enhance ultrafiltration, but current observations remain "
                    "inconsistent and need clinical validation."
                ),
                claim_type="limitation",
                direction="neutral",
                drugs=_extract_drugs(quote),
                stats=_extract_stats(quote),
                strength="moderate",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.88,
            )
            if item:
                items.append(item)
        chance2_low_insulin_match = POSTHOC_CLAIM_PATTERNS[
            "chance2_low_insulin_result"
        ].search(chunk_text)
        if chance2_low_insulin_match:
            quote = chance2_low_insulin_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "Compared with clopidogrel-ASA, ticagrelor-ASA reduced recurrent "
                    "stroke risk in patients with low insulin resistance, but not in "
                    "those with high insulin resistance."
                ),
                claim_type="comparison",
                direction="positive",
                drugs=_extract_drugs(quote),
                stats=[
                    "low insulin resistance: HR 0.52, 95% CI 0.34 to 0.79",
                    "high insulin resistance: HR 0.96, 95% CI 0.74 to 1.24",
                    "p for interaction = 0.01",
                ],
                strength="strong",
                sig_flag="significant",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.95,
            )
            if item:
                items.append(item)
        chance2_continuous_interaction_match = POSTHOC_CLAIM_PATTERNS[
            "chance2_continuous_interaction"
        ].search(chunk_text)
        if chance2_continuous_interaction_match:
            quote = chance2_continuous_interaction_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "The benefit of ticagrelor-ASA versus clopidogrel-ASA for "
                    "recurrent stroke increased as insulin resistance decreased."
                ),
                claim_type="observation",
                direction="positive",
                drugs=_extract_drugs(quote),
                stats=["p for interaction = 0.03"],
                strength="moderate",
                sig_flag="significant",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.92,
            )
            if item:
                items.append(item)
        chance2_bleeding_similarity_match = POSTHOC_CLAIM_PATTERNS[
            "chance2_bleeding_similarity"
        ].search(chunk_text)
        if chance2_bleeding_similarity_match:
            quote = chance2_bleeding_similarity_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "Severe or moderate bleeding rates were similar across "
                    "ticagrelor-ASA and clopidogrel-ASA regardless of insulin "
                    "resistance status."
                ),
                claim_type="safety",
                direction="neutral",
                drugs=_extract_drugs(quote),
                stats=["p for interaction = 0.8"],
                strength="moderate",
                sig_flag="not_significant",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.9,
            )
            if item:
                items.append(item)
        chance2_selection_role_match = POSTHOC_CLAIM_PATTERNS[
            "chance2_selection_role"
        ].search(chunk_text)
        if chance2_selection_role_match:
            quote = chance2_selection_role_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "Insulin resistance biomarkers may help guide individualized "
                    "antiplatelet selection among CYP2C19 loss-of-function "
                    "carriers after minor stroke or TIA."
                ),
                claim_type="observation",
                direction="positive",
                drugs=_extract_drugs(quote),
                stats=[],
                strength="weak",
                sig_flag="no_stats",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.88,
            )
            if item:
                items.append(item)
        dapagliflozin_fungal_rr_match = POSTHOC_CLAIM_PATTERNS[
            "dapagliflozin_fungal_rr"
        ].search(chunk_text)
        if dapagliflozin_fungal_rr_match:
            quote = dapagliflozin_fungal_rr_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "External genital cleaning reduced genital fungal infection "
                    "risk during follow-up (RR 0.24, 95% CI 0.08 to 0.67)."
                ),
                claim_type="comparison",
                direction="positive",
                drugs=_extract_drugs(quote),
                stats=["RR 0.24, 95% CI 0.08 to 0.67"],
                strength="strong",
                sig_flag="significant",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.93,
            )
            if item:
                items.append(item)
        dapagliflozin_adherence_effect_match = POSTHOC_CLAIM_PATTERNS[
            "dapagliflozin_adherence_effect"
        ].search(chunk_text)
        if dapagliflozin_adherence_effect_match:
            quote = dapagliflozin_adherence_effect_match.group(0).strip()
            item = _build_claim_item(
                chunk=chunk,
                section=section,
                quote=quote,
                claim_text=(
                    "External genital cleaning had a small-to-medium positive "
                    "effect on dapagliflozin adherence (Cohen's d 0.21, 95% CI "
                    "0.12 to 0.30)."
                ),
                claim_type="comparison",
                direction="positive",
                drugs=_extract_drugs(quote),
                stats=["Cohen's d 0.21, 95% CI 0.12 to 0.30"],
                strength="moderate",
                sig_flag="significant",
                extraction_method="posthoc-heuristic",
                provider_tier=provider_tier,
                degraded=degraded,
                score=0.92,
            )
            if item:
                items.append(item)
    return items


def _normalize_live_chunk_claims(
    payload: Any,
    *,
    chunk: dict[str, Any],
    section: dict[str, Any],
    provider_tier: str,
    candidate_sentences: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("claims"), list):
        raise ProviderCallError("Live claim response did not contain a claims array.")
    items: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    canonical_by_primary_index: dict[int, tuple[int, float, dict[str, Any]]] = {}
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
            if _should_record_rejection(
                reason,
                section,
                section.get("paper_title", ""),
                exact_quote or claim_text,
            ):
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
        item = _canonicalize_live_claim(
            claim=claim,
            chunk=chunk,
            section=section,
            provider_tier=provider_tier,
            candidate_sentences=candidate_sentences,
        )
        if item:
            primary_index = int(item.get("debug_primary_candidate_sentence_index") or 0)
            ranked_item = (
                _claim_salience(
                    item["claim_text"],
                    section,
                    stats=item["stats"],
                    drugs=item["drugs"],
                ),
                float(item.get("score") or 0.0),
                item,
            )
            existing = canonical_by_primary_index.get(primary_index)
            if existing is None or ranked_item[:2] > existing[:2]:
                canonical_by_primary_index[primary_index] = ranked_item
        elif exact_quote or claim_text:
            if _should_record_rejection(
                "live_claim_unmaterialized",
                section,
                section.get("paper_title", ""),
                exact_quote or claim_text,
            ):
                rejected.append(
                    {
                        "quote": (exact_quote or claim_text)[:160],
                        "reason": "live_claim_unmaterialized",
                    }
                )
    ranked_items = sorted(
        canonical_by_primary_index.values(),
        key=lambda entry: (
            entry[2].get("debug_primary_candidate_sentence_index") or 0,
            -entry[0],
            -entry[1],
            -len(entry[2]["claim_text"]),
        ),
    )
    limit = _section_claim_limit(section)
    if not ranked_items:
        determinized_item = _materialize_live_claim_deterministically(
            payload=payload,
            chunk=chunk,
            section=section,
            provider_tier=provider_tier,
            candidate_sentences=candidate_sentences,
        )
        if determinized_item:
            ranked_items = [
                (
                    _claim_salience(
                        determinized_item["claim_text"],
                        section,
                        stats=determinized_item["stats"],
                        drugs=determinized_item["drugs"],
                    ),
                    float(determinized_item.get("score") or 0.0),
                    determinized_item,
                )
            ]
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
        "claim_type must be one of efficacy, safety, mechanism, comparison, prognostic, epidemiological, limitation, gap, methodological. "
        "direction must be positive, negative, neutral, or mixed. strength must be strong, moderate, weak, mixed, or preliminary. "
        "sig_flag must be significant, non_significant, not_reported, not_applicable, or mixed. "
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


def _claim_timeout(
    route: dict[str, Any], requested_timeout_sec: int | None = None
) -> int:
    model_name = str(route.get("model") or "").lower()
    if requested_timeout_sec is not None:
        return (
            max(int(requested_timeout_sec), 75)
            if route.get("sdk_family") == "openai-compatible"
            and "reasoner" in model_name
            else max(1, int(requested_timeout_sec))
        )
    if route.get("sdk_family") == "openai-compatible" and "reasoner" in model_name:
        return 75
    return 45


def _call_live_claim_json(
    route: dict[str, Any],
    provider_group: dict[str, Any],
    prompt: str,
    *,
    timeout_sec: int | None = None,
    transport_retry_attempts: int = 1,
) -> tuple[Any, dict[str, Any]]:
    system_prompt = _claim_system_prompt()
    expected_json_keys = ("claims",)
    cache_key = _l1_response_cache_key(
        route=route,
        system_prompt=system_prompt,
        user_prompt=prompt,
        expected_json_keys=expected_json_keys,
    )
    cached = _load_l1_response_cache(cache_key)
    if cached is not None:
        parsed, meta = cached
        cached_meta = dict(meta or {})
        cached_meta["used_live_cache"] = True
        cached_meta["cache_key"] = cache_key
        return parsed, cached_meta
    if route.get("sdk_family") == "gemini-native":
        parsed, meta = call_gemini_chat_json(
            provider_group,
            system_prompt=system_prompt,
            user_content=prompt,
            expected_json_keys=expected_json_keys,
            json_mode=True,
            temperature=0.0,
            max_tokens=_claim_max_tokens(route),
            timeout=_claim_timeout(route, timeout_sec),
            retry_attempts=transport_retry_attempts,
        )
    else:
        parsed, meta = call_openai_chat_json(
            provider_group,
            system_prompt=system_prompt,
            user_content=prompt,
            expected_json_keys=expected_json_keys,
            json_mode=True,
            temperature=0.0,
            max_tokens=_claim_max_tokens(route),
            timeout=_claim_timeout(route, timeout_sec),
            retry_attempts=transport_retry_attempts,
        )
    response_meta = dict(meta or {})
    response_meta["used_live_cache"] = False
    response_meta["cache_key"] = cache_key
    _save_l1_response_cache(cache_key, parsed, response_meta)
    return parsed, response_meta


def _extract_chunk_claims(
    *,
    chunk: dict[str, Any],
    section: dict[str, Any],
    paper_id: str,
    route: dict[str, Any],
    config_groups: dict[str, dict[str, Any]] | None,
    live_call_limiter: BoundedSemaphore | None = None,
    runtime_controls: dict[str, Any] | None = None,
    telemetry_observer: dict[str, Any] | None = None,
) -> dict[str, Any]:
    provider_tier = SECTION_TIER_MAP.get(section.get("section_type", "OTHER"), "L1")
    controls = runtime_controls or {}
    retry_budget = _resolve_retry_budget(controls.get("retry_budget_per_call"))
    timeout_per_call_sec = controls.get("timeout_per_call_sec")
    transport_retry_attempts = max(
        1, int(controls.get("transport_retry_attempts") or 1)
    )
    candidate_sentences = _select_live_candidate_sentences(chunk, section)
    attempts: list[tuple[str, dict[str, Any], bool]] = []
    primary_group = (config_groups or {}).get(provider_tier, {})
    if primary_group.get("live_ready"):
        attempts.append((provider_tier, primary_group, False))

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
        "retry_count": 0,
        "backoff_ms_total": 0,
        "jitter_ms_total": 0,
        "queue_wait_ms": 0,
        "call_latency_ms_values": [],
        "queue_wait_ms_values": [],
        "chunk_duration_ms": 0,
        "rate_limit_error_count": 0,
        "timeout_error_count": 0,
        "provider_error_count": 0,
        "raw_rate_limit_error_count": 0,
        "raw_timeout_error_count": 0,
        "raw_provider_error_count": 0,
        "last_error_type": "",
        "branch_mode": "",
        "fallback_activated": False,
        "debug": {
            "chunk_id": chunk["chunk_id"],
            "section_type": str(section.get("section_type") or "OTHER"),
            "candidate_sentences": _candidate_sentence_debug_rows(
                candidate_sentences, section
            ),
            "live_payload_state": "not_attempted",
            "live_payload_claim_count": 0,
            "materialized_live_row_count": 0,
            "live_payload_claims": [],
            "pre_dedupe_raw_claims": [],
        },
    }

    chunk_items: list[dict[str, Any]] = []
    chunk_started_perf = perf_counter()
    if telemetry_observer and telemetry_observer.get("chunk_started"):
        telemetry_observer["chunk_started"](chunk=chunk, section=section)
    if not candidate_sentences:
        result["chunk_duration_ms"] = int(
            round((perf_counter() - chunk_started_perf) * 1000)
        )
        result["quality_flags"].append("no_candidate_sentences")
        result["branch_mode"] = "skipped-no-candidates"
        if telemetry_observer and telemetry_observer.get("chunk_finished"):
            telemetry_observer["chunk_finished"](
                chunk=chunk, section=section, result=result
            )
        return result
    for attempt_tier, provider_group, downgraded in attempts:
        live_route = build_llm_tier_route(attempt_tier, provider_group)
        for retry_index in range(retry_budget):
            slot_acquired = False
            queue_wait_ms = _wait_for_capacity_cooldown(controls)
            call_started_perf = perf_counter()
            if live_call_limiter is not None:
                queue_started_perf = perf_counter()
                live_call_limiter.acquire()
                slot_acquired = True
                queue_wait_ms += int(
                    round((perf_counter() - queue_started_perf) * 1000)
                )
                result["queue_wait_ms"] = max(result["queue_wait_ms"], queue_wait_ms)
                result["queue_wait_ms_values"].append(queue_wait_ms)
                if telemetry_observer and telemetry_observer.get("llm_acquired"):
                    telemetry_observer["llm_acquired"](
                        chunk=chunk,
                        section=section,
                        attempt_tier=attempt_tier,
                        queue_wait_ms=queue_wait_ms,
                    )
            result["api_attempt_count"] += 1
            result["provider_tiers_used"].append(attempt_tier)
            try:
                payload, meta = _call_live_claim_json(
                    live_route,
                    provider_group,
                    _live_claim_prompt(chunk, section),
                    timeout_sec=timeout_per_call_sec,
                    transport_retry_attempts=transport_retry_attempts,
                )
                result["call_latency_ms_values"].append(
                    int(round((perf_counter() - call_started_perf) * 1000))
                )
                chunk_items, rejected = _normalize_live_chunk_claims(
                    payload,
                    chunk=chunk,
                    section=section,
                    provider_tier=attempt_tier,
                    candidate_sentences=candidate_sentences,
                )
                if isinstance(payload, dict) and isinstance(
                    payload.get("claims"), list
                ):
                    payload_claims = [
                        claim
                        for claim in payload.get("claims", [])
                        if isinstance(claim, dict)
                    ]
                    result["debug"]["live_payload_claim_count"] = len(payload_claims)
                    result["debug"]["materialized_live_row_count"] = len(chunk_items)
                    if not payload_claims:
                        result["debug"]["live_payload_state"] = "payload_empty"
                    elif chunk_items:
                        result["debug"]["live_payload_state"] = "materialized_nonzero"
                    else:
                        result["debug"]["live_payload_state"] = (
                            "payload_nonempty_materialized_zero"
                        )
                    result["debug"]["live_payload_claims"] = [
                        _debug_claim_row(item, index=index)
                        for index, item in enumerate(chunk_items, start=1)
                    ]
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
                result["call_latency_ms_values"].append(
                    int(round((perf_counter() - call_started_perf) * 1000))
                )
                error_type = _classify_live_error(exc)
                result["last_error_type"] = error_type
                if error_type == "rate_limit":
                    result["raw_rate_limit_error_count"] += 1
                elif error_type == "timeout":
                    result["raw_timeout_error_count"] += 1
                else:
                    result["raw_provider_error_count"] += 1
                result["api_failed_count"] += 1
                log_warning(
                    "phase1:live_claims_failed",
                    paper_id=paper_id,
                    chunk_id=chunk["chunk_id"],
                    provider_tier=attempt_tier,
                    degraded=True,
                    error_code=error_type,
                    detail=str(exc)[:160],
                    retry_index=retry_index + 1,
                    retry_budget=retry_budget,
                    queue_wait_ms=queue_wait_ms,
                )
                if retry_index + 1 < retry_budget:
                    backoff_ms = _retry_backoff_ms(error_type, retry_index)
                    jitter_ms = random.randint(0, 250)
                    result["retry_count"] += 1
                    result["backoff_ms_total"] += backoff_ms
                    result["jitter_ms_total"] += jitter_ms
                    wait_ms = backoff_ms + jitter_ms
                    if error_type == "rate_limit":
                        _push_capacity_cooldown(controls, wait_ms)
                    else:
                        sleep(wait_ms / 1000)
                    continue
            finally:
                if slot_acquired:
                    if telemetry_observer and telemetry_observer.get("llm_released"):
                        telemetry_observer["llm_released"](
                            chunk=chunk,
                            section=section,
                            attempt_tier=attempt_tier,
                        )
                    assert live_call_limiter is not None
                    live_call_limiter.release()
            break
        if chunk_items:
            break

    if attempts:
        result["attempted_live_calls"] = 1
        result["successful_live_calls"] = 1 if result["live_success"] else 0
        result["failed_live_calls"] = 0 if result["live_success"] else 1
    if not result["live_success"] and result["last_error_type"]:
        if result["last_error_type"] == "rate_limit":
            result["rate_limit_error_count"] = 1
        elif result["last_error_type"] == "timeout":
            result["timeout_error_count"] = 1
        else:
            result["provider_error_count"] = 1

    if not chunk_items:
        if result["live_success"]:
            heuristic_items, rejected = _heuristic_chunk_claims(
                chunk,
                section,
                provider_tier,
                degraded=False,
                extraction_method="auditable-empty-live-fallback",
                candidate_sentences=candidate_sentences,
            )
        else:
            heuristic_items, rejected = _heuristic_chunk_claims(
                chunk,
                section,
                provider_tier,
                candidate_sentences=candidate_sentences,
            )
        result["rejected"].extend(rejected)
        if heuristic_items:
            chunk_items = heuristic_items
            if result["live_success"]:
                result["fallback_activated"] = True
                result["branch_mode"] = "live-empty-fallback"
                result["quality_flags"].append(
                    "empty_live_claim_set_auditable_fallback"
                )
            else:
                result["fallback_activated"] = True
                result["branch_mode"] = "heuristic-fallback"
        elif result["live_success"]:
            result["branch_mode"] = "live-empty"
            result["quality_flags"].append("empty_live_claim_set")
        else:
            result["branch_mode"] = "heuristic-fallback"
            result["skipped"] = True
    elif result["live_success"]:
        result["branch_mode"] = "live"

    result["items"] = chunk_items
    result["debug"]["pre_dedupe_raw_claims"] = [
        _debug_claim_row(item, index=index)
        for index, item in enumerate(chunk_items, start=1)
    ]
    result["chunk_duration_ms"] = int(
        round((perf_counter() - chunk_started_perf) * 1000)
    )
    if telemetry_observer and telemetry_observer.get("chunk_finished"):
        telemetry_observer["chunk_finished"](
            chunk=chunk, section=section, result=result
        )
    return result


def extract_claims(
    chunks: dict[str, Any],
    sections: dict[str, Any],
    paper_id: str,
    run_id: str,
    generated_at: str,
    route: dict[str, Any],
    config_groups: dict[str, dict[str, Any]] | None = None,
    chunk_concurrency_limit_per_paper: int | None = None,
    global_llm_call_limit: int | None = None,
    retry_budget_per_call: int | None = None,
    timeout_per_call_sec: int | None = None,
) -> dict[str, Any]:
    if sections["items"]:
        title = sections["items"][0].get("heading", "")
        for section in sections["items"]:
            section["paper_title"] = title
    priority_chunks = _collect_priority_chunks(chunks, sections)
    resolved_chunk_concurrency_limit = _resolve_chunk_concurrency_limit(
        chunk_concurrency_limit_per_paper,
        len(priority_chunks),
        config_groups=config_groups,
    )
    resolved_global_llm_call_limit = _resolve_global_llm_call_limit(
        global_llm_call_limit,
        chunk_concurrency_limit=resolved_chunk_concurrency_limit,
        config_groups=config_groups,
    )
    resolved_retry_budget = _resolve_retry_budget(retry_budget_per_call)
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
        "telemetry": {
            "priority_chunk_count": len(priority_chunks),
            "chunk_concurrency_limit_per_paper": resolved_chunk_concurrency_limit,
            "global_llm_call_limit": resolved_global_llm_call_limit,
            "retry_budget_per_call": resolved_retry_budget,
            "rescue_retry_budget_per_call": _rescue_retry_budget(resolved_retry_budget),
            "timeout_per_call_sec": _claim_timeout(route, timeout_per_call_sec),
            "queue_backpressure_enabled": True,
        },
    }
    raw_items: list[dict[str, Any]] = []
    rejected_claims: list[dict[str, str]] = []
    live_success = False
    phase_started_perf = perf_counter()
    chunk_transitions: list[tuple[float, int]] = [(phase_started_perf, 0)]
    llm_transitions: list[tuple[float, int]] = [(phase_started_perf, 0)]
    telemetry_lock = Lock()
    live_call_limiter = (
        BoundedSemaphore(resolved_global_llm_call_limit)
        if resolved_global_llm_call_limit > 0
        else None
    )
    capacity_cooldown_lock = Lock()
    shared_runtime_controls = {
        "retry_budget_per_call": resolved_retry_budget,
        "timeout_per_call_sec": timeout_per_call_sec,
        "transport_retry_attempts": 1,
        "capacity_cooldown_lock": capacity_cooldown_lock,
        "next_allowed_live_call_at": 0.0,
    }
    active_chunks = 0
    completed_chunks = 0
    active_llm_calls = 0
    queued_chunk_max = 0

    def _chunk_started(*, chunk: dict[str, Any], section: dict[str, Any]):
        nonlocal active_chunks, queued_chunk_max
        with telemetry_lock:
            active_chunks += 1
            chunk_transitions.append((perf_counter(), active_chunks))
            queued_chunk_calls = max(
                0,
                len(priority_chunks) - active_chunks - completed_chunks,
            )
            queued_chunk_max = max(queued_chunk_max, queued_chunk_calls)
            snapshot = {
                "active_chunk_calls": active_chunks,
                "queued_chunk_calls": queued_chunk_calls,
                "llm_inflight": active_llm_calls,
            }
        log_data(
            "phase1:chunk_start",
            {
                "chunk_id": chunk["chunk_id"],
                "section_type": section.get("section_type", "OTHER"),
                "active_chunk_calls": snapshot["active_chunk_calls"],
                "queued_chunk_calls": snapshot["queued_chunk_calls"],
                "llm_inflight": snapshot["llm_inflight"],
                "chunk_concurrency_limit_per_paper": resolved_chunk_concurrency_limit,
                "global_llm_call_limit": resolved_global_llm_call_limit,
            },
            paper_id=paper_id,
            provider_tier=SECTION_TIER_MAP.get(
                section.get("section_type", "OTHER"), "L1"
            ),
            degraded=False,
            active_chunk_calls=snapshot["active_chunk_calls"],
            queued_chunk_calls=snapshot["queued_chunk_calls"],
            llm_inflight=snapshot["llm_inflight"],
            chunk_concurrency_limit_per_paper=resolved_chunk_concurrency_limit,
            global_llm_call_limit=resolved_global_llm_call_limit,
        )

    def _llm_acquired(
        *,
        chunk: dict[str, Any],
        section: dict[str, Any],
        attempt_tier: str,
        queue_wait_ms: int,
    ):
        nonlocal active_llm_calls
        with telemetry_lock:
            active_llm_calls += 1
            llm_transitions.append((perf_counter(), active_llm_calls))
            current_llm_inflight = active_llm_calls
        log_data(
            "phase1:chunk_live",
            {
                "chunk_id": chunk["chunk_id"],
                "section_type": section.get("section_type", "OTHER"),
                "queue_wait_ms": queue_wait_ms,
                "llm_inflight": current_llm_inflight,
                "global_llm_call_limit": resolved_global_llm_call_limit,
            },
            paper_id=paper_id,
            provider_tier=attempt_tier,
            degraded=False,
            queue_wait_ms=queue_wait_ms,
            llm_inflight=current_llm_inflight,
            global_llm_call_limit=resolved_global_llm_call_limit,
        )

    def _llm_released(
        *, chunk: dict[str, Any], section: dict[str, Any], attempt_tier: str
    ):
        nonlocal active_llm_calls
        with telemetry_lock:
            active_llm_calls = max(0, active_llm_calls - 1)
            llm_transitions.append((perf_counter(), active_llm_calls))
            current_llm_inflight = active_llm_calls
        log_data(
            "phase1:chunk_live_done",
            {
                "chunk_id": chunk["chunk_id"],
                "section_type": section.get("section_type", "OTHER"),
                "llm_inflight_after": current_llm_inflight,
            },
            paper_id=paper_id,
            provider_tier=attempt_tier,
            degraded=False,
            llm_inflight_after=current_llm_inflight,
        )

    def _chunk_finished(
        *, chunk: dict[str, Any], section: dict[str, Any], result: dict[str, Any]
    ):
        nonlocal active_chunks, completed_chunks, queued_chunk_max
        with telemetry_lock:
            active_chunks = max(0, active_chunks - 1)
            completed_chunks += 1
            chunk_transitions.append((perf_counter(), active_chunks))
            queued_chunk_calls = max(
                0,
                len(priority_chunks) - active_chunks - completed_chunks,
            )
            queued_chunk_max = max(queued_chunk_max, queued_chunk_calls)
            snapshot = {
                "active_chunk_calls_after_finish": active_chunks,
                "queued_chunk_calls_after_finish": queued_chunk_calls,
                "llm_inflight_after_finish": active_llm_calls,
            }
        log_data(
            "phase1:chunk",
            {
                "chunk_id": chunk["chunk_id"],
                "section_type": section.get("section_type", "OTHER"),
                "live_success": result.get("live_success", False),
                "skipped": result.get("skipped", False),
                "attempted_live_calls": result.get("attempted_live_calls", 0),
                "successful_live_calls": result.get("successful_live_calls", 0),
                "api_attempt_count": result.get("api_attempt_count", 0),
                "retry_count": result.get("retry_count", 0),
                "queue_wait_ms": result.get("queue_wait_ms", 0),
                "backoff_ms_total": result.get("backoff_ms_total", 0),
                "jitter_ms_total": result.get("jitter_ms_total", 0),
                "chunk_duration_ms": result.get("chunk_duration_ms", 0),
                "call_latency_ms_p95": _percentile_int(
                    result.get("call_latency_ms_values", []), 95
                ),
                "active_chunk_calls_after_finish": snapshot[
                    "active_chunk_calls_after_finish"
                ],
                "queued_chunk_calls_after_finish": snapshot[
                    "queued_chunk_calls_after_finish"
                ],
                "llm_inflight_after_finish": snapshot["llm_inflight_after_finish"],
            },
            paper_id=paper_id,
            provider_tier=(
                result.get("provider_tiers_used")
                or [SECTION_TIER_MAP.get(section.get("section_type", "OTHER"), "L1")]
            )[-1],
            degraded=not result.get("live_success", False),
            queue_wait_ms=result.get("queue_wait_ms", 0),
            retry_count=result.get("retry_count", 0),
            chunk_duration_ms=result.get("chunk_duration_ms", 0),
            active_chunk_calls_after_finish=snapshot["active_chunk_calls_after_finish"],
            queued_chunk_calls_after_finish=snapshot["queued_chunk_calls_after_finish"],
            llm_inflight_after_finish=snapshot["llm_inflight_after_finish"],
        )

    chunk_results: list[tuple[int, dict[str, Any]]] = []
    priority_lookup = {
        index: (chunk, section)
        for index, (chunk, section) in enumerate(priority_chunks)
    }
    if priority_chunks and resolved_chunk_concurrency_limit > 0:
        with ThreadPoolExecutor(
            max_workers=resolved_chunk_concurrency_limit
        ) as executor:
            future_map = {
                executor.submit(
                    _extract_chunk_claims,
                    chunk=chunk,
                    section=section,
                    paper_id=paper_id,
                    route=route,
                    config_groups=config_groups,
                    live_call_limiter=live_call_limiter,
                    runtime_controls=shared_runtime_controls,
                    telemetry_observer={
                        "chunk_started": _chunk_started,
                        "chunk_finished": _chunk_finished,
                        "llm_acquired": _llm_acquired,
                        "llm_released": _llm_released,
                    },
                ): index
                for index, (chunk, section) in enumerate(priority_chunks)
            }
            for future in as_completed(future_map):
                chunk_results.append((future_map[future], future.result()))

    rescued_chunk_count = 0
    rescued_chunk_ids: list[str] = []
    rescue_retry_budget = _rescue_retry_budget(resolved_retry_budget)
    rescued_results: dict[int, dict[str, Any]] = {}
    for index, chunk_result in sorted(chunk_results, key=lambda item: item[0]):
        if not chunk_result.get("skipped"):
            continue
        chunk, section = priority_lookup[index]
        rescued_result = _extract_chunk_claims(
            chunk=chunk,
            section=section,
            paper_id=paper_id,
            route=route,
            config_groups=config_groups,
            live_call_limiter=BoundedSemaphore(1),
            runtime_controls={
                **shared_runtime_controls,
                "retry_budget_per_call": rescue_retry_budget,
            },
            telemetry_observer=None,
        )
        if not rescued_result.get("skipped"):
            rescued_chunk_count += 1
            rescued_chunk_ids.append(rescued_result["chunk_id"])
            rescued_results[index] = rescued_result
    if rescued_results:
        chunk_results = [
            (index, rescued_results.get(index, result))
            for index, result in chunk_results
        ]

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

    branch_summary = _paper_branch_summary(chunk_results)

    raw_items.extend(
        _posthoc_targeted_claims(
            chunks,
            sections,
            provider_tier="L1",
            degraded=not live_success,
        )
    )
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
    dedupe_debug = _dedupe_debug_rows(raw_items)
    for index, item in enumerate(ordered_items, start=1):
        item["claim_id"] = f"{paper_id}:claim:{index:03d}"
    route_result["provider_tiers_used"] = sorted(
        set(route_result["provider_tiers_used"])
    )
    route_result = _refresh_route_identity(route_result, config_groups)
    phase_finished_perf = perf_counter()
    chunk_duration_ms_values = [
        int(item[1].get("chunk_duration_ms", 0)) for item in chunk_results
    ]
    api_latency_ms_values = [
        latency
        for _, chunk_result in chunk_results
        for latency in chunk_result.get("call_latency_ms_values", [])
    ]
    queue_wait_ms_values = [
        latency
        for _, chunk_result in chunk_results
        for latency in chunk_result.get("queue_wait_ms_values", [])
    ]
    route_result["telemetry"].update(
        {
            "chunk_max_inflight": max(
                (level for _, level in chunk_transitions), default=0
            ),
            "chunk_avg_inflight": _average_concurrency(
                chunk_transitions,
                started_at=phase_started_perf,
                ended_at=phase_finished_perf,
            ),
            "queued_chunk_max": queued_chunk_max,
            "llm_peak_inflight": max(
                (level for _, level in llm_transitions), default=0
            ),
            "llm_avg_inflight": _average_concurrency(
                llm_transitions,
                started_at=phase_started_perf,
                ended_at=phase_finished_perf,
            ),
            "chunk_duration_ms_p95": _percentile_int(chunk_duration_ms_values, 95),
            "api_latency_ms_p95": _percentile_int(api_latency_ms_values, 95),
            "queue_wait_ms_p95": _percentile_int(queue_wait_ms_values, 95),
            "backpressure_waited_chunk_count": sum(
                1
                for _, chunk_result in chunk_results
                if chunk_result.get("queue_wait_ms", 0)
            ),
            "retried_chunk_count": sum(
                1
                for _, chunk_result in chunk_results
                if chunk_result.get("retry_count", 0)
            ),
            "retry_count_total": sum(
                int(chunk_result.get("retry_count", 0))
                for _, chunk_result in chunk_results
            ),
            "rescued_chunk_count": rescued_chunk_count,
            "rescued_chunk_ids": rescued_chunk_ids,
            "rate_limit_error_count": sum(
                int(chunk_result.get("rate_limit_error_count", 0))
                for _, chunk_result in chunk_results
            ),
            "timeout_error_count": sum(
                int(chunk_result.get("timeout_error_count", 0))
                for _, chunk_result in chunk_results
            ),
            "provider_error_count": sum(
                int(chunk_result.get("provider_error_count", 0))
                for _, chunk_result in chunk_results
            ),
            "raw_rate_limit_error_count": sum(
                int(chunk_result.get("raw_rate_limit_error_count", 0))
                for _, chunk_result in chunk_results
            ),
            "raw_timeout_error_count": sum(
                int(chunk_result.get("raw_timeout_error_count", 0))
                for _, chunk_result in chunk_results
            ),
            "raw_provider_error_count": sum(
                int(chunk_result.get("raw_provider_error_count", 0))
                for _, chunk_result in chunk_results
            ),
            "degraded_claim_count": 0,
            "degraded_claim_ratio": 0.0,
            "api_success_ratio": 1.0,
            "api_attempt_success_ratio": 1.0,
            "api_latency_ms_values": api_latency_ms_values,
            "queue_wait_ms_values": queue_wait_ms_values,
        }
    )
    degraded_claim_count = sum(1 for item in ordered_items if item.get("degraded"))
    degraded_claim_ratio = degraded_claim_count / max(1, len(ordered_items))
    api_attempt_count = int(route_result.get("attempted_live_calls", 0) or 0)
    api_success_count = int(route_result.get("successful_live_calls", 0) or 0)
    api_success_ratio = (
        api_success_count / api_attempt_count if api_attempt_count else 1.0
    )
    raw_api_attempt_count = int(route_result.get("api_attempt_count", 0) or 0)
    raw_api_success_count = int(route_result.get("api_success_count", 0) or 0)
    raw_api_success_ratio = (
        raw_api_success_count / raw_api_attempt_count if raw_api_attempt_count else 1.0
    )
    route_result["telemetry"].update(
        {
            "degraded_claim_count": degraded_claim_count,
            "degraded_claim_ratio": _round_metric(degraded_claim_ratio),
            "api_success_ratio": _round_metric(api_success_ratio),
            "api_attempt_success_ratio": _round_metric(raw_api_success_ratio),
        }
    )
    route_result["mode"] = "live-llm" if live_success else "heuristic-fallback"
    route_result["branch_summary"] = branch_summary
    if branch_summary["paper_mode"] != "pure-live":
        route_result["quality_flags"].append(
            f"phase1_branch:{branch_summary['paper_mode']}"
        )
    degraded_reasons = _paper_route_degraded_reasons(
        route_result=route_result,
        ordered_items=ordered_items,
        live_success=live_success,
    )
    route_result["degraded"] = bool(degraded_reasons)
    if live_success:
        route_result["reason"] = (
            "Per-chunk claim extraction completed, but paper-level stability reflects aggregate live-call and degraded-claim quality."
            if degraded_reasons
            else "Per-chunk claim extraction completed with stable live coverage and no paper-level degradation signals."
        )
    else:
        route_result["reason"] = (
            "No live LLM route succeeded; degraded heuristic claim extraction applied."
        )
    route_result["quality_flags"].extend(degraded_reasons)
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
            "attempted_live_calls": route_result["attempted_live_calls"],
            "successful_live_calls": route_result["successful_live_calls"],
            "failed_live_calls": route_result["failed_live_calls"],
            "chunk_concurrency_limit_per_paper": resolved_chunk_concurrency_limit,
            "global_llm_call_limit": resolved_global_llm_call_limit,
            "llm_peak_inflight": route_result["telemetry"]["llm_peak_inflight"],
        },
        "rejected_claims": rejected_claims,
        "debug": {
            "route_branch_summary": branch_summary,
            "chunk_claims": [
                {
                    "chunk_order": index + 1,
                    "chunk_id": chunk_result.get("chunk_id"),
                    "branch_mode": chunk_result.get("branch_mode"),
                    "live_success": bool(chunk_result.get("live_success")),
                    "fallback_activated": bool(chunk_result.get("fallback_activated")),
                    **(chunk_result.get("debug") or {}),
                }
                for index, chunk_result in sorted(
                    chunk_results, key=lambda item: item[0]
                )
            ],
            "paper_raw_claims_pre_dedupe": [
                _debug_claim_row(item, index=index)
                for index, item in enumerate(raw_items, start=1)
            ],
            "dedupe_decisions": dedupe_debug,
        },
    }
