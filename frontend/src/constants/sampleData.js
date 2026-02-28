export const SAMPLE_PROFILE = {
  patientIdHash: "sha256-demo",
  age: "63",
  sex: "F",
  diagnosisText: "Non-small cell lung cancer",
  diagnosisCode: "C34.90",
  stage: "IV",
  ecog: "1",
  biomarkersText: "EGFR:L858R:positive",
  therapiesText: "Osimertinib",
  comorbiditiesText: "",
  labsText: "Creatinine|1.2|mg/dL"
};

export const SAMPLE_FHIR_BUNDLE = {
  resourceType: "Bundle",
  type: "collection",
  entry: [
    {
      resource: {
        resourceType: "Patient",
        id: "patient-123",
        gender: "female",
        birthDate: "1962-04-11"
      }
    },
    {
      resource: {
        resourceType: "Condition",
        code: {
          coding: [
            {
              system: "http://hl7.org/fhir/sid/icd-10-cm",
              code: "C34.90",
              display: "Non-small cell lung cancer"
            }
          ]
        }
      }
    },
    {
      resource: {
        resourceType: "Observation",
        code: { text: "ECOG Performance Status" },
        valueInteger: 1
      }
    },
    {
      resource: {
        resourceType: "Observation",
        code: { text: "EGFR mutation" },
        valueCodeableConcept: { text: "Positive" },
        valueString: "L858R"
      }
    }
  ]
};
