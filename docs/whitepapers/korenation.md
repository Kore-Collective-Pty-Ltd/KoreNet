# KoreNation — Sovereign Jurisdiction Policy and Rail Entitlement

**Module:** `KoreNation.Module/` (with `InternationalReceptors.Module/`, `RegulatoryGateway.Module/`, `Sahara.Module/`, `KoreGlobal.Module/`)
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KoreNation is the sovereign-jurisdiction policy and rail-entitlement
module of KoreNet. It models the world as a set of jurisdictions — each
with its own regulator, its own allowed rails, its own currency controls,
and its own reporting obligations — and enforces that every KoreNet
operation is permitted by the source jurisdiction, the destination
jurisdiction, and any jurisdiction the operation transits. KoreNation is
where sovereignty constraints become concrete runtime checks.

## 2. Scope & Positioning

KoreNation **is**:

- The jurisdiction catalogue (countries, regulators, rules).
- The rail-entitlement authority (which rails are permitted from where to
  where, for what).
- The regulatory gateway (outbound reporting to regulators per
  jurisdiction).
- The international-receptor surface for partner sovereigns.

KoreNation **is not**:

- A sanctions engine. Sanctions are `Compliance/` and `KoreGuard.Module`.
- A tax engine. Tax calculation lives in the compliance pipeline.
- A rail connector. KoreNation permits or forbids; connectors execute.

## 3. Architecture

```
   caller ─▶ ┌────────────────────────────┐
             │     KoreNation.Module      │
             │                            │
             │  JurisdictionService        │
             │  RailEntitlementService     │
             │  RegulatoryGateway          │
             │  InternationalReceptors     │
             └──────────┬─────────────────┘
                        │
                ┌───────┼─────────────┐
                ▼       ▼             ▼
          Compliance   KoreID     KoreOrchestrator
                                     (policy hook)
```

## 4. Key Concepts

**Jurisdiction.** A first-class entity: ISO 3166-1 country, regulator,
permitted currencies, permitted rails, permitted counterparties,
reporting schedule.

**Rail Entitlement.** A tuple `(origin_jurisdiction, destination_jurisdiction,
rail, product) → Allowed | ConditionalAllowed | Denied`. Conditional
allowance carries preconditions (additional disclosures, declarations,
or signer tiers).

**Regulatory Gateway.** A submission surface that produces regulator-
specific filings (e.g., SARB, SEC, FCA, MAS, HKMA) from anchored
KoreNet events.

**International Receptor.** A partner-sovereign surface — permissioned
endpoints over which another sovereign's platform can submit messages
or receive notifications consistent with KoreNet policy.

**Sovereignty Check.** A synchronous check executed before any rail
dispatch; fails closed.

## 5. Public Interfaces

### 5.1 REST

- `GET /api/korenation/jurisdictions`
- `GET /api/korenation/rails?origin=...&destination=...`
- `POST /api/korenation/entitlement/check`
- `POST /api/korenation/regulator/filing`
- `GET /api/korenation/receptors`

### 5.2 gRPC

- `CheckEntitlement`, `ListRails`, `SubmitFiling`, `OpenReceptor`,
  `CloseReceptor`.

## 6. Security & Compliance

- Entitlement checks are LICK-signed; the signature binds to a policy
  version so the result is replayable.
- Regulatory filings are LICK-signed and anchored on KoreChain before
  submission.
- International receptor traffic uses mTLS with partner-sovereign CAs
  and is subject to KoreMesh jurisdictional routing tags.

## 7. Data & Persistence

- Jurisdiction and entitlement tables in PostgreSQL; versioned by
  policy snapshot.
- Filings archived as immutable artefacts under Azure Blob with
  KoreChain anchors.

## 8. Operations

- **Deployment.** AKS workload.
- **Observability.** Entitlement decision rate, policy-version drift,
  filing submission latency, receptor error rate.

## 9. Integration Points

- **Upstream.** KoreNet.API, KoreOrchestrator.Module, PayLockX,
  KoreSettlement.Module, KoreBridge.Module.
- **Downstream.** Compliance/, KoreID.Module, KoreChain, KoreMesh.Module.

## 10. References

- `KoreNation.Module/Services/`
- `KoreNation.Module/Protos/`
- `InternationalReceptors.Module/`
- `RegulatoryGateway.Module/`
- `KoreGlobal.Module/`
- `Sahara.Module/`
- `Compliance/`
