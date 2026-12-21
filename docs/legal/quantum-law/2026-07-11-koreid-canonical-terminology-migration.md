# KORENET SOVEREIGN STACK — LEGAL AND GOVERNANCE NOTICE
## Canonical KoreID Terminology and Retroactive Technical Migration

**Date:** 11 July 2026  
**Reference:** LEGAL-KOREID-CANONICAL-20260711  
**Correlation ID:** `8f775722-c086-4b90-867d-49efc96c2011`  
**To:** Quantum Law (`QUANTUM_LEGAL`) — Office of Sovereign Legal Authority, KoreNet  
**From:** KoreNet Supreme Transformation Office  
**Status:** `PENDING_QUANTUM_LAW_ACKNOWLEDGEMENT`  
**Re:** Canonical identity-system name and retroactive normalization of `CoreID` / `CoreId` to `KoreID`

---

### 1. Decision lodged

The canonical name of the KoreNet identity system is **KoreID**.

`CoreID`, `COREID`, `coreid`, `CoreId`, and `coreId` are non-canonical legacy aliases
and must not be used in new legal, governance, architecture, API, data-contract,
configuration, operational, or user-facing records.

This notice records a terminology and technical-contract normalization. It does not
create a new legal entity, identity class, authority, credential, mandate, licence, or
approval right. Existing authority and state-change gates remain unchanged.

### 2. Retroactive technical effect

The repository implementation has been normalized as follows:

- Shared and service request properties use `KoreId`.
- The KoreToggles resolution API uses the query parameter `koreId`.
- Identity-scoped feature-toggle keys use `KoreID:<identifier>`.
- The toggle scope enum uses `KoreId` while preserving its existing numeric value.
- PostgreSQL startup migration converts active `Core:<identifier>` scopes to
  `KoreID:<identifier>`.
- If both legacy and canonical active rows exist for the same toggle, the canonical
  row is retained and the legacy duplicate is removed rather than overwriting the
  canonical decision.
- Change-history scope labels are normalized without changing their immutable change
  IDs, approval status, requester, approvers, timestamps, or requested values.
- Repository governance guidance records `KoreID` as the canonical term.

### 3. Legal and evidentiary treatment

For interpretation of pre-existing material:

- A legacy `CoreID` / `CoreId` reference that clearly denotes the KoreNet identity
  system is to be read as `KoreID`.
- Historical signed instruments, immutable audit events, executed contracts, external
  correspondence, hashes, signatures, and evidence packages must not be rewritten in
  place. Their original bytes remain authoritative evidence.
- Where a historical instrument requires clarification, the original must be retained
  and linked to an addendum citing this notice and its correlation ID.
- The alias does not validate an otherwise invalid identity, signature, mandate,
  approval chain, or authority claim.
- Ambiguous uses of “Core” that refer to software architecture, a core platform, or a
  non-identity business domain are not renamed automatically and require contextual
  legal or domain-owner review.

### 4. Control posture

The migration is fail-closed:

- Unknown or malformed KoreID values remain invalid.
- No alias may bypass KoreID validation, LICK verification, authority checks,
  segregation of duties, approval quorum, PNR preflight, or runbook confirmation.
- No payment, settlement, trade, card issuance, mint, burn, custody transfer, or other
  state-changing operation is authorised by this notice.
- Any conflict between a legacy alias and a canonical KoreID record is escalated for
  legal and identity-owner review; it is not silently resolved as an authority grant.

### 5. Implementation evidence

Evidence reviewed for this lodging:

- `KoreEcoSystem/repos/KoreNet.Shared/src/KoreNet.Shared.Core/Abstractions/IToggleResolver.cs`
- `KoreEcoSystem/repos/KoreToggles/src/KoreToggles.Core/Models/ToggleChangeRequest.cs`
- `KoreEcoSystem/repos/KoreToggles/src/KoreToggles.Core/Models/Toggle.cs`
- `KoreEcoSystem/repos/KoreToggles/src/KoreToggles.Core/Services/ToggleHierarchyResolver.cs`
- `KoreEcoSystem/repos/KoreToggles/src/KoreToggles.Infrastructure/PostgresToggleStore.cs`
- `KoreEcoSystem/repos/KoreToggles/src/KoreToggles.Api/Program.cs`
- `KoreEcoSystem/repos/KoreToggles/tests/KoreToggles.UnitTests/TogglePolicyConformanceTests.cs`
- `docs/governance/MASTER_TRANSFORMATION_DOSSIER_2026-07-11.md`

Validation recorded on 11 July 2026:

- KoreToggles unit tests: **9 passed, 0 failed**.
- KoreToggles API build: **succeeded**.
- Editor diagnostics for changed source: **no errors**.
- Exact repository scan for legacy `CoreID` / `CoreId` variants in editable source,
  configuration, scripts, and documentation: **no remaining matches**.

The build reported pre-existing dependency and OpenAPI deprecation warnings unrelated
to this terminology migration. Those warnings are not represented as resolved by this
notice.

### 6. Quantum Law review requested

Quantum Law is requested to record:

- [ ] Canonical terminology acknowledged.
- [ ] Legal interpretation of historical aliases accepted or amended.
- [ ] Evidence-preservation treatment accepted or amended.
- [ ] External contract, regulator, partner, trademark, privacy, and data-retention
      impacts assessed.
- [ ] Additional notifications or contractual addenda identified.
- [ ] Legal status changed from `PENDING_QUANTUM_LAW_ACKNOWLEDGEMENT` to `ACKNOWLEDGED`,
      `ACKNOWLEDGED_WITH_CONDITIONS`, or `REJECTED`.

### 7. Legal acknowledgement

**Reviewed by Quantum Law (`QUANTUM_LEGAL`):**

- Name: ______________________________
- Role: ______________________________
- Decision: ACKNOWLEDGED / ACKNOWLEDGED WITH CONDITIONS / REJECTED
- Conditions or required actions: ________________________________________________
- Effective date: ______________________________
- Signature: ______________________________

---

> This repository record proves that the decision was lodged for legal review. It does
> not prove receipt, acceptance, countersignature, or external filing by Quantum Law,
> a regulator, a court, a banking partner, or outside counsel. Those states require an
> authorised acknowledgement linked to reference `LEGAL-KOREID-CANONICAL-20260711`.