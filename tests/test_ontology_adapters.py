import unittest
from unittest.mock import MagicMock, patch

from app.services.ontology_adapters import map_mesh, map_snomed


class OntologyAdaptersTest(unittest.TestCase):
    def test_map_snomed_parses_clinical_tables_payload(self) -> None:
        response = MagicMock()
        response.raise_for_status.return_value = None
        response.json.return_value = [1, ["254637007"], None, [["Non-small cell lung carcinoma"]]]

        client = MagicMock()
        client.get.return_value = response

        with patch("app.services.ontology_adapters.httpx.Client") as client_cls:
            client_cls.return_value.__enter__.return_value = client
            hit = map_snomed("non-small cell lung cancer")

        self.assertIsNotNone(hit)
        self.assertEqual(hit.code, "254637007")
        self.assertEqual(hit.source_id, "254637007")
        self.assertIn("clinicaltables", hit.source_url)

    def test_map_mesh_parses_mesh_lookup_payload(self) -> None:
        response = MagicMock()
        response.raise_for_status.return_value = None
        response.json.return_value = [
            {
                "resource": "http://id.nlm.nih.gov/mesh/D002289",
                "label": "Carcinoma, Non-Small-Cell Lung",
            }
        ]

        client = MagicMock()
        client.get.return_value = response

        with patch("app.services.ontology_adapters.httpx.Client") as client_cls:
            client_cls.return_value.__enter__.return_value = client
            hit = map_mesh("non-small cell lung cancer")

        self.assertIsNotNone(hit)
        self.assertEqual(hit.code, "D002289")
        self.assertEqual(hit.source_id, "D002289")
        self.assertIn("mesh", hit.source_url)


if __name__ == "__main__":
    unittest.main()
