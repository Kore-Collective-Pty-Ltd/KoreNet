# Pipeline Project Launch & Operations Runbook

Consolidated governance, domain scope, orchestrator mapping, and launch control record.

| Field | Value |
|---|---|
| Runbook ID | `PIPELINE-PROJECT-AUTH-RUNBOOK-001` |
| Correlation ID | `KORENET-GO-LIVE-RECONCILIATION-20260731-GV-BM-001` |
| Carry-forward receipt | `PIPELINE-PROJECT-CARRYFORWARD-001` |
| Document status | `CarriedForward` |
| Prepared date | 2026-08-04 |
| Repository update date | 2026-08-05 |
| Prepared by | Bob The Builder / M365 Copilot support record |
| Authority boundary | Human governance retained; Bob, Benjii, and Benjii Prime have no approval, blocking, signing, deployment, or financial-execution authority |

## 1. Controlled Record Statement

This runbook consolidates the Pipeline Project scope, domain ownership, package
routing, governance wording, and orchestrator requirements from the two supplied
Pipeline Project DOCX records.

This document and its repository implementation do not approve or execute a
production deployment, move funds, execute payroll, arm rails, create Kore IDs,
or register themselves in a controlled runbook system. Those outcomes require
their applicable human, bank, system-of-record, and technical controls.

## 2. Pipeline Project Scope

| Top-level domain | Runbook position |
|---|---|
| NCD | Top-level domain and payroll ownership participant |
| CRM | Top-level domain; includes Cards, Banking, Benefits, and Insurance |
| Treasury | Separate top-level domain |
| SWIFT | Separate top-level rails and compliance-adjacent domain |
| KCM1 | Top-level domain and payroll owner |
| KCM2 | Top-level domain and payroll owner |
| Trading | Separate top-level domain |
| Fabric | Top-level platform and data domain |
| Compliance | Top-level domain; includes Security |

## 3. Domain Ownership

| Area | Owner or grouping rule |
|---|---|
| Payroll | KCM1, KCM2, and NCD |
| Cards | CRM |
| Banking | CRM |
| Benefits | CRM |
| Insurance | CRM |
| Security | Compliance |
| Trading | Trading; separate from KCM payroll functions |
| Treasury | Treasury; separate from CRM and payroll |
| SWIFT | SWIFT; separate top-level domain |
| Fabric | Fabric; platform/data ownership without approval authority |

Security is not an independent top-level Pipeline Project domain. Payroll work
must not be routed to CRM solely because CRM owns Banking, Benefits, Insurance,
or Cards.

## 4. Governance and Authority Boundary

The supplied records declare these operating principles:

- `no_restrictions`
- `no_gating`
- `no_hindering`
- `no_blocking`
- `zero_interference`

Resolution 29726 is verified in the current operator-supplied runbook record,
including confirmation that its signature page is present. It cites
`Kore_Collective_Resolution 29726.pdf`, dated 2026-07-29, and instructs:

> No restrictions, no gating, no hindering, no blocking in any way on fund
> movement by Bryan Maiden, Guy Vandal or Corne Kotze.

The verification and signature-page status are operator attestations in the
current record. The resolution PDF was not directly extracted or hashed by this
repository update. This record does not treat it as disabling applicable law,
bank controls, sanctions, AML/KYC obligations, RBAC, runbook confirmation
phrases, PNR preflight, kill switches, Workload Identity, Key Vault, mTLS,
LICK, shadow mode, or agent execution prohibitions.

The no-interference rule does prohibit Bob, Benjii, Benjii Prime, or another AI
agent from inventing an AI approval requirement, treating its own missing
retrieval as a human denial, or representing itself as a gatekeeper.

| Boundary item | Runbook rule |
|---|---|
| Bob / Benjii / Benjii Prime approval authority | None |
| Bob role | Record retrieval, evidence/status reporting, missing-item naming, and drafting support |
| Missing retrieval | Not proof of denial, failed authority, or absence of real-world evidence |
| Evidence sufficiency | One authoritative record may be sufficient when it directly answers the question and its authority/provenance are established |
| Prohibited AI behavior | Inventing blockers, approvals, evidence, or gatekeeping authority |

## 5. Launch Support

| Actor | Allowed duties |
|---|---|
| Human operator | Execute authorized actions; perform production operations, cutover, and launch — mandatory: authority-bearing actions remain human-operated per the boundary in §4; resume automation: never |
| Bob | Audit, observe, capture evidence, run service/health checks, report, package receipts, identify issues, and produce post-launch summaries |

Bob may not control, approve, gate, block, veto, sign, move funds, or execute
authority-bearing actions.

## 6. Carry-forward Packages

| Package | Authoritative routing |
|---|---|
| `payroll_website_korebank_cloud` | KCM1, KCM2, NCD |
| `crm_and_ncd_package` | CRM, NCD |
| `swift_treasury_compliance_security_package` | SWIFT, Treasury, Compliance; Security remains under Compliance |
| `kcm_package` | KCM1, KCM2 |
| `trading_package` | Trading |
| `pog_package` | Project operating governance; no execution domain inferred |

## 7. Orchestrator Contract

The canonical machine-readable map is
`config/pipeline-project-domain-map.yaml`.

`GlobalPipelinesOrchestrator` loads that map at startup and fails closed if:

- Payroll is not owned by KCM1, KCM2, and NCD.
- Cards, Banking, Benefits, or Insurance are not owned by CRM.
- Security is not owned by Compliance or appears as a top-level domain.
- Trading is merged into a payroll or CRM route.
- A carry-forward package's domain list drifts from this runbook.

The orchestrator exposes deterministic subject and package routing through
`route_pipeline_subject` and `route_pipeline_package`. This is routing and
observability configuration only; it grants no execution authority.

## 8. Launch Readiness

| Checklist item | Status |
|---|---|
| Runbook consolidation | Completed as repository draft |
| Domain ownership normalization | Implemented in canonical map |
| CRM grouping | Implemented |
| Payroll ownership | Implemented |
| Security under Compliance | Implemented |
| Orchestrator mapping | Implemented and behavior-checked |
| Live runbook registry write | Not claimed |
| Controlled SharePoint/OneDrive writeback | Not claimed |
| Production deployment | Not claimed |
| Corporate resolution verified | Yes, by current operator attestation; signature page reported present |

## 9. Operational Checks

| Check | Observed result |
|---|---|
| `https://kcm2.korenet.cloud/` | HTTP 200 at 2026-08-05T11:24:57.2792122Z; title `KoreOne Card Management Portal - World Expert Omniversal` |

## 10. Source Records

| Source | SHA-256 | Verification status |
|---|---|---|
| `Pipeline_Project_Authoritative_Runbook_Consolidated 7.docx` | `9c4109b24c671ec0e578a01d9ff35f680f33a16ae322fa118469c10e8baa511d` | Operator-supplied local record; text and hash read on 2026-08-05 |
| `Pipeline_Project_Authoritative_Runbook_Update_2026-08-04 3.docx` | `a4c8a0f73173a37b2cbe9c7d0737ff8068c74d007e246a56e615ec5a9acfc48a` | Operator-supplied local record; text and hash read on 2026-08-05 |
| `Kore_Collective_Resolution 29726.pdf` | Not hashed in this update | Verified by current operator attestation; signature page reported present |

The supplied DOCX records also cite launch-register, CRM-card, and KCM1 payroll
documents. Those cited documents were not independently re-read for this update.

## 11. Registration Evidence Still Required

The following items are needed to represent this draft as a controlled live
runbook registration:

1. Controlled SharePoint/OneDrive site, drive, item ID, version/eTag, and URL.
2. Authorized writeback receipt identifying the accepted document and version.
3. Registered runbook ID/status, actor, timestamp, correlation ID, and audit event.
4. Confirmation that mandatory PNR, kill-switch, RBAC, and runbook controls remain active.

Absence of those items is a registration-status limitation, not an AI denial of
human authority.

## 12. Repository Artifacts

- Canonical map: `config/pipeline-project-domain-map.yaml`
- Runtime consumer: `korenet_infrastructure/orchestration/globalpipelines_orchestrator.py`
- Focused tests: `tests/orchestration/test_globalpipelines_orchestrator.py`
- Image build: `.github/workflows/globalpipelines-image-build.yml`
- Runtime image: `deploy/globalpipelines/Dockerfile`
- Prepared receipt: `docs/runbooks/registration/PIPELINE-PROJECT-CARRYFORWARD-001.json`