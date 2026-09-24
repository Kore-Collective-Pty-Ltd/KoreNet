# Shared KoreNet Reference Substrate

Every one of the 100 enhancement blueprints plugs into this substrate. It is defined
**once** here so each blueprint references it instead of repeating it.

## 1. Reference Architecture (C4 Container view)

```mermaid
C4Container
    title KoreNet Governance & Control Substrate
    Person(op, "Human Operator", "Approves gated actions")
    System_Boundary(kn, "KoreNet Sovereign Stack") {
        Container(cp, "Control Plane", "ASP.NET 10 / AKS", "Policy admin, identity, authz")
        Container(opa, "Policy Engine", "OPA sidecar + bundle server", "Policy-as-Code decisions")
        Container(orch, "KoreOrchestrator", ".NET/Python", "Agent routing + workflow")
        Container(rbx, "Runbook Executor", ".NET", "Gated state changes")
        Container(pnr, "PNR Module", ".NET", "Arm-state + kill-switch preflight")
        ContainerDb(pg, "PostgreSQL", "Flexible Server", "State + audit index")
        ContainerDb(redis, "Redis", "Azure Cache", "Decision cache / dedupe")
        ContainerQueue(sb, "Service Bus", "Topics", "EventBus: *-errors, sentinel-events")
        Container(lick, "LICK Anchor", "HSM-backed", "Crypto audit anchoring")
        Container(otel, "OTel Collector", "Managed", "Traces/metrics/logs")
    }
    System_Ext(graph, "Microsoft Graph", "Teams alerts / approvals")
    System_Ext(kv, "Azure Key Vault", "Secrets / signing keys")

    Rel(op, graph, "Confirms via Teams")
    Rel(orch, opa, "authz query", "gRPC/localhost")
    Rel(orch, rbx, "propose runbook")
    Rel(rbx, pnr, "preflight", "HTTPS")
    Rel(rbx, sb, "audit event")
    Rel(cp, pg, "reads/writes")
    Rel(orch, redis, "cache")
    Rel(rbx, lick, "anchor decision hash")
    Rel_Back(kv, cp, "WI token exchange")
    Rel(cp, otel, "correlationId spans")
```

## 2. Cross-cutting invariants (apply to ALL 100 enhancements)

| Concern | Substrate rule |
|---|---|
| Auth | `DefaultAzureCredential` (Workload Identity in-cluster). No inline secrets. mTLS v1.3, per-agent client cert from Key Vault. |
| Identity | Unified JWT (`iss=https://auth.korenet.cloud`, `aud=korenet-fleet`, RS256, key from KV). |
| Signing | LICK-HMAC on every inter-service call: `X-Kore-LICK-Signature/-Timestamp/-Nonce`. |
| Correlation | `correlationId` mandatory on every call, log, event; propagated as W3C `traceparent`. |
| State-change gate | Any create/modify/delete → `runbooks_execute` requiring exact `CONFIRM RUNBOOK EXECUTION: <id>` + PNR preflight (Armed && !killSwitch). Fail-closed. |
| Error routing | Every caught error → structured JSON log → mapped topic (`korenet-payment-errors`, `-settlement-`, `-compliance-`, `-infrastructure-`, `-vault-errors`). Never suppress. |
| Writes | Route through Fabric where a write path exists; reads direct. |
| K8s | non-root, read-only rootfs, resource limits, no `privileged`/`hostNetwork`. |
| IaC | Bicep parameterized with `@description`; no hardcoded values. GitHub Actions OIDC only. |
| Money arithmetic | `decimal` / `Decimal` / `decimal.js` only. Never IEEE-754 float. Fail on precision overflow. |

## 3. Canonical event envelope

```json
{
  "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
  "eventId": "uuid",
  "eventType": "korenet.<domain>.<name>.v1",
  "correlationId": "uuid",
  "causationId": "uuid|null",
  "occurredAt": "ISO8601",
  "source": "mcp-<server>|svc-<name>",
  "severity": "LOW|MEDIUM|HIGH|CRITICAL",
  "subject": "resource/id",
  "lick": { "sig": "...", "ts": "...", "nonce": "..." },
  "data": {},
  "dataSchemaRef": "https://schemas.korenet.cloud/<type>/v1.json"
}
```

Service Bus messages additionally carry `correlationId` and `traceparent` as
application properties for consumer-side trace continuation.

## 4. Canonical LICK audit anchor record

```json
{
  "anchorId": "uuid",
  "correlationId": "uuid",
  "decisionHash": "sha256(canonical-decision-json)",
  "actorSub": "jwt.sub",
  "policyBundleDigest": "sha256",
  "anchoredAt": "ISO8601",
  "ledgerRef": "ull://.../txid",
  "prevAnchorId": "uuid"
}
```

Anchors form a hash chain (`prevAnchorId`) → tamper-evident audit ledger.

## 5. Shared Postgres audit index

```sql
CREATE SCHEMA IF NOT EXISTS governance;

CREATE TABLE governance.audit_event (
  audit_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  correlation_id UUID NOT NULL,
  causation_id   UUID,
  event_type     TEXT NOT NULL,
  actor_sub      TEXT NOT NULL,
  subject        TEXT NOT NULL,
  severity       TEXT NOT NULL CHECK (severity IN ('LOW','MEDIUM','HIGH','CRITICAL')),
  decision_hash  BYTEA,
  anchor_id      UUID,              -- FK to LICK anchor
  payload        JSONB NOT NULL,
  occurred_at    TIMESTAMPTZ NOT NULL,
  ingested_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_corr ON governance.audit_event (correlation_id);
CREATE INDEX ix_audit_type_time ON governance.audit_event (event_type, occurred_at DESC);

-- Append-only: revoke UPDATE/DELETE from all application roles.
-- Only a break-glass role (gated) may prune per the Data Retention Engine (#47).
```

## 6. Shared CI/CD governance gate (reusable workflow)

```yaml
# .github/workflows/_reusable-governance-gate.yml — called by every enhancement pipeline
on: { workflow_call: {} }
permissions: { id-token: write, contents: read }   # OIDC only — no long-lived secrets
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.OIDC_CLIENT_ID }}
          tenant-id: ${{ vars.TENANT_ID }}
          subscription-id: ${{ vars.SUBSCRIPTION_ID }}
      - name: OPA policy conftest
        run: conftest test --policy policy/ deploy/
      - name: Bicep what-if
        run: az deployment group what-if -g ${{ vars.RG }} -f infra/main.bicep
      - name: Secret scan
        run: gitleaks detect --no-banner
      - name: Event schema compat check
        run: ./scripts/schema-compat-check.sh   # see enhancement #84
```

## 7. Standard error-routing map

| Error category | Service Bus topic |
|---|---|
| payment-* | `korenet-payment-errors` |
| settlement-* | `korenet-settlement-errors` |
| compliance-* | `korenet-compliance-errors` |
| infra-* / code | `korenet-infrastructure-errors` |
| vault-* / auth-* | `korenet-vault-errors` |

## 8. Fail-posture policy (referenced by every "Safer Alternative")

- **Money / settlement / arming / privileged write paths:** fail-CLOSED. Any dependency
  outage or ambiguity → deny + alert.
- **Read-only observability paths:** degrade-OPEN **with alert** and max-staleness bound.
- Never silently pick a default on ambiguity; unresolved ambiguity = deny + `HIGH` alert.
