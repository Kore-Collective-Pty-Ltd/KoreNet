#!/usr/bin/env python3
"""KoreNet Universal Communication Fabric V777 — spec validator.

Validates ``config/fleet/communication-fabric.v777.yaml`` against the V777
invariants. This is the real enforcement logic behind
``Scripts/v777/verify-fabric.ps1 -Mode Spec`` and CI governance.

Invariants enforced (fail-closed — any violation is a hard error):
  * NO-SILOS      : every one of the 20 communication patterns declares a
                    primary transport AND at least one distinct fallback; the
                    noSilos policy requires >=2 transports and forbids orphans.
  * REDUNDANCY    : the four redundancy-ladder tiers (primary/secondary/
                    tertiary/quaternary) each declare non-empty transports;
                    dedup + failover are configured.
  * MESSAGE-QoS   : the message contract declares all required fields and all
                    eight cross-cutting qualities.
  * NO-ORPHANS    : every channel<->topic mapping names a channel + topic; the
                    catalogue lists all eight required registries; the agent
                    package lists all required components + published metadata.
  * GOVERNANCE    : autonomy forbids autonomous payment/settlement/arming.
  * GATE-NOT-LIFTED : the state-change gate is required + fail-closed.
  * CONTROL-PLANE : all six planes exist and report to benjii-prime.

Exit code 0 = all invariants pass; 1 = one or more violations; 2 = usage/parse
error. No network access, no secrets, deterministic — safe to run in CI.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover - environment guard
    sys.stderr.write("PyYAML is required: pip install --user pyyaml\n")
    raise SystemExit(2) from exc

EXPECTED_PATTERN_COUNT = 20

REQUIRED_MESSAGE_FIELDS = {
    "correlationId",
    "causationId",
    "timestampUtc",
    "eventType",
    "source",
}

REQUIRED_QOS = {
    "bidirectional",
    "acknowledged",
    "retriable",
    "deduplicated",
    "idempotent",
    "encrypted",
    "observable",
    "correlationAware",
}

REQUIRED_TIERS = ("primary", "secondary", "tertiary", "quaternary")

REQUIRED_CATALOGUE_KEYS = {
    "copilot",
    "teams",
    "registry",
    "mcp",
    "foundry",
    "tool",
    "service",
    "api",
}

REQUIRED_AGENT_COMPONENTS = {
    "copilotAgent",
    "teamsAgent",
    "botServiceBot",
    "foundryAssistant",
    "entraAppRegistration",
    "managedIdentity",
    "mcpSurface",
    "restApi",
    "grpcEndpoint",
    "openApiSpec",
    "eventCatalogue",
    "auditTrail",
    "dashboard",
    "forms",
    "approvalWorkflows",
}

REQUIRED_PUBLISHED_METADATA = {
    "description",
    "skills",
    "tools",
    "mcpServers",
    "apis",
    "permissions",
    "ownership",
    "status",
    "health",
    "correlationInformation",
}

REQUIRED_CONTROL_PLANES = {
    "master",
    "fleet",
    "security",
    "data",
    "agent",
    "communication",
}


def load_spec(path: Path) -> dict[str, Any]:
    """Load and parse the fabric spec YAML into a dict."""
    if not path.is_file():
        raise SystemExit(f"[FATAL] spec not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise SystemExit(f"[FATAL] spec did not parse to a mapping: {path}")
    return data


def check_no_silos(spec: dict[str, Any]) -> list[str]:
    """Every pattern must have a primary + at least one distinct fallback."""
    errors: list[str] = []
    patterns = spec.get("communicationPatterns") or []
    if not isinstance(patterns, list):
        return ["NO-SILOS: communicationPatterns must be a list"]
    if len(patterns) != EXPECTED_PATTERN_COUNT:
        errors.append(
            f"NO-SILOS: expected {EXPECTED_PATTERN_COUNT} communication patterns, "
            f"found {len(patterns)}"
        )
    for pattern in patterns:
        name = pattern.get("id", "<unnamed>")
        primary = pattern.get("primaryTransport")
        fallbacks = pattern.get("fallbackTransports") or []
        if not primary:
            errors.append(f"NO-SILOS: pattern '{name}' has no primaryTransport")
            continue
        distinct = [t for t in fallbacks if t and t != primary]
        if not distinct:
            errors.append(
                f"NO-SILOS: pattern '{name}' has no distinct fallback transport "
                f"(primary={primary}, fallbacks={fallbacks})"
            )
    no_silos = (spec.get("governance") or {}).get("noSilos") or {}
    if no_silos.get("orphanReferencesPermitted") is not False:
        errors.append("NO-SILOS: governance.noSilos.orphanReferencesPermitted must be false")
    min_transports = no_silos.get("minTransportsPerEntity")
    if not (isinstance(min_transports, int) and min_transports >= 2):
        errors.append("NO-SILOS: governance.noSilos.minTransportsPerEntity must be >= 2")
    return errors


def check_message_qos(spec: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    contract = (spec.get("governance") or {}).get("messageContract") or {}
    required = set(contract.get("required") or [])
    missing_fields = REQUIRED_MESSAGE_FIELDS - required
    if missing_fields:
        errors.append(f"MESSAGE-QoS: missing required message fields: {sorted(missing_fields)}")
    props = contract.get("properties") or {}
    for quality in REQUIRED_QOS:
        if props.get(quality) is not True:
            errors.append(f"MESSAGE-QoS: message contract quality '{quality}' must be true")
    return errors


def check_redundancy(spec: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    ladder = spec.get("redundancyLadder") or {}
    tiers = ladder.get("tiers") or {}
    for tier in REQUIRED_TIERS:
        transports = (tiers.get(tier) or {}).get("transports")
        if not transports:
            errors.append(f"REDUNDANCY: tier '{tier}' has no transports")
    dedup = ladder.get("deduplication") or {}
    if not dedup.get("key"):
        errors.append("REDUNDANCY: redundancyLadder.deduplication.key must be set")
    if not dedup.get("windowSeconds"):
        errors.append("REDUNDANCY: redundancyLadder.deduplication.windowSeconds must be set")
    failover = ladder.get("failover") or {}
    if not failover.get("onExhaustion"):
        errors.append("REDUNDANCY: redundancyLadder.failover.onExhaustion must be set")
    if ladder.get("deliveryGuarantee") not in {"at-least-once", "exactly-once"}:
        errors.append("REDUNDANCY: redundancyLadder.deliveryGuarantee must be at-least-once/exactly-once")
    return errors


def check_no_orphans(spec: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    ctm = spec.get("channelTopicMap") or {}
    if ctm.get("syncDirection") != "two-way":
        errors.append("NO-ORPHANS: channelTopicMap.syncDirection must be 'two-way'")
    for entry in ctm.get("mappings") or []:
        if not (entry.get("channel") and entry.get("topic")):
            errors.append(f"NO-ORPHANS: incomplete channel<->topic mapping: {entry!r}")

    catalogue_keys = {c.get("key") for c in (spec.get("catalogues") or [])}
    missing_cat = REQUIRED_CATALOGUE_KEYS - catalogue_keys
    if missing_cat:
        errors.append(f"NO-ORPHANS: catalogues missing keys: {sorted(missing_cat)}")

    pkg = spec.get("agentPackage") or {}
    components = set(pkg.get("requiredComponents") or [])
    missing_comp = REQUIRED_AGENT_COMPONENTS - components
    if missing_comp:
        errors.append(f"NO-ORPHANS: agentPackage missing components: {sorted(missing_comp)}")
    metadata = set(pkg.get("requiredPublishedMetadata") or [])
    missing_meta = REQUIRED_PUBLISHED_METADATA - metadata
    if missing_meta:
        errors.append(f"NO-ORPHANS: agentPackage missing published metadata: {sorted(missing_meta)}")

    naming = spec.get("namingGovernance") or {}
    if (naming.get("onRename") or {}).get("orphanReferencesPermitted") is not False:
        errors.append("NO-ORPHANS: namingGovernance.onRename.orphanReferencesPermitted must be false")
    return errors


def check_governance(spec: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    gov = spec.get("governance") or {}
    gate = gov.get("stateChangeGate") or {}
    if not gate.get("confirmationPhraseRequired"):
        errors.append("GATE-NOT-LIFTED: stateChangeGate.confirmationPhraseRequired must be true")
    if not gate.get("pnrPreflightRequired"):
        errors.append("GATE-NOT-LIFTED: stateChangeGate.pnrPreflightRequired must be true")
    if not gate.get("failClosed"):
        errors.append("GATE-NOT-LIFTED: stateChangeGate.failClosed must be true")
    autonomy = gov.get("autonomy") or {}
    for forbidden in (
        "autonomousPaymentExecution",
        "autonomousSettlementExecution",
        "autonomousGoLiveArming",
        "autonomousCredentialProvisioning",
    ):
        if autonomy.get(forbidden) is not False:
            errors.append(f"GATE-NOT-LIFTED: autonomy.{forbidden} must be false")
    return errors


def check_control_planes(spec: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    cps = spec.get("controlPlanes") or {}
    if cps.get("reportsTo") != "benjii-prime":
        errors.append("CONTROL-PLANE: controlPlanes.reportsTo must be 'benjii-prime'")
    planes = cps.get("planes") or []
    keys = {p.get("key") for p in planes}
    missing = REQUIRED_CONTROL_PLANES - keys
    if missing:
        errors.append(f"CONTROL-PLANE: missing planes: {sorted(missing)}")
    for plane in planes:
        if plane.get("reportsTo") != "benjii-prime":
            errors.append(
                f"CONTROL-PLANE: plane '{plane.get('key')}' must report to benjii-prime"
            )
    master = cps.get("masterOrchestrator") or {}
    if master.get("key") != "benjii-prime":
        errors.append("CONTROL-PLANE: masterOrchestrator.key must be 'benjii-prime'")
    return errors


ALL_CHECKS = (
    check_no_silos,
    check_message_qos,
    check_redundancy,
    check_no_orphans,
    check_governance,
    check_control_planes,
)


def validate(spec: dict[str, Any]) -> list[str]:
    """Run every invariant check and return the flat list of violations."""
    errors: list[str] = []
    for check in ALL_CHECKS:
        errors.extend(check(spec))
    return errors


def default_spec_path() -> Path:
    root = Path(__file__).resolve().parents[2]
    return root / "config" / "fleet" / "communication-fabric.v777.yaml"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the V777 fabric spec.")
    parser.add_argument(
        "--spec",
        type=Path,
        default=default_spec_path(),
        help="Path to communication-fabric.v777.yaml",
    )
    args = parser.parse_args(argv)

    spec = load_spec(args.spec)
    errors = validate(spec)

    if errors:
        sys.stderr.write(f"[FAIL] V777 spec validation: {len(errors)} violation(s)\n")
        for err in errors:
            sys.stderr.write(f"  - {err}\n")
        return 1

    patterns = spec.get("communicationPatterns") or []
    mappings = (spec.get("channelTopicMap") or {}).get("mappings") or []
    sys.stdout.write(
        "[PASS] V777 spec validation: "
        f"{len(patterns)} patterns, {len(mappings)} channel<->topic mappings, "
        "4 redundancy tiers, 6 control planes -> benjii-prime.\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
