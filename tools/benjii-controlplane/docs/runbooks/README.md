# Benjii Control-Plane — Developer Portal & Runbooks (#49)

Operational entry point for the Benjii Prime control-plane host
([`Tools/benjii-controlplane`](../..)). Every runbook here is designed for the
governed model: reads are safe, state changes are gated (confirmation phrase +
PNR preflight), and every action is correlation-stamped and audited.

## Quick reference

| Task | Runbook | Gated? |
|---|---|---|
| Build + deploy the host | [deploy.md](deploy.md) | ✅ environment approval |
| Roll back a bad release | [rollback.md](rollback.md) | ✅ |
| Triage a control-plane incident | [incident-triage.md](incident-triage.md) | read-only |
| Execute an approval | [approval-execution.md](approval-execution.md) | ✅ confirmation phrase + SoD |
| Replay dead-lettered events | [dlq-replay.md](dlq-replay.md) | ✅ `replay` authority |

## Local development

```bash
cd Tools/benjii-controlplane
npm install
npm run typecheck   # strict
npm run lint
npm test            # unit + contract + integration + e2e
```

## Endpoints (host)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health`, `/healthz` | liveness / readiness |
| GET | `/metrics` | telemetry counts |
| GET | `/api/v1/controlplane/bindings` | wired-service self-report |
| POST | `/api/messages` | Teams bot inbound → `router.handle` |

## Governance invariants (never bypass)

- `correlationId` on every request/response; `causationId` on caused messages.
- `getAgentStatus` before `routeToAgent`; never route to a non-`healthy` agent.
- Reads via postgres-mcp only; writes via fabric-proxy-mcp only, LICK-signed.
- Every state change is signed, audited, and fail-closed.
