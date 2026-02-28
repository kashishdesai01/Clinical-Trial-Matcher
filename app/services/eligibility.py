from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

from app.models.schemas import (
    BiomarkerStatus,
    CriterionEvidence,
    CriterionResult,
    EligibilityStatus,
    LabResult,
    MatchConfidenceLabel,
    ParsedCriterionTrace,
    PatientProfile,
    ScoreBreakdown,
    TrialMatch,
)
from app.services.criteria_parser import (
    CriterionSection,
    CriterionType,
    ParsedCriterion,
    parse_eligibility_criteria,
)


_EGFR_TKI_NAMES = {"erlotinib", "gefitinib", "afatinib", "dacomitinib", "osimertinib"}
_ALK_INHIBITOR_NAMES = {"crizotinib", "alectinib", "brigatinib", "lorlatinib", "ceritinib"}
_LAB_CONVERSIONS: dict[tuple[str, str, str], float] = {
    # value_in_target = value_in_source * factor
    ("creatinine", "umol/L", "mg/dL"): 1.0 / 88.4,
    ("creatinine", "mg/dL", "umol/L"): 88.4,
    ("bilirubin", "umol/L", "mg/dL"): 1.0 / 17.104,
    ("bilirubin", "mg/dL", "umol/L"): 17.104,
    ("hemoglobin", "g/L", "g/dL"): 0.1,
    ("hemoglobin", "g/dL", "g/L"): 10.0,
}


def _as_text(value: Any) -> str:
    return str(value) if value is not None else ""


def _extract_trial_fields(study: dict[str, Any]) -> tuple[str, str, str, str, str, str, str]:
    protocol = study.get("protocolSection", {})
    ident = protocol.get("identificationModule", {})
    status_module = protocol.get("statusModule", {})
    eligibility_module = protocol.get("eligibilityModule", {})
    phase = study.get("normalized_phase") or ",".join(
        protocol.get("designModule", {}).get("phases", [])
    ) or "UNKNOWN"
    nct_id = ident.get("nctId", "UNKNOWN_NCT")
    title = ident.get("briefTitle", "Untitled Trial")
    status = status_module.get("overallStatus", "UNKNOWN")
    updated = status_module.get("lastUpdateSubmitDate")
    sex = eligibility_module.get("sex", "ALL")
    criteria = eligibility_module.get("eligibilityCriteria", "")
    return nct_id, title, phase, status, _as_text(updated), _as_text(sex), _as_text(criteria)


def _parse_age_years(age_field: str | None) -> int | None:
    if not age_field:
        return None
    match = re.search(r"(\d+)\s*year", age_field.lower())
    if not match:
        return None
    return int(match.group(1))


def _contains_nsclc(profile: PatientProfile) -> bool:
    for diagnosis in profile.diagnoses:
        text = diagnosis.text.lower()
        if "non-small cell" in text or "nsclc" in text:
            return True
        code = (diagnosis.code or "").upper()
        if code.startswith("C34"):
            return True
    return False


def _has_therapy(profile: PatientProfile, names: set[str]) -> bool:
    for therapy in profile.therapies:
        if therapy.name.lower() in names:
            return True
    return False


def _has_comorbidity(profile: PatientProfile, keyword: str) -> bool:
    keyword = keyword.lower()
    for comorbidity in profile.comorbidities:
        if keyword in comorbidity.text.lower():
            return True
    return False


def _build_explanation(status: EligibilityStatus, evidence: list[CriterionEvidence], title: str) -> str:
    if status == EligibilityStatus.INELIGIBLE:
        blockers = [
            item.trial_text
            for item in evidence
            if item.hard_exclusion and item.result == CriterionResult.NOT_MET
        ]
        reason = blockers[0] if blockers else "one or more exclusion criteria conflicts"
        return f"Ineligible for {title} because of {reason}."

    unknowns = [item.trial_text for item in evidence if item.result == CriterionResult.UNKNOWN]
    if status == EligibilityStatus.NEEDS_REVIEW and unknowns:
        return f"Needs review for {title}; missing or ambiguous data for: {', '.join(unknowns[:3])}."

    met_count = len([item for item in evidence if item.result == CriterionResult.MET])
    return f"Eligible for {title} based on deterministic checks across {met_count} criteria."


def _confidence_label(score: float) -> MatchConfidenceLabel:
    if score >= 0.90:
        return MatchConfidenceLabel.HIGH
    if score >= 0.70:
        return MatchConfidenceLabel.PROBABLE
    return MatchConfidenceLabel.POSSIBLE


def _apply_ecog_criterion(
    profile: PatientProfile,
    criterion: ParsedCriterion,
    add_evidence: Any,
    unknown_requirements: list[str],
) -> float:
    if profile.ecog is None:
        add_evidence(
            trial_text=criterion.raw_text,
            patient_value="missing",
            result=CriterionResult.UNKNOWN,
            source="profile.ecog",
        )
        unknown_requirements.append("ECOG performance status")
        return 0.5

    min_v = int(criterion.min_value) if criterion.min_value is not None else 0
    max_v = int(criterion.max_value) if criterion.max_value is not None else 5
    within = min_v <= profile.ecog <= max_v
    hard = criterion.section == CriterionSection.INCLUSION and not within
    add_evidence(
        trial_text=criterion.raw_text,
        patient_value=str(profile.ecog),
        result=CriterionResult.MET if within else CriterionResult.NOT_MET,
        source="profile.ecog",
        hard_exclusion=hard,
    )
    return 1.0 if within else 0.0


def _apply_biomarker_criterion(
    profile: PatientProfile,
    criterion: ParsedCriterion,
    add_evidence: Any,
    unknown_requirements: list[str],
) -> tuple[float, bool]:
    gene = criterion.entity or "UNKNOWN"
    marker_map = {item.gene.upper(): item.status for item in profile.biomarkers}
    status = marker_map.get(gene)

    if criterion.section == CriterionSection.INCLUSION:
        if status is None or status == BiomarkerStatus.UNKNOWN:
            add_evidence(
                trial_text=criterion.raw_text,
                patient_value="missing",
                result=CriterionResult.UNKNOWN,
                source="profile.biomarkers",
            )
            unknown_requirements.append(f"{gene} biomarker status")
            return 0.5, False

        if status == BiomarkerStatus.POSITIVE:
            add_evidence(
                trial_text=criterion.raw_text,
                patient_value="positive",
                result=CriterionResult.MET,
                source="profile.biomarkers",
            )
            return 1.0, False

        add_evidence(
            trial_text=criterion.raw_text,
            patient_value="negative",
            result=CriterionResult.NOT_MET,
            source="profile.biomarkers",
            hard_exclusion=True,
        )
        return 0.0, True

    # Exclusion section biomarker logic.
    if status is None or status == BiomarkerStatus.UNKNOWN:
        add_evidence(
            trial_text=criterion.raw_text,
            patient_value="missing",
            result=CriterionResult.UNKNOWN,
            source="profile.biomarkers",
        )
        unknown_requirements.append(f"{gene} biomarker status")
        return 0.5, False

    excluded = status == BiomarkerStatus.POSITIVE
    add_evidence(
        trial_text=criterion.raw_text,
        patient_value="positive" if status == BiomarkerStatus.POSITIVE else "negative",
        result=CriterionResult.NOT_MET if excluded else CriterionResult.MET,
        source="profile.biomarkers",
        hard_exclusion=excluded,
    )
    return (0.0 if excluded else 1.0), excluded


def _apply_therapy_criterion(
    profile: PatientProfile,
    criterion: ParsedCriterion,
    add_evidence: Any,
) -> tuple[float, bool]:
    if criterion.entity == "EGFR_TKI":
        has_prior = _has_therapy(profile, _EGFR_TKI_NAMES)
        add_evidence(
            trial_text=criterion.raw_text,
            patient_value="prior EGFR TKI" if has_prior else "none documented",
            result=CriterionResult.NOT_MET if has_prior else CriterionResult.MET,
            source="profile.therapies",
            hard_exclusion=has_prior,
        )
        return (0.0 if has_prior else 1.0), has_prior

    if criterion.entity == "ALK_INHIBITOR":
        has_prior = _has_therapy(profile, _ALK_INHIBITOR_NAMES)
        add_evidence(
            trial_text=criterion.raw_text,
            patient_value="prior ALK inhibitor" if has_prior else "none documented",
            result=CriterionResult.NOT_MET if has_prior else CriterionResult.MET,
            source="profile.therapies",
            hard_exclusion=has_prior,
        )
        return (0.0 if has_prior else 1.0), has_prior

    return 0.7, False


def _apply_comorbidity_criterion(
    profile: PatientProfile,
    criterion: ParsedCriterion,
    add_evidence: Any,
) -> bool:
    if criterion.entity == "HEPATITIS_B_OR_C":
        has_condition = _has_comorbidity(profile, "hepatitis b") or _has_comorbidity(profile, "hepatitis c")
        add_evidence(
            trial_text=criterion.raw_text,
            patient_value="hepatitis documented" if has_condition else "none documented",
            result=CriterionResult.NOT_MET if has_condition else CriterionResult.MET,
            source="profile.comorbidities",
            hard_exclusion=has_condition,
        )
        return has_condition

    if criterion.entity == "HIV":
        has_condition = _has_comorbidity(profile, "hiv")
        add_evidence(
            trial_text=criterion.raw_text,
            patient_value="hiv documented" if has_condition else "none documented",
            result=CriterionResult.NOT_MET if has_condition else CriterionResult.MET,
            source="profile.comorbidities",
            hard_exclusion=has_condition,
        )
        return has_condition

    return False


def _find_latest_lab(profile: PatientProfile, lab_entity: str) -> LabResult | None:
    aliases: dict[str, tuple[str, ...]] = {
        "creatinine": ("creatinine",),
        "bilirubin": ("bilirubin",),
        "lvef": ("lvef", "ejection fraction"),
        "hemoglobin": ("hemoglobin", "hgb"),
        "platelet": ("platelet", "plt"),
        "anc": ("anc", "absolute neutrophil"),
    }
    keys = aliases.get(lab_entity, (lab_entity,))
    candidates: list[LabResult] = []
    for lab in profile.labs:
        label = lab.name.lower()
        if any(token in label for token in keys):
            candidates.append(lab)
    if not candidates:
        return None

    def key_fn(item: LabResult) -> str:
        return item.date or ""

    candidates.sort(key=key_fn, reverse=True)
    return candidates[0]


def _check_numeric_operator(value: float, operator: str | None, min_value: float | None, max_value: float | None) -> bool:
    if operator == "range" and min_value is not None and max_value is not None:
        return min_value <= value <= max_value
    if operator == "gte" and min_value is not None:
        return value >= min_value
    if operator == "gt" and min_value is not None:
        return value > min_value
    if operator == "lte" and max_value is not None:
        return value <= max_value
    if operator == "lt" and max_value is not None:
        return value < max_value
    return True


def _normalize_unit(unit: str | None) -> str | None:
    if unit is None:
        return None
    token = unit.strip().replace("μ", "u").replace("µ", "u").lower()
    if token in {"mg/dl", "mg per dl"}:
        return "mg/dL"
    if token in {"umol/l", "µmol/l", "μmol/l"}:
        return "umol/L"
    if token in {"mmol/l"}:
        return "mmol/L"
    if token in {"g/dl"}:
        return "g/dL"
    if token in {"g/l"}:
        return "g/L"
    if token == "%":
        return "%"
    if token in {"x_uln", "x uln", "xuln"}:
        return "x_uln"
    return unit


def _convert_unit(entity: str, value: float, source_unit: str | None, target_unit: str | None) -> float | None:
    s = _normalize_unit(source_unit)
    t = _normalize_unit(target_unit)
    if s is None or t is None:
        return None
    if s == t:
        return value
    factor = _LAB_CONVERSIONS.get((entity, s, t))
    if factor is None:
        return None
    return value * factor


def _apply_lab_criterion(
    profile: PatientProfile,
    criterion: ParsedCriterion,
    add_evidence: Any,
    unknown_requirements: list[str],
) -> tuple[float, bool]:
    entity = criterion.entity or "lab"
    lab = _find_latest_lab(profile, entity)
    if lab is None or lab.value is None:
        add_evidence(
            trial_text=criterion.raw_text,
            patient_value="missing",
            result=CriterionResult.UNKNOWN,
            source="profile.labs",
        )
        unknown_requirements.append(f"{entity} lab value")
        return 0.5, False

    criterion_unit = _normalize_unit(criterion.unit)
    lab_unit = _normalize_unit(lab.unit)
    comparable_value = float(lab.value)

    if criterion_unit == "x_uln":
        if lab.reference_upper is None or lab.reference_upper <= 0:
            add_evidence(
                trial_text=criterion.raw_text,
                patient_value=f"{lab.value} {lab.unit or ''}".strip(),
                result=CriterionResult.UNKNOWN,
                source="profile.labs",
            )
            unknown_requirements.append(f"{entity} ULN context")
            return 0.5, False
        ratio = lab.value / lab.reference_upper
        met = _check_numeric_operator(ratio, criterion.operator, criterion.min_value, criterion.max_value)
        hard = criterion.section == CriterionSection.INCLUSION and not met
        add_evidence(
            trial_text=criterion.raw_text,
            patient_value=f"{lab.value} {lab.unit or ''} ({ratio:.2f} x ULN)".strip(),
            result=CriterionResult.MET if met else CriterionResult.NOT_MET,
            source="profile.labs",
            hard_exclusion=hard,
        )
        return (1.0 if met else 0.0), hard

    if criterion_unit is not None and lab_unit is not None and criterion_unit != lab_unit:
        converted = _convert_unit(entity, lab.value, lab_unit, criterion_unit)
        if converted is None:
            add_evidence(
                trial_text=criterion.raw_text,
                patient_value=f"{lab.value} {lab.unit or ''}",
                result=CriterionResult.UNKNOWN,
                source="profile.labs",
            )
            unknown_requirements.append(f"{entity} unit conversion ({lab_unit}->{criterion_unit})")
            return 0.5, False
        comparable_value = converted

    met = _check_numeric_operator(comparable_value, criterion.operator, criterion.min_value, criterion.max_value)
    hard = criterion.section == CriterionSection.INCLUSION and not met
    add_evidence(
        trial_text=criterion.raw_text,
        patient_value=f"{comparable_value:.3f} {criterion_unit or lab_unit or ''}".strip(),
        result=CriterionResult.MET if met else CriterionResult.NOT_MET,
        source="profile.labs",
        hard_exclusion=hard,
    )
    return (1.0 if met else 0.0), hard


def _parse_iso_date(date_str: str | None) -> datetime | None:
    if not date_str:
        return None
    token = date_str.strip()
    if token.endswith("Z"):
        token = token[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(token)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _latest_therapy_end_date(profile: PatientProfile) -> datetime | None:
    parsed_dates: list[datetime] = []
    for therapy in profile.therapies:
        parsed = _parse_iso_date(therapy.end or therapy.start)
        if parsed is not None:
            parsed_dates.append(parsed)
    if not parsed_dates:
        return None
    parsed_dates.sort(reverse=True)
    return parsed_dates[0]


def _apply_time_since_event_criterion(
    profile: PatientProfile,
    criterion: ParsedCriterion,
    add_evidence: Any,
    unknown_requirements: list[str],
) -> tuple[float, bool]:
    if criterion.entity != "prior_therapy":
        add_evidence(
            trial_text=criterion.raw_text,
            patient_value="unsupported event type",
            result=CriterionResult.UNKNOWN,
            source="profile.therapies",
        )
        unknown_requirements.append("event date for time-window criterion")
        return 0.5, False

    last_end = _latest_therapy_end_date(profile)
    if last_end is None:
        add_evidence(
            trial_text=criterion.raw_text,
            patient_value="missing therapy timeline",
            result=CriterionResult.UNKNOWN,
            source="profile.therapies",
        )
        unknown_requirements.append("therapy end date")
        return 0.5, False

    days_since = (datetime.now(timezone.utc) - last_end).days
    met = True
    if criterion.operator in {"since_min_days"} and criterion.min_value is not None:
        met = days_since >= int(criterion.min_value)
    elif criterion.operator in {"since_max_days", "within_days"} and criterion.max_value is not None:
        met = days_since <= int(criterion.max_value)

    hard = criterion.section == CriterionSection.INCLUSION and not met
    add_evidence(
        trial_text=criterion.raw_text,
        patient_value=f"{days_since} days since therapy end",
        result=CriterionResult.MET if met else CriterionResult.NOT_MET,
        source="profile.therapies",
        hard_exclusion=hard,
    )
    return (1.0 if met else 0.0), hard


def evaluate_trial(profile: PatientProfile, study: dict[str, Any]) -> TrialMatch:
    nct_id, title, phase, status, updated, sex_rule, criteria_text = _extract_trial_fields(study)
    protocol = study.get("protocolSection", {})
    eligibility_module = protocol.get("eligibilityModule", {})
    evidence: list[CriterionEvidence] = []
    unknown_requirements: list[str] = []
    hard_exclusion_triggered = False
    index = 1

    def add_evidence(
        trial_text: str,
        patient_value: str,
        result: CriterionResult,
        source: str,
        hard_exclusion: bool = False,
        parsed_criterion_id: str | None = None,
    ) -> None:
        nonlocal index
        evidence.append(
            CriterionEvidence(
                criterion_id=f"crit_{index:03d}",
                parsed_criterion_id=parsed_criterion_id,
                trial_text=trial_text,
                patient_value=patient_value,
                result=result,
                source=source,
                hard_exclusion=hard_exclusion,
            )
        )
        index += 1

    # V1 domain scope gate.
    diagnosis_match = _contains_nsclc(profile)
    add_evidence(
        trial_text="Diagnosis includes NSCLC",
        patient_value="yes" if diagnosis_match else "no",
        result=CriterionResult.MET if diagnosis_match else CriterionResult.NOT_MET,
        source="profile.diagnoses",
        hard_exclusion=not diagnosis_match,
    )
    if not diagnosis_match:
        hard_exclusion_triggered = True

    # Sex rule from eligibility module.
    patient_sex = profile.sex.value
    normalized_sex = sex_rule.upper()
    sex_met = normalized_sex in {"ALL", "ANY", ""} or patient_sex == normalized_sex
    add_evidence(
        trial_text=f"Sex eligibility: {sex_rule}",
        patient_value=patient_sex,
        result=CriterionResult.MET if sex_met else CriterionResult.NOT_MET,
        source="profile.sex",
        hard_exclusion=not sex_met,
    )
    if not sex_met:
        hard_exclusion_triggered = True

    # Age bounds from explicit module fields.
    min_age = _parse_age_years(eligibility_module.get("minimumAge"))
    max_age = _parse_age_years(eligibility_module.get("maximumAge"))
    age_met = True
    if min_age is not None and profile.age < min_age:
        age_met = False
    if max_age is not None and profile.age > max_age:
        age_met = False
    age_rule = f"Age range: {eligibility_module.get('minimumAge', 'N/A')} - {eligibility_module.get('maximumAge', 'N/A')}"
    add_evidence(
        trial_text=age_rule,
        patient_value=str(profile.age),
        result=CriterionResult.MET if age_met else CriterionResult.NOT_MET,
        source="profile.age",
        hard_exclusion=not age_met,
    )
    if not age_met:
        hard_exclusion_triggered = True

    parsed = parse_eligibility_criteria(criteria_text)
    parsed_traces: list[ParsedCriterionTrace] = []
    parsed_id_by_idx: dict[int, str] = {}
    for idx, criterion in enumerate(parsed, start=1):
        parsed_id = f"parsed_{idx:03d}"
        parsed_id_by_idx[idx - 1] = parsed_id
        parsed_traces.append(
            ParsedCriterionTrace(
                parsed_criterion_id=parsed_id,
                section=criterion.section.value,
                criterion_type=criterion.criterion_type.value,
                raw_text=criterion.raw_text,
                entity=criterion.entity,
                operator=criterion.operator,
                min_value=criterion.min_value,
                max_value=criterion.max_value,
                unit=criterion.unit,
            )
        )
    ecog_scores: list[float] = []
    biomarker_scores: list[float] = []
    prior_scores: list[float] = []
    lab_scores: list[float] = []
    time_scores: list[float] = []

    for idx, criterion in enumerate(parsed):
        parsed_id = parsed_id_by_idx[idx]
        if criterion.criterion_type == CriterionType.ECOG and criterion.operator == "range":
            ecog_score = _apply_ecog_criterion(
                profile,
                criterion,
                lambda **kwargs: add_evidence(**kwargs, parsed_criterion_id=parsed_id),
                unknown_requirements,
            )
            ecog_scores.append(ecog_score)
            if ecog_score == 0.0 and criterion.section == CriterionSection.INCLUSION:
                hard_exclusion_triggered = True
            continue

        if criterion.criterion_type == CriterionType.BIOMARKER:
            score, blocked = _apply_biomarker_criterion(
                profile,
                criterion,
                lambda **kwargs: add_evidence(**kwargs, parsed_criterion_id=parsed_id),
                unknown_requirements,
            )
            biomarker_scores.append(score)
            if blocked:
                hard_exclusion_triggered = True
            continue

        if criterion.criterion_type == CriterionType.THERAPY and criterion.section == CriterionSection.EXCLUSION:
            score, blocked = _apply_therapy_criterion(
                profile,
                criterion,
                lambda **kwargs: add_evidence(**kwargs, parsed_criterion_id=parsed_id),
            )
            prior_scores.append(score)
            if blocked:
                hard_exclusion_triggered = True
            continue

        if criterion.criterion_type == CriterionType.COMORBIDITY and criterion.section == CriterionSection.EXCLUSION:
            blocked = _apply_comorbidity_criterion(
                profile,
                criterion,
                lambda **kwargs: add_evidence(**kwargs, parsed_criterion_id=parsed_id),
            )
            if blocked:
                hard_exclusion_triggered = True
            continue

        if criterion.criterion_type == CriterionType.LAB:
            score, blocked = _apply_lab_criterion(
                profile,
                criterion,
                lambda **kwargs: add_evidence(**kwargs, parsed_criterion_id=parsed_id),
                unknown_requirements,
            )
            lab_scores.append(score)
            if blocked:
                hard_exclusion_triggered = True
            continue

        if criterion.criterion_type == CriterionType.TIME_SINCE_EVENT:
            score, blocked = _apply_time_since_event_criterion(
                profile,
                criterion,
                lambda **kwargs: add_evidence(**kwargs, parsed_criterion_id=parsed_id),
                unknown_requirements,
            )
            time_scores.append(score)
            if blocked:
                hard_exclusion_triggered = True
            continue

    # Score features align with the five-dimensional rubric in the implementation spec.
    diagnosis_feature = 1.0 if diagnosis_match else 0.0
    ecog_feature = min(ecog_scores) if ecog_scores else 1.0
    lab_feature = sum(lab_scores) / len(lab_scores) if lab_scores else 1.0
    time_feature = sum(time_scores) / len(time_scores) if time_scores else 1.0
    eligibility_feature = round((ecog_feature + lab_feature + time_feature) / 3.0, 3)
    biomarker_feature = sum(biomarker_scores) / len(biomarker_scores) if biomarker_scores else 1.0
    prior_feature = sum(prior_scores) / len(prior_scores) if prior_scores else 0.7
    logistics_feature = 0.6 if profile.location else 0.5

    score = (
        0.35 * diagnosis_feature
        + 0.25 * eligibility_feature
        + 0.20 * biomarker_feature
        + 0.10 * prior_feature
        + 0.10 * logistics_feature
    )
    score = round(max(0.0, min(1.0, score)), 3)

    has_unknown = any(item.result == CriterionResult.UNKNOWN for item in evidence)
    if hard_exclusion_triggered:
        eligibility_status = EligibilityStatus.INELIGIBLE
    elif has_unknown:
        eligibility_status = EligibilityStatus.NEEDS_REVIEW
    else:
        eligibility_status = EligibilityStatus.ELIGIBLE

    explanation = _build_explanation(eligibility_status, evidence, title)

    score_breakdown = ScoreBreakdown(
        diagnosis_condition_match=round(diagnosis_feature, 3),
        eligibility_criteria_coverage=round(eligibility_feature, 3),
        biomarker_genomic_match=round(biomarker_feature, 3),
        phase_treatment_alignment=round(prior_feature, 3),
        geographic_logistical_fit=round(logistics_feature, 3),
        confidence_label=_confidence_label(score),
    )

    return TrialMatch(
        nct_id=nct_id,
        title=title,
        phase=phase,
        status=status,
        eligibility_status=eligibility_status,
        match_score=score,
        score_breakdown=score_breakdown,
        hard_exclusion_triggered=hard_exclusion_triggered,
        parsed_criteria=parsed_traces,
        criteria_evidence=evidence,
        unknown_requirements=sorted(set(unknown_requirements)),
        explanation=explanation,
        last_updated=updated or None,
    )
