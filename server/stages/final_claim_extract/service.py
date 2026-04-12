from __future__ import annotations

from typing import Any

from server.stages.final_claim_extract.claim_normalization import (
    build_claim_normalization_outputs,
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
    ) -> dict[str, list[dict[str, Any]]]:
        wide_recall = build_wide_recall_outputs(
            run_id=run_id, fused_chunks=fused_chunks
        )
        normalization = build_claim_normalization_outputs(
            run_id=run_id,
            papers=papers,
            raw_claims=wide_recall["raw_claims_wide_recall"],
            mentions=wide_recall["entity_mentions_wide_recall"],
        )
        review = build_review_outputs(
            run_id=run_id,
            paper_profiles=normalization["paper_profiles_document_typing"],
            normalized_claims=normalization["normalized_claims_claim_normalization"],
            evidence_candidates=wide_recall["evidence_candidates_wide_recall"],
            entity_links=normalization[
                "entity_registry_claim_links_claim_normalization"
            ],
        )
        dedup = build_semantic_deduplication_outputs(
            run_id=run_id,
            reviewed_claims=review["reviewed_claims_review_application"],
            reviewed_evidences=review["reviewed_evidences_review_application"],
            final_release_checks=review["final_release_checks_review_application"],
        )
        return {**wide_recall, **normalization, **review, **dedup}
