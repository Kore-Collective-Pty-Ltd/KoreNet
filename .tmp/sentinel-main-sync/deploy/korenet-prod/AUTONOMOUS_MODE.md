# Autonomous Mode

## Objective
Move KoreNet deployment from assisted automation to governed autonomous operation.

## Autonomous loop
1. ingest live Azure and repo truth
2. hydrate deployment values
3. run strict policy preflight
4. run canary by cluster class
5. evaluate health gates
6. pause, roll forward, or rollback automatically
7. emit incident and audit trail events

## Required triggers
- rollout start
- policy violation
- health regression
- secret sync failure
- EventBus connectivity failure
- Graph connectivity failure
- cost anomaly

## Required actions
- auto pause rollout on failure
- auto rollback current wave on failure
- auto open incident context artifact
- auto emit status events to EventBus
- auto require explicit human override for policy bypass

## Human override
Autonomous mode is not reckless mode.
- policy bypass requires explicit operator approval
- heavy workloads on xs clusters require explicit override
- mutable tags remain blocked even with override

## Definition of done
- live ingestion runs before every deployment wave
- policy preflight gates every wave
- wave progression is conditional, not time-based
- failures produce rollback and audit artifacts automatically
