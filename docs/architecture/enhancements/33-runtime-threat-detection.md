# Rank 32 · #66 — Runtime Threat Detection

**TITLE:** Runtime Threat Detection
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.90

## A. Business Value
Real-time detection of active threats across the platform — anomalous auth, lateral movement,
data-access spikes, container drift — with automated containment. Reduces dwell time and
limits breach impact on a sovereign financial stack.

## B. Technical Purpose
Correlate security telemetry (auth logs, network flows, K8s audit, tool abuse #68, injection
#67) into threat detections with response playbooks, driven by Sentinel.

## C. Architecture Design
- **Control plane:** detection/correlation engine (Sentinel agent).
- **Data plane:** telemetry ingestion → detection → response.
- **Security:** dominant.
- **Observability:** threat feed + MTTD/MTTR metrics.

```mermaid
sequenceDiagram
  participant Tel as Telemetry (auth/net/k8s)
  participant Det as Detection Engine
  participant SB as korenet-vault-errors
  participant Resp as Response (gated)
  Tel->>Det: signals
  Det-->>Det: correlate -> threat
  Det->>SB: publish threat (HIGH/CRITICAL)
  Det->>Resp: playbook (isolate/rotate/quarantine)
```

## D. Components
Telemetry collectors, correlation rules (KQL/Sentinel analytics), detection engine, response
playbooks (SOAR), integration with #67/#68/#7 revocation.

## E. APIs
```
GET  /api/v1/threats?severity=..
POST /api/v1/threats/{id}/respond    # execute playbook (gated for disruptive actions)
```

## F. Event Contracts
`korenet.security.threat.detected.v1`, `korenet.security.threat.contained.v1`
→ `korenet-vault-errors` / `sentinel-events`.

## G. Data Models
```sql
CREATE TABLE security.threat (
  threat_id UUID PRIMARY KEY, category TEXT, severity TEXT, signals JSONB,
  correlation_id UUID, state TEXT, detected_at TIMESTAMPTZ, contained_at TIMESTAMPTZ);
```

## H. Security Controls
Response actions least-privilege + reversible where possible; disruptive containment gated;
telemetry integrity protected.

## I. Governance Controls
Detection rules versioned (Governance-as-Code #22); auto-containment scope policy-bounded.

## J. Audit Controls
Detections + responses anchored; MTTD/MTTR tracked; false-positive review loop.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** auth-anomaly + failed-attestation detections into a threat feed.
**Phase 2 — Production:** correlation across signals; alerting; manual response playbooks.
**Phase 3 — Scale:** automated non-disruptive responses (agent revocation #7, secret rotation #64); K8s audit.
**Phase 4 — Enterprise:** ML correlation; cross-region threat sharing; digital-twin attack simulation (#99).

## L. Test Strategy
Simulated brute-force detected; lateral-movement pattern flagged; containment revokes agent;
disruptive response requires gate; false-positive tuning.

## M. Rollout Strategy
Detect+alert → automated safe responses → gated disruptive containment.

## N. Risk Analysis
Automated containment causes self-inflicted outage — **HIGH**.

## O. Safer Alternative
Only non-disruptive automated responses (revoke token, rotate secret, throttle); anything that
can take down a service requires human confirmation (#27); every response reversible + logged.
