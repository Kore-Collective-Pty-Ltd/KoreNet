# Data Residency Policy

| Field | Value |
|---|---|
| Title | AFRA Global Jurisdiction-Specific Data Location and Transfer Review |
| Document ID | AFRA-34-DATA-RESIDENCY-POLICY |
| Version | 1.0.0 |
| Status | DRAFT - no jurisdiction or transfer cleared |
| Purpose | Require evidence of lawful location, access and transfer before protected data use. |
| Scope | Storage, processing, remote access, replication, backups, support and publication. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5.1 and 5.2 |
| Owner | Data Director |
| Assurance | Chief Compliance Officer |
| Prepared | 2026-09-08 |

## PURPOSE

Charter S4 requires residency to follow national law and participant data not to
leave a jurisdiction without a lawful basis. This is an `INTERNAL` programme
constraint, not a legal opinion on any country. A cloud region name or contract
checkbox does not establish compliance.

## SCOPE

### Complete location inventory

| Surface | Evidence required |
|---|---|
| Primary storage and processing | Actual region/jurisdiction, provider and purpose |
| Replicas and disaster recovery | Destination, replication scope and recovery-access model |
| Backups and archives | Location, retention, deletion and restoration behavior |
| Remote administration/support | Who can access from where, purpose and contractual controls |
| Logs and telemetry | Fields transmitted, service endpoints, retention and masking |
| AI/analytics services | Input/output destinations, subprocessors, retention and training-use terms |
| Public exports and caches | Data disclosed, hosting/distribution scope and removal limits |

This document inspects no live infrastructure. The inventory must be completed
from approved evidence for each actual data flow, including onward processing.
Pseudonymised data must not automatically be treated as anonymous or unrestricted.

### Transfer assessment workflow

1. Identify the dataset, people affected, collection jurisdiction, purpose and
   minimum fields needed. Record consent and any other applicable lawful basis
   without assuming consent alone resolves every transfer requirement.
2. Map origin, destination, remote-access and onward-transfer locations. Identify
   responsible organisations and contract/subprocessor evidence.
3. Counsel assesses the applicable national and sector-specific rules and records
   the proposed legal mechanism, restrictions and required notices or approvals.
4. Compliance checks technical and organisational evidence against that assessment,
   including access, encryption, key handling, minimisation and retention.
5. Authorised human decision approves only the specified flow, purpose and validity
   period. Implement through the separately authorised process and verify actual
   configuration before declaring the flow ready.

Unknown location, missing applicable-law assessment or unapproved onward use blocks
the proposed transfer. Encryption can reduce risk but does not itself authorise
transfer. Residency inside a named region does not prove all support, telemetry or
backup processing stays there.

### Participant rights and research

Provide accessible information about purpose, recipients and rights under the
applicable process. Route access, correction, withdrawal and erasure requests to a
verified human workflow. Account for lawful retention and holds explicitly; do not
promise unconditional deletion from every backup. Research secondary use requires
its ethics review and purpose-specific permission in addition to residency review.

### Change, incident and recovery

New region, subprocessor, access location, dataset category, purpose or retention
term triggers reassessment before use. A failover plan must not treat an unreviewed
destination as automatically permitted during an outage; design an approved
alternative or pause the affected processing.

If a flow diverges from its approved location or purpose, stop new affected transfer
through the authorised incident process, preserve minimised evidence, assess impact
and involve compliance/counsel. Determine actual notification duties and clocks
for that jurisdiction rather than inventing a global deadline. Record correlation
ID, flow/version, evidence, affected scope, containment and reapproval. Do not claim
containment or deletion until independently verified.

## DEPENDENCIES

- [DATA_GOVERNANCE.md](DATA_GOVERNANCE.md): owner, purpose, access and retention.
- [../33_Research/RESEARCH_ETHICS.md](../33_Research/RESEARCH_ETHICS.md): secondary-use and participant protections.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), P2/P5/P6, S1/S4/S5, HLTH-04 and EDU-06: `INTERNAL` protection requirements.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): lawful cross-border and minimisation acceptance.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Data Director | PENDING flow-inventory procedure | Not recorded in this draft |
| Chief Compliance Officer | PENDING protection controls | Not recorded in this draft |
| The Jurist / Lex | PENDING policy legal review; each flow needs specific assessment | Not recorded in this draft |
| Programme Owner | PENDING publication | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Location inventory, flow-specific review and incident handling. |

## CROSS REFERENCES

- [DATA_LINEAGE.md](DATA_LINEAGE.md): downstream and onward-processing traceability.
- [../19_GIS/GIS_ARCHITECTURE.md](../19_GIS/GIS_ARCHITECTURE.md): protected spatial data separation.

## APPENDICES

### Appendix A - Residency and transfer decision form

Record flow ID/version, dataset classification, affected jurisdiction, purpose,
fields, origin/destinations, support access, subprocessors, lawful basis, counsel
assessment, contracts, technical evidence, consent/notices, retention, safeguards,
human decision, expiry, change triggers and independent configuration verification.

### Appendix B - Recovery exercise

Review a proposed failover against the approved destination inventory. Test whether
backup restoration, support access and telemetry introduce an unreviewed location.
Record pass/block and corrective actions. A tabletop exercise is not evidence of
an actual lawful transfer or deployed control.