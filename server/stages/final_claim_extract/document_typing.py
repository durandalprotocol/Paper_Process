from __future__ import annotations

from collections import defaultdict
from typing import Any

from server.core.stable_ids import stable_uuid


def build_document_typing_outputs(
    *,
    run_id: str,
    papers: list[dict[str, Any]],
    fused_chunks: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    chunks_by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for chunk in sorted(fused_chunks, key=_fused_chunk_sort_key):
        paper_id = str(chunk.get("paper_id") or "")
        if paper_id:
            chunks_by_paper[paper_id].append(chunk)

    paper_profiles: list[dict[str, Any]] = []
    for paper in papers:
        paper_id = str(paper.get("paper_id") or "")
        paper_chunks = chunks_by_paper.get(paper_id, [])
        paper_genre = _paper_genre(
            title=str(paper.get("title") or ""),
            abstract=str(paper.get("abstract") or ""),
            fused_chunks=paper_chunks,
            source_basis=str(paper.get("source_basis") or ""),
        )
        paper_primary_evidence_mode = _paper_primary_evidence_mode(
            fused_chunks=paper_chunks,
            source_basis=str(paper.get("source_basis") or ""),
        )
        paper_profiles.append(
            {
                "paper_profile_id": stable_uuid("paper_profile", paper_id),
                "run_id": run_id,
                "paper_id": paper_id,
                "paper_genre": paper_genre,
                "paper_primary_evidence_mode": paper_primary_evidence_mode,
                "allowed_final_claim_roles": _allowed_final_claim_roles(paper_genre),
                "background_claim_policy": "retain_as_context",
                "typing_confidence": _typing_confidence(
                    paper_chunks=paper_chunks,
                    source_basis=str(paper.get("source_basis") or ""),
                ),
                "typing_notes": {
                    "title": paper.get("title"),
                    "source_basis": paper.get("source_basis"),
                    "paper_primary_evidence_mode": paper_primary_evidence_mode,
                    "fused_chunk_count": len(paper_chunks),
                    "genre_evidence": _genre_evidence(
                        title=str(paper.get("title") or ""),
                        abstract=str(paper.get("abstract") or ""),
                        fused_chunks=paper_chunks,
                    ),
                },
            }
        )
    return {"paper_profiles_document_typing": paper_profiles}


def _fused_chunk_sort_key(chunk: dict[str, Any]) -> tuple[str, str, str]:
    return (
        str(chunk.get("paper_id") or ""),
        f"{int(chunk.get('chunk_order') or 0):08d}",
        str(chunk.get("chunk_id") or ""),
    )


def _paper_genre(
    *, title: str, abstract: str, fused_chunks: list[dict[str, Any]], source_basis: str
) -> str:
    title_lower = title.lower()
    abstract_lower = abstract.lower()
    title_abstract = f"{title_lower} {abstract_lower}"
    chunk_corpus = " ".join(
        str(chunk.get("chunk_text") or "")[:500].lower() for chunk in fused_chunks[:20]
    )
    combined = f"{title_abstract} {chunk_corpus}"
    strong_current_study = _strong_current_study_signal(combined)
    review_like = _review_like_signal(title_abstract)
    if any(
        token in title_abstract
        for token in ("systematic review", "meta-analysis", "meta analysis")
    ):
        return "meta_analysis"
    if any(
        token in title_abstract
        for token in (
            "guidance statement",
            "consensus statement",
            "clinical practice guideline",
            "guidance update",
        )
    ):
        return "guideline"
    if any(
        token in title_abstract
        for token in (
            "commentary",
            "perspective",
            "grand rounds",
            "review article",
        )
    ):
        return "clinical_discussion"
    if review_like and not strong_current_study:
        return "clinical_discussion"
    if "follow-up" in title_abstract or "follow up" in title_abstract:
        if review_like:
            return "clinical_discussion"
        return "follow_up_study"
    if strong_current_study:
        return "rct_result"
    if source_basis.strip().lower() == "abstract_only":
        return "clinical_research"
    return "clinical_research"


def _paper_primary_evidence_mode(
    *, fused_chunks: list[dict[str, Any]], source_basis: str
) -> str:
    normalized_source_basis = source_basis.strip().lower()
    if normalized_source_basis == "abstract_only":
        return "abstract_only"
    if not fused_chunks:
        return "full_text_blocked"
    corpus = " ".join(
        str(chunk.get("chunk_text") or "").lower() for chunk in fused_chunks[:16]
    )
    section_types = {
        str(chunk.get("section_type") or "").lower() for chunk in fused_chunks
    }
    if section_types & {"results", "discussion", "conclusion", "body", "other"} and any(
        token in corpus
        for token in (
            "hazard ratio",
            "odds ratio",
            "relative risk",
            "confidence interval",
            "p=",
            "p <",
            "reduced",
            "increased",
            "no significant difference",
            "participants were",
        )
    ):
        return "structured_full_text"
    if section_types <= {"abstract", "summary", "unknown", ""}:
        return "full_text_blocked"
    return "structured_full_text"


def _allowed_final_claim_roles(paper_genre: str) -> list[str]:
    if paper_genre in {"guideline", "clinical_discussion"}:
        return []
    if paper_genre == "meta_analysis":
        return ["primary_finding"]
    return ["primary_finding"]


def _typing_confidence(
    *, paper_chunks: list[dict[str, Any]], source_basis: str
) -> float:
    if source_basis.strip().lower() == "abstract_only":
        return 0.55
    if len(paper_chunks) >= 6:
        return 0.8
    if paper_chunks:
        return 0.7
    return 0.4


def _genre_evidence(*, title: str, abstract: str, fused_chunks: list[dict[str, Any]]) -> list[str]:
    evidence: list[str] = []
    title_lower = title.lower()
    abstract_lower = abstract.lower()
    for token in (
        "systematic review",
        "meta-analysis",
        "guidance statement",
        "consensus statement",
        "clinical practice guideline",
        "commentary",
        "perspective",
        "review article",
        "moving practice toward evidence-based strategies",
        "randomized",
        "trial",
        "cohort",
        "follow-up",
    ):
        if token in title_lower:
            evidence.append(f"title:{token}")
        elif token in abstract_lower:
            evidence.append(f"abstract:{token}")
    for chunk in fused_chunks[:6]:
        section_type = str(chunk.get("section_type") or "").lower()
        text = str(chunk.get("chunk_text") or "").lower()
        if section_type in {"results", "discussion", "conclusion"} and any(
            token in text
            for token in ("hazard ratio", "confidence interval", "p=", "p <")
        ):
            evidence.append(f"chunk:{section_type}:result_signal")
            break
    if _review_like_signal(f"{title_lower} {abstract_lower}"):
        evidence.append("paper:review_like_signal")
    if _strong_current_study_signal(f"{title_lower} {abstract_lower}"):
        evidence.append("paper:current_study_signal")
    return evidence


def _review_like_signal(text: str) -> bool:
    return any(
        token in text
        for token in (
            "commentary",
            "perspective",
            "review article",
            "narrative review",
            "moving practice toward evidence-based strategies",
            "we here report the results of",
            "recently published randomized controlled trials",
            "results of 4 recently published randomized controlled trials",
            "evidence-based strategies",
        )
    )


def _strong_current_study_signal(text: str) -> bool:
    return any(
        token in text
        for token in (
            "we randomized",
            "we randomised",
            "participants were randomly assigned",
            "patients were randomly assigned",
            "in this trial",
            "our trial",
            "we enrolled",
            "we assigned",
            "primary outcome",
            "hazard ratio",
            "confidence interval",
            "odds ratio",
            "relative risk",
        )
    )
