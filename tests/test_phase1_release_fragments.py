import unittest

from paper_claim_graph.phase1.architecture_pipeline import (
    CLAIM_ROLE_CITED_BACKGROUND,
    CLAIM_ROLE_GUIDELINE_CONTEXT,
    FINAL_GATE_ATOMICITY,
    FINAL_GATE_DEDUP,
    FINAL_GATE_EVIDENCE,
    FINAL_GATE_PAPER_GENRE,
    FINAL_GATE_REVIEW,
    OWNERSHIP_CITED,
    OWNERSHIP_CURRENT,
    PAPER_GENRE_GUIDELINE,
    PAPER_GENRE_META_ANALYSIS,
    PAPER_GENRE_SYSTEMATIC_REVIEW,
    REVIEW_RELEASE_READY,
    SOURCE_SCOPE_CURRENT,
    SOURCE_SCOPE_CITED,
    _classify_claim_identity,
    _complete_review_release,
    _is_atomic_release_candidate,
    _is_malformed_release_fragment,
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


if __name__ == "__main__":
    unittest.main()
