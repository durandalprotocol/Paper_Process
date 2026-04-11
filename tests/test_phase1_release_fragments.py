import unittest
from unittest.mock import patch

from paper_claim_graph.phase1.architecture_pipeline import (
    CLAIM_ROLE_CITED_BACKGROUND,
    CLAIM_ROLE_GUIDELINE_CONTEXT,
    FINAL_GATE_ATOMICITY,
    FINAL_GATE_DEDUP,
    FINAL_GATE_EVIDENCE,
    FINAL_GATE_PAPER_GENRE,
    FINAL_GATE_SEMANTIC_OWNERSHIP,
    FINAL_GATE_REVIEW,
    FINAL_GATE_REVIEW_RELEASE,
    OWNERSHIP_CITED,
    OWNERSHIP_CURRENT,
    PAPER_GENRE_PROTOCOL,
    PAPER_GENRE_GUIDELINE,
    PAPER_GENRE_META_ANALYSIS,
    PAPER_GENRE_SYSTEMATIC_REVIEW,
    REVIEW_RELEASE_READY,
    REVIEW_RELEASE_WITHHOLD_RECALL,
    REVIEW_RELEASE_WITHHOLD_UNRESOLVED,
    SOURCE_SCOPE_CURRENT,
    SOURCE_SCOPE_CITED,
    _classify_claim_identity,
    _complete_review_release,
    _evaluate_final_release_checks,
    embed_texts,
    _is_atomic_release_candidate,
    _is_malformed_release_fragment,
    _resolve_review_release_contract,
    _routes_to_context_layer,
)


class Phase1ReleaseFragmentTests(unittest.TestCase):
    def test_punctuation_only_fragment_is_malformed(self) -> None:
        self.assertTrue(_is_malformed_release_fragment("."))
        self.assertFalse(_is_atomic_release_candidate("."))

    def test_study_count_only_fragment_is_malformed(self) -> None:
        text = "2 studies, n =5 6 0)."
        self.assertTrue(_is_malformed_release_fragment(text))
        self.assertFalse(_is_atomic_release_candidate(text))

    def test_study_count_leading_fragment_is_malformed(self) -> None:
        text = (
            "1 study, n=98) and physical functioning mean difference 6.10 points lower."
        )
        self.assertTrue(_is_malformed_release_fragment(text))
        self.assertFalse(_is_atomic_release_candidate(text))

    def test_unmatched_closing_paren_fragment_is_malformed(self) -> None:
        text = "and physical functioning mean difference 6.10 points lower)."
        self.assertTrue(_is_malformed_release_fragment(text))
        self.assertFalse(_is_atomic_release_candidate(text))

    def test_complete_review_release_records_rejected_passthrough_residue(self) -> None:
        review, release_claims, completion_log = _complete_review_release(
            review_id="review:test",
            review={
                "decision": "pass",
                "ready_for_release": True,
                "release_status": REVIEW_RELEASE_READY,
                "final_claim_text": ".",
                "quality_flags": [],
            },
            merged_claim={"claim_text": ".", "exact_quote": "."},
            member_claims=[],
        )
        self.assertEqual(release_claims, [])
        self.assertEqual(review["release_status"], "withhold_unresolved")
        self.assertFalse(review["ready_for_release"])
        self.assertEqual(completion_log[0]["rejected_residue"], ["."])

    def test_complete_review_release_rejects_malformed_split_residue(self) -> None:
        with patch(
            "paper_claim_graph.phase1.architecture_pipeline._deterministic_split_review_claim_texts",
            return_value=[
                "Systolic blood pressure improved after the intervention.",
                ".",
            ],
        ):
            review, release_claims, completion_log = _complete_review_release(
                review_id="review:split",
                review={
                    "decision": "pass",
                    "ready_for_release": False,
                    "release_status": "withhold_split",
                    "needs_recall": False,
                    "final_claim_text": "placeholder split source",
                    "quality_flags": [],
                },
                merged_claim={
                    "claim_text": "placeholder split source",
                    "exact_quote": "placeholder split source",
                },
                member_claims=[],
            )
        self.assertEqual(
            [claim["claim_text"] for claim in release_claims],
            ["Systolic blood pressure improved after the intervention."],
        )
        self.assertEqual(review["release_status"], REVIEW_RELEASE_READY)
        self.assertIn(
            "invalid_output_rejected", [row["action"] for row in completion_log]
        )
        self.assertEqual(completion_log[-1]["rejected_residue"], ["."])

    def test_valid_context_claim_still_routes_to_context_layer(self) -> None:
        projected_claim = {
            "claim_text": "Canadian diabetes guidelines recommend the Portfolio Diet as a cholesterol-lowering dietary pattern.",
            "claim_role": CLAIM_ROLE_GUIDELINE_CONTEXT,
            "source_scope": SOURCE_SCOPE_CITED,
            "ownership_status": OWNERSHIP_CITED,
            "paper_genre": PAPER_GENRE_GUIDELINE,
            "exact_quote": "Canadian diabetes guidelines recommend the Portfolio Diet as a cholesterol-lowering dietary pattern.",
            "chunk_id": "chunk-1",
        }
        gate_rows = [
            {"name": FINAL_GATE_PAPER_GENRE, "passed": True},
            {"name": FINAL_GATE_EVIDENCE, "passed": True},
            {"name": FINAL_GATE_ATOMICITY, "passed": True},
            {"name": FINAL_GATE_REVIEW, "passed": True},
            {"name": FINAL_GATE_REVIEW_RELEASE, "passed": True},
            {"name": FINAL_GATE_DEDUP, "passed": True},
        ]
        self.assertFalse(
            _is_malformed_release_fragment(str(projected_claim["claim_text"]))
        )
        self.assertTrue(
            _routes_to_context_layer(
                projected_claim=projected_claim, gate_rows=gate_rows
            )
        )

    def test_malformed_fragment_never_routes_to_context_layer(self) -> None:
        gate_rows = [
            {"name": FINAL_GATE_PAPER_GENRE, "passed": True},
            {"name": FINAL_GATE_EVIDENCE, "passed": True},
            {"name": FINAL_GATE_ATOMICITY, "passed": True},
            {"name": FINAL_GATE_REVIEW, "passed": True},
            {"name": FINAL_GATE_REVIEW_RELEASE, "passed": True},
            {"name": FINAL_GATE_DEDUP, "passed": True},
        ]
        self.assertFalse(
            _routes_to_context_layer(
                projected_claim={
                    "claim_text": "1 study, n=98) and physical functioning mean difference 6.10 points lower.",
                    "claim_role": CLAIM_ROLE_CITED_BACKGROUND,
                    "source_scope": SOURCE_SCOPE_CITED,
                    "ownership_status": OWNERSHIP_CITED,
                },
                gate_rows=gate_rows,
            )
        )

    def test_systematic_review_study_specific_result_routes_to_cited_context(
        self,
    ) -> None:
        identity = _classify_claim_identity(
            {
                "claim_text": "Pandey 2017 reported 90% adherence in the intervention group versus 70% in the control group (P < 0.001).",
                "exact_quote": "Pandey 2017 reported 90% adherence in intervention group vs 70% in control group.",
                "section_type": "RESULTS",
            },
            {
                "paper_id": "paper-review",
                "paper_genre": PAPER_GENRE_SYSTEMATIC_REVIEW,
                "current_study_aliases": ["this review", "this study"],
            },
        )
        self.assertEqual(identity["claim_role"], CLAIM_ROLE_CITED_BACKGROUND)
        self.assertEqual(identity["source_scope"], SOURCE_SCOPE_CITED)
        self.assertEqual(identity["ownership_status"], OWNERSHIP_CITED)

    def test_meta_analysis_author_year_background_statistic_routes_to_cited_context(
        self,
    ) -> None:
        identity = _classify_claim_identity(
            {
                "claim_text": "Even in low- and middle-income countries, the penetration rate of mobile phones is over 90% (Feroz 2020).",
                "exact_quote": "the penetration rate of mobile phones is over 90% (Feroz 2020)",
                "section_type": "ABSTRACT",
            },
            {
                "paper_id": "paper-meta",
                "paper_genre": PAPER_GENRE_META_ANALYSIS,
                "current_study_aliases": ["this meta-analysis", "this study"],
            },
        )
        self.assertEqual(identity["claim_role"], CLAIM_ROLE_CITED_BACKGROUND)
        self.assertEqual(identity["source_scope"], SOURCE_SCOPE_CITED)
        self.assertEqual(identity["ownership_status"], OWNERSHIP_CITED)

    def test_current_meta_analysis_summary_stays_current_paper(self) -> None:
        identity = _classify_claim_identity(
            {
                "claim_text": "In this meta-analysis, semaglutide was associated with suboptimal therapeutic response in a pooled subset of participants.",
                "exact_quote": "In this meta-analysis, semaglutide was associated with suboptimal therapeutic response in a pooled subset of participants.",
                "section_type": "RESULTS",
            },
            {
                "paper_id": "paper-meta",
                "paper_genre": PAPER_GENRE_META_ANALYSIS,
                "current_study_aliases": ["this meta-analysis", "this study"],
            },
        )
        self.assertEqual(identity["source_scope"], SOURCE_SCOPE_CURRENT)
        self.assertEqual(identity["ownership_status"], OWNERSHIP_CURRENT)

    def test_protocol_meta_analysis_background_routes_to_cited_context(self) -> None:
        identity = _classify_claim_identity(
            {
                "claim_text": "Of note, a meta-analysis of 26 studies found no significant change in LVMi after kidney transplantation, possibly explaining the persistently high cardiovascular risk in kidney transplant recipients, although the evidence is limited by methodological limitations of the included studies [47].",
                "exact_quote": "Of note, a meta-analysis of 26 studies found no significant change in LVMi after kidney transplantation, possibly explaining the persistently high cardiovascular risk in kidney transplant recipients, although the evidence is limited by methodological limitations of the included studies [47]",
                "section_type": "ABSTRACT",
            },
            {
                "paper_id": "paper-protocol",
                "paper_genre": PAPER_GENRE_PROTOCOL,
                "current_study_aliases": ["this study", "this trial", "repair trial"],
            },
        )
        self.assertEqual(identity["claim_role"], CLAIM_ROLE_CITED_BACKGROUND)
        self.assertEqual(identity["source_scope"], SOURCE_SCOPE_CITED)
        self.assertEqual(identity["ownership_status"], OWNERSHIP_CITED)

    def test_semantic_ownership_gate_routes_mislabelled_protocol_claim_to_context(
        self,
    ) -> None:
        projected_claim = {
            "paper_id": "paper-protocol",
            "claim_text": "Of note, a meta-analysis of 26 studies found no significant change in LVMi after kidney transplantation, possibly explaining the persistently high cardiovascular risk in kidney transplant recipients, although the evidence is limited by methodological limitations of the included studies [47].",
            "exact_quote": "Of note, a meta-analysis of 26 studies found no significant change in LVMi after kidney transplantation, possibly explaining the persistently high cardiovascular risk in kidney transplant recipients, although the evidence is limited by methodological limitations of the included studies [47]",
            "section_type": "ABSTRACT",
            "claim_role": "paper_method_design",
            "source_scope": SOURCE_SCOPE_CURRENT,
            "ownership_status": OWNERSHIP_CURRENT,
            "paper_genre": PAPER_GENRE_PROTOCOL,
            "claim_family_id": "paper-protocol:paper_method_design:detail",
            "chunk_id": "chunk-12",
        }
        gate_rows, ready_for_final = _evaluate_final_release_checks(
            projected_claim=projected_claim,
            paper_profile={
                "paper_id": "paper-protocol",
                "paper_genre": PAPER_GENRE_PROTOCOL,
                "allowed_final_claim_roles": [
                    "paper_method_design",
                    "paper_objective",
                    "paper_hypothesis",
                    "paper_statistical_plan",
                ],
                "current_study_aliases": ["this study", "this trial", "repair trial"],
            },
            review_verdict="pass",
            review_passed=True,
            review_ready_for_release=True,
            review_release_status=REVIEW_RELEASE_READY,
            needs_recall=False,
            seen_final_claims=set(),
        )
        gate_lookup = {row["name"]: row for row in gate_rows}
        self.assertFalse(ready_for_final)
        self.assertFalse(gate_lookup[FINAL_GATE_SEMANTIC_OWNERSHIP]["passed"])
        self.assertTrue(
            _routes_to_context_layer(
                projected_claim=projected_claim,
                gate_rows=gate_rows,
            )
        )

    def test_release_contract_does_not_allow_ready_status_with_unresolved_flags(
        self,
    ) -> None:
        resolved = _resolve_review_release_contract(
            decision="pass",
            quality_flags=["needs_context"],
            parsed_release_status=REVIEW_RELEASE_READY,
            parsed_needs_recall=False,
            final_claim_text="Current paper claim",
            merged_claim_text="Current paper claim",
        )
        self.assertEqual(resolved["release_status"], REVIEW_RELEASE_WITHHOLD_UNRESOLVED)
        self.assertFalse(resolved["ready_for_release"])

    def test_release_contract_promotes_recall_blocker_over_requested_ready(
        self,
    ) -> None:
        resolved = _resolve_review_release_contract(
            decision="pass",
            quality_flags=[],
            parsed_release_status=REVIEW_RELEASE_READY,
            parsed_needs_recall=True,
            final_claim_text="Current paper claim",
            merged_claim_text="Current paper claim",
        )
        self.assertEqual(resolved["release_status"], REVIEW_RELEASE_WITHHOLD_RECALL)
        self.assertTrue(resolved["needs_recall"])
        self.assertFalse(resolved["ready_for_release"])

    def test_embed_texts_recovers_by_splitting_failed_batch(self) -> None:
        route = {
            "provider_tier": "EMBEDDING",
            "provider": "openrouter",
            "model": "text-embedding-3-large",
            "transport_surface": "openai-compatible/embeddings",
            "degraded": False,
        }
        config_groups = {
            "EMBEDDING": {
                "live_ready": True,
                "runtime": {
                    "api_key": "test-key",
                    "base_url": "https://example.invalid/v1",
                    "model": "text-embedding-3-large",
                },
            }
        }
        calls: list[list[str]] = []

        def fake_embed(_group_payload, texts, _timeout_sec):
            calls.append(list(texts))
            if len(texts) > 1:
                raise RuntimeError("peer closed connection")
            return [[1.0, 0.0]]

        with (
            patch(
                "paper_claim_graph.phase1.architecture_pipeline._embedding_route",
                return_value=route,
            ),
            patch(
                "paper_claim_graph.phase1.architecture_pipeline._load_embedding_cache",
                return_value=None,
            ),
            patch(
                "paper_claim_graph.phase1.architecture_pipeline._save_embedding_cache"
            ),
            patch(
                "paper_claim_graph.phase1.architecture_pipeline._embed_live_batch",
                side_effect=fake_embed,
            ),
        ):
            vectors, resolved_route, stats = embed_texts(
                ["alpha", "beta"],
                config_groups=config_groups,
                batch_size=2,
            )

        self.assertEqual(len(vectors), 2)
        self.assertEqual(vectors[0], [1.0, 0.0])
        self.assertEqual(vectors[1], [1.0, 0.0])
        self.assertFalse(resolved_route["degraded"])
        self.assertEqual(stats["fallback_count"], 0)
        self.assertEqual(calls[0], ["alpha", "beta"])
        self.assertEqual(calls[-2:], [["alpha"], ["beta"]])


if __name__ == "__main__":
    unittest.main()
