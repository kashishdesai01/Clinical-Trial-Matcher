import unittest

from app.services.criteria_parser import (
    CriterionSection,
    CriterionType,
    parse_eligibility_criteria,
)


class CriteriaParserTest(unittest.TestCase):
    def test_parses_inclusion_and_exclusion_predicates(self) -> None:
        text = (
            "Inclusion Criteria:\n"
            "- ECOG 0-1\n"
            "- EGFR exon 19 deletion or exon 21 L858R mutation\n"
            "Exclusion Criteria:\n"
            "- Prior treatment with EGFR TKI\n"
            "- Active hepatitis B or C"
        )
        parsed = parse_eligibility_criteria(text)
        self.assertTrue(any(item.section == CriterionSection.INCLUSION for item in parsed))
        self.assertTrue(any(item.section == CriterionSection.EXCLUSION for item in parsed))
        self.assertTrue(any(item.criterion_type == CriterionType.ECOG for item in parsed))
        self.assertTrue(any(item.criterion_type == CriterionType.BIOMARKER for item in parsed))
        self.assertTrue(any(item.criterion_type == CriterionType.THERAPY for item in parsed))
        self.assertTrue(any(item.criterion_type == CriterionType.COMORBIDITY for item in parsed))

    def test_handles_headingless_text(self) -> None:
        text = "ECOG 0-2; NSCLC; Age >= 18"
        parsed = parse_eligibility_criteria(text)
        self.assertGreaterEqual(len(parsed), 3)
        self.assertTrue(any(item.criterion_type == CriterionType.DIAGNOSIS for item in parsed))
        self.assertTrue(any(item.criterion_type == CriterionType.AGE for item in parsed))

    def test_parses_lab_and_time_window(self) -> None:
        text = (
            "Inclusion Criteria:\n"
            "- Creatinine < 1.5 mg/dL\n"
            "- At least 14 days since prior therapy\n"
        )
        parsed = parse_eligibility_criteria(text)
        self.assertTrue(any(item.criterion_type == CriterionType.LAB for item in parsed))
        self.assertTrue(any(item.criterion_type == CriterionType.TIME_SINCE_EVENT for item in parsed))
        self.assertTrue(any(item.unit == "mg/dL" for item in parsed if item.criterion_type == CriterionType.LAB))

    def test_parses_uln_threshold(self) -> None:
        text = "Inclusion Criteria:\n- Bilirubin <= 1.5 x ULN"
        parsed = parse_eligibility_criteria(text)
        labs = [item for item in parsed if item.criterion_type == CriterionType.LAB]
        self.assertEqual(len(labs), 1)
        self.assertEqual(labs[0].unit, "x_uln")


if __name__ == "__main__":
    unittest.main()
