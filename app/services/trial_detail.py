from __future__ import annotations

from typing import Any

from app.models.schemas import ParsedCriterionTrace, TrialContact, TrialDetailResponse, TrialSite
from app.services.criteria_parser import parse_eligibility_criteria


def _as_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _phase(study: dict[str, Any]) -> str:
    phases = study.get("normalized_phase") or (
        study.get("protocolSection", {})
        .get("designModule", {})
        .get("phases", [])
    )
    if isinstance(phases, str) and phases:
        return phases
    if isinstance(phases, list) and phases:
        return ",".join(str(item) for item in phases)
    return "UNKNOWN"


def _parse_sites(study: dict[str, Any]) -> list[TrialSite]:
    locations_module = study.get("protocolSection", {}).get("contactsLocationsModule", {})
    locations = locations_module.get("locations")
    if not isinstance(locations, list):
        return []

    sites: list[TrialSite] = []
    for location in locations:
        if not isinstance(location, dict):
            continue
        facility = location.get("facility") if isinstance(location.get("facility"), str) else None
        geo = location.get("geoPoint") if isinstance(location.get("geoPoint"), dict) else {}
        latitude = geo.get("lat") if isinstance(geo.get("lat"), (int, float)) else None
        longitude = geo.get("lon") if isinstance(geo.get("lon"), (int, float)) else None
        sites.append(
            TrialSite(
                facility=facility,
                city=_as_str(location.get("city")),
                state=_as_str(location.get("state")),
                postal_code=_as_str(location.get("zip")),
                country=_as_str(location.get("country")),
                status=_as_str(location.get("status")),
                latitude=latitude,
                longitude=longitude,
            )
        )
    return sites


def _parse_contacts(study: dict[str, Any]) -> list[TrialContact]:
    locations_module = study.get("protocolSection", {}).get("contactsLocationsModule", {})

    contacts: list[TrialContact] = []

    central_contacts = locations_module.get("centralContacts")
    if isinstance(central_contacts, list):
        for item in central_contacts:
            if not isinstance(item, dict):
                continue
            contacts.append(
                TrialContact(
                    name=_as_str(item.get("name")),
                    role=_as_str(item.get("role")),
                    phone=_as_str(item.get("phone")),
                    email=_as_str(item.get("email")),
                )
            )

    overall_officials = study.get("protocolSection", {}).get("contactsLocationsModule", {}).get("overallOfficials")
    if isinstance(overall_officials, list):
        for item in overall_officials:
            if not isinstance(item, dict):
                continue
            contacts.append(
                TrialContact(
                    name=_as_str(item.get("name")),
                    role=_as_str(item.get("role")),
                    phone=None,
                    email=None,
                )
            )

    return contacts


def _parse_criteria(criteria_text: str) -> list[ParsedCriterionTrace]:
    parsed = parse_eligibility_criteria(criteria_text)
    traces: list[ParsedCriterionTrace] = []
    for idx, criterion in enumerate(parsed, start=1):
        traces.append(
            ParsedCriterionTrace(
                parsed_criterion_id=f"parsed_{idx:03d}",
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
    return traces


def _parse_evidence_links(nct_id: str, study: dict[str, Any]) -> list[str]:
    links: list[str] = [f"https://clinicaltrials.gov/study/{nct_id}"]

    references_module = study.get("protocolSection", {}).get("referencesModule", {})
    references = references_module.get("references")
    if isinstance(references, list):
        for item in references:
            if not isinstance(item, dict):
                continue
            url = item.get("url")
            if isinstance(url, str) and url.strip():
                links.append(url.strip())
            pmid = item.get("pmid")
            if isinstance(pmid, str) and pmid.strip():
                links.append(f"https://pubmed.ncbi.nlm.nih.gov/{pmid.strip()}/")

    # Keep deterministic, unique ordering.
    seen: set[str] = set()
    unique_links: list[str] = []
    for link in links:
        if link in seen:
            continue
        seen.add(link)
        unique_links.append(link)
    return unique_links


def build_trial_detail_response(study: dict[str, Any]) -> TrialDetailResponse:
    protocol = study.get("protocolSection", {})
    ident = protocol.get("identificationModule", {})
    status_module = protocol.get("statusModule", {})
    sponsor_module = protocol.get("sponsorCollaboratorsModule", {})
    eligibility_module = protocol.get("eligibilityModule", {})

    criteria_text = str(eligibility_module.get("eligibilityCriteria") or "")

    nct_id = str(ident.get("nctId") or "UNKNOWN_NCT")
    return TrialDetailResponse(
        nct_id=nct_id,
        title=str(ident.get("briefTitle") or "Untitled Trial"),
        official_title=_as_str(ident.get("officialTitle")),
        phase=_phase(study),
        sponsor=_as_str(sponsor_module.get("leadSponsor", {}).get("name") if isinstance(sponsor_module.get("leadSponsor"), dict) else None),
        status=str(status_module.get("overallStatus") or "UNKNOWN"),
        last_updated=_as_str(status_module.get("lastUpdateSubmitDate")),
        protocol_amendment_date=_as_str(status_module.get("lastUpdatePostDateStruct", {}).get("date") if isinstance(status_module.get("lastUpdatePostDateStruct"), dict) else None),
        eligibility_text=criteria_text,
        evidence_links=_parse_evidence_links(nct_id, study),
        parsed_criteria=_parse_criteria(criteria_text),
        sites=_parse_sites(study),
        contacts=_parse_contacts(study),
    )
