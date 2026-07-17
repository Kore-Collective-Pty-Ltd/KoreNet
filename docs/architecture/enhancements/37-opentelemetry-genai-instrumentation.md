# Rank 36 · #53 — OpenTelemetry GenAI Instrumentation

**TITLE:** OpenTelemetry GenAI Instrumentation
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.85

## A. Business Value
Full observability of agent/LLM behaviour — prompts, tool calls, token usage, latency, cost,
model versions — as standard OTel traces. Enables debugging, cost control, and the
accountability records (#45) regulators expect for AI decisions.

## B. Technical Purpose
Instrument all agent/LLM interactions with OTel GenAI semantic conventions, emitting spans
with model, tokens, tool calls, and (hashed) prompt/response references, exported to Azure Monitor.

## C. Architecture Design
- **Data plane:** instrumentation library in agent runtime + MCP tool calls.
- **Observability:** dominant.
- **Compliance:** feeds explainability (#44) + accountability (#45).
- **Security:** prompts/responses hashed or classified — not stored raw in traces.

```mermaid
C4Component
  title GenAI Instrumentation
  Container(agent,"Agent Runtime","","LLM + tool calls")
  Container(otel,"OTel GenAI lib","","spans: model/tokens/tools")
  Container(col,"OTel Collector","","export")
  Container(mon,"Azure Monitor","","traces/metrics")
  Rel(agent,otel,"emit spans")
  Rel(otel,col,"OTLP")
  Rel(col,mon,"export")
```

## D. Components
GenAI OTel instrumentation lib, span processor (PII scrubbing), cost/token metrics, collector
config, model-version tagging.

## E. APIs
Instrumentation SDK (auto-wrap LLM/tool clients). No new REST surface.

## F. Event Contracts
Emits OTel spans (`gen_ai.*` attributes) + metric `gen_ai.token.usage`; optional
`korenet.genai.invocation.v1` summary event.

## G. Data Models
Trace store in Azure Monitor; optional invocation index:
```sql
CREATE TABLE observability.genai_invocation (
  invocation_id UUID PRIMARY KEY, correlation_id UUID, agent_id TEXT, model TEXT,
  model_version TEXT, prompt_hash BYTEA, tokens_in INT, tokens_out INT, cost NUMERIC,
  latency_ms INT, tool_calls JSONB, at TIMESTAMPTZ);
```

## H. Security Controls
Raw prompts/responses NOT in spans (hash + classified reference only); PII scrubber in span processor.

## I. Governance Controls
Model version tagged on every invocation (feeds #45); cost budgets alert (#98).

## J. Audit Controls
Invocation index correlates to the decision it informed; feeds accountability records (#45).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** instrument LLM calls (model/tokens/latency) for one agent.
**Phase 2 — Production:** tool-call spans; PII scrubbing; collector → Azure Monitor.
**Phase 3 — Scale:** fleet-wide; cost metrics + budgets (#98); invocation index.
**Phase 4 — Enterprise:** replay linkage (#54); accountability records (#45); continuous eval hooks.

## L. Test Strategy
Span emitted per invocation with correct attributes; no raw prompt in span; token/cost accurate;
correlationId propagated.

## M. Rollout Strategy
One agent → fleet via shared runtime lib.

## N. Risk Analysis
Sensitive prompt content leaking into traces — **MEDIUM/HIGH**.

## O. Safer Alternative
Default to hashes + classification tags; raw capture only in a gated, short-retention debug
mode with explicit approval; scrubber enforced in the span pipeline.
