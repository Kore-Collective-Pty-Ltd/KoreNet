# KoreNet.QuantumV13

Working package for the "KoreNet Global Bank Integration Master File (v13.0)"
spec received 2026-10-23.

> **Scope:** everything here is a simulation / demo implementation of the spec.
> It moves no money, touches no rails, and asserts no real-world settlement.
> See `REVIEW.md` for which spec claims are not implementable as written.

## Layout

| Path | Contents |
|---|---|
| `spec/korenet-master-file-v13.json` | The spec payload, verbatim |
| `spec/master-file-v13.md` | Human-readable source doc (routing, vault, compliance as declared) |
| `REVIEW.md` | Technical critique — impossible claims, schema defects, compliance gaps, what's needed for real |
| `engine/` | Python settlement-engine simulation: normalized registry, compliance screening (all parties), collateralized vault lock/settle state machine, idempotent tx IDs, measured latency, event log |
| `dashboard/` | React 18 + Vite + TS admin dashboard: stat bar, per-region `BankCard` grid, interactive `RoutingMap` settlement simulator |

## Run the engine

```bash
cd engine
python -m unittest        # 13 tests
python demo.py            # replays the spec's $50M BoA -> Emirates NBD sample
```

## Run the dashboard

```bash
cd dashboard
npm install
npm run dev               # http://localhost:5173
npm run build             # typecheck + production build
```

## Production packaging

Advanced from standalone sim to deployable fleet assets (simulation backend —
moves no real funds):

| Path | Contents |
|---|---|
| `services/quantum-v13-router/` | FastAPI service wrapping the engine: fleet health contract, correlationId middleware, LICK-signed settle responses, Service Bus event emission (`quantum-v13-events` / `korenet-infrastructure-errors`), JWT fail-closed via shared `security.py` |
| `Tools/mcp-quantum-v13-server/` | Config-driven read-only MCP server (repo convention) exposing registry/quote/transaction GET tools |
| `charts/quantum-v13-router/` | Standalone-deployable chart (canonical): router Deployment+Service, MCP-server Deployment+Service, nginx Ingress |
| `values.yaml`, `Chart.yaml` | `quantumV13Router` block + chart dependency for future umbrella integration |
| `config/fleet/service-inventory.option3.yaml` | Registered under `routing-bridges` |

### Deployed state (akskoreneet, ns `default`, release `korenet-qv13`)

- `korenet-qv13-quantum-v13-router` — FastAPI service, 1/1, LICK + JWT keys live,
  Service Bus events publishing via Workload Identity
- `korenet-qv13-mcp-quantum-v13` — read-only MCP server, 1/1, tools over the router API
- Ingress `quantum-v13.korenet.cloud` (nginx class, `wildcardcloudcert-fullchain`)
  → `/health` 200; protected routes 401 unauthenticated (fail-closed)
- Deploy command: `helm upgrade --install korenet-qv13 ./charts/quantum-v13-router -n default`

### Remediation notes (2026-10-23)

- `.helmignore`: added `*.trx` + `TestResults/` — the >5MB
  `KoreNet.Krpt.Tests/TestResults/*.trx` files previously broke `helm template`
- Root `templates/quantum-v13-router-*.yaml` removed — the subchart is canonical;
  root templates referencing undefined `korenet.*` helpers are the pattern
  `.helmignore` already excludes for payment-processor
- `templates/_helpers.tpl` is still absent by design — every manifest needing it
  is `.helmignore`d; the subchart carries its own helpers
- The umbrella chart (repo root, 7k+ files) still cannot `helm template` in
  reasonable time — the `.trx` error is fixed but the scan is effectively
  unusable; the standalone subchart remains the working deploy path

## Spec corrections applied in code

- Registry normalized to one `BankRecord` schema (spec mixed nested/flat shapes)
- Rails as `{type, code}` pairs (spec used one-off fields per rail)
- Screening covers sender + receiver + intermediaries (spec screened sender only)
- Collateral ≥105% enforced as a fail-closed gate (spec stated it, never checked it)
- Latency measured and reported (spec asserted `0ms`, which is not achievable)
- Transaction IDs deterministic/idempotent (spec had none)
