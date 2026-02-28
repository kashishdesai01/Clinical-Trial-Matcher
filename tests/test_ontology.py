import unittest
from unittest.mock import patch

from app.models.schemas import Diagnosis, LabResult, PatientProfile, Sex, Therapy
from app.services.ontology_adapters import OntologyHit
from app.services.ontology import normalize_patient_profile


class OntologyNormalizationTest(unittest.TestCase):
    def test_heuristic_nsclc_mapping_sets_icd_code(self) -> None:
        profile = PatientProfile(
            patient_id_hash="demo",
            age=63,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="Non-small cell lung cancer")],
            biomarkers=[],
            labs=[],
            therapies=[],
            comorbidities=[],
        )

        result = normalize_patient_profile(profile)
        self.assertEqual(result.profile.diagnoses[0].code, "C34.90")
        self.assertEqual(result.profile.diagnoses[0].code_system, "ICD10")
        self.assertTrue(result.warnings)

    def test_existing_code_defaults_code_system(self) -> None:
        profile = PatientProfile(
            patient_id_hash="demo",
            age=63,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="NSCLC", code="C34.10")],
            biomarkers=[],
            labs=[],
            therapies=[],
            comorbidities=[],
        )

        result = normalize_patient_profile(profile)
        self.assertEqual(result.profile.diagnoses[0].code_system, "ICD10")

    def test_lab_and_medication_heuristic_mapping(self) -> None:
        profile = PatientProfile(
            patient_id_hash="demo",
            age=63,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="NSCLC", code="C34.10")],
            biomarkers=[],
            labs=[LabResult(name="Creatinine", value=1.2, unit="mg/dL")],
            therapies=[Therapy(name="Osimertinib")],
            comorbidities=[],
        )

        result = normalize_patient_profile(profile)
        self.assertEqual(result.profile.labs[0].loinc, "2160-0")
        self.assertEqual(result.profile.therapies[0].rxnorm, "1721963")
        self.assertEqual(result.summary["labs_mapped"], 1)
        self.assertEqual(result.summary["medications_mapped"], 1)
        self.assertIsNotNone(result.summary["average_confidence"])
        lab_trace = next((item for item in result.summary["entity_traces"] if item["entity_type"] == "lab"), None)
        self.assertIsNotNone(lab_trace)
        self.assertEqual(lab_trace["provenance"][0]["source_id"], "2160-0")
        self.assertEqual(lab_trace["provenance"][0]["source_url"], "https://loinc.org/")

    def test_external_snomed_mesh_mapping_traces(self) -> None:
        profile = PatientProfile(
            patient_id_hash="demo",
            age=63,
            sex=Sex.F,
            diagnoses=[Diagnosis(text="Non-small cell lung cancer")],
            biomarkers=[],
            labs=[],
            therapies=[],
            comorbidities=[],
        )

        with (
            patch("app.services.ontology.external_lookup_enabled", return_value=True),
            patch(
                "app.services.ontology._cached_snomed_lookup",
                return_value=OntologyHit(
                    code="254637007",
                    label="Non-small cell lung carcinoma",
                    source="NLM ClinicalTables SNOMEDCT",
                    confidence=0.76,
                ),
            ),
            patch(
                "app.services.ontology._cached_mesh_lookup",
                return_value=OntologyHit(
                    code="D002289",
                    label="Carcinoma, Non-Small-Cell Lung",
                    source="NLM MeSH API",
                    confidence=0.73,
                ),
            ),
        ):
            result = normalize_patient_profile(profile)

        self.assertTrue(result.summary["external_adapter_enabled"])
        self.assertEqual(result.summary["snomed_mapped"], 1)
        self.assertEqual(result.summary["mesh_mapped"], 1)
        trace = result.summary["entity_traces"][0]
        self.assertEqual(trace["snomed_id"], "254637007")
        self.assertEqual(trace["mesh_term"], "Carcinoma, Non-Small-Cell Lung")
        self.assertTrue(trace["provenance"])
        self.assertEqual(trace["provenance"][0]["system"], "ICD10")
        self.assertEqual(trace["provenance"][1]["system"], "SNOMED-CT")


if __name__ == "__main__":
    unittest.main()
