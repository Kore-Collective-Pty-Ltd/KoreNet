# Rank 58 · #94 — Release Governance Pipeline

**TITLE:** Release Governance Pipeline
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.65

## A. Business Value
Every production release passes a consistent, auditable gauntlet — tests, security scans,
policy checks, approvals, change record — before deploy. No unreviewed or unscanned code
reaches the sovereign financial stack. Reduces change-related incidents.

## B. Technical Purpose
A reusable CI/CD pipeline enforcing quality/security gates, gated approval (#25), signed
artifacts, and an immutable change record, integrated with the shared governance gate (substrate §6).

## C. Architecture Design
- **Control plane:** pipeline definition + approval gates.
- **Data plane:** build/scan/deploy stages.
- **Governance:** dominant for delivery.
- **Security:** OIDC, SBOM, image signing.

```mermaid
C4Component
  title Release Governance
  Container(ci,"CI Pipeline","Actions","build+test+scan")
  Container(gate,"Gov Gate (§6)","","policy+secret+schema")
  Container(ap,"Approval (#25)","","gated deploy")
  Container(cd,"CD Deploy","AKS/Helm","signed image")
  Rel(ci,gate,"must pass")
  Rel(gate,ap,"prod approval")
  Rel(ap,cd,"deploy")
```

## D. Components
Reusable release workflow, quality gates (tests/coverage), security gates (SAST/DAST/deps/secret
scan/SBOM), image signing (cosign), approval gate (#25), change-record generator.

## E. APIs
```
# GitHub Actions driven. Runtime:
GET /api/v1/releases/{id}        # change record + gate results
```

## F. Event Contracts
`korenet.release.gate.passed.v1`, `korenet.release.deployed.v1`, `korenet.release.blocked.v1`.

## G. Data Models
```sql
CREATE TABLE ops.release_record (
  release_id UUID PRIMARY KEY, service TEXT, git_sha TEXT, image_digest TEXT,
  gate_results JSONB, approved_by TEXT, deployed_at TIMESTAMPTZ, env TEXT);
```

## H. Security Controls
OIDC-only (no long-lived creds); SBOM + vuln scan gate; cosign-signed images; secret scan blocks.

## I. Governance Controls
Prod deploy gated (#25) + environment protection; no deploy without passing all gates;
change record mandatory.

## J. Audit Controls
Change record + gate results + approvals anchored → full release audit trail.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** reusable workflow: build + test + secret scan + what-if (substrate §6).
**Phase 2 — Production:** SAST/deps/SBOM; image signing; prod approval gate.
**Phase 3 — Scale:** DAST; change record; all services adopt.
**Phase 4 — Enterprise:** progressive delivery (canary/blue-green); auto-rollback on SLO breach.

## L. Test Strategy
Failing test/scan blocks; unsigned image rejected at admission; prod deploy needs approval;
change record complete.

## M. Rollout Strategy
Core gates → security gates → progressive delivery.

## N. Risk Analysis
Gate bypass (e.g. `--no-verify`, manual deploy) — **HIGH**.

## O. Safer Alternative
Admission controller rejects unsigned/unscanned images at the cluster (defense beyond CI);
branch protection + no direct prod access; bypass attempts alert.
