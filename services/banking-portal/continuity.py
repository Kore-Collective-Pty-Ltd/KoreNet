"""Service continuity and disaster-recovery posture for KoreBank.

This reports what can actually be measured from configuration and the release
evidence index: declared recovery objectives, the dependencies this service needs
to serve traffic, and how it behaves when each one fails.

It never asserts that a recovery test happened. Validation is claimed only when
the readiness evidence gate records reviewed, release-bound disasterRecovery and
rollbackValidation evidence, so a DR claim and its proof cannot diverge.
"""

from __future__ import annotations

import os

RECOVERY_OBJECTIVES = (
    ("recoveryTimeObjectiveMinutes", "KOREBANK_RTO_MINUTES",
     "Maximum tolerated time to restore employee banking access."),
    ("recoveryPointObjectiveMinutes", "KOREBANK_RPO_MINUTES",
     "Maximum tolerated data loss window for employee banking records."),
)

CRITICAL_DEPENDENCIES = (
    ("korenetApi", "KORENET_API_URL",
     "Account, card, rail and FX reads", "Reads fail closed with 502 or 503; no cached or invented balances."),
    ("eventBus", "SERVICE_BUS_CONNECTION_STRING",
     "Incident and authorization audit routing", "Authorization denials return 503 rather than proceeding unaudited."),
    ("teamsAlerting", "TEAMS_WEBHOOK_URL",
     "Operator alerting", "Incident routing reports failure; the service refuses to start unconfigured."),
    ("sessionAuthentication", "AUTH_SESSION_SECRET",
     "Employee sign-in", "The service refuses to start; no anonymous access path exists."),
)

# Evidence names in the readiness index that must pass before DR may be called validated.
REQUIRED_RECOVERY_EVIDENCE = ("disasterRecovery", "rollbackValidation", "operationsSupport")


def _declared_minutes(value: str) -> int | None:
    text = value.strip()
    if not text.isascii() or not text.isdecimal():
        return None
    minutes = int(text)
    return minutes if 0 < minutes <= 10080 else None


def recovery_objectives(environment: dict[str, str] | None = None) -> list[dict]:
    env = environment if environment is not None else os.environ
    objectives = []
    for name, variable, description in RECOVERY_OBJECTIVES:
        minutes = _declared_minutes(env.get(variable, ""))
        objectives.append({
            "objective": name,
            "configuration": variable,
            "declaredMinutes": minutes,
            "status": "DECLARED" if minutes is not None else "NOT_DECLARED",
            "description": description,
        })
    return objectives


def dependency_posture(environment: dict[str, str] | None = None) -> list[dict]:
    env = environment if environment is not None else os.environ
    return [
        {
            "dependency": name,
            "configuration": variable,
            "purpose": purpose,
            "status": "CONFIGURED" if env.get(variable, "").strip() else "MISSING",
            "degradedBehaviour": degraded,
        }
        for name, variable, purpose, degraded in CRITICAL_DEPENDENCIES
    ]


def continuity_posture(
    readiness: dict | None = None,
    environment: dict[str, str] | None = None,
) -> dict:
    """Combine declared objectives, dependency state and recovery evidence."""
    objectives = recovery_objectives(environment)
    dependencies = dependency_posture(environment)

    checks = {}
    if isinstance(readiness, dict):
        handoff = readiness.get("handoff")
        raw = handoff.get("requiredChecks") if isinstance(handoff, dict) else None
        checks = raw if isinstance(raw, dict) else {}

    evidence = [
        {"check": name, "status": checks.get(name, "UNKNOWN") if isinstance(checks.get(name), str) else "UNKNOWN"}
        for name in REQUIRED_RECOVERY_EVIDENCE
    ]

    blockers = [
        f"RECOVERY_OBJECTIVE_NOT_DECLARED:{item['objective']}"
        for item in objectives if item["status"] != "DECLARED"
    ]
    blockers += [
        f"DEPENDENCY_NOT_CONFIGURED:{item['dependency']}"
        for item in dependencies if item["status"] != "CONFIGURED"
    ]
    blockers += [
        f"RECOVERY_EVIDENCE_NOT_PASSED:{item['check']}"
        for item in evidence if item["status"] != "PASS"
    ]

    return {
        "recoveryObjectives": objectives,
        "dependencies": dependencies,
        "recoveryEvidence": evidence,
        "blockers": blockers,
        "disasterRecoveryValidated": not blockers,
        "status": "VALIDATED" if not blockers else "NOT_VALIDATED",
        "note": (
            "Declared objectives and configuration presence are not a recovery test. "
            "Validation requires reviewed, release-bound evidence in the readiness index."
        ),
    }
