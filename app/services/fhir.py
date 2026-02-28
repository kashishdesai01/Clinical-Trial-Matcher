from __future__ import annotations

import hashlib
from datetime import date, datetime, timezone
from typing import Any

from app.models.schemas import (
    Biomarker,
    BiomarkerStatus,
    Comorbidity,
    Diagnosis,
    FhirExtractionSummary,
    LabResult,
    PatientProfile,
    Sex,
    Therapy,
)


_KNOWN_BIOMARKERS = ("EGFR", "ALK", "ROS1", "KRAS", "BRAF", "MET", "RET")


def _entries(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    raw = bundle.get("entry")
    if isinstance(raw, list):
        return raw
    return []


def _resource(entry: dict[str, Any]) -> dict[str, Any]:
    resource = entry.get("resource")
    if isinstance(resource, dict):
        return resource
    return {}


def _resource_type(resource: dict[str, Any]) -> str:
    return str(resource.get("resourceType") or "")


def _read_text_from_codeable_concept(concept: dict[str, Any]) -> tuple[str | None, str | None, str | None]:
    text = concept.get("text")
    coding = concept.get("coding")
    if isinstance(coding, list) and coding:
        first = coding[0] if isinstance(coding[0], dict) else {}
        return (
            str(first.get("system")) if first.get("system") else None,
            str(first.get("code")) if first.get("code") else None,
            str(text or first.get("display") or first.get("code")) if (text or first.get("display") or first.get("code")) else None,
        )
    if text:
        return None, None, str(text)
    return None, None, None


def _sex_from_fhir_gender(gender: str | None) -> Sex:
    token = (gender or "").strip().lower()
    if token == "male":
        return Sex.M
    if token == "female":
        return Sex.F
    return Sex.O


def _compute_age(birth_date: str | None) -> int:
    if not birth_date:
        return 0
    try:
        born = date.fromisoformat(birth_date)
    except ValueError:
        return 0
    today = datetime.now(timezone.utc).date()
    age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return max(age, 0)


def _extract_patient_id_hash(resource: dict[str, Any]) -> str:
    raw = str(resource.get("id") or "unknown-patient")
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _extract_ecog(observation: dict[str, Any]) -> int | None:
    code = observation.get("code", {})
    _, _, label = _read_text_from_codeable_concept(code if isinstance(code, dict) else {})
    label_token = (label or "").upper()
    if "ECOG" not in label_token:
        return None

    value_integer = observation.get("valueInteger")
    if isinstance(value_integer, int):
        return value_integer

    value_quantity = observation.get("valueQuantity")
    if isinstance(value_quantity, dict):
        val = value_quantity.get("value")
        if isinstance(val, (int, float)):
            return int(val)
    return None


def _extract_biomarker(observation: dict[str, Any]) -> Biomarker | None:
    code = observation.get("code", {})
    _, _, label = _read_text_from_codeable_concept(code if isinstance(code, dict) else {})
    marker = None
    upper_label = (label or "").upper()
    for candidate in _KNOWN_BIOMARKERS:
        if candidate in upper_label:
            marker = candidate
            break
    if marker is None:
        return None

    status = BiomarkerStatus.UNKNOWN
    value_concept = observation.get("valueCodeableConcept")
    tokens: list[str] = []
    if isinstance(value_concept, dict):
        _, _, text = _read_text_from_codeable_concept(value_concept)
        if text:
            tokens.append(text.lower())
    interpretation = observation.get("interpretation")
    if isinstance(interpretation, list):
        for item in interpretation:
            if isinstance(item, dict):
                _, code, text = _read_text_from_codeable_concept(item)
                if code:
                    tokens.append(code.lower())
                if text:
                    tokens.append(text.lower())

    all_tokens = " ".join(tokens)
    if any(key in all_tokens for key in ("positive", "detected", "present", "pos")):
        status = BiomarkerStatus.POSITIVE
    elif any(key in all_tokens for key in ("negative", "not detected", "neg", "absent")):
        status = BiomarkerStatus.NEGATIVE

    value_string = observation.get("valueString")
    variant = str(value_string) if value_string else None
    return Biomarker(gene=marker, variant=variant, status=status)


def _extract_lab(observation: dict[str, Any]) -> LabResult | None:
    value_quantity = observation.get("valueQuantity")
    if not isinstance(value_quantity, dict):
        return None
    code = observation.get("code", {})
    system, loinc, label = _read_text_from_codeable_concept(code if isinstance(code, dict) else {})
    # Only keep explicit lab values.
    value = value_quantity.get("value")
    if not isinstance(value, (int, float)):
        return None
    if system and "loinc" not in system.lower() and not loinc:
        loinc = None
    reference_lower: float | None = None
    reference_upper: float | None = None
    reference_range = observation.get("referenceRange")
    if isinstance(reference_range, list) and reference_range:
        first = reference_range[0] if isinstance(reference_range[0], dict) else {}
        low = first.get("low")
        high = first.get("high")
        if isinstance(low, dict) and isinstance(low.get("value"), (int, float)):
            reference_lower = float(low.get("value"))
        if isinstance(high, dict) and isinstance(high.get("value"), (int, float)):
            reference_upper = float(high.get("value"))
    return LabResult(
        loinc=loinc,
        name=label or "Unknown Lab",
        value=float(value),
        unit=str(value_quantity.get("unit")) if value_quantity.get("unit") else None,
        date=str(observation.get("effectiveDateTime")) if observation.get("effectiveDateTime") else None,
        reference_lower=reference_lower,
        reference_upper=reference_upper,
    )


def extract_patient_profile(bundle: dict[str, Any]) -> tuple[PatientProfile, FhirExtractionSummary]:
    diagnoses: list[Diagnosis] = []
    biomarkers: list[Biomarker] = []
    therapies: list[Therapy] = []
    labs: list[LabResult] = []
    comorbidities: list[Comorbidity] = []
    summary = FhirExtractionSummary()

    patient_hash = hashlib.sha256("unknown-patient".encode("utf-8")).hexdigest()
    sex = Sex.O
    age = 0
    stage: str | None = None
    ecog: int | None = None

    for entry in _entries(bundle):
        resource = _resource(entry)
        if not resource:
            continue
        summary.resources_processed += 1
        r_type = _resource_type(resource)

        if r_type == "Patient":
            patient_hash = _extract_patient_id_hash(resource)
            sex = _sex_from_fhir_gender(str(resource.get("gender")) if resource.get("gender") else None)
            age = _compute_age(str(resource.get("birthDate")) if resource.get("birthDate") else None)
            continue

        if r_type == "Condition":
            code = resource.get("code", {})
            system, code_value, text = _read_text_from_codeable_concept(code if isinstance(code, dict) else {})
            if text:
                diagnoses.append(Diagnosis(code_system=system, code=code_value, text=text))
                summary.diagnoses_extracted += 1

                upper_text = text.upper()
                if "STAGE" in upper_text and stage is None:
                    stage = text
                if "HEPATITIS" in upper_text or "HIV" in upper_text:
                    comorbidities.append(Comorbidity(code_system=system, code=code_value, text=text))
            continue

        if r_type == "Observation":
            maybe_ecog = _extract_ecog(resource)
            if maybe_ecog is not None:
                ecog = maybe_ecog
                summary.ecog_found = True

            marker = _extract_biomarker(resource)
            if marker:
                biomarkers.append(marker)
                summary.biomarkers_extracted += 1

            lab = _extract_lab(resource)
            if lab:
                labs.append(lab)
                summary.labs_extracted += 1
            continue

        if r_type == "MedicationRequest":
            med = resource.get("medicationCodeableConcept", {})
            _, _, text = _read_text_from_codeable_concept(med if isinstance(med, dict) else {})
            if text:
                therapies.append(Therapy(name=text))
                summary.therapies_extracted += 1
            continue

    if not diagnoses:
        summary.warnings.append("No Condition resources extracted into diagnoses.")

    profile = PatientProfile(
        patient_id_hash=patient_hash,
        age=age,
        sex=sex,
        diagnoses=diagnoses,
        stage=stage,
        ecog=ecog,
        biomarkers=biomarkers,
        labs=labs,
        therapies=therapies,
        comorbidities=comorbidities,
    )
    return profile, summary
