from datetime import datetime, timezone
import unittest

from app.models.schemas import (
    Diagnosis,
    FhirExtractionSummary,
    MatchOptions,
    MatchResponse,
    PatientProfile,
    Sex,
    StatusSummary,
)
from app.services.audit import write_audit_record
from app.services.fhir import extract_patient_profile


class FhirAndAuditTest(unittest.TestCase):
    def test_extract_patient_profile_from_bundle(self) -> None:
        bundle = {
            "resourceType": "Bundle",
            "entry": [
                {
                    "resource": {
                        "resourceType": "Patient",
                        "id": "abc-123",
                        "gender": "female",
                        "birthDate": "1960-01-01",
                    }
                },
                {
                    "resource": {
                        "resourceType": "Condition",
                        "code": {
                            "coding": [
                                {
                                    "system": "http://hl7.org/fhir/sid/icd-10-cm",
                                    "code": "C34.90",
                                    "display": "Non-small cell lung cancer",
                                }
                            ]
                        },
                    }
                },
                {
                    "resource": {
                        "resourceType": "Observation",
                        "code": {"text": "ECOG Performance Status"},
                        "valueInteger": 1,
                    }
                },
            ],
        }

        profile, summary = extract_patient_profile(bundle)
        self.assertEqual(profile.sex, Sex.F)
        self.assertGreaterEqual(profile.age, 60)
        self.assertTrue(any("lung cancer" in item.text.lower() for item in profile.diagnoses))
        self.assertTrue(summary.ecog_found)

    def test_write_audit_record(self) -> None:
        profile = PatientProfile(
            patient_id_hash="sha256-demo",
            age=60,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="NSCLC")],
        )
        response = MatchResponse(
            run_id="run-demo",
            processed_at=datetime.now(tz=timezone.utc),
            total_candidates_evaluated=3,
            status_summary=StatusSummary(eligible=1, needs_review=1, ineligible=1),
            warnings=[],
            matches=[],
        )
        options = MatchOptions()
        extraction = FhirExtractionSummary(resources_processed=2)

        record_hash, audit_log_path = write_audit_record(
            response=response,
            profile=profile,
            options=options,
            input_source="fhir",
            fhir_extraction_summary=extraction.model_dump(),
        )
        self.assertEqual(len(record_hash), 64)
        self.assertTrue(audit_log_path.endswith("audit/match_runs.jsonl"))


if __name__ == "__main__":
    unittest.main()

