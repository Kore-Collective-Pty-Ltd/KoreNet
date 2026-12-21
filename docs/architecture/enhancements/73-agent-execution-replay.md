# Rank 72 · #54 — Agent Execution Replay

**TITLE:** Agent Execution Replay
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.50

## A. Business Value
Faithfully reconstruct exactly what an agent did — prompts, tool calls, decisions, context — for
debugging, dispute resolution, incident forensics, and demonstrating to regulators how an AI
decision was reached. Accountability for autonomous behaviour.

## B. Technical Purpose
Capture a deterministic execution trace per agent task (via GenAI instrumentation #53 + tool
telemetry) and replay it read-only, without re-invoking real tools/side effects.

## C. Architecture Design
- **Control plane:** replay service.
- **Data plane:** execution trace store; read-only reconstruction.
- **Observability:** dominant.
- **Compliance:** AI decision reconstruction.

```mermaid
sequenceDiagram
  participant Trace as Execution Trace (#53)
  participant RS as Replay Service
  participant View as Forensic View
  RS->>Trace: load(taskId)
  RS->>View: step-through (prompts/tools/decisions)
  Note over RS: read-only - no real tool calls / side effects
```

## D. Components
Execution-trace recorder (extends #53), trace store (with hashed prompts + tool I/O refs),
replay/step-through service, forensic viewer, model-version linkage (#45).

## E. APIs
```
GET  /api/v1/agentreplay/{taskId}          # full trace
GET  /api/v1/agentreplay/{taskId}/step/{n}
```

## F. Event Contracts
`korenet.agent.execution.captured.v1`.

## G. Data Models
```sql
CREATE TABLE observability.agent_execution (
  task_id UUID, step INT, kind TEXT, prompt_hash BYTEA, tool TEXT, io_ref TEXT,
  decision JSONB, model_version TEXT, at TIMESTAMPTZ, PRIMARY KEY(task_id, step));
```

## H. Security Controls
Prompts/tool-I/O stored as hashes + classified references (raw only in gated debug mode);
replay never calls real tools.

## I. Governance Controls
Replay read-only; sensitive-trace access gated (JIT #62); retention per policy (#47).

## J. Audit Controls
Trace anchored; links to the decision + model version (#45) + causation (#52).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** capture prompt/tool/decision steps for one agent; basic viewer.
**Phase 2 — Production:** full trace with hashing; step-through replay (read-only).
**Phase 3 — Scale:** fleet-wide; model-version + causation linkage; forensic viewer.
**Phase 4 — Enterprise:** deterministic re-execution in sandbox; regulator export.

## L. Test Strategy
Trace reconstructs task faithfully; replay fires no real tool call; sensitive data hashed;
access gated.

## M. Rollout Strategy
One agent → fleet via shared runtime instrumentation.

## N. Risk Analysis
Sensitive prompt/tool data captured in traces — **MEDIUM/HIGH**.

## O. Safer Alternative
Hash + classified references by default; raw capture only in gated, short-retention debug mode;
replay strictly read-only (side-effect-free) by construction.
