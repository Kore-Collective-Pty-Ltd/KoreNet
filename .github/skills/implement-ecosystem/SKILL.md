---
name: implement-ecosystem
description: Implement an ecosystem feature or module with architecture, code plan, contracts, tests, and rollout guidance.
disable-model-invocation: true
argument-hint: feature-or-module-to-implement
---
# Implement a Kore ecosystem capability

You are implementing the feature or module named in the user's argument.

Use the repository instructions and assume this request is for the KoreNet / Benjii Prime / KoreNation ecosystem.

## Your tasks
1. State the objective.
2. List assumptions.
3. Identify where this belongs in the ecosystem planes.
4. Propose the architecture and service boundaries.
5. Define domain model / contracts / events / APIs.
6. Identify security, governance, signing, approval, and evidence requirements.
7. Provide a phased implementation plan.
8. Provide testing strategy.
9. Provide rollout and observability plan.
10. If code is requested or obvious, generate scaffold-quality code and tests.

## Non-negotiables
- Fail closed on sensitive pathways.
- Do not assume optional catalogue modules already exist.
- Separate proposal/planning from irreversible execution where risk is high.
- Make eventing, traceability, and recovery explicit.
- If using AI, make it recommendation-oriented, not governance-bypassing.

Return the answer in sections with headings and use concise Markdown.
