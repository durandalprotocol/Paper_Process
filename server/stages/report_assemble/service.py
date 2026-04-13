from __future__ import annotations

from typing import Any

from server.stages.report_assemble.claim_cluster_building import build_claim_clusters
from server.stages.report_assemble.comparison_matrix_building import (
    build_comparison_matrix,
)
from server.stages.report_assemble.controversy_report_writing import (
    build_controversy_reports,
)
from server.stages.report_assemble.final_report_assembly import build_final_report
from server.stages.report_assemble.representative_claim_writing import (
    build_cluster_details,
)
from server.stages.report_assemble.topic_group_building import (
    build_topic_tension_groups,
)


class ReportAssembleService:
    def run(
        self,
        *,
        run_id: str,
        papers: list[dict[str, Any]],
        final_claim_extract_outputs: dict[str, list[dict[str, Any]]],
        claim_relation_outputs: dict[str, list[dict[str, Any]]],
    ) -> dict[str, list[dict[str, Any]]]:
        clusters = build_claim_clusters(
            run_id=run_id,
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
            relations=claim_relation_outputs[
                "cross_paper_relations_cross_paper_relation_judgement"
            ],
            confidence_scores=claim_relation_outputs[
                "confidence_scores_confidence_propagation"
            ],
        )
        details = build_cluster_details(
            run_id=run_id,
            clusters=clusters["claim_clusters_claim_cluster_building"],
            cluster_members=clusters["cluster_members"],
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
            final_evidences=final_claim_extract_outputs[
                "final_evidences_semantic_deduplication"
            ],
            confidence_scores=claim_relation_outputs[
                "confidence_scores_confidence_propagation"
            ],
        )
        matrix = build_comparison_matrix(
            run_id=run_id,
            papers=papers,
            clusters=clusters["claim_clusters_claim_cluster_building"],
            cluster_members=clusters["cluster_members"],
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
            relations=claim_relation_outputs[
                "cross_paper_relations_cross_paper_relation_judgement"
            ],
            confidence_scores=claim_relation_outputs[
                "confidence_scores_confidence_propagation"
            ],
        )
        controversies = build_controversy_reports(
            run_id=run_id,
            clusters=clusters["claim_clusters_claim_cluster_building"],
            cluster_details=details["cluster_details_representative_claim_writing"],
            cluster_members=clusters["cluster_members"],
            relations=claim_relation_outputs[
                "cross_paper_relations_cross_paper_relation_judgement"
            ],
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
            final_evidences=final_claim_extract_outputs[
                "final_evidences_semantic_deduplication"
            ],
        )
        topic_groups = build_topic_tension_groups(
            run_id=run_id,
            clusters=clusters["claim_clusters_claim_cluster_building"],
            cluster_members=clusters["cluster_members"],
            cluster_details=details["cluster_details_representative_claim_writing"],
            relations=claim_relation_outputs[
                "cross_paper_relations_cross_paper_relation_judgement"
            ],
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
        )
        report = build_final_report(
            run_id=run_id,
            papers=papers,
            clusters=clusters["claim_clusters_claim_cluster_building"],
            cluster_members=clusters["cluster_members"],
            cluster_details=details["cluster_details_representative_claim_writing"],
            matrix_rows=matrix["comparison_matrix_comparison_matrix_building"],
            controversies=controversies[
                "controversy_reports_controversy_report_writing"
            ],
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
            final_evidences=final_claim_extract_outputs[
                "final_evidences_semantic_deduplication"
            ],
            confidence_scores=claim_relation_outputs[
                "confidence_scores_confidence_propagation"
            ],
            topic_groups=topic_groups,
        )
        return {**clusters, **details, **matrix, **controversies, **report}
