import unittest

from server.stages.structured_preprocess.text_normalization import (
    normalize_text_surface,
)


class Phase0StructuredNormalizationTests(unittest.TestCase):
    def test_glp_spacing_is_repaired(self) -> None:
        text = "GLP- 1 agonists improved HbA- 1c more than SGLT- 2 comparators."
        self.assertEqual(
            normalize_text_surface(text),
            "GLP-1 agonists improved HbA1c more than SGLT-2 comparators.",
        )

    def test_glp_based_spacing_is_repaired(self) -> None:
        text = "Weight loss with GLP- 1-based agents exceeded placebo."
        self.assertEqual(
            normalize_text_surface(text),
            "Weight loss with GLP-1-based agents exceeded placebo.",
        )


if __name__ == "__main__":
    unittest.main()
