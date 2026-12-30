#!/usr/bin/env python3
"""Fail-closed enrollment gate for the original external General Benjii.

Validates config/federation/general-benjii-external-enrollment.v1.yaml,
computes the runbook verification level from recorded evidence and decides
whether the external federation adapter may be activated.

It performs no network calls, sends no agent messages, reads no secrets and
moves no money. An activation decision of ``allowed`` only means the
operator-supplied evidence is complete; it never establishes that evidence.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENROLLMENT = (
    ROOT / "config" / "federation" / "general-benjii-external-enrollment.v1.yaml"
)
SCHEMA = "korenet.general-benjii-federation-enrollment/v1"
REGISTRY_NODE = "SN-AI-GENERAL-BENJII-EXTERNAL"
STATUSES = (
    "NOT_VERIFIED",
    "ENROLLMENT_IN_PROGRESS",
    "FEDERATED",
    "PRODUCTION_ACCEPTED",
)
LEVEL_STATUSES = {"MET", "NOT_MET"}
ROUTE_CLASSES = {"INTERNAL_NOT_EXTERNAL", "VERIFIED_EXTERNAL_ROUTE"}
PROTOCOLS = {"KORE_AI_PLATFORM_API", "A2A", "MCP", "REST", "OTHER"}
EXTERNAL_FIELDS = (
    "operatorIdentity",
    "deploymentIdentity",
    "agentId",
    "apiEndpoint",
    "authentication",
    "oauthAudience",
    "oauthScopes",
    "protocol",
    "supportedTools",
    "knowledgeAccess",
    "memoryOperations",
    "agentToAgentCapabilities",
    "rateLimits",
    "usageLimits",
    "dataProcessingRestrictions",
    "residency",
    "permittedActions",
    "credentialKeyVaultSecretName",
)
# Fields that must be operator-supplied before a level can be met.
LEVEL_FIELDS = {
    4: ("operatorIdentity", "deploymentIdentity", "agentId", "apiEndpoint"),
    5: (
        "authentication",
        "oauthAudience",
        "oauthScopes",
        "protocol",
        "credentialKeyVaultSecretName",
    ),
    6: ("permittedActions",),
    7: ("knowledgeAccess", "memoryOperations"),
}
ACTIVATION_LEVEL = 6
MEMORY_LEVEL = 7
# KoreNet's own estate: a name here cannot identify an external system.
INTERNAL_SUFFIXES = (
    "korenet.cloud",
    "korecollective.co.za",
    "svc",
    "cluster.local",
    "internal",
    "local",
    "localhost",
)
FINANCIAL_ACTION_MARKERS = (
    "payment",
    "settle",
    "ledger",
    "vault",
    "transfer",
    "fund",
    "disburse",
    "bank_instruction",
    "bank-instruction",
)


def load(path: Path) -> dict:
    with open(path, encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: enrollment record must be a mapping")
    return data


def _fact(record: dict, name: str):
    ext = record.get("externalSystem")
    return ext.get(name) if isinstance(ext, dict) else None


def _supplied(record: dict, name: str) -> bool:
    fact = _fact(record, name)
    return isinstance(fact, dict) and fact.get("value") not in (None, "", [], {})


def is_internal_host(host: str) -> bool:
    host = (host or "").strip().lower().rstrip(".")
    if not host:
        return True
    try:
        ip = ipaddress.ip_address(host)
        return not ip.is_global
    except ValueError:
        pass
    if "." not in host:
        return True
    return any(host == s or host.endswith("." + s) for s in INTERNAL_SUFFIXES)


def endpoint_errors(value) -> list[str]:
    if not isinstance(value, str):
        return ["apiEndpoint.value must be a URL string"]
    # Reject malformed or ambiguous URLs before relying on parsed components.
    # urllib normalizes certain control characters and raises on malformed
    # bracketed hosts or ports. A bad enrollment must report a denial, not crash.
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        return ["apiEndpoint must not contain whitespace or control characters"]
    try:
        parsed = urlparse(value)
        host = parsed.hostname
        _ = parsed.port
    except ValueError:
        return ["apiEndpoint must be a well-formed HTTPS URL"]
    errors = []
    if parsed.scheme != "https":
        errors.append("apiEndpoint must use https")
    if is_internal_host(host or ""):
        errors.append(
            "apiEndpoint host is inside KoreNet's estate "
            "(*.korenet.cloud is a wildcard record; in-cluster names are internal) "
            "and cannot identify the external General Benjii"
        )
    if parsed.username is not None or parsed.password is not None or parsed.query:
        errors.append("apiEndpoint must not embed credentials or query parameters")
    if parsed.fragment:
        errors.append("apiEndpoint must not include a fragment")
    return errors


def financial_actions(values) -> list[str]:
    items = values if isinstance(values, list) else [values]
    return [
        str(v)
        for v in items
        if any(m in str(v).lower() for m in FINANCIAL_ACTION_MARKERS)
    ]


def _levels(record: dict) -> dict[int, dict]:
    raw = record.get("verificationLevels")
    if not isinstance(raw, dict):
        return {}
    levels = {}
    for key, row in raw.items():
        try:
            n = int(key)
        except (TypeError, ValueError):
            continue
        levels[n] = row if isinstance(row, dict) else {}
    return levels


def _malformed_levels(record: dict) -> list[str]:
    raw = record.get("verificationLevels")
    if not isinstance(raw, dict):
        return [
            "verificationLevels must be a mapping of level -> {status, evidenceRef}"
        ]
    errors = []
    for key, row in raw.items():
        try:
            int(key)
        except (TypeError, ValueError):
            errors.append(f"verificationLevels key {key!r} is not a level number")
            continue
        if not isinstance(row, dict):
            errors.append(f"verificationLevels.{key} must be a mapping")
    return errors


def achieved_level(record: dict) -> int:
    """Highest level N such that levels 1..N are all MET with evidence."""
    levels = _levels(record)
    achieved = 0
    for n in range(1, 9):
        row = levels.get(n) or {}
        if row.get("status") != "MET" or not row.get("evidenceRef"):
            break
        if any(not _supplied(record, f) for f in LEVEL_FIELDS.get(n, ())):
            break
        achieved = n
    return achieved


def validate(record: dict, registry: dict | None = None) -> list[str]:
    errors: list[str] = []
    err = errors.append
    if record.get("schema") != SCHEMA:
        err(f"schema must be {SCHEMA}")
    if record.get("mode") != "FAIL_CLOSED":
        err("mode must be FAIL_CLOSED")
    if record.get("registryNode") != REGISTRY_NODE:
        err(f"registryNode must be {REGISTRY_NODE}")
    status = record.get("status")
    if status not in STATUSES:
        err(f"status must be one of {', '.join(STATUSES)}")

    ext = record.get("externalSystem")
    if not isinstance(ext, dict):
        err("externalSystem must be a mapping")
        ext = {}
    for name in EXTERNAL_FIELDS:
        if name not in ext:
            err(f"externalSystem.{name} must be declared (null until supplied)")
    for name in ext:
        if name not in EXTERNAL_FIELDS:
            err(f"externalSystem.{name} is not a recognised field")
    for name, fact in ext.items():
        if fact is None:
            continue
        if not isinstance(fact, dict):
            err(
                f"externalSystem.{name} must be null or {{value, authority, evidenceRef}}"
            )
            continue
        if fact.get("authority") != "OPERATOR":
            err(
                f"externalSystem.{name} must be supplied by the external operator (authority OPERATOR)"
            )
        if not fact.get("evidenceRef"):
            err(f"externalSystem.{name} needs an evidenceRef")
    if _supplied(record, "apiEndpoint"):
        errors.extend(endpoint_errors(_fact(record, "apiEndpoint")["value"]))
    if _supplied(record, "protocol"):
        proto = _fact(record, "protocol")["value"]
        if not isinstance(proto, str) or proto not in PROTOCOLS:
            err(f"protocol must be one of {sorted(PROTOCOLS)}")
    if _supplied(record, "permittedActions"):
        bad = financial_actions(_fact(record, "permittedActions")["value"])
        if bad:
            err(
                f"permittedActions may not include financial execution (rule XX.12): {bad}"
            )
    if _supplied(record, "credentialKeyVaultSecretName"):
        name = str(_fact(record, "credentialKeyVaultSecretName")["value"])
        if len(name) > 127 or not all(c.isalnum() or c == "-" for c in name):
            err(
                "credentialKeyVaultSecretName must be a Key Vault secret name, never a value"
            )

    errors.extend(_malformed_levels(record))
    levels = _levels(record)
    if set(levels) != set(range(1, 9)):
        err("verificationLevels must declare levels 1..8")
    for n, row in sorted(levels.items()):
        if row.get("status") not in LEVEL_STATUSES:
            err(f"verificationLevels.{n}.status must be MET or NOT_MET")
        if row.get("status") == "MET":
            if not row.get("evidenceRef"):
                err(f"verificationLevels.{n} is MET without an evidenceRef")
            lower = [
                m for m in range(1, n) if (levels.get(m) or {}).get("status") != "MET"
            ]
            if lower:
                err(f"verificationLevels.{n} is MET but lower levels {lower} are not")
            missing = [f for f in LEVEL_FIELDS.get(n, ()) if not _supplied(record, f)]
            if missing:
                err(
                    f"verificationLevels.{n} is MET but operator facts are missing: {missing}"
                )

    level = achieved_level(record)
    if status in ("FEDERATED", "PRODUCTION_ACCEPTED") and level < ACTIVATION_LEVEL:
        err(
            f"status {status} requires level {ACTIVATION_LEVEL}; evidence supports level {level}"
        )
    if status == "PRODUCTION_ACCEPTED" and level < 8:
        err("status PRODUCTION_ACCEPTED requires level 8")
    if status == "NOT_VERIFIED" and level >= 4:
        err("status NOT_VERIFIED contradicts operator-identified evidence (level >= 4)")

    activation = record.get("activation") or {}
    if not isinstance(activation, dict):
        err("activation must be a mapping")
        activation = {}
    if not isinstance(activation.get("requested", False), bool):
        err("activation.requested must be a boolean")
    if activation.get("requested") is True and not activation.get("ownerApprovalRef"):
        err("activation.requested needs an ownerApprovalRef")

    routes = record.get("candidateRoutes") or []
    if not isinstance(routes, list) or not routes:
        err("candidateRoutes must record the existing routes examined (§5.2)")
        routes = []
    seen = set()
    for route in routes:
        if not isinstance(route, dict):
            err("each candidateRoutes entry must be a mapping")
            continue
        rid = route.get("id")
        if not rid or rid in seen:
            err(f"candidateRoutes id {rid!r} missing or duplicated")
        seen.add(rid)
        klass = route.get("classification")
        if klass not in ROUTE_CLASSES:
            err(f"route {rid}: classification must be one of {sorted(ROUTE_CLASSES)}")
        if not route.get("reason"):
            err(f"route {rid}: a reason is required")
        if klass == "VERIFIED_EXTERNAL_ROUTE":
            if level < ACTIVATION_LEVEL:
                err(
                    f"route {rid}: VERIFIED_EXTERNAL_ROUTE requires level {ACTIVATION_LEVEL}"
                )
            if not route.get("evidenceRef"):
                err(f"route {rid}: VERIFIED_EXTERNAL_ROUTE needs an evidenceRef")
    if level < ACTIVATION_LEVEL and not record.get("blockers"):
        err("an unverified enrollment must name its blockers (owner + requirement)")
    blockers = record.get("blockers") or []
    if not isinstance(blockers, list):
        err("blockers must be a list")
        blockers = []
    for b in blockers:
        if not isinstance(b, dict) or not b.get("owner") or not b.get("requirement"):
            err("each blocker needs an owner and a requirement")

    if registry is not None:
        errors.extend(registry_errors(record, registry, level))
    return errors


def registry_errors(record: dict, registry: dict, level: int) -> list[str]:
    nodes = {n.get("id"): n for n in registry.get("nodes") or []}
    node = nodes.get(REGISTRY_NODE)
    if node is None:
        return [f"registry has no {REGISTRY_NODE} node"]
    errors = []
    ext = node.get("externalIdentity") or {}
    if int(ext.get("level", 0)) != level:
        errors.append(
            f"registry {REGISTRY_NODE} externalIdentity.level={ext.get('level', 0)} "
            f"but enrollment evidence supports level {level}"
        )
    if ext.get("verified") is True and level < ACTIVATION_LEVEL:
        errors.append(
            f"registry marks {REGISTRY_NODE} verified below level {ACTIVATION_LEVEL}"
        )
    orchestrator = record.get("orchestrator")
    if orchestrator not in nodes:
        errors.append(f"orchestrator {orchestrator!r} is not a registry node")
    return errors


def activation_decision(record: dict, registry: dict | None = None) -> dict:
    errors = validate(record, registry)
    level = achieved_level(record)
    activation = record.get("activation")
    if not isinstance(activation, dict):
        activation = {}
    reasons = []
    if errors:
        reasons.append("enrollment record is invalid")
    if registry is None:
        reasons.append("no SuperNode registry to cross-check the enrollment against")
    if level < ACTIVATION_LEVEL:
        reasons.append(
            f"verification level {level} < {ACTIVATION_LEVEL}: no attributable "
            "round trip to the original external General Benjii"
        )
    if activation.get("requested") is not True:
        reasons.append("activation not requested")
    if not activation.get("ownerApprovalRef"):
        reasons.append("no owner approval reference")
    allowed = not reasons
    return {
        "allowed": allowed,
        "memoryAllowed": allowed and level >= MEMORY_LEVEL,
        "level": level,
        "reasons": reasons,
        "errors": errors,
    }


def _list(value) -> list:
    return value if isinstance(value, list) else []


def report(record: dict, registry: dict | None) -> dict:
    decision = activation_decision(record, registry)
    return {
        "correlationId": str(uuid.uuid4()),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "general_benjii_external_federation_enrollment_gate",
        "registryNode": record.get("registryNode"),
        "status": record.get("status"),
        "level": decision["level"],
        "activation": {k: decision[k] for k in ("allowed", "memoryAllowed", "reasons")},
        "errors": decision["errors"],
        "missingOperatorFacts": [
            f for f in EXTERNAL_FIELDS if not _supplied(record, f)
        ],
        "candidateRoutes": {
            r.get("id"): r.get("classification")
            for r in _list(record.get("candidateRoutes"))
            if isinstance(r, dict)
        },
        "blockers": _list(record.get("blockers")),
        "interpretation": (
            "allowed=true only means the operator-supplied evidence is complete; "
            "this gate performs no network call and proves no connectivity"
        ),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--enrollment", type=Path, default=DEFAULT_ENROLLMENT)
    parser.add_argument(
        "--registry",
        type=Path,
        default=None,
        help="cross-check against the SuperNode registry",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit 1 when the enrollment record is invalid",
    )
    parser.add_argument(
        "--require-active",
        action="store_true",
        help="exit 3 unless activation is allowed",
    )
    args = parser.parse_args(argv)
    record = load(args.enrollment)
    registry_path = args.registry
    if registry_path is None and record.get("registry"):
        registry_path = ROOT / record["registry"]
    registry = None
    registry_error = None
    if registry_path is None:
        registry_error = "no registry declared or given"
    elif not registry_path.exists():
        registry_error = f"registry {registry_path} not found"
    else:
        registry = load(registry_path)
    data = report(record, registry)
    if registry_error:
        data["errors"].append(registry_error)
    sys.stdout.write(json.dumps(data, indent=2, sort_keys=True) + "\n")
    if args.check and data["errors"]:
        return 1
    if args.require_active and not data["activation"]["allowed"]:
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
