#!/usr/bin/env python3
"""Static validator for the KoreNet Microsoft Fabric pipeline definitions.

Read-only. Makes no network call, no Azure call, no Fabric call and no Azure
Resource Manager call. It inspects the JSON under ``Infrastructure/fabric`` and
answers one question: *if this definition were deployed, would it land data with
the lineage and the source-provenance the contract claims?*

What it enforces
----------------
1. **Well-formedness** — every pipeline directory carries ``.platform``,
   ``pipeline-content.json`` and ``contract.json``; each parses; every activity
   has a name and a type; activity names are unique across nested branches; every
   ``dependsOn`` reference resolves to a real activity.
2. **Source is a parameter, not a literal** — the canonical payment store is
   supplied as a pipeline parameter whose default is the unresolved sentinel, and
   the extraction query references that parameter rather than naming a store. A
   hardcoded store would silently pre-empt the open owner decision (G-P0-009) and
   stamp a false provenance value onto every landed row.
3. **Fail-closed on an unresolved source** — a guard activity exists whose false
   branch is a ``Fail`` activity.
4. **Row-level lineage** — every column the contract declares as required lineage
   is produced by the copy source ``additionalColumns`` *and* carried into the
   sink through an explicit translator mapping. A lineage column that is produced
   but not mapped is silently dropped at write time, so both halves are checked.
5. **Event contract** — the success and failure activities exist, the failure
   activity is wired to a ``Failed`` dependency, and both bodies carry
   ``eventType``, ``correlationId``, ``causationId``, ``timestampUtc``,
   ``severity`` and ``source``.
6. **No inline secrets** — the definition carries connection *identifiers* and
   MSI authentication, never a credential.
7. **Identifier safety** — allow-listed store names and the default source column
   map are SQL identifiers, so the concatenated extraction query cannot be turned
   into an injection vector by configuration.
8. **Pause-aware** — the definition does not assume an always-on capacity, and
   agrees with the capacity pause policy recorded for the workspace. An F2
   capacity bills hourly and is pausable.
9. **Still owner-gated** — the recorded deployment state is ``NOT_DEPLOYED``.
   This validator passing is not an authorisation to deploy.

Exit code 0 when there are no errors, 1 otherwise. Warnings do not fail.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator

DEFAULT_FABRIC_DIR = Path("Infrastructure") / "fabric"

PLACEHOLDER_RE = re.compile(r"\$\{[A-Z0-9_]+\}")
SQL_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
QUALIFIED_STORE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*$")

# Patterns that must never appear in a committed pipeline definition.
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private-key-block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("storage-account-key", re.compile(r"AccountKey\s*=")),
    ("inline-password", re.compile(r"\"?password\"?\s*[:=]\s*\"[^\"]+\"", re.IGNORECASE)),
    ("inline-bearer", re.compile(r"Bearer\s+[A-Za-z0-9._\-]{16,}")),
    ("postgres-dsn", re.compile(r"postgres(?:ql)?://[^\"\s]*:[^\"@\s]+@")),
    ("shared-access-signature", re.compile(r"SharedAccessSignature\s*=")),
)

REQUIRED_WORKSPACE_KEYS = (
    "tenantId",
    "capacity",
    "workspace",
    "lakehouse",
    "oneLakeDomains",
    "tokenResources",
    "capacityPausePolicy",
    "deployment",
)

# The three audiences are genuinely different; a token for one 401s against the
# others. Keeping them asserted here stops the distinction from being lost.
REQUIRED_TOKEN_RESOURCES = {
    "capacityControlPlane": "https://management.azure.com/",
    "fabricItems": "https://api.fabric.microsoft.com",
    "oneLakeStorage": "https://storage.azure.com",
}


@dataclass
class Finding:
    severity: str
    scope: str
    code: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "scope": self.scope,
            "code": self.code,
            "message": self.message,
        }


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    pipelines: list[str] = field(default_factory=list)

    def error(self, scope: str, code: str, message: str) -> None:
        self.findings.append(Finding("ERROR", scope, code, message))

    def warn(self, scope: str, code: str, message: str) -> None:
        self.findings.append(Finding("WARNING", scope, code, message))

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "ERROR"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "WARNING"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "pipelines": sorted(self.pipelines),
            "errorCount": len(self.errors),
            "warningCount": len(self.warnings),
            "findings": [f.as_dict() for f in self.findings],
            "note": "Static validation only. Passing is not an authorisation to deploy; deployment and the capacity hours it consumes remain owner-gated.",
        }


def _load_json(path: Path, scope: str, report: Report) -> Any | None:
    if not path.is_file():
        report.error(scope, "FILE_MISSING", f"{path.as_posix()} does not exist")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        report.error(scope, "FILE_UNPARSEABLE", f"{path.as_posix()}: {exc}")
        return None


def _walk_activities(activities: Iterable[Any]) -> Iterator[dict[str, Any]]:
    """Yield every activity, descending into IfCondition/Switch/ForEach branches."""
    for activity in activities:
        if not isinstance(activity, dict):
            continue
        yield activity
        props = activity.get("typeProperties")
        if not isinstance(props, dict):
            continue
        for key in ("ifTrueActivities", "ifFalseActivities", "activities"):
            nested = props.get(key)
            if isinstance(nested, list):
                yield from _walk_activities(nested)
        cases = props.get("cases")
        if isinstance(cases, list):
            for case in cases:
                if isinstance(case, dict) and isinstance(case.get("activities"), list):
                    yield from _walk_activities(case["activities"])
        default = props.get("defaultActivities")
        if isinstance(default, list):
            yield from _walk_activities(default)


def _find_activity(activities: Iterable[Any], name: str) -> dict[str, Any] | None:
    for activity in _walk_activities(activities):
        if activity.get("name") == name:
            return activity
    return None


def _strings(node: Any) -> Iterator[str]:
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value)


def validate_workspace(workspace: Any, report: Report) -> None:
    scope = "workspace.json"
    if not isinstance(workspace, dict):
        report.error(scope, "NOT_AN_OBJECT", "workspace.json must be a JSON object")
        return

    for key in REQUIRED_WORKSPACE_KEYS:
        if key not in workspace:
            report.error(scope, "MISSING_KEY", f"missing required key '{key}'")

    capacity = workspace.get("capacity")
    if isinstance(capacity, dict):
        if capacity.get("pausable") is not True:
            report.error(
                scope,
                "CAPACITY_NOT_MARKED_PAUSABLE",
                "capacity.pausable must be true; an F2 capacity bills hourly and is pausable",
            )
        if capacity.get("billing") != "hourly":
            report.error(scope, "CAPACITY_BILLING", "capacity.billing must be 'hourly'")
    else:
        report.error(scope, "CAPACITY_MISSING", "capacity block is missing or not an object")

    policy = workspace.get("capacityPausePolicy")
    if isinstance(policy, dict):
        if policy.get("assumeAlwaysOn") is not False:
            report.error(
                scope,
                "ASSUMES_ALWAYS_ON",
                "capacityPausePolicy.assumeAlwaysOn must be false",
            )
        for key in ("resumeBeforeRun", "suspendAfterRun"):
            if policy.get(key) is not True:
                report.error(scope, "PAUSE_POLICY_INCOMPLETE", f"capacityPausePolicy.{key} must be true")
    else:
        report.error(scope, "PAUSE_POLICY_MISSING", "capacityPausePolicy is missing or not an object")

    tokens = workspace.get("tokenResources")
    if isinstance(tokens, dict):
        seen: dict[str, str] = {}
        for key, expected in REQUIRED_TOKEN_RESOURCES.items():
            entry = tokens.get(key)
            if not isinstance(entry, dict):
                report.error(scope, "TOKEN_RESOURCE_MISSING", f"tokenResources.{key} is missing")
                continue
            actual = entry.get("resource")
            if actual != expected:
                report.error(
                    scope,
                    "TOKEN_RESOURCE_WRONG",
                    f"tokenResources.{key}.resource is {actual!r}, expected {expected!r}",
                )
            if isinstance(actual, str):
                seen[key] = actual
        if len(set(seen.values())) != len(seen):
            report.error(
                scope,
                "TOKEN_RESOURCE_COLLISION",
                "the capacity, Fabric item and OneLake audiences must be three distinct resources",
            )
    else:
        report.error(scope, "TOKEN_RESOURCES_MISSING", "tokenResources is missing or not an object")

    deployment = workspace.get("deployment")
    if isinstance(deployment, dict):
        if deployment.get("state") != "NOT_DEPLOYED":
            report.error(
                scope,
                "DEPLOYMENT_STATE",
                "workspace deployment.state must record NOT_DEPLOYED until an owner authorises deployment",
            )
        if deployment.get("gate") != "OWNER":
            report.error(scope, "DEPLOYMENT_GATE", "workspace deployment.gate must be OWNER")
    else:
        report.error(scope, "DEPLOYMENT_MISSING", "deployment block is missing or not an object")

    domains = workspace.get("oneLakeDomains")
    if not isinstance(domains, list) or not domains:
        report.error(scope, "DOMAINS_MISSING", "oneLakeDomains must be a non-empty list")


def _collect_parameters(pipeline: dict[str, Any]) -> dict[str, Any]:
    props = pipeline.get("properties")
    if not isinstance(props, dict):
        return {}
    params = props.get("parameters")
    return params if isinstance(params, dict) else {}


def _copy_source(activity: dict[str, Any]) -> dict[str, Any] | None:
    props = activity.get("typeProperties")
    if not isinstance(props, dict):
        return None
    source = props.get("source")
    return source if isinstance(source, dict) else None


def _expression_text(node: Any) -> str:
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        value = node.get("value")
        if isinstance(value, str):
            return value
    return ""


def _validate_structure(scope: str, pipeline: Any, report: Report) -> list[Any]:
    if not isinstance(pipeline, dict) or not isinstance(pipeline.get("properties"), dict):
        report.error(scope, "PIPELINE_SHAPE", "pipeline-content.json must have a 'properties' object")
        return []
    activities = pipeline["properties"].get("activities")
    if not isinstance(activities, list) or not activities:
        report.error(scope, "NO_ACTIVITIES", "properties.activities must be a non-empty list")
        return []

    names: list[str] = []
    for activity in _walk_activities(activities):
        name = activity.get("name")
        atype = activity.get("type")
        if not isinstance(name, str) or not name:
            report.error(scope, "ACTIVITY_UNNAMED", "an activity has no name")
            continue
        if not isinstance(atype, str) or not atype:
            report.error(scope, "ACTIVITY_UNTYPED", f"activity '{name}' has no type")
        names.append(name)

    duplicates = sorted({n for n in names if names.count(n) > 1})
    for name in duplicates:
        report.error(scope, "ACTIVITY_NAME_DUPLICATE", f"activity name '{name}' is used more than once")

    known = set(names)
    for activity in _walk_activities(activities):
        for dep in activity.get("dependsOn", []) or []:
            if not isinstance(dep, dict):
                continue
            target = dep.get("activity")
            if isinstance(target, str) and target not in known:
                report.error(
                    scope,
                    "DEPENDENCY_UNRESOLVED",
                    f"activity '{activity.get('name')}' depends on unknown activity '{target}'",
                )
    return activities


def _validate_source_parameterisation(
    scope: str,
    pipeline: dict[str, Any],
    activities: list[Any],
    contract: dict[str, Any],
    report: Report,
) -> None:
    source_contract = contract.get("source")
    if not isinstance(source_contract, dict):
        report.error(scope, "CONTRACT_SOURCE_MISSING", "contract.json has no 'source' block")
        return

    if source_contract.get("parameterised") is not True:
        report.error(
            scope,
            "SOURCE_NOT_PARAMETERISED",
            "contract.source.parameterised must be true; the canonical store is an open owner decision",
        )

    params = _collect_parameters(pipeline)
    store_param = source_contract.get("parameter")
    allow_param = source_contract.get("allowListParameter")
    sentinel = source_contract.get("unresolvedSentinel")

    if not isinstance(store_param, str) or store_param not in params:
        report.error(
            scope,
            "SOURCE_PARAM_UNDECLARED",
            f"contract source parameter {store_param!r} is not declared in properties.parameters",
        )
        return

    declared_default = params[store_param].get("defaultValue") if isinstance(params[store_param], dict) else None
    if declared_default != sentinel:
        report.error(
            scope,
            "SOURCE_DEFAULT_NOT_SENTINEL",
            f"parameter '{store_param}' defaults to {declared_default!r}; it must default to the unresolved sentinel {sentinel!r}",
        )

    allow_values: list[str] = []
    if not isinstance(allow_param, str) or allow_param not in params:
        report.error(
            scope,
            "ALLOWLIST_PARAM_UNDECLARED",
            f"allow-list parameter {allow_param!r} is not declared in properties.parameters",
        )
    else:
        raw = params[allow_param].get("defaultValue") if isinstance(params[allow_param], dict) else None
        if not isinstance(raw, list) or not raw:
            report.error(scope, "ALLOWLIST_EMPTY", f"parameter '{allow_param}' must default to a non-empty list")
        else:
            allow_values = [v for v in raw if isinstance(v, str)]
            for value in allow_values:
                if not QUALIFIED_STORE_RE.match(value):
                    report.error(
                        scope,
                        "ALLOWLIST_NOT_IDENTIFIER",
                        f"allow-listed store {value!r} is not a schema-qualified SQL identifier",
                    )

    column_map_param = source_contract.get("columnMapParameter")
    if isinstance(column_map_param, str):
        if column_map_param not in params:
            report.error(
                scope,
                "COLUMN_MAP_UNDECLARED",
                f"column map parameter '{column_map_param}' is not declared in properties.parameters",
            )
        else:
            raw = params[column_map_param].get("defaultValue") if isinstance(params[column_map_param], dict) else None
            if not isinstance(raw, dict) or not raw:
                report.error(scope, "COLUMN_MAP_EMPTY", f"parameter '{column_map_param}' must default to a non-empty object")
            else:
                for key, value in sorted(raw.items()):
                    if not isinstance(value, str) or not SQL_IDENTIFIER_RE.match(value):
                        report.error(
                            scope,
                            "COLUMN_MAP_NOT_IDENTIFIER",
                            f"column map default '{key}' -> {value!r} is not a bare SQL identifier",
                        )

    # The extraction query must reference the parameter and must not name a store.
    copy_name = _copy_activity_name(contract)
    copy_activity = _find_activity(activities, copy_name) if copy_name else None
    if copy_activity is None:
        report.error(scope, "COPY_ACTIVITY_MISSING", f"copy activity {copy_name!r} not found")
        return

    source = _copy_source(copy_activity)
    if source is None:
        report.error(scope, "COPY_SOURCE_MISSING", f"activity '{copy_name}' has no typeProperties.source")
        return

    query = _expression_text(source.get("query"))
    if not query:
        report.error(scope, "COPY_QUERY_MISSING", f"activity '{copy_name}' has no source query")
        return

    if f"pipeline().parameters.{store_param}" not in query:
        report.error(
            scope,
            "SOURCE_NOT_REFERENCED",
            f"the extraction query does not reference pipeline().parameters.{store_param}; the source store appears to be hardcoded",
        )

    for value in allow_values:
        if value in query:
            report.error(
                scope,
                "SOURCE_HARDCODED",
                f"the extraction query names the store {value!r} literally; the store must come from the parameter",
            )

    guard_name = source_contract.get("failClosedActivity")
    guard = _find_activity(activities, guard_name) if isinstance(guard_name, str) else None
    if guard is None:
        report.error(
            scope,
            "FAIL_CLOSED_GUARD_MISSING",
            f"fail-closed guard activity {guard_name!r} not found",
        )
    else:
        props = guard.get("typeProperties") if isinstance(guard.get("typeProperties"), dict) else {}
        false_branch = props.get("ifFalseActivities") if isinstance(props, dict) else None
        has_fail = isinstance(false_branch, list) and any(
            isinstance(a, dict) and a.get("type") == "Fail" for a in _walk_activities(false_branch)
        )
        if not has_fail:
            report.error(
                scope,
                "FAIL_CLOSED_GUARD_OPEN",
                f"guard '{guard_name}' does not fail closed: its false branch contains no Fail activity",
            )
        expression = _expression_text(props.get("expression")) if isinstance(props, dict) else ""
        if isinstance(sentinel, str) and sentinel and sentinel not in expression:
            report.error(
                scope,
                "FAIL_CLOSED_GUARD_WEAK",
                f"guard '{guard_name}' does not test for the unresolved sentinel {sentinel!r}",
            )


def _copy_activity_name(contract: dict[str, Any]) -> str | None:
    lineage = contract.get("lineage")
    if isinstance(lineage, dict):
        explicit = lineage.get("copyActivity")
        if isinstance(explicit, str):
            return explicit
    return "CopyCanonicalSettlementToLakehouse"


def _validate_lineage(
    scope: str,
    activities: list[Any],
    contract: dict[str, Any],
    report: Report,
) -> None:
    lineage = contract.get("lineage")
    if not isinstance(lineage, dict):
        report.error(scope, "CONTRACT_LINEAGE_MISSING", "contract.json has no 'lineage' block")
        return

    required = lineage.get("requiredColumns")
    if not isinstance(required, list) or not required:
        report.error(scope, "LINEAGE_COLUMNS_MISSING", "contract.lineage.requiredColumns must be a non-empty list")
        return

    copy_name = _copy_activity_name(contract)
    copy_activity = _find_activity(activities, copy_name)
    if copy_activity is None:
        report.error(scope, "COPY_ACTIVITY_MISSING", f"copy activity {copy_name!r} not found")
        return

    source = _copy_source(copy_activity) or {}
    additional = source.get("additionalColumns")
    produced: dict[str, str] = {}
    if isinstance(additional, list):
        for column in additional:
            if not isinstance(column, dict):
                continue
            name = column.get("name")
            if isinstance(name, str):
                produced[name] = _expression_text(column.get("value"))
    else:
        report.error(
            scope,
            "LINEAGE_NOT_PRODUCED",
            f"activity '{copy_name}' source has no additionalColumns; lineage cannot be attached per row",
        )

    props = copy_activity.get("typeProperties") if isinstance(copy_activity.get("typeProperties"), dict) else {}
    translator = props.get("translator") if isinstance(props, dict) else None
    mapped_sources: set[str] = set()
    mapped_sinks: set[str] = set()
    if isinstance(translator, dict) and isinstance(translator.get("mappings"), list):
        for mapping in translator["mappings"]:
            if not isinstance(mapping, dict):
                continue
            src = mapping.get("source")
            snk = mapping.get("sink")
            if isinstance(src, dict) and isinstance(src.get("name"), str):
                mapped_sources.add(src["name"])
            if isinstance(snk, dict) and isinstance(snk.get("name"), str):
                mapped_sinks.add(snk["name"])
    else:
        report.error(
            scope,
            "TRANSLATOR_MISSING",
            f"activity '{copy_name}' has no TabularTranslator mappings; lineage columns could be dropped at write time",
        )

    for column in sorted(str(c) for c in required):
        if column not in produced:
            report.error(
                scope,
                "LINEAGE_COLUMN_NOT_PRODUCED",
                f"required lineage column '{column}' is not in the copy source additionalColumns",
            )
        elif not produced[column].strip():
            report.error(
                scope,
                "LINEAGE_COLUMN_EMPTY",
                f"required lineage column '{column}' has an empty value expression",
            )
        if mapped_sources and column not in mapped_sources:
            report.error(
                scope,
                "LINEAGE_COLUMN_NOT_MAPPED",
                f"required lineage column '{column}' is produced but not mapped into the sink",
            )
        if mapped_sinks and column not in mapped_sinks:
            report.error(
                scope,
                "LINEAGE_COLUMN_NOT_LANDED",
                f"required lineage column '{column}' has no sink mapping target",
            )

    manifest_activity = lineage.get("manifestActivity")
    if isinstance(manifest_activity, str) and _find_activity(activities, manifest_activity) is None:
        report.error(
            scope,
            "LINEAGE_MANIFEST_MISSING",
            f"lineage manifest activity '{manifest_activity}' not found",
        )


def _validate_observability(
    scope: str,
    activities: list[Any],
    contract: dict[str, Any],
    report: Report,
) -> None:
    obs = contract.get("observability")
    if not isinstance(obs, dict):
        report.error(scope, "CONTRACT_OBSERVABILITY_MISSING", "contract.json has no 'observability' block")
        return

    required_fields = obs.get("requiredEventFields")
    required_fields = [f for f in required_fields if isinstance(f, str)] if isinstance(required_fields, list) else []

    for key, must_be_failure_wired in (("successEvent", False), ("failureEvent", True)):
        entry = obs.get(key)
        if not isinstance(entry, dict):
            report.error(scope, "EVENT_UNDECLARED", f"observability.{key} is missing")
            continue
        name = entry.get("activity")
        activity = _find_activity(activities, name) if isinstance(name, str) else None
        if activity is None:
            report.error(scope, "EVENT_ACTIVITY_MISSING", f"observability.{key} activity {name!r} not found")
            continue

        body = "".join(_strings(activity.get("typeProperties", {})))
        for field_name in required_fields:
            if field_name not in body:
                report.error(
                    scope,
                    "EVENT_FIELD_MISSING",
                    f"activity '{name}' body does not carry required event field '{field_name}'",
                )
        topic = entry.get("topic")
        if isinstance(topic, str) and topic not in body:
            report.error(
                scope,
                "EVENT_TOPIC_MISMATCH",
                f"activity '{name}' does not reference the declared topic '{topic}'",
            )

        auth = (activity.get("typeProperties") or {}).get("authentication")
        if not isinstance(auth, dict) or auth.get("type") != "MSI":
            report.error(
                scope,
                "EVENT_AUTH_NOT_MSI",
                f"activity '{name}' must authenticate with MSI, not an inline credential",
            )

        if must_be_failure_wired:
            conditions = {
                cond
                for dep in activity.get("dependsOn", []) or []
                if isinstance(dep, dict)
                for cond in (dep.get("dependencyConditions") or [])
            }
            if "Failed" not in conditions:
                report.error(
                    scope,
                    "FAILURE_EVENT_NOT_WIRED",
                    f"activity '{name}' is not wired to any Failed dependency; failures would be silent",
                )


def _validate_placeholders(
    scope: str,
    raw_pipeline_text: str,
    contract: dict[str, Any],
    report: Report,
) -> None:
    used = set(PLACEHOLDER_RE.findall(raw_pipeline_text))
    bindings = contract.get("deployTimeBindings")
    declared: set[str] = set()
    if isinstance(bindings, list):
        for binding in bindings:
            if isinstance(binding, dict) and isinstance(binding.get("placeholder"), str):
                declared.add(binding["placeholder"])
                if binding.get("secret") is True:
                    report.error(
                        scope,
                        "SECRET_PLACEHOLDER_DECLARED",
                        f"deploy-time binding {binding['placeholder']} is marked secret; secrets must come from Key Vault via a connection, never a definition placeholder",
                    )
    else:
        report.error(scope, "BINDINGS_MISSING", "contract.json has no 'deployTimeBindings' list")

    for placeholder in sorted(used - declared):
        report.error(
            scope,
            "PLACEHOLDER_UNDECLARED",
            f"pipeline-content.json uses {placeholder} but contract.json does not declare it",
        )
    for placeholder in sorted(declared - used):
        report.error(
            scope,
            "PLACEHOLDER_UNUSED",
            f"contract.json declares {placeholder} but pipeline-content.json never uses it",
        )


def _validate_secrets(scope: str, raw_pipeline_text: str, report: Report) -> None:
    for code, pattern in SECRET_PATTERNS:
        if pattern.search(raw_pipeline_text):
            report.error(
                scope,
                "INLINE_SECRET",
                f"pipeline definition matches the {code} pattern; credentials must live in Key Vault behind a connection object",
            )


def _validate_capacity(scope: str, contract: dict[str, Any], workspace: Any, report: Report) -> None:
    capacity = contract.get("capacity")
    if not isinstance(capacity, dict):
        report.error(scope, "CONTRACT_CAPACITY_MISSING", "contract.json has no 'capacity' block")
        return
    if capacity.get("assumeAlwaysOn") is not False:
        report.error(
            scope,
            "PIPELINE_ASSUMES_ALWAYS_ON",
            "contract.capacity.assumeAlwaysOn must be false; the F2 capacity bills hourly and is pausable",
        )
    if capacity.get("requiresResumeBeforeRun") is not True:
        report.error(
            scope,
            "RESUME_NOT_DECLARED",
            "contract.capacity.requiresResumeBeforeRun must be true; a trigger against a suspended capacity fails",
        )
    if isinstance(workspace, dict):
        policy = workspace.get("capacityPausePolicy")
        if isinstance(policy, dict) and policy.get("assumeAlwaysOn") is not capacity.get("assumeAlwaysOn"):
            report.error(
                scope,
                "PAUSE_POLICY_DISAGREEMENT",
                "contract.capacity.assumeAlwaysOn disagrees with workspace.capacityPausePolicy.assumeAlwaysOn",
            )


def _validate_deployment_gate(scope: str, contract: dict[str, Any], report: Report) -> None:
    deployment = contract.get("deployment")
    if not isinstance(deployment, dict):
        report.error(scope, "CONTRACT_DEPLOYMENT_MISSING", "contract.json has no 'deployment' block")
        return
    if deployment.get("state") != "NOT_DEPLOYED":
        report.error(
            scope,
            "DEPLOYMENT_STATE",
            "contract.deployment.state must record NOT_DEPLOYED; this repository does not deploy Fabric items",
        )
    if deployment.get("gate") != "OWNER":
        report.error(scope, "DEPLOYMENT_GATE", "contract.deployment.gate must be OWNER")


def validate_pipeline(pipeline_dir: Path, workspace: Any, report: Report) -> None:
    scope = pipeline_dir.name
    report.pipelines.append(scope)

    platform = _load_json(pipeline_dir / ".platform", scope, report)
    contract = _load_json(pipeline_dir / "contract.json", scope, report)
    content_path = pipeline_dir / "pipeline-content.json"
    pipeline = _load_json(content_path, scope, report)

    if not isinstance(contract, dict):
        return

    if isinstance(platform, dict):
        metadata = platform.get("metadata")
        if not isinstance(metadata, dict):
            report.error(scope, "PLATFORM_METADATA_MISSING", ".platform has no metadata object")
        else:
            if metadata.get("type") != "DataPipeline":
                report.error(scope, "PLATFORM_TYPE", ".platform metadata.type must be 'DataPipeline'")
            if metadata.get("displayName") != scope:
                report.error(
                    scope,
                    "PLATFORM_NAME_MISMATCH",
                    f".platform displayName {metadata.get('displayName')!r} does not match the directory name",
                )

    if contract.get("name") != scope:
        report.error(
            scope,
            "CONTRACT_NAME_MISMATCH",
            f"contract.json name {contract.get('name')!r} does not match the directory name",
        )

    _validate_deployment_gate(scope, contract, report)
    _validate_capacity(scope, contract, workspace, report)

    if pipeline is None:
        return

    activities = _validate_structure(scope, pipeline, report)
    if not activities:
        return

    _validate_source_parameterisation(scope, pipeline, activities, contract, report)
    _validate_lineage(scope, activities, contract, report)
    _validate_observability(scope, activities, contract, report)

    raw = content_path.read_text(encoding="utf-8")
    _validate_placeholders(scope, raw, contract, report)
    _validate_secrets(scope, raw, report)


def validate(fabric_dir: Path) -> Report:
    """Validate every Fabric pipeline definition under ``fabric_dir``."""
    report = Report()
    if not fabric_dir.is_dir():
        report.error("root", "FABRIC_DIR_MISSING", f"{fabric_dir.as_posix()} does not exist")
        return report

    workspace = _load_json(fabric_dir / "workspace.json", "workspace.json", report)
    validate_workspace(workspace, report)

    pipelines_dir = fabric_dir / "pipelines"
    if not pipelines_dir.is_dir():
        report.error("root", "PIPELINES_DIR_MISSING", f"{pipelines_dir.as_posix()} does not exist")
        return report

    found = sorted(p for p in pipelines_dir.iterdir() if p.is_dir())
    if not found:
        report.error(
            "root",
            "NO_PIPELINES",
            "no pipeline definitions found; G-P1-009 requires at least one landing pipeline",
        )
    for pipeline_dir in found:
        validate_pipeline(pipeline_dir, workspace, report)

    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--fabric-dir",
        type=Path,
        default=None,
        help="Directory holding workspace.json and pipelines/ (default: <repo root>/Infrastructure/fabric)",
    )
    parser.add_argument("--json", action="store_true", help="Emit the full report as JSON")
    args = parser.parse_args(argv)

    fabric_dir = args.fabric_dir or (Path(__file__).resolve().parents[2] / DEFAULT_FABRIC_DIR)
    report = validate(fabric_dir)

    if args.json:
        print(json.dumps(report.as_dict(), indent=2, sort_keys=True))
    else:
        for finding in report.findings:
            print(f"{finding.severity}: [{finding.scope}] {finding.code} — {finding.message}")
        verdict = "PASS" if report.ok else "FAIL"
        print(
            f"{verdict}: {len(report.pipelines)} pipeline definition(s), "
            f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)"
        )
        print("Static validation only. Deployment and the capacity hours it consumes remain owner-gated.")

    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
