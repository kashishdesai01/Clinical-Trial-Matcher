import unittest

from app.data.sample_trials import SAMPLE_TRIALS
from app.services.trial_detail import build_trial_detail_response


class TrialDetailTest(unittest.TestCase):
    def test_build_trial_detail_response(self) -> None:
        response = build_trial_detail_response(SAMPLE_TRIALS[0])
        self.assertEqual(response.nct_id, "NCT_DEMO_001")
        self.assertGreaterEqual(len(response.parsed_criteria), 1)
        self.assertGreaterEqual(len(response.evidence_links), 1)
        self.assertTrue(response.evidence_links[0].endswith("/NCT_DEMO_001"))
        self.assertIn("NSCLC", response.eligibility_text.upper())


if __name__ == "__main__":
    unittest.main()
