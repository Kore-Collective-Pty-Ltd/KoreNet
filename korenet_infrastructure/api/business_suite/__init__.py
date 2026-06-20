"""KoreNet Sovereign Business Suite.

Unified, cross-integrated business modules running on the shared KoreNet
sovereign stack: event-sourced PostgreSQL audit-trail persistence, best-effort
Azure Service Bus event fan-out, Redis cache hooks, Teams/Graph alert hooks,
Omega777 sovereign sealing, and a strict production fail-gate.

Modules
-------
- bpm        : Business Process Management engine (definitions, instances,
               tasks, approvals, state-machine transitions)
- workspace  : Collaborative workspaces, members, channels, documents, tasks
- intranet   : Announcements, knowledge documents, spaces
- neobank    : Neobank operations facade (accounts, ledger, cards, transfers)
- pmo        : Portfolio / project office (delegated to project_office_router)
- ticketing  : Service-desk / support ticketing (SLA, priorities, comments)
- hr         : Human resources (employees, departments, leave, attendance,
               payroll, performance)
- accounting : Chart of accounts, journals, double-entry postings, trial balance
- finance    : Budgets, invoices, expenses, cashflow, financial KPIs
- fleet      : Vehicle fleet, maintenance, telemetry, assignments
- driver     : Drivers, licences, compliance, trips, scoring

Every router exposes its routes on the unified KoreNet FastAPI app so they are
visible in the single Swagger UI at ``/api/docs``.
"""

from __future__ import annotations

SUITE_NAME = "KoreNet Sovereign Business Suite"
SUITE_VERSION = "7.7.7"
SUITE_SOURCE = "korenet-business-suite"

__all__ = ["SUITE_NAME", "SUITE_VERSION", "SUITE_SOURCE"]
