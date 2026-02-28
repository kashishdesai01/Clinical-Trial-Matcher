import unittest
from unittest.mock import AsyncMock, patch

import httpx

from app.data.sample_trials import SAMPLE_TRIALS
from app.models.schemas import Diagnosis, MatchOptions, PatientProfile, Sex
from app.services import clinicaltrials
from app.services.trial_cache import reset_cache_state_for_tests


class _FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            request = httpx.Request("GET", "https://clinicaltrials.gov/api/v2/studies")
            response = httpx.Response(self.status_code, request=request)
            raise httpx.HTTPStatusError("status error", request=request, response=response)

    def json(self) -> dict:
        return self._payload


class _SequenceClient:
    def __init__(self, sequence):
        self.sequence = list(sequence)
        self.calls = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def get(self, url, params=None):
        del url, params
        self.calls += 1
        item = self.sequence[min(self.calls - 1, len(self.sequence) - 1)]
        if isinstance(item, Exception):
            raise item
        return _FakeResponse(item)


class ClinicalTrialsClientTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        clinicaltrials.reset_client_state_for_tests()
        reset_cache_state_for_tests()
        self.profile = PatientProfile(
            patient_id_hash="demo",
            age=63,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="NSCLC")],
            biomarkers=[],
            labs=[],
            therapies=[],
            comorbidities=[],
        )
        self.options = MatchOptions(max_results=5, statuses=["RECRUITING"])

    async def test_fetch_trials_uses_cache_on_repeated_query(self) -> None:
        client = _SequenceClient([
            {
                "studies": [SAMPLE_TRIALS[0]],
            }
        ])

        with (
            patch("app.services.clinicaltrials.httpx.AsyncClient", return_value=client),
            patch("app.services.clinicaltrials._respect_rate_limit", new=AsyncMock()),
        ):
            first_trials, _ = await clinicaltrials.fetch_trials(self.profile, self.options)
            second_trials, _ = await clinicaltrials.fetch_trials(self.profile, self.options)

        self.assertEqual(client.calls, 1)
        self.assertEqual(len(first_trials), 1)
        self.assertEqual(len(second_trials), 1)

    async def test_fetch_trial_detail_retries_with_backoff(self) -> None:
        client = _SequenceClient(
            [
                httpx.ReadTimeout("timeout"),
                {"studies": [SAMPLE_TRIALS[0]]},
            ]
        )
        sleep_mock = AsyncMock()

        with (
            patch("app.services.clinicaltrials.httpx.AsyncClient", return_value=client),
            patch("app.services.clinicaltrials._respect_rate_limit", new=AsyncMock()),
            patch("app.services.clinicaltrials.asyncio.sleep", new=sleep_mock),
        ):
            study = await clinicaltrials.fetch_trial_detail("NCT_DEMO_001")

        self.assertIsNotNone(study)
        self.assertEqual(client.calls, 2)
        sleep_mock.assert_awaited_with(1.0)

    async def test_circuit_breaker_opens_after_consecutive_failures(self) -> None:
        client = _SequenceClient([httpx.ReadTimeout("timeout")])

        with (
            patch("app.services.clinicaltrials.httpx.AsyncClient", return_value=client),
            patch("app.services.clinicaltrials._respect_rate_limit", new=AsyncMock()),
            patch.object(clinicaltrials, "_MAX_RETRIES", 0),
            patch.object(clinicaltrials, "_CIRCUIT_FAILURE_THRESHOLD", 2),
            patch.object(clinicaltrials, "_CIRCUIT_OPEN_SECONDS", 60.0),
        ):
            with self.assertRaises(httpx.ReadTimeout):
                await clinicaltrials.fetch_trial_detail("NCT_DEMO_001")
            with self.assertRaises(httpx.ReadTimeout):
                await clinicaltrials.fetch_trial_detail("NCT_DEMO_001")
            with self.assertRaises(httpx.RequestError):
                await clinicaltrials.fetch_trial_detail("NCT_DEMO_001")

        self.assertEqual(client.calls, 2)


if __name__ == "__main__":
    unittest.main()
