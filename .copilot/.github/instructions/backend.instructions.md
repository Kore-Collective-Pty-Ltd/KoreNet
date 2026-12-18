---
applyTo: "**/*.{cs,ts,tsx,js,py,go,java,kt,sql,yaml,yml,json}"
---
# Backend and platform implementation instructions

Prefer:
- layered architecture
- explicit contracts
- adapter boundaries around external systems
- structured logging and traces
- idempotency-conscious write paths
- explicit error and recovery handling
- event-driven boundaries where useful

Always include:
- correlation metadata where relevant
- domain-driven naming
- validation at ingress
- fail-closed behavior for sensitive operations
- tests for failure paths and policy gates

Do not:
- hide side effects
- couple business logic directly to infrastructure SDKs
- produce untestable God classes
- assume optional catalogue modules already exist
