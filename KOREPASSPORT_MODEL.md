# KOREPASSPORT MODEL

**Spec §4–§5, §14, §71.**

## Two layers, deliberately separate

- `Common.Fabric/Services/KorePassportService.cs` — **authentication** passport
  (JWT + mTLS + LICK + clearance). Unchanged.
- `src/KoreNet.Qgm/Passport/KorePassportPolicyEngine.cs` — **disclosure policy**
  engine delivered by this spec: who may see which facets of which KoreID, why,
  under which mandate and jurisdiction.

## Policy pipeline (`EvaluateAccessAsync`)

1. `ResolveObserver` — unknown observer class ⇒ deny.
2. `ValidateMandate` — mandate must exist in `KsscpRegistries`, be effective, and
   cover the request purpose scope (or `*`).
3. `ValidateJurisdiction` — mandate jurisdiction must match the request (or `*`).
4. `ValidateTrust` — an active entanglement (`MayObserve` / `MayDiscloseTo` /
   `MayAccessLedger` / `MayAccessNostro`) between observer and subject, OR the
   mandate is granted directly to the observer/institution.
5. `ResolveAllowedFacets` — per-facet visibility rules: `Public` always; `Ecosystem`
   under validated mandate; `Tenant` same-tenant; `MandatedObservers` only facet
   types the entanglement encodes; `InstitutionalOnly` only to the issuer.
6. `ResolveDataMinimisation` — denied facet types are listed; nothing over the
   intersection is ever disclosed.
7. `ResolveProcessingLocation` / `ResolveRetention` — processing stays in subject
   jurisdiction; default 30-day retention ceiling.
8. `RecordAccessEvidence` — every decision recorded in `AccessEvidence` and emitted
   (`KRPT.PASSPORT.ACCESS_REQUESTED/GRANTED/DENIED/DISCLOSURE_PERFORMED`).

## Default posture

`DENY + MINIMUM DISCLOSURE` — not allow-and-filter. Facets with no matching rule are
denied; observers with no mandate get nothing. No universal surveillance is possible:
graph reachability does not imply permission (§71).
