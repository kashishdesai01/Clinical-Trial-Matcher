import unittest

from app.data.sample_trials import SAMPLE_TRIALS
from app.models.schemas import Biomarker, BiomarkerStatus, Diagnosis, LabResult, PatientProfile, Sex, Therapy
from app.services.eligibility import evaluate_trial


class EligibilityEngineTest(unittest.TestCase):
    def test_marks_egfr_tki_exclusion_as_ineligible(self) -> None:
        profile = PatientProfile(
            patient_id_hash="demo",
            age=63,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="Non-small cell lung cancer", code_system="ICD10", code="C34.9")],
            stage="IV",
            ecog=1,
            biomarkers=[Biomarker(gene="EGFR", variant="L858R", status=BiomarkerStatus.POSITIVE)],
            therapies=[Therapy(name="Osimertinib")],
            labs=[],
            comorbidities=[],
        )
        result = evaluate_trial(profile, SAMPLE_TRIALS[0])
        self.assertEqual(result.eligibility_status.value, "ineligible")
        self.assertTrue(result.hard_exclusion_triggered)
        self.assertIsNotNone(result.score_breakdown)
        self.assertIn(result.score_breakdown.confidence_label.value, {"probable_match", "possible_match"})
        self.assertGreaterEqual(len(result.parsed_criteria), 1)
        self.assertTrue(any(item.parsed_criterion_id is not None for item in result.criteria_evidence))

    def test_marks_unknown_biomarker_as_needs_review(self) -> None:
        profile = PatientProfile(
            patient_id_hash="demo",
            age=58,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="NSCLC", code_system="ICD10", code="C34.9")],
            stage="IV",
            ecog=1,
            biomarkers=[],
            therapies=[],
            labs=[],
            comorbidities=[],
        )
        result = evaluate_trial(profile, SAMPLE_TRIALS[2])
        self.assertEqual(result.eligibility_status.value, "needs_review")
        self.assertIsNotNone(result.score_breakdown)
        self.assertIn("ALK biomarker status", result.unknown_requirements)

    def test_parsed_lab_and_time_criteria_evaluation(self) -> None:
        profile = PatientProfile(
            patient_id_hash="demo",
            age=58,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="NSCLC", code_system="ICD10", code="C34.9")],
            stage="IV",
            ecog=1,
            biomarkers=[Biomarker(gene="EGFR", status=BiomarkerStatus.POSITIVE)],
            labs=[LabResult(name="Creatinine", value=1.2, unit="mg/dL", date="2026-02-20")],
            therapies=[Therapy(name="Carboplatin", end="2026-01-10")],
            comorbidities=[],
        )
        trial = {
            "protocolSection": {
                "identificationModule": {
                    "nctId": "NCT_TEST_LAB_TIME",
                    "briefTitle": "Lab and Time Window Trial",
                },
                "statusModule": {"overallStatus": "RECRUITING"},
                "designModule": {"phases": ["PHASE2"]},
                "eligibilityModule": {
                    "sex": "ALL",
                    "minimumAge": "18 Years",
                    "eligibilityCriteria": (
                        "Inclusion Criteria:\n"
                        "- NSCLC\n"
                        "- Creatinine < 1.5 mg/dL\n"
                        "- At least 14 days since prior therapy"
                    ),
                },
            }
        }
        result = evaluate_trial(profile, trial)
        self.assertIn(result.eligibility_status.value, {"eligible", "needs_review"})
        self.assertTrue(any(item.criterion_type == "lab" for item in result.parsed_criteria))
        self.assertTrue(any(item.criterion_type == "time_since_event" for item in result.parsed_criteria))

    def test_lab_unit_conversion(self) -> None:
        profile = PatientProfile(
            patient_id_hash="demo",
            age=60,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="NSCLC", code_system="ICD10", code="C34.9")],
            biomarkers=[],
            ecog=1,
            labs=[LabResult(name="Creatinine", value=1.0, unit="mg/dL", date="2026-02-20")],
            therapies=[],
            comorbidities=[],
        )
        trial = {
            "protocolSection": {
                "identificationModule": {"nctId": "NCT_TEST_CONV", "briefTitle": "Conversion Trial"},
                "statusModule": {"overallStatus": "RECRUITING"},
                "designModule": {"phases": ["PHASE2"]},
                "eligibilityModule": {
                    "sex": "ALL",
                    "minimumAge": "18 Years",
                    "eligibilityCriteria": "Inclusion Criteria:\n- NSCLC\n- Creatinine < 110 umol/L",
                },
            }
        }
        result = evaluate_trial(profile, trial)
        lab_rows = [item for item in result.criteria_evidence if "creatinine" in item.trial_text.lower()]
        self.assertTrue(lab_rows)
        self.assertEqual(lab_rows[0].result.value, "met")

    def test_uln_threshold_evaluation(self) -> None:
        profile = PatientProfile(
            patient_id_hash="demo",
            age=60,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="NSCLC", code_system="ICD10", code="C34.9")],
            biomarkers=[],
            ecog=1,
            labs=[
                LabResult(
                    name="Bilirubin",
                    value=2.0,
                    unit="mg/dL",
                    reference_upper=1.0,
                    date="2026-02-20",
                )
            ],
            therapies=[],
            comorbidities=[],
        )
        trial = {
            "protocolSection": {
                "identificationModule": {"nctId": "NCT_TEST_ULN", "briefTitle": "ULN Trial"},
                "statusModule": {"overallStatus": "RECRUITING"},
                "designModule": {"phases": ["PHASE2"]},
                "eligibilityModule": {
                    "sex": "ALL",
                    "minimumAge": "18 Years",
                    "eligibilityCriteria": "Inclusion Criteria:\n- NSCLC\n- Bilirubin <= 1.5 x ULN",
                },
            }
        }
        result = evaluate_trial(profile, trial)
        lab_rows = [item for item in result.criteria_evidence if "bilirubin" in item.trial_text.lower()]
        self.assertTrue(lab_rows)
        self.assertEqual(lab_rows[0].result.value, "not_met")
        self.assertTrue(result.hard_exclusion_triggered)


if __name__ == "__main__":
    unittest.main()
