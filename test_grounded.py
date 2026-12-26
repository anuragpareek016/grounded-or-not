"""Run with: python3 -m unittest test_grounded -v"""
import unittest

from grounded import check_answer, split_sentences
from examples.cases import REFERENCE, CASES


class TestGrounded(unittest.TestCase):
    def test_example_cases(self):
        for case in CASES:
            with self.subTest(case=case["name"]):
                report = check_answer(REFERENCE, case["answer"])
                verdicts = [c["verdict"] for c in report["claims"]]
                self.assertEqual(verdicts, case["expected"])

    def test_supported_claim_has_excerpt(self):
        report = check_answer(REFERENCE, CASES[0]["answer"])
        self.assertIsNotNone(report["claims"][0]["reference_excerpt"])
        self.assertTrue(report["grounded"])

    def test_unsupported_claim_has_no_excerpt(self):
        report = check_answer(REFERENCE, CASES[4]["answer"])
        self.assertIsNone(report["claims"][0]["reference_excerpt"])
        self.assertFalse(report["grounded"])

    def test_omitted_required_fact_flagged(self):
        report = check_answer(
            REFERENCE,
            "The company was founded in 2019 in Bengaluru.",
            required_facts=["120 employees in 2025",
                            "founded in 2019 in Bengaluru"],
        )
        self.assertEqual(report["omitted_required_facts"],
                         ["120 employees in 2025"])

    def test_sentence_split(self):
        self.assertEqual(len(split_sentences("One. Two! Three?")), 3)

    def test_empty_answer(self):
        report = check_answer(REFERENCE, "")
        self.assertEqual(report["claims"], [])


if __name__ == "__main__":
    unittest.main()


class TestEdgeCases(unittest.TestCase):
    def test_empty_reference(self):
        report = check_answer("", "The company was founded in 2019.")
        self.assertEqual(report["claims"][0]["verdict"], "not supported")
        self.assertFalse(report["grounded"])

    def test_whitespace_only(self):
        self.assertEqual(check_answer("  ", "  ")["claims"], [])

    def test_number_with_comma_matches(self):
        report = check_answer("Revenue was 1,200 rupees.",
                              "Revenue was 1200 rupees.")
        self.assertEqual(report["claims"][0]["verdict"], "supported")

    def test_number_changed_is_partly(self):
        report = check_answer("Revenue was 40 crore rupees in 2025.",
                              "Revenue was 90 crore rupees in 2025.")
        self.assertEqual(report["claims"][0]["verdict"], "partly supported")

    def test_negation_both_sides_supported(self):
        report = check_answer(
            "The software does not support cryptocurrency payments.",
            "The software does not support cryptocurrency payments.")
        self.assertEqual(report["claims"][0]["verdict"], "supported")

    def test_negation_flip_not_supported(self):
        report = check_answer(
            "The software does not support cryptocurrency payments.",
            "The software supports cryptocurrency payments.")
        self.assertEqual(report["claims"][0]["verdict"], "not supported")

    def test_synonym_paraphrase(self):
        report = check_answer("The firm bought a large office.",
                              "The firm purchased a huge office.")
        self.assertIn(report["claims"][0]["verdict"],
                      ("supported", "partly supported"))

    def test_mixed_answer_summary_counts(self):
        report = check_answer(REFERENCE, CASES[1]["answer"])
        self.assertEqual(report["summary"]["supported"], 1)
        self.assertEqual(report["summary"]["not supported"], 1)
