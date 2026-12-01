# KRPT Drift Verification — G-P0-020 closure evidence (2026-11-06)

## Verdict: NO ACTIVE DRIFT — verified against live cluster

### 1. Deployed catalog == repository catalog
- `config/krpt/canonical-trigger-catalog.json` md5 `b42e69053d4bb3f68ac52c645fd7919f`
- Identical md5 inside `korenet-api` and `korenet-akskoreneet-korenet-api` pods
  (`/app/config/krpt/canonical-trigger-catalog.json`).
- `KrptTriggerRegistry.LoadFromFile` (KoreNet.API Program.cs:849) loads this file
  fail-closed at startup; 576 trigger specs registered, zero duplicates.

### 2. Code handler coverage vs catalog — residuals fully explained
- 570 handler `Id` constants across `KoreNet.Common/Krpt`, `KoreReconcile.Core`,
  `Sentinel.Core`, `KoreNet.API`, `Common.Fabric`.
- **8 code-only IDs** are NOT catalog drift — they belong to the *other* KRPT
  meanings the catalog itself documents in `namingCollisionNotice` /
  `legacyAliases`: OmniView name/severity events (`KRPT-BENEFICIARY-SYNC`,
  `KRPT-CHAIN-ANCHOR`, `KRPT-LEDGER-RECONSTRUCTION`, `KRPT-OPERATOR-ALERT`,
  `KRPT-OPS-CONTACT-VERIFY`, `KRPT-VISIBILITY-REPAIR`), Sentinel.Core escalation
  (`KRPT-TRIGGER-TREASURY-GENESIS-001`), Genesis reconcile
  (`KRPT_SENTINEL_GENESIS_RECONCILE`). Separate subsystems, separate registries.
- **14 catalog-only IDs** (KRPT.CHAT.*, KRPT.LIBRARY.*, KRPT.SYSTEM.RESTART,
  KRPT.UETR.*, KRPT.VERSION.ROLLBACK) are OBSERVE/event triggers consumed via
  API/event paths (e.g. `KrptUetrController` `/api/krpt/uetr/*`), not
  `IKrptTriggerHandler` classes — catalog registration ≠ handler requirement.

### 3. KSSCP registry manifest — fully implemented
- `config/ksscp/registry-manifest.v1.yaml` declares 26 registries.
- `src/KoreNet.Ksscp/Registry/KsscpRegistries.cs` implements all 26:
  16 typed (institution, country, kingdom, community, tenant, node, trust,
  certificate, mandate, delegation, participant, apnumber, whitelist,
  revocation, stakeholderinterest, evidence) + 10 generic
  (treasury, settlement, ledger, endpoint, capability, jurisdiction, policy,
  finalitypolicy, communication, constitutionalpolicy).
- Persistence: `InMemoryKsscpRegistry` per manifest `persistence.current` —
  target Postgres/Cosmos swap is a documented future state, not drift.

## Conclusion
G-P0-020 closes as VERIFIED-CONVERGED: deployed catalog byte-identical to repo,
registry fail-closed and populated, manifest↔implementation 26/26.
Residual risk: catalog is a build-time file copy — image rebuilds must keep
`config/krpt/` in the publish output (csproj already links it).
