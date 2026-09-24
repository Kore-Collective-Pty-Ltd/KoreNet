# Rank 22 · #67 — Prompt Injection Detection

**TITLE:** Prompt Injection Detection & Mitigation
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.05

## A. Business Value
Protects the 43-agent fleet from adversarial content in tool outputs, documents, and user
input that attempts to hijack agent behaviour (exfiltrate secrets, trigger unauthorized
actions). Direct defense for an AI-native financial platform.

## B. Technical Purpose
Inspect all untrusted content entering an agent's context (tool results, retrieved docs,
inbound messages) for injection patterns; quarantine/annotate and block privileged actions
originating from tainted context.

## C. Architecture Design
- **Control plane:** detection service + taint tracker.
- **Data plane:** inline filter on context ingress; taint propagates to action authz.
- **Security:** dominant.
- **Observability:** injection-attempt rate + source.

```mermaid
sequenceDiagram
  participant Tool as Tool/RAG output
  participant Det as Injection Detector
  participant Agent
  participant Authz as Action Authz (#61)
  Tool->>Det: content
  Det-->>Det: classify (heuristics + model)
  alt suspicious
    Det->>Agent: annotate TAINTED
    Note over Authz: tainted context -> privileged actions denied
  else clean
    Det->>Agent: pass
  end
```

## D. Components
Detection service (heuristic + classifier), taint-tracking metadata, context sanitizer,
authz hook that blocks privileged actions from tainted context, alerting to Sentinel.

## E. APIs
```
POST /api/v1/pi/scan       # content -> {verdict, score, patterns}
GET  /api/v1/pi/stats
```

## F. Event Contracts
`korenet.security.prompt_injection.detected.v1` → `korenet-vault-errors` (HIGH) + Sentinel.

## G. Data Models
```sql
CREATE TABLE security.injection_event (
  event_id UUID PRIMARY KEY, correlation_id UUID, agent_id TEXT, source TEXT,
  verdict TEXT, score NUMERIC, patterns JSONB, detected_at TIMESTAMPTZ);
```

## H. Security Controls
Taint is sticky (propagates through derived context); privileged/tool-invoking actions from
tainted context are denied; secrets never placed in agent-readable context regardless.

## I. Governance Controls
Detection thresholds are policy (versioned); high-risk agents run in strict mode.

## J. Audit Controls
Every detection logged with source + correlationId; blocked actions evidenced.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** heuristic scanner (known patterns) on tool outputs for one agent.
**Phase 2 — Production:** classifier model; taint tracking; authz hook blocking privileged actions.
**Phase 3 — Scale:** fleet-wide; RAG/document ingestion coverage; Sentinel integration.
**Phase 4 — Enterprise:** adaptive detection with feedback; per-agent strictness tiers.

## L. Test Strategy
Known injection payloads → detected + tainted; privileged action from tainted context blocked;
false-positive rate bounded; benign content passes.

## M. Rollout Strategy
Detect-and-log → taint + block privileged → strict mode for sensitive agents.

## N. Risk Analysis
Evasion via novel injection → undetected hijack — **HIGH**.

## O. Safer Alternative
Defense-in-depth: even undetected injection cannot move money (all money actions still require
HITL #27 + PNR gate); least-privilege tool grants (#7) cap blast radius.
