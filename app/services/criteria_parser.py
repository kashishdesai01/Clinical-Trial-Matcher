from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re


class CriterionSection(str, Enum):
    INCLUSION = "inclusion"
    EXCLUSION = "exclusion"


class CriterionType(str, Enum):
    AGE = "age"
    ECOG = "ecog"
    BIOMARKER = "biomarker"
    LAB = "lab"
    TIME_SINCE_EVENT = "time_since_event"
    THERAPY = "therapy"
    COMORBIDITY = "comorbidity"
    DIAGNOSIS = "diagnosis"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ParsedCriterion:
    section: CriterionSection
    criterion_type: CriterionType
    raw_text: str
    entity: str | None = None
    operator: str | None = None
    min_value: float | None = None
    max_value: float | None = None
    unit: str | None = None


_KNOWN_BIOMARKERS = ("EGFR", "ALK", "ROS1", "KRAS", "BRAF", "MET", "RET")
_KNOWN_LABS = (
    ("creatinine", "creatinine"),
    ("bilirubin", "bilirubin"),
    ("lvef", "lvef"),
    ("hemoglobin", "hemoglobin"),
    ("platelet", "platelet"),
    ("anc", "anc"),
)


def _clean_line(line: str) -> str:
    return re.sub(r"^\s*[-*•\d\.\)\(]+\s*", "", line).strip()


def _split_sections(criteria_text: str) -> list[tuple[CriterionSection, str]]:
    if not criteria_text.strip():
        return []

    rows: list[tuple[CriterionSection, str]] = []
    section = CriterionSection.INCLUSION
    saw_heading = False

    for raw in criteria_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        lower = line.lower()
        if "inclusion criteria" in lower:
            section = CriterionSection.INCLUSION
            saw_heading = True
            continue
        if "exclusion criteria" in lower:
            section = CriterionSection.EXCLUSION
            saw_heading = True
            continue

        cleaned = _clean_line(line)
        if cleaned:
            parts = [part.strip() for part in cleaned.split(";") if part.strip()]
            if parts:
                for part in parts:
                    rows.append((section, part))
            else:
                rows.append((section, cleaned))

    if rows and saw_heading:
        return rows

    # If headings are absent, treat sentence chunks as inclusion criteria.
    fallback_chunks = [chunk.strip() for chunk in re.split(r"[;\n]+", criteria_text) if chunk.strip()]
    return [(CriterionSection.INCLUSION, _clean_line(chunk)) for chunk in fallback_chunks]


def _parse_age(section: CriterionSection, line: str) -> ParsedCriterion | None:
    low = line.lower()
    if "age" not in low:
        return None

    range_match = re.search(r"age[^0-9]{0,8}(\d+)\s*(?:-|to)\s*(\d+)", low)
    if range_match:
        left = float(range_match.group(1))
        right = float(range_match.group(2))
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.AGE,
            raw_text=line,
            operator="range",
            min_value=min(left, right),
            max_value=max(left, right),
        )

    ge_match = re.search(r"age[^0-9]{0,10}(?:>=|≥|at least)\s*(\d+)", low)
    if ge_match:
        min_age = float(ge_match.group(1))
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.AGE,
            raw_text=line,
            operator="gte",
            min_value=min_age,
        )

    le_match = re.search(r"age[^0-9]{0,10}(?:<=|≤|at most|under)\s*(\d+)", low)
    if le_match:
        max_age = float(le_match.group(1))
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.AGE,
            raw_text=line,
            operator="lte",
            max_value=max_age,
        )

    return None


def _parse_ecog(section: CriterionSection, line: str) -> ParsedCriterion | None:
    low = line.lower()
    if "ecog" not in low:
        return None

    range_match = re.search(r"ecog[^0-9]{0,8}([0-5])\s*(?:-|to)\s*([0-5])", low)
    if not range_match:
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.ECOG,
            raw_text=line,
            operator="present",
        )

    left = float(range_match.group(1))
    right = float(range_match.group(2))
    return ParsedCriterion(
        section=section,
        criterion_type=CriterionType.ECOG,
        raw_text=line,
        operator="range",
        min_value=min(left, right),
        max_value=max(left, right),
    )


def _parse_biomarker(section: CriterionSection, line: str) -> ParsedCriterion | None:
    upper = line.upper()
    entity = next((gene for gene in _KNOWN_BIOMARKERS if gene in upper), None)
    if entity is None:
        return None

    if section == CriterionSection.EXCLUSION:
        operator = "exclude_positive"
    else:
        operator = "required_positive"

    return ParsedCriterion(
        section=section,
        criterion_type=CriterionType.BIOMARKER,
        raw_text=line,
        entity=entity,
        operator=operator,
    )


def _parse_therapy(section: CriterionSection, line: str) -> ParsedCriterion | None:
    low = line.lower()
    if "prior" not in low:
        return None
    if "egfr tki" in low:
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.THERAPY,
            raw_text=line,
            entity="EGFR_TKI",
            operator="prior_use",
        )
    if "alk inhibitor" in low:
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.THERAPY,
            raw_text=line,
            entity="ALK_INHIBITOR",
            operator="prior_use",
        )
    return None


def _parse_comorbidity(section: CriterionSection, line: str) -> ParsedCriterion | None:
    low = line.lower()
    if "hepatitis b" in low or "hepatitis c" in low:
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.COMORBIDITY,
            raw_text=line,
            entity="HEPATITIS_B_OR_C",
            operator="active",
        )
    if "hiv" in low:
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.COMORBIDITY,
            raw_text=line,
            entity="HIV",
            operator="active",
        )
    return None


def _parse_diagnosis(section: CriterionSection, line: str) -> ParsedCriterion | None:
    low = line.lower()
    if "non-small cell" in low or "nsclc" in low:
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.DIAGNOSIS,
            raw_text=line,
            entity="NSCLC",
            operator="contains",
        )
    return None


def _detect_lab_unit(low: str) -> str | None:
    if "x uln" in low or "× uln" in low:
        return "x_uln"
    if "mg/dl" in low:
        return "mg/dL"
    if "µmol/l" in low or "umol/l" in low:
        return "umol/L"
    if "mmol/l" in low:
        return "mmol/L"
    if "g/dl" in low:
        return "g/dL"
    if "g/l" in low:
        return "g/L"
    if "%" in low:
        return "%"
    return None


def _parse_lab(section: CriterionSection, line: str) -> ParsedCriterion | None:
    low = line.lower()
    entity = None
    for token, key in _KNOWN_LABS:
        if token in low:
            entity = key
            break
    if entity is None:
        return None

    operator: str | None = None
    min_value: float | None = None
    max_value: float | None = None
    unit: str | None = _detect_lab_unit(low)

    range_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)", low)
    if range_match:
        left = float(range_match.group(1))
        right = float(range_match.group(2))
        operator = "range"
        min_value = min(left, right)
        max_value = max(left, right)
    else:
        ge_match = re.search(r"(?:>=|≥|at least|>\s*=)\s*(\d+(?:\.\d+)?)", low)
        gt_match = re.search(r"(?:>\s*)(\d+(?:\.\d+)?)", low)
        le_match = re.search(r"(?:<=|≤|at most|<\s*=)\s*(\d+(?:\.\d+)?)", low)
        lt_match = re.search(r"(?:<\s*)(\d+(?:\.\d+)?)", low)
        if ge_match:
            operator = "gte"
            min_value = float(ge_match.group(1))
        elif le_match:
            operator = "lte"
            max_value = float(le_match.group(1))
        elif gt_match:
            operator = "gt"
            min_value = float(gt_match.group(1))
        elif lt_match:
            operator = "lt"
            max_value = float(lt_match.group(1))

    if operator is None:
        return None

    return ParsedCriterion(
        section=section,
        criterion_type=CriterionType.LAB,
        raw_text=line,
        entity=entity,
        operator=operator,
        min_value=min_value,
        max_value=max_value,
        unit=unit,
    )


def _parse_time_since_event(section: CriterionSection, line: str) -> ParsedCriterion | None:
    low = line.lower()
    if "since" not in low and "within" not in low:
        return None
    if not any(token in low for token in ("day", "week", "month", "year")):
        return None

    amount_match = re.search(r"(\d+)\s*(day|days|week|weeks|month|months|year|years)", low)
    if not amount_match:
        return None
    amount = float(amount_match.group(1))
    unit = amount_match.group(2)
    day_factor = 1.0
    if unit.startswith("week"):
        day_factor = 7.0
    elif unit.startswith("month"):
        day_factor = 30.0
    elif unit.startswith("year"):
        day_factor = 365.0
    days = amount * day_factor

    entity = "prior_therapy" if any(token in low for token in ("therapy", "treatment", "chemo")) else "event"

    if "within" in low:
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.TIME_SINCE_EVENT,
            raw_text=line,
            entity=entity,
            operator="within_days",
            max_value=days,
            unit="days",
        )

    if "at least" in low or ">=" in low or "≥" in low:
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.TIME_SINCE_EVENT,
            raw_text=line,
            entity=entity,
            operator="since_min_days",
            min_value=days,
            unit="days",
        )

    if "more than" in low or "greater than" in low:
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.TIME_SINCE_EVENT,
            raw_text=line,
            entity=entity,
            operator="since_min_days",
            min_value=days,
            unit="days",
        )

    if "less than" in low or "<=" in low or "≤" in low:
        return ParsedCriterion(
            section=section,
            criterion_type=CriterionType.TIME_SINCE_EVENT,
            raw_text=line,
            entity=entity,
            operator="since_max_days",
            max_value=days,
            unit="days",
        )

    return None


def _parse_line(section: CriterionSection, line: str) -> ParsedCriterion:
    for parser in (
        _parse_age,
        _parse_ecog,
        _parse_lab,
        _parse_time_since_event,
        _parse_therapy,
        _parse_comorbidity,
        _parse_biomarker,
        _parse_diagnosis,
    ):
        parsed = parser(section, line)
        if parsed is not None:
            return parsed

    return ParsedCriterion(section=section, criterion_type=CriterionType.UNKNOWN, raw_text=line)


def parse_eligibility_criteria(criteria_text: str) -> list[ParsedCriterion]:
    parsed = [_parse_line(section, line) for section, line in _split_sections(criteria_text)]
    # Deduplicate exact repeats while preserving order.
    seen: set[ParsedCriterion] = set()
    result: list[ParsedCriterion] = []
    for item in parsed:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result
