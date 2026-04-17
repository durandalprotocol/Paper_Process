from __future__ import annotations

from typing import Any

from server.stages.final_claim_extract.claim_normalization import (
    build_claim_normalization_outputs,
)
from server.stages.final_claim_extract.document_typing import (
    build_document_typing_outputs,
)
from server.stages.final_claim_extract.embedding_cluster_recall import (
    build_embedding_cluster_recall_outputs,
)
from server.stages.final_claim_extract.merge_refinement import (
    build_merge_refinement_outputs,
)
from server.stages.final_claim_extract.review_application import (
    build_review_outputs,
)
from server.stages.final_claim_extract.semantic_deduplication import (
    build_semantic_deduplication_outputs,
)
from server.stages.final_claim_extract.wide_recall import build_wide_recall_outputs


class FinalClaimExtractService:
    def run(
        self,
        *,
        run_id: str,
        papers: list[dict[str, Any]],
        fused_chunks: list[dict[str, Any]],
        clean_tables: list[dict[str, Any]] | None = None,
        clean_images: list[dict[str, Any]] | None = None,
        cross_source_flags: list[dict[str, Any]] | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        wide_recall = build_wide_recall_outputs(
            run_id=run_id,
            fused_chunks=fused_chunks,
            clean_tables=clean_tables or [],
            clean_images=clean_images or [],
            cross_source_flags=cross_source_flags or [],
        )
        embedding_cluster_recall = build_embedding_cluster_recall_outputs(
            run_id=run_id,
            raw_claims=wide_recall["raw_claims_wide_recall"],
            fused_chunks=fused_chunks,
            evidence_candidates=wide_recall["evidence_candidates_wide_recall"],
        )
        merge_refinement = build_merge_refinement_outputs(
            run_id=run_id,
            raw_claims=wide_recall["raw_claims_wide_recall"],
            evidence_candidates=wide_recall["evidence_candidates_wide_recall"],
            intra_clusters=embedding_cluster_recall[
                "intra_clusters_embedding_cluster_recall"
            ],
            intra_cluster_members=embedding_cluster_recall[
                "intra_cluster_members_embedding_cluster_recall"
            ],
            cross_clusters=embedding_cluster_recall[
                "cross_clusters_embedding_cluster_recall"
            ],
            cross_cluster_members=embedding_cluster_recall[
                "cross_cluster_members_embedding_cluster_recall"
            ],
            cluster_recalls=embedding_cluster_recall[
                "cluster_recalls_embedding_cluster_recall"
            ],
        )
        document_typing = build_document_typing_outputs(
            run_id=run_id,
            papers=papers,
            fused_chunks=fused_chunks,
        )
        normalization = build_claim_normalization_outputs(
            run_id=run_id,
            paper_profiles=document_typing["paper_profiles_document_typing"],
            merged_claims=merge_refinement["merged_claims_merge_refinement"],
            mentions=wide_recall["entity_mentions_wide_recall"],
        )
        review = build_review_outputs(
            run_id=run_id,
            paper_profiles=document_typing["paper_profiles_document_typing"],
            normalized_claims=normalization["normalized_claims_claim_normalization"],
            evidence_candidates=wide_recall["evidence_candidates_wide_recall"],
            entity_links=normalization[
                "entity_registry_claim_links_claim_normalization"
            ],
            cluster_recalls=embedding_cluster_recall[
                "cluster_recalls_embedding_cluster_recall"
            ],
            coverage_gaps=embedding_cluster_recall[
                "coverage_gaps_embedding_cluster_recall"
            ],
            cross_source_flags=cross_source_flags or [],
            fused_chunks=fused_chunks,
            clean_tables=clean_tables or [],
            clean_images=clean_images or [],
        )
        dedup = build_semantic_deduplication_outputs(
            run_id=run_id,
            reviewed_claims=review["reviewed_claims_review_application"],
            reviewed_evidences=review["reviewed_evidences_review_application"],
            final_release_checks=review["final_release_checks_review_application"],
        )
        return {
            **wide_recall,
            **embedding_cluster_recall,
            **merge_refinement,
            **document_typing,
            **normalization,
            **review,
            **dedup,
        }
