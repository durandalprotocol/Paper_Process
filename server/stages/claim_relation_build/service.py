from __future__ import annotations

from typing import Any

from server.stages.claim_relation_build.confidence_propagation import (
    build_confidence_outputs,
)
from server.stages.claim_relation_build.cross_paper_relation_judgement import (
    build_cross_paper_relations,
)
from server.stages.claim_relation_build.feedback_orchestration import (
    build_feedback_orchestration_outputs,
)
from server.stages.claim_relation_build.graph_construction import build_graph_outputs
from server.stages.claim_relation_build.provider_gateway import (
    build_claim_relation_provider_context,
)


class ClaimRelationBuildService:
    def run(
        self,
        *,
        run_id: str,
        papers: list[dict[str, Any]],
        final_claim_extract_outputs: dict[str, list[dict[str, Any]]],
        coverage_gaps: list[dict[str, Any]],
        cross_source_flags: list[dict[str, Any]],
        authoritative_relations: list[dict[str, Any]] | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        provider_context = build_claim_relation_provider_context()
        graph = build_graph_outputs(
            run_id=run_id,
            papers=papers,
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
            final_evidences=final_claim_extract_outputs[
                "final_evidences_semantic_deduplication"
            ],
            entity_registry=final_claim_extract_outputs[
                "entity_registry_claim_normalization"
            ],
            entity_links=final_claim_extract_outputs[
                "entity_registry_claim_links_claim_normalization"
            ],
        )
        if authoritative_relations is None:
            relations = build_cross_paper_relations(
                run_id=run_id,
                graph_nodes=graph["graph_nodes_graph_construction"],
                graph_edges=graph["graph_edges_graph_construction"],
                final_claims=final_claim_extract_outputs[
                    "final_claims_semantic_deduplication"
                ],
                final_evidences=final_claim_extract_outputs[
                    "final_evidences_semantic_deduplication"
                ],
                claim_vectors=final_claim_extract_outputs[
                    "claim_vectors_embedding_cluster_recall"
                ],
                provider_context=provider_context,
            )
        else:
            relations = {
                "cross_paper_relations_cross_paper_relation_judgement": [
                    dict(row) for row in authoritative_relations
                ],
                "cross_paper_relation_judgement_failures": [],
            }
        confidence = build_confidence_outputs(
            run_id=run_id,
            graph_nodes=graph["graph_nodes_graph_construction"],
            graph_edges=graph["graph_edges_graph_construction"],
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
            final_evidences=final_claim_extract_outputs[
                "final_evidences_semantic_deduplication"
            ],
            relations=relations["cross_paper_relations_cross_paper_relation_judgement"],
        )
        feedback = build_feedback_orchestration_outputs(
            run_id=run_id,
            graph_nodes=graph["graph_nodes_graph_construction"],
            graph_edges=graph["graph_edges_graph_construction"],
            relations=relations["cross_paper_relations_cross_paper_relation_judgement"],
            confidence_scores=confidence["confidence_scores_confidence_propagation"],
            coverage_gaps=coverage_gaps,
            cross_source_flags=cross_source_flags,
        )
        return {**graph, **relations, **confidence, **feedback}
