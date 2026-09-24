# Rank 14 · #63 — Privileged Action Approval

**TITLE:** Privileged Action Approval (PAA)
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.20

## A. Business Value
Every privileged operation (prod deploy, secret access, payment rollout, kill-switch arm)
requires explicit, quorum-based approval bound to the action — closing the gap between
"has permission" and "is authorized right now". Directly reduces standing-privilege abuse.

## B. Technical Purpose
Wrap privileged operations with a just-in-time approval workflow (uses #25/#27), issuing a
single-use, action-scoped, time-boxed authorization token.

## C. Architecture Design
- **Control plane:** PAA service.
- **Data plane:** privileged op call carries the PAA token; verified at execution.
- **Security:** dominant.
- **Compliance:** each privileged action fully evidenced.

```mermaid
sequenceDiagram
  participant Req as Requester
  participant PAA
  participant AM as Approval Matrix (#25)
  participant Target as Privileged Target
  Req->>PAA: request(action, justification)
  PAA->>AM: resolve + collect approvals
  AM-->>PAA: approved
  PAA-->>Req: single-use token (TTL, action-scoped)
  Req->>Target: perform(action, token)
  Target->>PAA: verify(token) -> consume
```

## D. Components
PAA service, token issuer/verifier (signed, single-use), justification capture,
target-side verification middleware.

## E. APIs
```
POST /api/v1/paa/requests               # request privileged action
POST /api/v1/paa/requests/{id}/approve  # approver decision
POST /api/v1/paa/tokens/verify          # target verifies + consumes token
```

## F. Event Contracts
`korenet.paa.requested.v1`, `korenet.paa.approved.v1`, `korenet.paa.token.consumed.v1`,
`korenet.paa.denied.v1`.

## G. Data Models
```sql
CREATE TABLE security.paa_request (
  request_id UUID PRIMARY KEY, action TEXT, resource TEXT, justification TEXT,
  requester_sub TEXT, state TEXT, expires_at TIMESTAMPTZ);
CREATE TABLE security.paa_token (
  token_id UUID PRIMARY KEY, request_id UUID, scope TEXT, issued_at TIMESTAMPTZ,
  expires_at TIMESTAMPTZ, consumed_at TIMESTAMPTZ);  -- single-use: consumed_at set once
```

## H. Security Controls
Token single-use (consume is atomic), action-scoped, short TTL, signed; requester ≠ approver.

## I. Governance Controls
Privileged action catalog defines which ops require PAA; catalog is gated policy.

## J. Audit Controls
Request, justification, approvals, token consumption all anchored (#70).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** PAA for secret-access (KV) with single approver.
**Phase 2 — Production:** quorum via #25; token issuer/verifier; deploy + kill-switch actions.
**Phase 3 — Scale:** all privileged catalog ops; JIT privilege (#62) integration.
**Phase 4 — Enterprise:** risk-adaptive quorum (higher risk → more approvers) via #5.

## L. Test Strategy
Token reuse rejected; expired token rejected; scope mismatch rejected; self-approval blocked.

## M. Rollout Strategy
Secret-access → deploy → payment rollout, each shadow then enforce.

## N. Risk Analysis
Token leakage → privileged action — **HIGH** (mitigated by single-use + short TTL + scope).

## O. Safer Alternative
Bind token to requester identity + resource + correlationId; verify all four at consumption;
never long-lived tokens.
