# OMEGAFINAL Sovereign Library — Master Index

Generated: 2026-09-29 · Schema: `omegafinal.library-index/v1`
Machine-readable index: [`OMEGAFINAL_LIBRARY_INDEX.json`](OMEGAFINAL_LIBRARY_INDEX.json)
Gap analysis: [`gap-analysis.json`](gap-analysis.json)

## What this is

The authoritative catalog of every discovered runbook, trigger, playbook, agent,
skill, MCP server, contract, instrument, function, Logic App, test pack, evidence
pack and pipeline across the KoreNet estate — reconciled against *deployed* state,
not just repository claims.

## Operating rule applied

DISCOVER → INVENTORY → CLASSIFY → DEDUPLICATE → NORMALIZE → GAP ANALYZE →
(DESIGN/IMPLEMENT missing where safe) → TEST → VALIDATE → CERTIFY → VERSION →
PUBLISH → REGISTER → MONITOR

Nothing is marked CERTIFIED/TRAINED/VALIDATED without evidence. Items that cannot
be verified carry `DISCOVERED`, `UNVERIFIED`, `BLOCKED` or `MISSING` status.

## Canonical sources

| Domain | Authoritative source |
|---|---|
| Runbooks | `mcp-runbook-executor` registry (364 registered) + `config/runbooks/*.yaml` specs + `Scripts/rb_*.py` |
| Triggers | `config/krpt/canonical-trigger-catalog.json` — 57 domains, 517 governed triggers |
| Agents | `.github/agents/*.agent.md` (64 defs) + Teams org catalog (53 published @ 77777.7.8) |
| MCP | `config/fleet/mcp-hub.json` tiers + `.vscode/mcp.json` (183 entries) |
| Contracts | `deployments/sovereign_evidence/stage10/deployed-contracts-map.json` + on-chain verification |
| Instruments | `sql:KoreNetProd/fabric.instrument_registry` (migrated from postgres korenet_fabric — quarantined) |
| Services | live AKS snapshot — 1,553 deployments, `25_OPERATIONS/service-fleet-inventory.json` |
| Evidence | `deployments/sovereign_evidence/` — sealed packs |

## Producers

- `Scripts/omegafinal_library_scan.py` — repo discovery walk (writes `artifacts/library_scan/inventory.json`)
- `Scripts/omegafinal_library_build.py` — catalog builder
- `Scripts/omegafinal_library_index.py` — gap analysis + this index
- `Scripts/create_factory_agents.py` — the five factory agent definitions

Re-run order: scan → build → index. The Librarian agent owns currency checks.

## Notes on truthfulness

- `korenet-fresh/`, `.acr/`, `.tmp-buildctx/` are staging/mirror trees — counted as archive, excluded from canonical catalogs.
- The stage-10 contract map's KoreBond entry (`0xdff9986e…`) is **superseded**: live KoreBond is `0xf8099807…` (custody rotated to signable HSM `0x97eae5…`, 35 series issued). The catalog records both.
- Teams catalog: 53/53 agents published at `77777.7.8` (verified 2026-09-29); 7 stale duplicate entries removed.
- GT-0 = "ground-truth zero" full-corpus training pass — `[GATED-LIVE]`, never self-started (`.github/agents/benjii-prime.agent.md`).
