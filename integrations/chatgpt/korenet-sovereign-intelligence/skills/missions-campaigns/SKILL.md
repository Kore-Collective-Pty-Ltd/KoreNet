---
name: missions-campaigns
description: "Use for Missions and Campaigns: Missions, Campaigns; discover real tools, coordinate scoped management and track evidence."
---

# Missions and Campaigns

Read ../ecosystem-control-centre/references/mission-template.json and campaign-template.json as planning formats, never as backend API schemas. Discover the real mission/campaign tools and workers before creating runtime records.

Build a mission with stable ID, owner, objective, scope exclusions, service/agent identities, dependencies, milestones, acceptance evidence, deadline/timezone, budget/resource bounds, correlations, cancellation and rollback. A campaign groups missions with shared goals, sequencing, dependencies, measurable outcomes and reporting; track each child independently.

Use the discovered backend schema for any write. Bind approvals and executor receipts to immutable versions and exact work. Separate PLANNED, SUBMITTED, ACCEPTED, RUNNING, PAUSED, BLOCKED, CANCELLED and VERIFIED only when the backend/evidence supports each state. Distinguish a user's recorded decision from execution or independent certification.

For durable continuity verify storage, inbox/outbox, worker binding, scheduling, leases, heartbeat, checkpoint recovery and post-chat progress. If no runtime interface exists, return a PREPARED plan and explicit missing binding, not a fictional running campaign. Reconcile uncertain actions by original ID before retrying; cancellation must propagate through real task interfaces.

Suggested request: Create a reviewed campaign plan across these domains, show dependencies and acceptance evidence, and identify the actual worker/executor bindings required.

Read ../ecosystem-control-centre/references/operation-contract.md before actions. Preserve current connection and execution controls.
