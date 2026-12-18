---
name: implement-feature
description: Turn a requested feature into code-ready architecture, tasks, and scaffold implementation.
disable-model-invocation: true
argument-hint: feature-request
---
Feature to implement: the feature request given in the user's argument.

Using repository instructions:
- derive the smallest viable delivery slice
- identify backend, Windows, Android, and operator-plane impacts where relevant
- generate interfaces, event contracts, data models, and tests
- note risks and deferred items

If the feature is cross-platform, split by:
- shared backend/orchestration
- Windows UX
- Android UX
- telemetry/ops
