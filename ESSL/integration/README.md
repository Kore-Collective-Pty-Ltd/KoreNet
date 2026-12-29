# ESSL + ALIE: Four-profile integration with KoreNet

**Status:** Implementation contract and initial integration baseline. Not a production certification.

## Existing source of truth
- ESSL is already present under `ESSL/`; do not replace it with the retired `retired/pg-misc-essl/ESSL/` version.
- ALIE operates in `ALIE.Module/` and `Common.Fabric/ALIE/alie-spec/`; preserve existing Protobuf and policy contracts.
- The repository's formal authority for ALIE is `docs/specifications/ALIE_FORMAL_MASTER_SPECIFICATION.md`.
- ESSL estate registry ID: `KORE-MOD-00695`.
- Keep KoreNet existing Fabric gRPC, Sentinel, Entra, governance, payment finality and production-executor controls intact.

## Four profiles
| Profile | Deployment | Isolation | Payment execution |
|---|---|---|---|
| standalone | independent ESSL + ALIE container stack | dedicated stores, no KoreNet dependencies | disabled |
| saas | multi-tenant platform, dedicated tier supported | enforced tenant partitioning | disabled |
| sovereign | private / onshore infrastructure | agency compartments and encryption keys | disabled unless separately authorized by owning institution |
| hybrid | cloud control plane, private data planes | signed manifest, customer-held sensitive data | disabled by default; KoreNet connector separate |

## Integration rule
Use adapters and versioned contracts. The ESSL modeling core must **not** import `Fabric.Data`, `Common.Fabric`, `ALIE.Module`, KoreNet identity or settlement code. ALIE model compatibility is through generated schemas/contracts rather than a private database dependency. The optional KoreNet adapter maps authorized, read-only data from existing gateways/Fabric into an ESSL observation contract.

No simulation may:
- book a bank credit, move funds, initiate payments, alter a bank ledger, or certify finality;
- infer a regulator's endorsement, sovereign authority, diplomatic immunity, passport validity, or bank acceptance from a graph or simulated outcome;
- represent synthetic figures as observed production balances.

## Recommended interface contracts
`ObservationEnvelope` must include `id`, `tenantId`, `sourceSystem`, `recordedAtUtc`, `observedAtUtc`, `classification`, `provenance`, `confidence`, `payloadHash`, and `payload`.

`SimulationRequest` must include scenario version, model version, explicit seed, input snapshot digest, data source policy and tenant/compartment. Output must include `SIMULATED` classification, source timestamps, confidence bounds, uncertainty notes, model version, correlation ID and signed artifact checksum.

`ALIEAdvice` returns advisory liquidity-band breaches, collateral haircut stress, liquidity strain distribution and proposed controls. It must never call a live execution endpoint.

## Workstreams and acceptance gates
1. **Inventory:** reconcile ESSL source, current dependencies, Helm charts, ALIE gRPC, SQL models, auth and CI before editing existing components.
2. **Isolation:** implement standalone profile tests that boot with network access to all KoreNet hosts denied; no hard-coded KoreNet Redis, credentials or API URLs.
3. **SaaS:** implement independent multi-tenant control plane, database isolation, audit, metering and negative tenant-crossing tests.
4. **Sovereign:** implement private ingress, agency compartment controls, secret rotation, backup/restore and offline signed image/package verification.
5. **Hybrid:** implement authenticated, signed manifest dispatch with allowlisted payloads; signed/redacted summaries; replay protection; offline queue and recovery tests.
6. **KoreNet adapter:** only read-only governed contracts; no proxy credentials in ESSL; explicitly record UNAVAILABLE for missing services; fail closed on auth or provenance failure.
7. **Scenarios:** all three ESSL lanes (financial, environmental, enterprise) plus cross-lane cascading; liquidity stress under ALIE; scenario replay produces stable outputs from identical snapshot+seed.
8. **Deployment:** reuse repo CI patterns, immutable image tags, staging smoke tests, rollback plan and guarded production approval. Do not merge or deploy if any gate is failing.
9. **Evidence:** publish run hashes, reproducibility report, dependency scanning, SAST, tenant-isolation, compartment, hybrid, auth and load-testing receipts.

## Initial configuration specification
See `ESSL/integration/profiles.json` for explicit profile capability switches. It is a validation contract; runtime wiring must separately be implemented and tested before enabling any profile.

## Readiness
**Not yet GO LIVE.** This documentation and schema establish implementation direction and safe defaults, not tested deployments.
