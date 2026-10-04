# PRIVACY MINIMISATION MODEL

**Spec §5, §23, §27–§30, §70–§71, §83.**

## Principles enforced

1. **DENY + minimum disclosure** — `KorePassportPolicyEngine` grants exactly the
   facets a validated mandate/entanglement/jurisdiction/purpose permits.
2. **Federated data ownership** — banks/countries/kingdoms/regulators keep their
   authoritative systems; QGM stores relationships, facets, hashes, provenance,
   policy state and convergence state (§23).
3. **Raw data stays local** — the truth fabric holds proof tuples, not records (§30).
4. **No universal surveillance** — graph capability ≠ permission; every observation
   is mandate-gated (§71).

## `PiiFirewall` (`src/KoreNet.Qgm/Truth/PiiFirewall.cs`)

- `ClassifyPII(field)` — regex classifier → PersonalName / Address / AccountNumber /
  GovernmentId / ContactDetail / KycDocument / FinancialHistory.
- `TokeniseIdentifier(value, scope)` — HMAC-SHA256 scoped token (`TOK-…`).
- `PseudonymiseAccount` — institution-scoped account pseudonyms.
- `FieldsPermittedForPurpose` — purpose → allowlist (`settlement-proof`,
  `reconciliation`, `payment-status`).
- `CheckExport` — default-deny export gate: PII-category fields always blocked;
  non-allowlisted fields blocked; cross-jurisdiction PII blocked.
- `BuildProofTuple` — constructs the proof-only `BankTruthAssertion` that may cross
  the bank boundary.

## KoreID privacy aliasing (§29)

`KoreIdFacetRegistry.CreateScopedAliasAsync` mints `KID-ALIAS-<hmac>` projections
scoped per bank / transaction / edge. Resolution is internal-only via
`ResolveAliasAsync` under the same scope — the alias leaks nothing about the
canonical KoreID.

## Advanced privacy (§83)

Verifiable credentials, ZK proofs and confidential computing were evaluated and
documented as optional future layers — not adopted in wave 1 because scoped
HMAC aliasing + purpose allowlists already meet the minimisation bar without new
infrastructure (§59 / §83 "no complexity without material gain").
