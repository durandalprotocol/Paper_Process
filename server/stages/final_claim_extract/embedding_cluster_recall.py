from __future__ import annotations

from collections import defaultdict
import math
import re
from typing import Any

from server.core.stable_ids import stable_uuid
from server.stages.final_claim_extract.claim_semantics import canonical_claim_surface


def build_embedding_cluster_recall_outputs(
    *,
    run_id: str,
    raw_claims: list[dict[str, Any]],
    fused_chunks: list[dict[str, Any]],
    evidence_candidates: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    chunk_by_id = {str(row.get("chunk_id") or ""): row for row in fused_chunks}
    evidence_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for evidence in evidence_candidates:
        evidence_by_claim[str(evidence.get("raw_claim_id") or "")].append(evidence)

    claim_vectors: list[dict[str, Any]] = []
    intra_clusters: list[dict[str, Any]] = []
    intra_cluster_members: list[dict[str, Any]] = []
    cross_clusters: list[dict[str, Any]] = []
    cross_cluster_members: list[dict[str, Any]] = []
    intra_arbitration_log: list[dict[str, Any]] = []
    cross_arbitration_log: list[dict[str, Any]] = []
    cluster_recalls: list[dict[str, Any]] = []
    coverage_gaps: list[dict[str, Any]] = []
    supplement_extractions: list[dict[str, Any]] = []

    signature_by_raw_claim: dict[str, str] = {}
    embedding_by_raw_claim: dict[str, list[float]] = {}
    raw_claims_by_paper_and_signature: dict[tuple[str, str], list[dict[str, Any]]] = (
        defaultdict(list)
    )
    raw_claims_by_signature: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for raw_claim in raw_claims:
        raw_claim_id = str(raw_claim.get("raw_claim_id") or "")
        claim_text = str(raw_claim.get("claim_text") or "")
        signature = _claim_signature(raw_claim)
        embedding = _build_embedding(claim_text)
        signature_by_raw_claim[raw_claim_id] = signature
        embedding_by_raw_claim[raw_claim_id] = embedding
        raw_claims_by_paper_and_signature[
            (str(raw_claim.get("paper_id") or ""), signature)
        ].append(raw_claim)
        raw_claims_by_signature[signature].append(raw_claim)
        claim_vectors.append(
            {
                "id": stable_uuid("claim_vector", raw_claim_id),
                "run_id": run_id,
                "raw_claim_id": raw_claim_id,
                "embedding": embedding,
                "embedding_model": "deterministic_semantic_hash_v1",
                "vector_version": "v1",
            }
        )

    intra_index_by_paper: dict[str, int] = defaultdict(int)
    for (paper_id, signature), claims in sorted(
        raw_claims_by_paper_and_signature.items()
    ):
        intra_index_by_paper[paper_id] += 1
        intra_cluster_id = stable_uuid("intra_cluster", paper_id, signature)
        intra_clusters.append(
            {
                "intra_cluster_id": intra_cluster_id,
                "run_id": run_id,
                "paper_id": paper_id,
                "cluster_index": intra_index_by_paper[paper_id],
                "signature": signature,
            }
        )
        centroid = _centroid(
            [
                embedding_by_raw_claim[str(row.get("raw_claim_id") or "")]
                for row in claims
            ]
        )
        for claim in claims:
            raw_claim_id = str(claim.get("raw_claim_id") or "")
            intra_cluster_members.append(
                {
                    "intra_cluster_id": intra_cluster_id,
                    "raw_claim_id": raw_claim_id,
                    "similarity_to_centroid": round(
                        _cosine_similarity(
                            embedding_by_raw_claim[raw_claim_id], centroid
                        ),
                        3,
                    ),
                }
            )
            intra_arbitration_log.append(
                {
                    "log_id": stable_uuid(
                        "intra_arbitration_log", intra_cluster_id, raw_claim_id
                    ),
                    "run_id": run_id,
                    "cluster_id": intra_cluster_id,
                    "raw_claim_id": raw_claim_id,
                    "decision": "kept_in_cluster",
                    "reason": f"paper_signature={signature}",
                }
            )

    cross_cluster_index = 0
    for signature, claims in sorted(raw_claims_by_signature.items()):
        paper_ids = {str(row.get("paper_id") or "") for row in claims}
        if len(paper_ids) < 2:
            continue
        cross_cluster_index += 1
        cross_cluster_id = stable_uuid("cross_cluster", signature)
        cross_clusters.append(
            {
                "cross_cluster_id": cross_cluster_id,
                "run_id": run_id,
                "cluster_index": cross_cluster_index,
                "cluster_type": _cross_cluster_type(claims),
                "signature": signature,
            }
        )
        centroid = _centroid(
            [
                embedding_by_raw_claim[str(row.get("raw_claim_id") or "")]
                for row in claims
            ]
        )
        for claim in claims:
            raw_claim_id = str(claim.get("raw_claim_id") or "")
            cross_cluster_members.append(
                {
                    "cross_cluster_id": cross_cluster_id,
                    "raw_claim_id": raw_claim_id,
                    "similarity_to_centroid": round(
                        _cosine_similarity(
                            embedding_by_raw_claim[raw_claim_id], centroid
                        ),
                        3,
                    ),
                }
            )
            cross_arbitration_log.append(
                {
                    "log_id": stable_uuid(
                        "cross_arbitration_log", cross_cluster_id, raw_claim_id
                    ),
                    "run_id": run_id,
                    "cluster_id": cross_cluster_id,
                    "raw_claim_id": raw_claim_id,
                    "decision": "kept_in_cross_cluster",
                    "reason": f"shared_signature={signature}",
                }
            )
            cluster_recalls.append(
                {
                    "recall_id": stable_uuid(
                        "cluster_recall",
                        cross_cluster_id,
                        "raw_claim",
                        raw_claim_id,
                    ),
                    "run_id": run_id,
                    "cross_cluster_id": cross_cluster_id,
                    "source_type": "raw_claim",
                    "source_id": raw_claim_id,
                    "recall_type": "semantic_peer_claim",
                    "score": round(
                        _cosine_similarity(
                            embedding_by_raw_claim[raw_claim_id], centroid
                        ),
                        3,
                    ),
                    "content_snapshot": {
                        "claim_text": claim.get("claim_text"),
                        "paper_id": claim.get("paper_id"),
                        "signature": signature,
                    },
                }
            )
            for evidence in evidence_by_claim.get(raw_claim_id, []):
                cluster_recalls.append(
                    {
                        "recall_id": stable_uuid(
                            "cluster_recall",
                            cross_cluster_id,
                            "evidence_candidate",
                            str(evidence.get("evidence_id") or ""),
                        ),
                        "run_id": run_id,
                        "cross_cluster_id": cross_cluster_id,
                        "source_type": "evidence_candidate",
                        "source_id": str(evidence.get("evidence_id") or ""),
                        "recall_type": "supporting_evidence",
                        "score": 0.75,
                        "content_snapshot": {
                            "content": evidence.get("content"),
                            "paper_id": evidence.get("paper_id"),
                            "raw_claim_id": raw_claim_id,
                        },
                    }
                )

    claims_by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for raw_claim in raw_claims:
        claims_by_paper[str(raw_claim.get("paper_id") or "")].append(raw_claim)

    for paper_id, claims in sorted(claims_by_paper.items()):
        distinct_signatures = {
            signature_by_raw_claim[str(row.get("raw_claim_id") or "")] for row in claims
        }
        if len(distinct_signatures) <= 1:
            gap_id = stable_uuid("coverage_gap", paper_id, sorted(distinct_signatures))
            chunk_ids = [str(row.get("chunk_id") or "") for row in claims]
            target_area = "single_signature_claim_surface"
            evidence_hint = {
                "claim_ids": [str(row.get("raw_claim_id") or "") for row in claims],
                "chunk_ids": chunk_ids,
                "supporting_chunks": [
                    chunk_by_id.get(chunk_id, {}).get("chunk_text")
                    for chunk_id in chunk_ids
                ],
            }
            coverage_gaps.append(
                {
                    "gap_id": gap_id,
                    "run_id": run_id,
                    "paper_id": paper_id,
                    "gap_type": "coverage_sparse_same_signature",
                    "target_area": target_area,
                    "evidence_hint": evidence_hint,
                    "severity": "high" if len(claims) <= 1 else "medium",
                }
            )
            for claim in claims:
                supplement_extractions.append(
                    {
                        "supplement_id": stable_uuid(
                            "supplement_extraction",
                            gap_id,
                            str(claim.get("raw_claim_id") or ""),
                        ),
                        "run_id": run_id,
                        "gap_id": gap_id,
                        "raw_claim_id": str(claim.get("raw_claim_id") or ""),
                        "note": "candidate supporting claim retained for targeted recall follow-up",
                    }
                )

    return {
        "claim_vectors_embedding_cluster_recall": claim_vectors,
        "intra_clusters_embedding_cluster_recall": intra_clusters,
        "intra_cluster_members_embedding_cluster_recall": intra_cluster_members,
        "cross_clusters_embedding_cluster_recall": cross_clusters,
        "cross_cluster_members_embedding_cluster_recall": cross_cluster_members,
        "intra_arbitration_log_embedding_cluster_recall": intra_arbitration_log,
        "cross_arbitration_log_embedding_cluster_recall": cross_arbitration_log,
        "cluster_recalls_embedding_cluster_recall": cluster_recalls,
        "coverage_gaps_embedding_cluster_recall": coverage_gaps,
        "supplement_extractions_embedding_cluster_recall": supplement_extractions,
    }


def _claim_signature(raw_claim: dict[str, Any]) -> str:
    claim_text = canonical_claim_surface(str(raw_claim.get("claim_text") or "")).lower()
    normalized = re.sub(r"[^a-z0-9\s]", " ", claim_text)
    normalized = " ".join(normalized.split())
    anchors = []
    for token in (
        "hba1c",
        "hemoglobin a1c",
        "target",
        "goal",
        "individualized",
        "personalized",
        "intensive",
        "frailty",
        "microvascular",
        "macrovascular",
        "cardiovascular",
        "mortality",
        "older adults",
        "veterans",
    ):
        if token in normalized:
            anchors.append(token.replace(" ", "_"))
    direction = str(raw_claim.get("direction") or "neutral")
    claim_type = str(raw_claim.get("claim_type") or "finding")
    if not anchors:
        anchors = normalized.split()[:4]
    return "|".join([claim_type, direction, *anchors[:4]])


def _build_embedding(claim_text: str) -> list[float]:
    lowered = claim_text.lower()
    token_sets = (
        ("hba1c", "hemoglobin a1c", "a1c"),
        ("microvascular", "macrovascular", "cardiovascular", "mortality"),
        ("intensive", "intensified", "strict"),
        ("individualized", "individualised", "personalized", "personalised"),
        ("target", "goal", "goals"),
        ("older adults", "veterans", "frailty", "elderly"),
        ("should", "recommend", "recommended", "guidance"),
        ("reduced", "increased", "benefit", "risk", "lower", "higher"),
    )
    return [
        round(
            sum(1.0 for token in tokens if token in lowered) / max(1, len(tokens)),
            6,
        )
        for tokens in token_sets
    ]


def _centroid(vectors: list[list[float]]) -> list[float]:
    if not vectors:
        return [0.0] * 8
    width = len(vectors[0])
    return [
        round(sum(vector[index] for vector in vectors) / len(vectors), 6)
        for index in range(width)
    ]


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    numerator = sum(l * r for l, r in zip(left, right, strict=False))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return numerator / (left_norm * right_norm)


def _cross_cluster_type(claims: list[dict[str, Any]]) -> str:
    directions = {str(row.get("direction") or "") for row in claims}
    return "mixed_direction" if len(directions) > 1 else "aligned_direction"
