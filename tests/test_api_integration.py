import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.data.sample_trials import SAMPLE_TRIALS
from app.main import app
from app.models.schemas import AuthzDenialSummaryItem, AuthzDenialSummaryResponse


class ApiIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def test_health_endpoint(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_match_endpoint_returns_traceable_matches(self) -> None:
        payload = {
            "profile": {
                "patient_id_hash": "sha256-demo",
                "age": 63,
                "sex": "F",
                "diagnoses": [
                    {
                        "code_system": "ICD10",
                        "code": "C34.90",
                        "text": "Non-small cell lung cancer",
                    }
                ],
                "stage": "IV",
                "ecog": 1,
                "biomarkers": [{"gene": "EGFR", "variant": "L858R", "status": "positive"}],
                "labs": [],
                "therapies": [{"name": "Osimertinib"}],
                "comorbidities": [],
            },
            "options": {
                "max_results": 10,
                "include_conflicts": True,
                "statuses": ["RECRUITING", "NOT_YET_RECRUITING"],
            },
        }

        with (
            patch(
                "app.services.matcher.fetch_trials",
                new=AsyncMock(return_value=(SAMPLE_TRIALS, [])),
            ),
            patch(
                "app.services.matcher.write_audit_record",
                return_value=("testhash", "/tmp/match_runs.jsonl"),
            ),
        ):
            response = self.client.post("/v1/match", json=payload)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["audit_record_hash"], "testhash")
        self.assertIn("normalisation_summary", body)
        self.assertIn("normalisation_warnings", body)
        self.assertTrue(len(body["matches"]) >= 1)
        first = body["matches"][0]
        self.assertIn("parsed_criteria", first)
        self.assertIn("criteria_evidence", first)
        self.assertIn("score_breakdown", first)
        self.assertIn("confidence_label", first["score_breakdown"])
        self.assertTrue(any(item.get("parsed_criterion_id") for item in first["criteria_evidence"]))

    def test_match_fhir_endpoint_returns_extraction_summary(self) -> None:
        payload = {
            "bundle": {
                "resourceType": "Bundle",
                "type": "collection",
                "entry": [
                    {
                        "resource": {
                            "resourceType": "Patient",
                            "id": "patient-123",
                            "gender": "female",
                            "birthDate": "1962-04-11",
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
            },
            "options": {"max_results": 5},
        }

        with (
            patch(
                "app.services.matcher.fetch_trials",
                new=AsyncMock(return_value=(SAMPLE_TRIALS, [])),
            ),
            patch(
                "app.services.matcher.write_audit_record",
                return_value=("testhash-fhir", "/tmp/match_runs.jsonl"),
            ),
        ):
            response = self.client.post("/v1/match/fhir", json=payload)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["audit_record_hash"], "testhash-fhir")
        self.assertIn("fhir_extraction_summary", body)
        summary = body["fhir_extraction_summary"]
        self.assertGreaterEqual(summary["resources_processed"], 2)
        self.assertGreaterEqual(summary["diagnoses_extracted"], 1)

    def test_match_endpoint_validation_error_shape(self) -> None:
        payload = {
            "profile": {
                "patient_id_hash": "sha256-demo",
                "age": 63,
                "sex": "F",
                "diagnoses": [],
                "biomarkers": [],
                "labs": [],
                "therapies": [],
                "comorbidities": [],
            },
            "options": {"max_results": 10},
        }
        response = self.client.post("/v1/match", json=payload)
        self.assertEqual(response.status_code, 422)
        body = response.json()
        self.assertIn("error", body)
        self.assertEqual(body["error"]["code"], "validation_error")
        self.assertIn("details", body["error"])

    def test_match_fhir_endpoint_invalid_bundle_error_shape(self) -> None:
        payload = {
            "bundle": {
                "resourceType": "Patient",
            },
            "options": {"max_results": 5},
        }
        response = self.client.post("/v1/match/fhir", json=payload)
        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertIn("error", body)
        self.assertEqual(body["error"]["code"], "invalid_fhir_bundle")

    def test_run_history_endpoints_require_db_configuration(self) -> None:
        response_list = self.client.get("/v1/runs")
        self.assertEqual(response_list.status_code, 503)
        self.assertEqual(response_list.json()["error"]["code"], "persistence_not_configured")

        response_detail = self.client.get("/v1/runs/does-not-exist")
        self.assertEqual(response_detail.status_code, 503)
        self.assertEqual(response_detail.json()["error"]["code"], "persistence_not_configured")

    def test_feedback_endpoint_records_response(self) -> None:
        payload = {
            "run_id": "run-demo",
            "nct_id": "NCT00000000",
            "feedback": "accepted",
            "notes": "Clinically relevant to current line of therapy.",
            "metadata": {"source": "ui"},
        }
        response = self.client.post("/v1/feedback", json=payload)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("feedback_id", body)
        self.assertEqual(body["message"], "Feedback recorded.")

    def test_trial_detail_endpoint_returns_parsed_criteria(self) -> None:
        with patch("app.api.routes.fetch_trial_detail", new=AsyncMock(return_value=SAMPLE_TRIALS[0])):
            response = self.client.get("/v1/trials/NCT_DEMO_001")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["nct_id"], "NCT_DEMO_001")
        self.assertIn("parsed_criteria", body)
        self.assertIn("evidence_links", body)
        self.assertTrue(body["evidence_links"])
        self.assertTrue(len(body["parsed_criteria"]) >= 1)

    def test_trial_detail_endpoint_not_found_shape(self) -> None:
        with patch("app.api.routes.fetch_trial_detail", new=AsyncMock(return_value=None)):
            response = self.client.get("/v1/trials/NCT_UNKNOWN")

        self.assertEqual(response.status_code, 404)
        body = response.json()
        self.assertEqual(body["error"]["code"], "trial_not_found")

    def test_feedback_export_endpoint(self) -> None:
        response = self.client.get("/v1/feedback/export?limit=20")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("generated_at", body)
        self.assertIn("total_events", body)
        self.assertIn("items", body)

    def test_authz_denial_summary_endpoint(self) -> None:
        payload = AuthzDenialSummaryResponse(
            generated_at=datetime.now(timezone.utc),
            total_events=3,
            by_reason=[AuthzDenialSummaryItem(key="forbidden_role", count=2)],
            by_path=[AuthzDenialSummaryItem(key="/v1/feedback", count=2)],
        )
        with patch("app.api.routes.summarize_authz_denials", return_value=payload):
            response = self.client.get("/v1/authz/denials/summary?limit=25")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["total_events"], 3)
        self.assertEqual(body["by_reason"][0]["key"], "forbidden_role")
        self.assertEqual(body["by_path"][0]["key"], "/v1/feedback")

    def test_clinician_action_endpoint_records_response(self) -> None:
        payload = {
            "run_id": "run-demo",
            "nct_id": "NCT_DEMO_001",
            "action": "bookmarked",
            "notes": "Will review with tumor board.",
            "metadata": {"source": "ui"},
        }
        response = self.client.post("/v1/actions", json=payload)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("action_id", body)
        self.assertEqual(body["message"], "Clinician action recorded.")

    def test_list_actions_endpoint_returns_array(self) -> None:
        response = self.client.get("/v1/actions?limit=20")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIsInstance(body, list)

    def test_auth_guard_denies_missing_role_when_enabled(self) -> None:
        payload = {
            "run_id": "run-demo",
            "nct_id": "NCT_DEMO_001",
            "feedback": "accepted",
        }
        with patch("app.services.authz.auth_guards_enabled", return_value=True):
            response = self.client.post("/v1/feedback", json=payload)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "forbidden")

    def test_auth_guard_allows_authorized_role_and_key(self) -> None:
        payload = {
            "run_id": "run-demo",
            "nct_id": "NCT_DEMO_001",
            "feedback": "accepted",
        }
        with (
            patch("app.services.authz.auth_guards_enabled", return_value=True),
            patch("app.services.authz._configured_api_key", return_value="secret"),
        ):
            response = self.client.post(
                "/v1/feedback",
                json=payload,
                headers={"x-user-role": "physician", "x-api-key": "secret"},
            )
        self.assertEqual(response.status_code, 200)

    def test_feedback_materialize_endpoint(self) -> None:
        response = self.client.post("/v1/feedback/materialize?limit=50")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("dataset_id", body)
        self.assertIn("output_path", body)


if __name__ == "__main__":
    unittest.main()
