import unittest

from paper_claim_graph.phase3.cluster import build_clusters
from paper_claim_graph.phase3.final_output import build_final_output


class Phase3ClusterTests(unittest.TestCase):
    def test_triage_relation_claim_does_not_enter_authoritative_cluster(self) -> None:
        manifest = {
            "papers": [
                {"paper_id": "paper-a"},
                {"paper_id": "paper-b"},
            ]
        }
        claims_by_paper = {
            "paper-a": {
                "items": [
                    {
                        "claim_id": "paper-a:final:014",
                        "claim_text": "Liraglutide produced greater weight loss than placebo in the treated cohort.",
                        "exact_quote": "Liraglutide produced greater weight loss than placebo in the treated cohort.",
                        "claim_type": "comparison",
                        "claim_role": "paper_primary_finding",
                        "paper_genre": "meta_analysis",
                        "granularity_level": "atomic",
                        "section_type": "RESULTS",
                        "source_scope": "current_paper",
                        "score": 0.923,
                        "canonical_drugs": ["liraglutide", "placebo"],
                        "direction": "positive",
                        "relation_authority_lane": "authoritative_included",
                        "relation_authority_included": True,
                        "relation_authority_phase2_reviewable": True,
                        "relation_authority_category": "authoritative_included",
                    }
                ]
            },
            "paper-b": {
                "items": [
                    {
                        "claim_id": "paper-b:final:003",
                        "claim_text": "Adults receiving liraglutide achieved clinically meaningful weight loss across the study period.",
                        "exact_quote": "Adults receiving liraglutide achieved clinically meaningful weight loss across the study period.",
                        "claim_type": "efficacy",
                        "claim_role": "paper_primary_finding",
                        "paper_genre": "meta_analysis",
                        "granularity_level": "atomic",
                        "section_type": "RESULTS",
                        "source_scope": "current_paper",
                        "score": 0.901,
                        "canonical_drugs": ["liraglutide"],
                        "direction": "positive",
                        "relation_authority_lane": "authoritative_included",
                        "relation_authority_included": True,
                        "relation_authority_phase2_reviewable": True,
                        "relation_authority_category": "authoritative_included",
                    },
                    {
                        "claim_id": "paper-b:final:012",
                        "claim_text": "South Asian adults with type 2 diabetes have a lean-fat phenotype, and liraglutide promoted weight reduction in these mixed population profiles.",
                        "exact_quote": "South Asian adults with type 2 diabetes have a lean-fat phenotype, and liraglutide promoted weight reduction in these mixed population profiles.",
                        "claim_type": "efficacy",
                        "claim_role": "paper_primary_finding",
                        "paper_genre": "meta_analysis",
                        "granularity_level": "atomic",
                        "section_type": "RESULTS",
                        "source_scope": "current_paper",
                        "score": 0.935,
                        "canonical_drugs": ["liraglutide"],
                        "direction": "positive",
                        "relation_authority_lane": "triage_reviewable",
                        "relation_authority_included": False,
                        "relation_authority_phase2_reviewable": True,
                        "relation_authority_category": "needs_authoritative_triage",
                        "relation_authority_reason": "recommendation_or_population_profile_surface",
                    },
                ]
            },
        }
        relations = {
            "items": [
                {
                    "relation_id": "relation:001",
                    "source_claim_id": "paper-a:final:014",
                    "target_claim_id": "paper-b:final:003",
                    "relation": "REFINE",
                    "edge_type": "RELATED",
                    "classification_basis": {},
                },
                {
                    "relation_id": "relation:002",
                    "source_claim_id": "paper-a:final:014",
                    "target_claim_id": "paper-b:final:012",
                    "relation": "REFINE",
                    "edge_type": "RELATED",
                    "classification_basis": {
                        "seed": {"authority_lane": "triage_reviewable"}
                    },
                },
            ],
            "summary": {"candidate_pair_count": 2},
        }
        confidence = {
            "items": [
                {"claim_id": "paper-a:final:014", "final_confidence": 0.923},
                {"claim_id": "paper-b:final:003", "final_confidence": 0.901},
                {"claim_id": "paper-b:final:012", "final_confidence": 0.935},
            ]
        }

        clusters = build_clusters(
            run_id="run-test",
            generated_at="2026-04-12T00:00:00Z",
            manifest=manifest,
            claims_by_paper=claims_by_paper,
            evidences_by_paper={"paper-a": {"items": []}, "paper-b": {"items": []}},
            relations=relations,
            confidence=confidence,
        )

        multi_paper_cluster = clusters["clusters"][0]
        self.assertEqual(
            multi_paper_cluster["claim_ids"],
            ["paper-a:final:014", "paper-b:final:003"],
        )
        self.assertNotIn("paper-b:final:012", multi_paper_cluster["claim_ids"])
        self.assertNotEqual(
            multi_paper_cluster["representative"],
            claims_by_paper["paper-b"]["items"][1]["claim_text"],
        )
        self.assertEqual(
            multi_paper_cluster["section_contract"]["core_claim"],
            multi_paper_cluster["representative"],
        )
        self.assertEqual(
            clusters["gate_summary"]["authoritative_linked_claim_ids"],
            ["paper-a:final:014", "paper-b:final:003"],
        )

        final_output = build_final_output(
            run_id="run-test",
            generated_at="2026-04-12T00:00:00Z",
            manifest=manifest,
            claims_by_paper=claims_by_paper,
            evidences_by_paper={"paper-a": {"items": []}, "paper-b": {"items": []}},
            entities_by_paper={"paper-a": {"items": []}, "paper-b": {"items": []}},
            relations=relations,
            confidence=confidence,
            clusters=clusters,
            matrix={"rows": [], "summary": {"row_count": 0, "column_count": 2}},
            report={"controversies": [], "degraded": False},
            review_report={"summary": {"claims_without_evidence_count": 0}},
        )
        self.assertEqual(final_output["summary"]["claims_without_cluster_count"], 0)
        self.assertEqual(
            [item["claim_id"] for item in final_output["claims"]],
            ["paper-a:final:014", "paper-b:final:003"],
        )


if __name__ == "__main__":
    unittest.main()
