import unittest
from unittest.mock import patch

from paper_claim_graph.phase1.architecture_pipeline import (
    _build_relation_authority_metadata,
)
from paper_claim_graph.phase2.relation_resolution import (
    _classify_candidate_pair,
    build_claim_record,
    explain_candidate_seed,
    extract_relation_semantics,
    relation_supports_cluster_link,
)


class Phase2RelationResolutionTests(unittest.TestCase):
    def test_protocol_statistical_plan_claim_is_excluded_from_authoritative_lane(
        self,
    ) -> None:
        claim = {
            "claim_text": "In this study, the estimated sample size for the primary endpoint LVMi was based on prior DAPA-LVH and EMPA-HEART CardioLink-6 trials, which reportedly observed a 6% reduction in LVMi after SGLT-2 inhibitor treatment versus placebo.",
            "exact_quote": "The estimated sample size of the primary endpoint, LVMi, is based on the previous DAPA-LVH and EMPA-HEART CardioLink-6 trials.",
            "claim_type": "epidemiological",
            "claim_role": "paper_statistical_plan",
            "paper_genre": "protocol",
            "granularity_level": "assumption",
            "section_type": "ABSTRACT",
            "source_scope": "current_paper",
            "score": 0.95,
            "canonical_drugs": ["placebo"],
        }

        metadata = _build_relation_authority_metadata(claim)

        self.assertFalse(metadata["relation_authority_included"])
        self.assertEqual(metadata["relation_authority_lane"], "excluded")
        self.assertEqual(
            metadata["relation_authority_reason"], "protocol_or_method_planning_claim"
        )

    def test_report_facing_weight_and_safety_claims_gain_stable_semantics(self) -> None:
        weight_claim = {
            "claim_text": "One pooled analysis reported lower odds of weight reduction for dulaglutide versus other drugs (OR 0.11, 95% CI 0.06–0.19, P<0.0001).",
            "exact_quote": "The research revealed that dulaglutide is less effective in reducing weight than other drugs.",
            "canonical_drugs": ["dulaglutide", "mazdutide", "tirzepatide"],
            "claim_type": "comparison",
        }
        safety_claim = {
            "claim_text": "Nausea and vomiting associated with liraglutide are dose dependent.",
            "exact_quote": "Nausea and vomiting associated with liraglutide are dose dependent.",
            "canonical_drugs": ["liraglutide"],
            "claim_type": "epidemiological",
        }

        weight_semantics = extract_relation_semantics(weight_claim)
        safety_semantics = extract_relation_semantics(safety_claim)

        self.assertIn("weight_loss", weight_semantics["outcome_anchors"])
        self.assertEqual(weight_semantics["theme_bucket"], "weight_loss_effect")
        self.assertIn("anti-obesity medications", weight_semantics["normalized_drugs"])
        self.assertIn("obesity", weight_semantics["topic_terms"])
        self.assertIn("metabolic_result", weight_semantics["semantic_families"])
        self.assertIn("adverse_events", safety_semantics["outcome_anchors"])
        self.assertEqual(safety_semantics["theme_bucket"], "safety_signal")

    def test_requested_theme_bucket_does_not_override_stable_outcome_theme(
        self,
    ) -> None:
        claim = {
            "claim_text": "In the Lingvay et al study, 62.04% of tirzepatide users and 50.98% of semaglutide users lost weight.",
            "exact_quote": "Lingvay et al found that 62% of tirzepatide users and 51% of semaglutide users lost weight.",
            "canonical_drugs": ["semaglutide", "tirzepatide"],
            "claim_type": "epidemiological",
            "relation_semantics": {"theme_bucket": "lingvay"},
        }

        semantics = extract_relation_semantics(claim)

        self.assertIn("weight_loss", semantics["outcome_anchors"])
        self.assertEqual(semantics["theme_bucket"], "weight_loss_effect")
        self.assertIn("obesity", semantics["topic_terms"])

    def test_same_theme_outcome_pair_can_seed_and_link_without_exact_anchor_overlap(
        self,
    ) -> None:
        left_claim = {
            "claim_id": "paper-a:final:013",
            "paper_id": "paper-a",
            "claim_text": "One pooled analysis reported lower odds of weight reduction for dulaglutide versus other drugs (OR 0.11, 95% CI 0.06–0.19, P<0.0001).",
            "exact_quote": "The research revealed that dulaglutide is less effective in reducing weight than other drugs.",
            "canonical_drugs": ["dulaglutide", "mazdutide", "tirzepatide"],
            "claim_type": "comparison",
            "direction": "negative",
            "section_type": "RESULTS",
            "score": 0.95,
            "relation_authority_lane": "triage_reviewable",
            "relation_authority_phase2_reviewable": True,
            "relation_authority_included": False,
            "relation_authority_category": "needs_authoritative_triage",
        }
        right_claim = {
            "claim_id": "paper-b:final:019",
            "paper_id": "paper-b",
            "claim_text": "In this meta-analysis, liraglutide 1.8 mg produced a mean weight reduction of -2.81 kg versus OADs.",
            "exact_quote": "Liraglutide 1.8mg resulted in a mean weight reduction of -2.81kg compared to OADs.",
            "canonical_drugs": ["liraglutide"],
            "claim_type": "comparison",
            "direction": "negative",
            "section_type": "RESULTS",
            "score": 0.95,
            "relation_authority_lane": "triage_reviewable",
            "relation_authority_phase2_reviewable": True,
            "relation_authority_included": False,
            "relation_authority_category": "needs_authoritative_triage",
        }

        left = build_claim_record("paper-a", left_claim)
        right = build_claim_record("paper-b", right_claim)

        reviewable, detail = explain_candidate_seed(left, right)

        self.assertTrue(reviewable)
        self.assertEqual(detail["blocked_reason"], "")
        self.assertTrue(detail["same_theme"])
        self.assertTrue(
            relation_supports_cluster_link(left, right, "AGREE"),
            detail,
        )

    def test_population_profile_claim_stays_out_of_authoritative_denominator(
        self,
    ) -> None:
        claim = {
            "claim_text": "Asian-Indian and South Asian populations with type 2 diabetes are described as having a relatively lean body mass with greater abdominal adiposity and lower muscle mass than Western populations.",
            "exact_quote": "In the context of the ethnic minority phenotype of T2DM, a unique challenge arises due to the prevalence of lean fat body mass with abdominal obesity or adiposity in this population.",
            "claim_type": "comparison",
            "claim_role": "paper_primary_finding",
            "paper_genre": "meta_analysis",
            "granularity_level": "atomic",
            "section_type": "RESULTS",
            "source_scope": "current_paper",
            "score": 0.71,
            "canonical_drugs": ["liraglutide"],
        }

        metadata = _build_relation_authority_metadata(claim)

        self.assertFalse(metadata["relation_authority_included"])
        self.assertEqual(metadata["relation_authority_lane"], "triage_reviewable")
        self.assertEqual(
            metadata["relation_authority_reason"],
            "recommendation_or_population_profile_surface",
        )

    def test_mixed_population_context_result_claim_is_triaged_not_authoritative(
        self,
    ) -> None:
        claim = {
            "claim_text": "In the context of the ethnic minority phenotype of T2DM, Asian-Indian individuals have lean fat body mass and lower muscle mass. The use of 3mg liraglutide has been widely beneficial in Western populations and promoted weight reduction in these phenotypes.",
            "exact_quote": "In the context of the ethnic minority phenotype of T2DM, Asian-Indian individuals have lean fat body mass and lower muscle mass. The use of 3mg liraglutide has been widely beneficial in Western populations and promoted weight reduction in these phenotypes.",
            "claim_type": "efficacy",
            "claim_role": "paper_primary_finding",
            "paper_genre": "meta_analysis",
            "granularity_level": "atomic",
            "section_type": "RESULTS",
            "source_scope": "current_paper",
            "score": 0.71,
            "canonical_drugs": ["liraglutide"],
            "outcomes": ["weight_loss"],
        }

        metadata = _build_relation_authority_metadata(claim)

        self.assertFalse(metadata["relation_authority_included"])
        self.assertEqual(metadata["relation_authority_lane"], "triage_reviewable")
        self.assertEqual(
            metadata["relation_authority_reason"],
            "recommendation_or_population_profile_surface",
        )

    def test_weight_loss_language_with_modifier_keeps_atomic_anchor(self) -> None:
        claim = {
            "claim_text": "In all cases, people who got the medicine lost much more weight than those who took the placebo.",
            "exact_quote": "In all cases, people who got the medicine lost much more weight than those who took the placebo.",
            "canonical_drugs": ["placebo"],
            "claim_type": "comparison",
            "claim_role": "paper_primary_finding",
            "paper_genre": "meta_analysis",
            "granularity_level": "atomic",
            "section_type": "OTHER",
            "source_scope": "current_paper",
            "score": 0.71,
        }

        semantics = extract_relation_semantics(claim)
        metadata = _build_relation_authority_metadata(claim)

        self.assertIn("weight_loss", semantics["outcome_anchors"])
        self.assertTrue(metadata["relation_authority_included"])
        self.assertEqual(metadata["relation_authority_lane"], "authoritative_included")

    def test_safety_surface_without_drug_still_gains_atomic_authoritative_lane(
        self,
    ) -> None:
        claim = {
            "claim_text": "No other subjects developed liver enzyme elevations during the study period.",
            "exact_quote": "No other subjects developed liver enzyme elevations during the study period.",
            "claim_type": "epidemiological",
            "claim_role": "paper_primary_finding",
            "paper_genre": "rct_result",
            "granularity_level": "atomic",
            "section_type": "CONCLUSION",
            "source_scope": "current_paper",
            "score": 0.63,
        }

        semantics = extract_relation_semantics(claim)
        metadata = _build_relation_authority_metadata(claim)

        self.assertIn("adverse_events", semantics["outcome_anchors"])
        self.assertIn("safety_result", semantics["semantic_families"])
        self.assertTrue(metadata["relation_authority_included"])
        self.assertEqual(metadata["relation_authority_lane"], "authoritative_included")

    def test_metabolic_family_pair_can_seed_across_weight_and_glycemic_claims(
        self,
    ) -> None:
        left_claim = {
            "claim_id": "paper-a:final:013",
            "paper_id": "paper-a",
            "claim_text": "One pooled analysis reported lower odds of weight reduction for dulaglutide versus other drugs (OR 0.11, 95% CI 0.06-0.19, P<0.0001).",
            "exact_quote": "The research revealed that dulaglutide is less effective in reducing weight than other drugs.",
            "canonical_drugs": ["dulaglutide", "mazdutide", "tirzepatide"],
            "claim_type": "comparison",
            "direction": "negative",
            "section_type": "RESULTS",
            "score": 0.95,
            "relation_authority_lane": "triage_reviewable",
            "relation_authority_phase2_reviewable": True,
            "relation_authority_included": False,
            "relation_authority_category": "needs_authoritative_triage",
        }
        right_claim = {
            "claim_id": "paper-b:final:013",
            "paper_id": "paper-b",
            "claim_text": "This meta-analysis suggests that lower doses of liraglutide may improve glycemic control and reduce weight, with particular relevance for Asian populations.",
            "exact_quote": "This meta-analysis suggests that clinicians may consider lower doses of liraglutide as pragmatic options to optimize both glycemic control and weight reduction.",
            "canonical_drugs": ["liraglutide"],
            "outcomes": ["glycemic_control"],
            "claim_type": "epidemiological",
            "direction": "negative",
            "section_type": "RESULTS",
            "score": 0.95,
            "relation_authority_lane": "authoritative_included",
            "relation_authority_phase2_reviewable": True,
            "relation_authority_included": True,
            "relation_authority_category": "authoritative_included",
        }

        left = build_claim_record("paper-a", left_claim)
        right = build_claim_record("paper-b", right_claim)

        reviewable, detail = explain_candidate_seed(left, right)

        self.assertTrue(reviewable, detail)
        self.assertIn("metabolic_result", detail["shared_semantic_families"])
        self.assertEqual(detail["blocked_reason"], "")

    def test_live_independent_is_overridden_when_semantic_anchor_is_strong(
        self,
    ) -> None:
        left = build_claim_record(
            "paper-a",
            {
                "claim_id": "paper-a:final:001",
                "paper_id": "paper-a",
                "claim_text": "Anti-obesity medications may slightly increase serious adverse events.",
                "exact_quote": "Anti-obesity medications may slightly increase serious adverse events.",
                "canonical_drugs": ["anti-obesity medications"],
                "claim_type": "safety",
                "direction": "negative",
                "section_type": "RESULTS",
                "score": 0.95,
                "relation_authority_lane": "authoritative_included",
                "relation_authority_phase2_reviewable": True,
                "relation_authority_included": True,
                "relation_authority_category": "authoritative_included",
            },
        )
        right = build_claim_record(
            "paper-b",
            {
                "claim_id": "paper-b:final:001",
                "paper_id": "paper-b",
                "claim_text": "Nausea and vomiting associated with liraglutide are dose dependent.",
                "exact_quote": "Nausea and vomiting associated with liraglutide are dose dependent.",
                "canonical_drugs": ["liraglutide"],
                "claim_type": "epidemiological",
                "direction": "negative",
                "section_type": "RESULTS",
                "score": 0.95,
                "relation_authority_lane": "triage_reviewable",
                "relation_authority_phase2_reviewable": True,
                "relation_authority_included": False,
                "relation_authority_category": "needs_authoritative_triage",
            },
        )
        similarity = 0.4

        with (
            patch(
                "paper_claim_graph.phase2.relation_resolution.build_llm_tier_route",
                return_value={"provider_tier": "L2"},
            ),
            patch(
                "paper_claim_graph.phase2.relation_resolution._call_live_json",
                return_value=(
                    {
                        "relation": "INDEPENDENT",
                        "explanation": "Different enough.",
                        "confidence": 0.9,
                    },
                    {},
                ),
            ),
        ):
            result = _classify_candidate_pair(
                0,
                left,
                right,
                similarity,
                live_l2={"live_ready": True},
                relation_timeout_sec=30,
            )["item"]

        self.assertEqual(result["relation"], "REFINE")
        self.assertIn(
            "live_independent_overridden_by_semantic_anchor",
            result["quality_flags"],
        )

    def test_safety_family_pair_can_seed_across_distinct_papers(self) -> None:
        left = build_claim_record(
            "paper-a",
            {
                "claim_id": "paper-a:final:001",
                "paper_id": "paper-a",
                "claim_text": "Another subject was withdrawn due to an AE of ruptured ectopic pregnancy.",
                "exact_quote": "Another subject was withdrawn due to an AE of ruptured ectopic pregnancy.",
                "claim_type": "epidemiological",
                "direction": "negative",
                "section_type": "CONCLUSION",
                "score": 0.79,
                "relation_authority_lane": "authoritative_included",
                "relation_authority_phase2_reviewable": True,
                "relation_authority_included": True,
                "relation_authority_category": "authoritative_included",
            },
        )
        right = build_claim_record(
            "paper-b",
            {
                "claim_id": "paper-b:final:001",
                "paper_id": "paper-b",
                "claim_text": "Nausea and vomiting associated with liraglutide are dose dependent.",
                "exact_quote": "Nausea and vomiting associated with liraglutide are dose dependent.",
                "canonical_drugs": ["liraglutide"],
                "claim_type": "epidemiological",
                "direction": "negative",
                "section_type": "RESULTS",
                "score": 0.95,
                "relation_authority_lane": "authoritative_included",
                "relation_authority_phase2_reviewable": True,
                "relation_authority_included": True,
                "relation_authority_category": "authoritative_included",
            },
        )

        reviewable, detail = explain_candidate_seed(left, right)

        self.assertTrue(reviewable, detail)
        self.assertIn("adverse_events", detail["shared_anchors"])
        self.assertIn("safety_result", left["semantic_families"])
        self.assertIn("safety_result", right["semantic_families"])


if __name__ == "__main__":
    unittest.main()
