# Module Discovery & Register Reconciliation

Toolchain backing the KoreNation Universal Module Library.

## Artifacts (generated)

| File | Contents |
|---|---|
| `config/registry/module-register.vol2.yaml` | Machine-readable companion to `KoreNation_Volume_II_Module_Register.pdf` — all 150 KN records with declared vs repo-reconciled truth status and source locations (§05 schema). |
| `config/registry/estate-discovery.vol3.yaml` | Volume III seed — full repository estate enumeration (services, modules, charts, src projects, agent manifests, config domains, OMEGAFINAL sections, ops scripts, artifact bundles). |

## Scripts

```bash
# Reconcile the 150 KN records against the repo and emit the Vol II companion
python tools/module-discovery/reconcile_vol2.py

# Enumerate the whole estate and emit the Vol III discovery manifest
python tools/module-discovery/discover_estate.py [--out path.yaml]
```

## Truth-status rules (conservative, per Volume II §01)

- `DEPLOYMENT EVIDENCED` — deployable packaging present (Dockerfile + k8s/Chart).
- `IMPLEMENTATION EVIDENCED` — code/config/manifest observed in the repo.
- `DISCOVERED SOURCE` — named artifact observed; contents not asserted.
- `SOURCE VERIFIED` / `SPECIFIED` — publication/architecture truth only.
- `PRODUCTION VERIFIED` is **never** assigned from repository evidence — external
  bank posting/provider finality requires separate proof (External Truth Rule).

Records whose repo evidence is *adjacent* to the literally-named component are
capped (`IMPLEMENTATION EVIDENCED` at most) and carry an `auditNote`.
The `pg_source` / Postgres-vs-MSSQL divergence is tracked via `remediationFlag`.
