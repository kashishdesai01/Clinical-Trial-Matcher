from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile
import unittest

from app.models.schemas import (
    Diagnosis,
    MatchOptions,
    MatchResponse,
    PatientProfile,
    Sex,
    StatusSummary,
)
from app.services.db import SQLALCHEMY_AVAILABLE, init_db, reset_db_state_for_tests, save_match_run
from app.services.run_history import get_run_detail, get_run_summaries


@unittest.skipUnless(SQLALCHEMY_AVAILABLE, "SQLAlchemy not installed in current environment.")
class RunHistoryDbTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.NamedTemporaryFile(prefix="ctm_runs_", suffix=".db", delete=False)
        self._tmp.close()
        os.environ["DATABASE_URL"] = f"sqlite:///{self._tmp.name}"
        reset_db_state_for_tests()
        self.assertTrue(init_db())

    def tearDown(self) -> None:
        reset_db_state_for_tests()
        os.environ.pop("DATABASE_URL", None)
        path = Path(self._tmp.name)
        if path.exists():
            path.unlink()

    def test_save_and_query_run_history(self) -> None:
        response = MatchResponse(
            run_id="run-history-1",
            processed_at=datetime.now(tz=timezone.utc),
            total_candidates_evaluated=2,
            status_summary=StatusSummary(eligible=1, needs_review=1, ineligible=0),
            warnings=["demo warning"],
            matches=[],
            audit_record_hash="audit-hash-1",
        )
        profile = PatientProfile(
            patient_id_hash="sha256-demo",
            age=60,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="NSCLC", code_system="ICD10", code="C34.9")],
        )
        options = MatchOptions(max_results=5)

        saved = save_match_run(
            response=response,
            profile=profile,
            options=options,
            input_source="json",
            fhir_extraction_summary=None,
        )
        self.assertTrue(saved)

        summaries = get_run_summaries(limit=10, offset=0)
        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0].run_id, "run-history-1")

        detail = get_run_detail("run-history-1")
        self.assertIsNotNone(detail)
        assert detail is not None
        self.assertEqual(detail.run_id, "run-history-1")
        self.assertEqual(detail.status_summary.eligible, 1)


if __name__ == "__main__":
    unittest.main()
