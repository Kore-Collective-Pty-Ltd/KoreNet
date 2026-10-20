# KOREID CANONICAL MODEL

**Spec §2–§3, §29, §34.**

## Canonical identity

`KoreID` is the lowest practical canonical identifier. Generation, validation and
typed prefixes are owned by `Common.Fabric/Services/KoreIdService.cs` (canonical
PDF-spec display numbers with checksum; legacy `KORE-*` formats still accepted) and
the `KoreID.Module` service (gRPC + Postgres anchors). QGM does not re-implement ID
minting — it binds everything else TO a KoreID.

## Facets — `KoreIdFacet` (`src/KoreNet.Qgm/Domain/Facets.cs`)

Every external identifier is a scoped facet of a KoreID, never a competing root:

- facetId, koreId, facetType (§3 enum: BIC, LEI, AP number, IBAN, UETR,
  correlationId, transaction/settlement/posting/journal references, transport IDs…)
- issuer, authority, jurisdiction, purpose
- validFrom / validUntil (temporal)
- visibility (`InstitutionalOnly` → `MandatedObservers` → `Tenant` → `Ecosystem` → `Public`)
- classification, accessPolicy, disclosurePolicy, trustAnchorId, signature

`KoreIdFacetRegistry` (`src/KoreNet.Qgm/Identity/KoreIdFacetRegistry.cs`):

- `RegisterKoreIdAsync` — emits `KRPT.KOREID.CREATED`
- `RegisterFacetAsync` — emits `KRPT.KOREID.FACET_REGISTERED`; **refuses** a facet
  value already bound to a different KoreID (one canonical root, §3)
- `RevokeFacetAsync` — emits `KRPT.KOREID.FACET_REVOKED`
- `ResolveKoreIdAsync(type, value)` — external identifier → canonical KoreID
- `CreateScopedAliasAsync` / `ResolveAliasAsync` — §29 pseudonymous projections
  (HMAC-SHA256 scoped aliases; resolvable only in-scope, never carrying the raw KoreID)

## Identity convergence (§34)

`KoreConvergenceEngine` checks that all effective facets resolve consistently to the
intended KoreID; revoked facets on live subjects degrade the Identity domain to
PARTIALLY_CONVERGED; absence of facets yields REQUIRES_REOBSERVATION.
