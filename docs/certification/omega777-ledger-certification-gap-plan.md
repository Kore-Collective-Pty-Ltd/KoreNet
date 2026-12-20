# Omega777 + Ledger Certification Gap Plan

Status as of 2026-12-05. Internal technical certification only; external
institutional acceptance is a separate track (see the last section).

## Why the existing evidence does not cover this scope

`config/certification/omega-certification-evidence.v1.json` is bound to release
`rel-2026-10-20-fleet-c6d03ceb7f07`, which contains the 17 MCP servers plus
golive. It does **not** contain:

- the core ledger (settlement, reconciliation, finality), or
- `omega777-api` (`korenetsacr.azurecr.io/omega777-api:77.7.7`, plus the
  arbitrage, liquidity and routing bots in `default`).

A certificate for the Omega777 ecosystem or the ledger therefore needs its own
release with its own evidence.

## Blocking findings

| ID | Finding | Source |
|---|---|---|
| G-P0-011 | No reachable issuing CA: certificates cannot be issued, signed or revoked | `docs/omega-gap-matrix/01_OMEGA_EXECUTIVE_SUMMARY.md` |
| LEDGER-1 | 1,184 distinct UETRs across six transaction stores; only 145 (12%) in all four populated stores; no canonical store enforced | `docs/omega-gap-matrix/20_LEDGER_GAPS.md` |
| LEDGER-2 | `ledger-mcp` called `/api/ledger-dashboard/*`, which no KoreNet.API controller serves (every tool 404). **Code fix done 2026-12-06, not yet deployed:** ledger-mcp repointed to KoreNet.API real routes; new `GET /api/v1/ledger/finality` (fail-closed, 503 + `korenet-settlement-errors` on query failure). Needs image build + governed rollout of `korenet-api` and `mcp/ledger`. `ledger_getTruthState` additionally needs an MCP API token (endpoint is `[Authorize]`). | live probe 2026-12-05; `Tools/mcp-ledger-server/src/tools.json` |
| LEDGER-3 | Finality integrity not clean (`ledger_finality.transactions`, read 2026-12-06): 3,112 rows, 2,477 settled, 0 available, 0 spendable, **289 in violation**, **845 without LICK signature**, **4 missing state-chain hash**, 2,288 distinct UETRs | read-only SQL, KoreNetProd |
| SCAN-1 | Fleet release scan: 33 CRITICAL / 688 HIGH findings | `config/certification/evidence/rel-2026-10-20-fleet-c6d03ceb7f07/container-scan-summary.json` |
| BUILD-1 | runbook-executor build digest (`64abadce…`) differs from deployed digest (`42a27735…`) | `build-digest-map.json` vs `post-deployment-health.json` |

## Work required per gate (new release)

All 16 gates in `Scripts/generate_omega_certification.py` must be `PASS` with
release-bound evidence, plus per-image assurance documents
(`korenet.image-assurance-evidence/v1`) for every image in `expectedImages`.

| Gate | What is missing for Omega777 + ledger |
|---|---|
| BUILD | Pipeline build receipt binding source commit to immutable image digests for ledger services and omega777-api |
| UNIT | Unit results for the ledger and omega777 projects (fleet evidence covers only `Omega.MasterStateMachine.Tests`, 10 tests) |
| INTEGRATION | Ledger write path → Service Bus broadcast → settlement oracle consumer end-to-end run |
| SECURITY | Security assessment of ledger + omega777 services |
| CRYPTO | Verification of LICK/hybrid signing and ledger hash-chain integrity |
| POLICY | Policy-gate evidence (PNR preflight, kill-switch, fail-closed paths) |
| AUTHORIZATION | RBAC / maker-checker tests for ledger posting |
| RECONCILIATION | Converged canonical store (LEDGER-1) and zero-unexplained-variance reconciliation run |
| FAILURE | Failure-path tests (posting failure, bus outage, duplicate delivery) |
| CHAOS | Chaos run against ledger + omega777 workloads |
| RECOVERY | Restore/replay evidence with finality preserved |
| SBOM | CycloneDX SBOMs for the new images |
| CONTAINER_SCAN | Clean scan, or a documented accepted-risk decision for every CRITICAL |
| DEPLOYMENT | Governed deployment receipt (runbook-executor + PNR preflight) |
| POST_DEPLOYMENT | Live health incl. working finality/truth endpoints (LEDGER-2) |
| AUDIT | Audit-completeness evidence (EventBus + Scribe trail) |

## Sequence

1. Stand up the issuing CA (G-P0-011). Without it no certificate can carry a
   digital signature or verification chain.
2. Deploy the LEDGER-2 fix through the governed rollout, then remediate
   LEDGER-3 (violations, unsigned rows, missing chain hashes) and decide the
   canonical store (LEDGER-1).
3. Assign a release ID covering ledger + omega777 images; build with digests.
4. Run the gates above; collect evidence under
   `config/certification/evidence/<releaseId>/`.
5. Generate with `python Scripts/generate_omega_certification.py --manifest <new manifest>`.
6. Independent review by the OMEGAFINAL Certification Authority (never
   self-certified), then owner attestation.

## External institutional acceptance (separate track)

The generator hard-codes `externalAccreditationEstablished: false`. External
acceptance requires a named accredited assessor, the applicable standard and
version, jurisdiction, legal entity, release scope, control mapping and a
signed assessment decision (see `ASSESSMENT_LIMITATIONS.md` text in
`Scripts/generate_omega_certification.py`).
