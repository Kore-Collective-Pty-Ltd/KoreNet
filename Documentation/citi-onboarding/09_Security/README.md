# 09 — Information security and operational readiness

Evidence that the systems originating payments to Citi are operated to
the standard Citi's correspondent-banking security questionnaire requires.

## Required artefacts (per `Section H` of the parent checklist)

- Completed Citi information-security questionnaire.
- Penetration test / SOC 2 / ISO 27001 evidence covering the systems
  that originate payments: KoreNet API, CitiDirect workstations.
- Business continuity / disaster recovery plan.
- Incident response plan with named on-call contacts and a 24×7 phone
  number for fraud / suspected-compromise events.
- Fraud / dual-control attestation — written confirmation that all
  outbound payments require dual control (initiator + approver).
- Compromised-credentials procedure — what Kore Collective will do if a
  CitiConnect secret or CitiDirect token is suspected compromised
  (rotate via Citi service desk, invalidate Key Vault secret, redeploy).

## Owner

Kore Collective — Security / DevSecOps.

## Do not commit

- Penetration test reports identifying specific vulnerabilities,
  internal IP ranges, host names, or service versions.
- SOC 2 / ISO 27001 reports if they include named auditors or
  internal scoping detail.
- BCP / DR plans naming individuals with on-call phone numbers.
- The 24×7 fraud-response phone number itself (it is operationally
  sensitive even if internal).

## May commit

- A redacted public summary of the security posture.
- A generic incident-response runbook using role names rather than
  named individuals.
- The compromised-credentials procedure (it does not contain secrets,
  only the recovery steps).
