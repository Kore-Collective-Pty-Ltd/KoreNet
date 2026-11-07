# Omega-50 Addendum — K-ALEF Implementation Map

**Status:** implemented in-repo, pending cluster deployment +
MQSGA certification evidence sweep.

This document maps the Final Production Assurance / Universal Agent
Intelligence directive sections to delivered artifacts. It claims nothing
beyond what exists in this checkout (NO CLAIM WITHOUT EVIDENCE).

## Directive → artifact map

| § | Requirement | Delivered |
|---|---|---|
| §2 | K-ALEF as permanent platform capability | `services/kalef/` — one deployable, module-per-domain; not embedded inside any single agent |
| §3 | Universal agent discovery | `services/kalef/registry.py` + `config/kalef/agent-registry.v1.yaml` (all named agents + categories + external providers) |
| §4 | Continuous feedback loop on durable infra | `services/kalef/feedback.py` + `worker.py`; MSSQL durable store, `KALEF_REQUIRE_MSSQL` fail-closed — independent of any session |
| §5 | Verified outcome learning + reward protection | `feedback.py`: evidence+independent-verifier gate, financial-domain external-authority rule, circular-validation rejection, poisoning screens |
| §6 | Knowledge evolution | `knowledge.py`: DISCOVERED→VALIDATED→CLASSIFIED→INDEXED, provenance-gated, versioning, freshness sweep, retirement |
| §7 | Memory governance | `knowledge.py` MemoryGovernor: 7 tiers, relevance scoring, dedup, contradiction flags, TTL retention, tenant isolation, scoped sharing |
| §8 | Skill/tool/prompt evolution | `evolution.py`: full gated pipeline; `FORBIDDEN_CANDIDATE_FIELDS` deep-scan blocks permission self-expansion |
| §9 | Model registry/routing/training | `routing.py` + `config/kalef/model-routing-policy.v1.yaml`: hard constraints incl. data-classification clearance; training gate list |
| §10 | Multi-agent collaborative learning | `learning.py`: capability matching, governed sharing (tenant/jurisdiction/institutional boundaries) |
| §11 | Modes A/B/C | `learning.py` + `config/kalef/learning-modes.v1.yaml`, per-agent config in registry |
| §12 | Predictive intelligence | `predictive.py`: failure-risk from real outcome history, drift report, regression candidates, safety eval; predictions carry evidence + confidence + `simulated` flag |
| §13 | Champion–challenger | `routing.py` ExperimentManager + `release.py`; financial actions permanently disallowed in experiments |
| §14 | Teams operational interface | `config/kalef/teams-tabs.v1.yaml` (12 tabs); cards via `approvals.py` renderers; packaging reuses `MSTeamsNotification.Module` conventions |
| §15 | Adaptive approval/feedback cards | `approvals.py`: required data shape, HMAC signature, nonce replay protection, duplicate prevention, expiry, four-eyes, financial categories route to runbook/PNR only |
| §16 | Foundry/Azure ML | `adapters.py` foundry adapter (conditional training, full participation); model registry integrates Foundry-hosted models |
| §17 | ChatGPT MCP + feedback | `mcp_tools.py` — 21 tools (`omega50_*`, `kpaef_*`, `korenet_*`, `mqsga_*`, `agent_*`) on the single federation gateway; `config/kalef/mcp-federation-tools.v1.json` |
| §18 | M365 Copilot / Copilot Studio | `adapters.py` m365copilot adapter — operational interface, federated knowledge only |
| §19 | GitHub Copilot | `adapters.py` githubcopilot adapter — repo-scoped engineering signals |

## Deployment (verified 2026-11-06)

- `deploy/kalef` + `deploy/kalef-worker` live on `akskoreneet`,
  `korenetsacr.azurecr.io/kalef:0.1.1`, MSSQL durable (`KALEF_REQUIRE_MSSQL=1`).
- Schema `db/azure-sql/130_kalef.sql` applied to `KoreNetProd`.
- 74 agents seeded via `config/kalef/seed_registry.py` (0 failures).
- MCP federation verified live: `kpaef_get_worker_health` → omegaprime workers.
- `config/fleet/mcp-hub.json` `kalef` entry is `deployed:true`.

## Deliberately not claimed
- **Proprietary model training** — OpenAI/M365/GitHub Copilot weights are
  outside KoreNet's reach; Mode C is gated to models where provider terms
  permit.
- **Financial execution** — K-ALEF records/routes financial approvals but
  executes none; money movement stays on runbook/PNR.
- **Private ChatGPT content** — KoreNet receives only what the authorised
  MCP client submits.

## Run

```bash
pip install -r services/kalef/requirements.txt
cd services/kalef && uvicorn app:app --port 8080
python worker.py
python -m pytest services/kalef -q     # 55 tests
KALEF_URL=http://localhost:8080 python config/kalef/seed_registry.py
```
