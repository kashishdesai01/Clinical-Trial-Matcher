from __future__ import annotations

from dataclasses import dataclass

from app.models.schemas import Diagnosis, LabResult, PatientProfile, Therapy
from app.services.ontology_adapters import external_lookup_enabled, map_mesh, map_snomed


_LAB_LOINC_MAP: list[tuple[str, str, float]] = [
    ("creatinine", "2160-0", 0.92),
    ("bilirubin", "1975-2", 0.92),
    ("hemoglobin", "718-7", 0.9),
    ("platelet", "777-3", 0.9),
    ("anc", "751-8", 0.88),
]

_MED_RXNORM_MAP: list[tuple[str, str, float]] = [
    ("osimertinib", "1721963", 0.94),
    ("erlotinib", "722547", 0.94),
    ("gefitinib", "31448", 0.94),
    ("afatinib", "1311408", 0.93),
    ("alectinib", "1725062", 0.93),
    ("crizotinib", "1100702", 0.93),
]

_SNOMED_CACHE: dict[str, object | None] = {}
_MESH_CACHE: dict[str, object | None] = {}


@dataclass
class NormalizationResult:
    profile: PatientProfile
    warnings: list[str]
    summary: dict


def _provenance_entry(
    *,
    source_name: str,
    source_id: str | None,
    source_url: str | None,
    method: str,
    system: str | None = None,
    confidence: float | None = None,
    label: str | None = None,
) -> dict[str, object | None]:
    return {
        "source_name": source_name,
        "source_id": source_id,
        "source_url": source_url,
        "method": method,
        "system": system,
        "confidence": round(confidence, 3) if confidence is not None else None,
        "label": label,
    }


def _normalize_code_system(value: str | None) -> str | None:
    if value is None:
        return None
    token = value.strip().lower()
    if token in {"icd10", "icd-10", "icd10-cm", "icd_10"}:
        return "ICD10"
    if token in {"snomed", "snomed ct", "snomed_ct", "snomedct"}:
        return "SNOMED"
    if token in {"loinc"}:
        return "LOINC"
    if token in {"rxnorm"}:
        return "RXNORM"
    return value


def _heuristic_diagnosis_mapping(diagnosis: Diagnosis) -> tuple[Diagnosis, float, bool, str | None]:
    normalized = diagnosis.model_copy(deep=True)
    normalized.code_system = _normalize_code_system(normalized.code_system)

    text = diagnosis.text.lower()
    code = (diagnosis.code or "").upper()

    if code and normalized.code_system:
        return normalized, 0.98, True, None

    # Domain-focused bootstrap ontology mapping for NSCLC wedge.
    if not normalized.code and ("non-small cell" in text or "nsclc" in text):
        normalized.code = "C34.90"
        normalized.code_system = normalized.code_system or "ICD10"
        return normalized, 0.84, True, "Heuristic ICD10 mapping applied for NSCLC diagnosis text."

    if code.startswith("C34"):
        normalized.code_system = normalized.code_system or "ICD10"
        return normalized, 0.9, True, "Diagnosis code system inferred as ICD10 from C34 code family."

    if normalized.code_system is None and normalized.code:
        normalized.code_system = "ICD10"
        return normalized, 0.72, True, "Diagnosis code system missing; defaulted to ICD10."

    return normalized, 0.0, False, "Diagnosis could not be mapped to canonical ontology code."


def _map_lab_loinc(lab: LabResult) -> tuple[LabResult, float, bool, str | None]:
    normalized = lab.model_copy(deep=True)
    if normalized.loinc:
        return normalized, 0.98, True, None

    label = normalized.name.lower()
    for token, loinc_code, confidence in _LAB_LOINC_MAP:
        if token in label:
            normalized.loinc = loinc_code
            return normalized, confidence, True, f"Heuristic LOINC mapping applied for lab '{lab.name}'."

    return normalized, 0.0, False, f"Lab '{lab.name}' not mapped to LOINC."


def _map_medication_rxnorm(therapy: Therapy) -> tuple[Therapy, float, bool, str | None]:
    normalized = therapy.model_copy(deep=True)
    if normalized.rxnorm:
        return normalized, 0.98, True, None

    label = normalized.name.lower()
    for token, rxnorm_code, confidence in _MED_RXNORM_MAP:
        if token in label:
            normalized.rxnorm = rxnorm_code
            return normalized, confidence, True, f"Heuristic RxNorm mapping applied for medication '{therapy.name}'."

    return normalized, 0.0, False, f"Medication '{therapy.name}' not mapped to RxNorm."


def _cached_snomed_lookup(text: str):
    key = text.strip().lower()
    if key in _SNOMED_CACHE:
        return _SNOMED_CACHE[key]
    hit = map_snomed(text)
    _SNOMED_CACHE[key] = hit
    return hit


def _cached_mesh_lookup(text: str):
    key = text.strip().lower()
    if key in _MESH_CACHE:
        return _MESH_CACHE[key]
    hit = map_mesh(text)
    _MESH_CACHE[key] = hit
    return hit


def normalize_patient_profile(profile: PatientProfile) -> NormalizationResult:
    normalized = profile.model_copy(deep=True)
    warnings: list[str] = []
    confidence_scores: list[float] = []

    diagnoses_mapped = 0
    labs_mapped = 0
    medications_mapped = 0
    snomed_mapped = 0
    mesh_mapped = 0
    entity_traces: list[dict] = []
    use_external = external_lookup_enabled()

    normalized_diagnoses: list[Diagnosis] = []
    for diagnosis in normalized.diagnoses:
        mapped, confidence, was_mapped, warning = _heuristic_diagnosis_mapping(diagnosis)
        provenance: list[dict[str, object | None]] = []
        if was_mapped and mapped.code_system == "ICD10":
            provenance.append(
                _provenance_entry(
                    source_name="Local heuristic ICD10 mapper",
                    source_id=mapped.code,
                    source_url=None,
                    method="heuristic_icd10",
                    system="ICD10",
                    confidence=confidence,
                    label=diagnosis.text,
                )
            )
        trace = {
            "entity_type": "diagnosis",
            "raw_text": diagnosis.text,
            "icd10_code": mapped.code if mapped.code_system == "ICD10" else None,
            "snomed_id": None,
            "mesh_term": None,
            "confidence": round(confidence, 3),
            "sources": ["heuristic_icd10"] if was_mapped else [],
            "provenance": provenance,
        }
        if use_external:
            snomed_hit = _cached_snomed_lookup(diagnosis.text)
            if snomed_hit is not None:
                trace["snomed_id"] = snomed_hit.code
                trace["sources"].append(snomed_hit.source)
                trace["provenance"].append(
                    _provenance_entry(
                        source_name=snomed_hit.source,
                        source_id=snomed_hit.source_id or snomed_hit.code,
                        source_url=snomed_hit.source_url,
                        method="external_snomed_lookup",
                        system="SNOMED-CT",
                        confidence=snomed_hit.confidence,
                        label=snomed_hit.label,
                    )
                )
                snomed_mapped += 1
                confidence = max(confidence, float(snomed_hit.confidence))
            mesh_hit = _cached_mesh_lookup(diagnosis.text)
            if mesh_hit is not None:
                trace["mesh_term"] = mesh_hit.label
                trace["sources"].append(mesh_hit.source)
                trace["provenance"].append(
                    _provenance_entry(
                        source_name=mesh_hit.source,
                        source_id=mesh_hit.source_id or mesh_hit.code,
                        source_url=mesh_hit.source_url,
                        method="external_mesh_lookup",
                        system="MeSH",
                        confidence=mesh_hit.confidence,
                        label=mesh_hit.label,
                    )
                )
                mesh_mapped += 1
                confidence = max(confidence, float(mesh_hit.confidence))

        trace["confidence"] = round(confidence, 3)
        entity_traces.append(trace)
        normalized_diagnoses.append(mapped)
        if was_mapped:
            diagnoses_mapped += 1
        if confidence > 0.0:
            confidence_scores.append(confidence)
        if warning:
            warnings.append(warning)
    normalized.diagnoses = normalized_diagnoses

    normalized_labs: list[LabResult] = []
    for lab in normalized.labs:
        mapped, confidence, was_mapped, warning = _map_lab_loinc(lab)
        provenance: list[dict[str, object | None]] = []
        if was_mapped:
            provenance.append(
                _provenance_entry(
                    source_name="Local heuristic LOINC mapper",
                    source_id=mapped.loinc,
                    source_url="https://loinc.org/",
                    method="heuristic_loinc",
                    system="LOINC",
                    confidence=confidence,
                    label=lab.name,
                )
            )
        entity_traces.append(
            {
                "entity_type": "lab",
                "raw_text": lab.name,
                "loinc_code": mapped.loinc,
                "confidence": round(confidence, 3),
                "sources": ["heuristic_loinc"] if was_mapped else [],
                "provenance": provenance,
            }
        )
        normalized_labs.append(mapped)
        if was_mapped:
            labs_mapped += 1
            confidence_scores.append(confidence)
        if warning:
            warnings.append(warning)
    normalized.labs = normalized_labs

    normalized_therapies: list[Therapy] = []
    for therapy in normalized.therapies:
        mapped, confidence, was_mapped, warning = _map_medication_rxnorm(therapy)
        provenance: list[dict[str, object | None]] = []
        if was_mapped:
            provenance.append(
                _provenance_entry(
                    source_name="Local heuristic RxNorm mapper",
                    source_id=mapped.rxnorm,
                    source_url="https://www.nlm.nih.gov/research/umls/rxnorm/",
                    method="heuristic_rxnorm",
                    system="RxNorm",
                    confidence=confidence,
                    label=therapy.name,
                )
            )
        entity_traces.append(
            {
                "entity_type": "medication",
                "raw_text": therapy.name,
                "rxnorm_code": mapped.rxnorm,
                "confidence": round(confidence, 3),
                "sources": ["heuristic_rxnorm"] if was_mapped else [],
                "provenance": provenance,
            }
        )
        normalized_therapies.append(mapped)
        if was_mapped:
            medications_mapped += 1
            confidence_scores.append(confidence)
        if warning:
            warnings.append(warning)
    normalized.therapies = normalized_therapies

    average_confidence = round(sum(confidence_scores) / len(confidence_scores), 3) if confidence_scores else None

    summary = {
        "mapping_engine_version": "heuristic-bootstrap-v3",
        "external_adapter_enabled": use_external,
        "diagnoses_mapped": diagnoses_mapped,
        "diagnoses_total": len(normalized.diagnoses),
        "snomed_mapped": snomed_mapped,
        "mesh_mapped": mesh_mapped,
        "labs_mapped": labs_mapped,
        "labs_total": len(normalized.labs),
        "medications_mapped": medications_mapped,
        "medications_total": len(normalized.therapies),
        "average_confidence": average_confidence,
        "entity_traces": entity_traces,
    }

    deduped_warnings = sorted(set(warnings))
    return NormalizationResult(profile=normalized, warnings=deduped_warnings, summary=summary)
