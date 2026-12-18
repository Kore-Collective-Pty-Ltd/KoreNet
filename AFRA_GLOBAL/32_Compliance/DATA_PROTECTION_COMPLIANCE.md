# Data Protection Compliance Procedure

| Field | Value |
|---|---|
| Title | Data Protection Compliance Procedure |
| Document ID | AFRA-32-DATA-PROTECTION-COMPLIANCE |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - proposed procedure; no compliance certification |
| Prepared | 2026-09-08 |
| Owner | Chief Compliance Officer |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5, 6 and 7 |

## PURPOSE

Specify lawful, minimal and accountable handling of participant, funder and provider data, including rights requests and incidents. This procedure inherits the Charter and supplies no legal opinion, transfer authorisation or claim of compliant systems.

## SCOPE

Processing inventory, purpose/basis, access, residency, retention, rights, vendors and incident review. `UNSET`: actual processing inventory, legal roles, jurisdictions, retention schedules and transfers are not supplied. All administrative designs are `ASSUMPTION - PROPOSED DESIGN`, pending adoption and qualified review.

## DEPENDENCIES

[REGULATORY_MAP.md](REGULATORY_MAP.md) establishes actual applicable law; [COMPLIANCE_FRAMEWORK.md](COMPLIANCE_FRAMEWORK.md) governs ownership and testing. Require controller/processor determinations, data-flow inventory, notices, lawful bases, contracts, security evidence and named rights/incident handlers before reliance.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): P2/P5/P6, S4, MEM-02/04/06, HLTH-04, EDU-04/06 and CE-05. [INVESTOR_REGISTER.md](../25_Investor_Relations/INVESTOR_REGISTER.md): controlled references rather than public identities.

## APPROVALS

| Role | Responsibility | Status |
|---|---|---|
| Chief Compliance Officer | Inventory and control implementation | PENDING |
| Qualified privacy/legal reviewer | Lawful basis, roles, transfers and deadlines | PENDING |
| Audit Branch | Independent evidence and control testing | PENDING |
| Programme Owner | Adopt procedure and appointments | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Processing, rights and incident controls | Draft |

## CROSS REFERENCES

[COMMUNITY_MODEL_TEMPLATE.md](../08_Financial_Models/COMMUNITY_MODEL_TEMPLATE.md) uses pseudonymous references; [DISCLOSURE_STANDARD.md](../25_Investor_Relations/DISCLOSURE_STANDARD.md) prevents confidential details leaking into funder releases. Pseudonymisation is not asserted to make data anonymous.

## APPENDICES

### A. Processing Inventory Schema

| Field | Requirement |
|---|---|
| processing_id; version; owner | Specific purpose and accountable legal actor |
| data subjects and categories | Minimum necessary fields; sensitive/child/health data separately identified |
| source and collection method | Original source, notice, consent where appropriate and permitted reuse |
| lawful_basis and role determination | Source-linked legal assessment; consent not presumed universally sufficient |
| systems and data locations | Collection, storage, access, backups, vendors and onward transfers |
| recipients/processors | Actual contract, role, purpose and safeguards |
| retention and deletion | Purpose/legal schedule, trigger, hold exceptions and disposal evidence |
| security and access | Role-based need, encryption/control evidence, access review and incident contact |
| rights process | Access, correction, withdrawal/erasure and applicable response-clock basis |
| assessment and approval | Privacy impact review, unresolved risks, reviewer and reassessment trigger |

Inventory state: **no verified entries supplied**. This does not prove no personal data is processed. Do not claim residency or lawful transfers from an intended architecture alone.

### B. Pre-Processing Review

1. Establish purpose, legal actor and applicable jurisdiction before collecting data. Remove fields without a demonstrated need; do not collect clinical records merely to cost services.
2. Determine lawful basis, notice language and additional protections for vulnerable subjects with qualified review. Participation consent is informed and in the participant's language under P2; it does not automatically validate every secondary use.
3. Verify storage/access/backup locations and each transfer's lawful basis under S4. A shared global model does not justify exporting identity data.
4. Review processor contracts, access limits, retention and security evidence. Dataset access or a public endpoint is not a licence for every reuse.
5. Record required impact assessment and unresolved risks before approving use. Unknown controlling basis blocks the proposed processing; no implied compliance from document adoption.

### C. Rights Request Form and Procedure

Fields: request ID; received time/channel; proportionately verified requester authority; requested right and record scope; jurisdiction/legal deadline source; assigned handler; records searched; third-party rights; legal retention/hold basis; decision and rationale; response evidence; corrections/erasure propagated; unresolved systems; independent review.

Verify identity without demanding unnecessary data. Record corrections with lineage rather than silently altering financial source evidence. Erasure requests require actual retention/hold review; do not promise universal immediate deletion or deny every request under an invented permanent retention rule. Track downstream processors and backups according to the adopted lawful schedule. Avoid revealing another person's information in the response.

### D. Incident and Transfer Review

Record discovery time, affected systems/categories, known versus suspected exposure, source evidence, containment actually performed and qualified legal notification assessment. Derive authority/subject notification clocks from actual applicable law, not a generic number of hours. Preserve evidence with restricted access and lawful retention. Do not claim no breach without sufficient investigation.

For each transfer, record exporter/importer, roles, purpose, data categories, source/destination/access locations, legal mechanism, assessment, onward transfer conditions and review date. Unknown permission blocks proposed transfer. This procedure executes no data movement.

### E. Independent Assurance

Test access removal, rights-request identity checks, correction propagation, deletion/hold handling, vendor restrictions and unapproved-location access. Reconcile inventory to actual system/data-flow evidence and record unknown coverage. A complete design is not an implemented security control or statutory certification; report residual limitations explicitly.