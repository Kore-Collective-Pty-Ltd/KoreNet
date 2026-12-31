# K-ALEF — KoreNet Agent Learning and Evolution Fabric

Permanent, independently deployable platform capability implementing the
Omega-50 universal agent intelligence directive (§2–§19). One service,
module-per-domain — not a microservice per logical component.

## Surfaces

| Domain | Module | Directive |
|---|---|---|
| Agent + capability registry | `registry.py` | §3 |
| Feedback pipeline + outcome verification | `feedback.py` | §4, §5 |
| Knowledge evolution + memory governance | `knowledge.py` | §6, §7 |
| Skill/tool/prompt improvement pipeline | `evolution.py` | §8 |
| Model registry, router, experiments | `routing.py` | §9, §13 |
| Multi-agent + federated learning (modes A/B/C) | `learning.py` | §10, §11 |
| Predictive intelligence, drift, regression, safety | `predictive.py` | §12 |
| Release/rollback/performance | `release.py` | §13 |
| Teams approval + feedback cards | `approvals.py` | §14, §15 |
| Provider adapters | `adapters.py` | §16–§19 |
| MCP federation tool surface | `mcp_tools.py` | §17 |
| Continuous-loop worker | `worker.py` | §4 |

## Hard guards

- **Evidence-gated reinforcement** — `VERIFIED_SUCCESS`/`VERIFIED_IMPROVEMENT`
  need evidence refs + an independent verifier; financial domains reject
  human-attestation-only verification. No circular self-validation.
- **No self-expansion** — improvement candidates deep-scanned for
  permission/security/governance fields (`FORBIDDEN_CANDIDATE_FIELDS`).
- **Approval cards** — HMAC-signed callbacks, nonce replay protection,
  duplicate-action prevention, expiry, four-eyes on privileged categories.
- **Financial actions never execute here** — financial approval categories
  are routed to the runbook/PNR path for recording only.
- **Simulation ≠ production** — `simulationOnly` candidates can never reach
  `CONTROLLED_DEPLOYMENT`; predictions carry a `simulated` flag.
- **No dead endpoints** — the MCP hub entry ships `deployed=false` until a
  live cluster endpoint exists (mcp-hub.v1 rule).

## Run

```bash
pip install -r requirements.txt
uvicorn app:app --port 8080          # control plane
python worker.py                    # continuous loop
python -m pytest services/kalef -q  # tests (from repo root)
```

Durable mode (production): `KALEF_SQL_SERVER`, `KALEF_SQL_DATABASE`,
`KALEF_REQUIRE_MSSQL=1`, AKS Workload Identity. Schema:
`db/azure-sql/130_kalef.sql`.

The optional ESSL/ALIE/RCE simulation-review inbox is implemented in
`essl_worker.py` and `essl_bindings.py`, with additive migration
`db/azure-sql/131_kalef_essl_worker.sql`. It is disabled by default.
See `ESSL/integration/K-ALEF.md` for scoped identity provisioning,
producer bindings, reviewer decisions, worker leases and release gates.
No production promotion or payment execution is permitted by this path.
