#!/usr/bin/env python3
"""Enforce human-only scale-down and the money-runbook live-execution contract.

GITOPS-CI control (Benjii Prime directive):

1.  Human-only scale-down.  Changed Kubernetes/Helm manifests are scanned for
    replica knobs.  The verifier FAILS when:

    * a ``replicas`` / ``replicaCount`` / ``desiredReplicas`` value is
      *reduced* below the replica floor (default 2) without a matching human
      instruction artifact in ``config/scale-control/instructions/*.json``;
    * a ``minReplicas`` / ``minReplicaCount`` value (HPA ``spec.minReplicas``,
      KEDA ``ScaledObject``, Helm values) sits below the floor — no
      instruction may authorise a sub-floor autoscaler floor;
    * scale-to-zero is introduced (``replicas: 0`` or ``minReplicas: 0`` where
      none existed before, or in a new manifest) — never permitted via PR.

    Two instruction artifact formats are recognised (the directory may not
    exist yet — the loader is defensive and treats that as "zero instructions
    in force"):

    * ``sdi-*`` reconciler schema
      (``config/scale-control/scale-down-instructions.schema.json``):
      ``instructionId``, ``issuedBy{humanIdentity,authority}``,
      ``authenticatedBy``, ``scope{kind,namespace,selector}``,
      ``requestedReplicas``, ``issuedAt``, ``reason``, ``expiresAt|null``,
      ``status`` — only ``issued``/``active`` status authorises; terminal
      states are audit records, not authority.
    * ``SCALE-*`` script-gate schema (``instructions/schema.json``, enforced
      for scripts by ``Scripts/scale_instruction_gate.py``): ``schemaVersion:
      1``, ``issuedBy{upn|objectId|name}``, ``issuedAtUtc``,
      ``expiresAtUtc``, ``action``, ``targets[{kind,namespace,name}]``,
      ``approval{method,reference}``.

    Scope matching: an ``sdi`` instruction binds a workload when its
    ``scope.selector`` equals the workload/chart name or ``*`` (and, for
    typed manifests, the namespace matches).  A ``SCALE`` instruction binds
    when one of its ``targets`` covers the ``kind``/``namespace``/``name``.
    ``requestedReplicas`` (sdi) must be <= the post-change count.
    Expired, terminal-status, non-human-issued, or ``*-EXAMPLE-*`` template
    artifacts never authorise.  Scale-to-zero stays banned in manifests even
    for ``decommission`` instructions — a decommission removes the workload,
    it does not leave a ``replicas: 0`` manifest behind.

2.  Money-runbook contract (no shadow default).  Every
    ``config/runbooks/*.yaml`` whose contract declares ``movesMoney: true``
    must hold ``observeOnly: false`` and ``dryRunByDefault: false``
    (executable live posture, per owner directive) while keeping
    ``pnrPreflightRequired``, ``approvalEnvelopeRequired`` and
    ``executionIntentRequired`` at ``true``.  Legacy ``dryRunDefault: true``
    and shadow defaults (``shadowModeOnly``, ``mode``/``defaultMode`` of
    ``shadow``/``dry-run``) on a money runbook are violations.

Fail closed: any violation, unparseable manifest, malformed instruction
artifact, or missing required field is reported and the script exits 1.

Usage:
    python Scripts/verify_scale_targets.py --base-ref origin/main
    python Scripts/verify_scale_targets.py --files deploy/k8s/api/dep.yaml
    python Scripts/verify_scale_targets.py --all          # absolute checks only
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml

REPO = Path(__file__).resolve().parents[1]

DEFAULT_RUNBOOKS_DIR = "config/runbooks"
DEFAULT_INSTRUCTIONS_DIR = "config/scale-control/instructions"
DEFAULT_FLOORS_FILE = "config/scale-control/floors.yaml"
DEFAULT_REPLICA_FLOOR = int(os.environ.get("KORENET_REPLICA_FLOOR", "2"))

MANIFEST_EXTENSIONS = {".yaml", ".yml", ".json"}
SCALABLE_KINDS = {"Deployment", "StatefulSet", "ReplicaSet"}
REPLICA_KEYS = {"replicas", "replicaCount", "desiredReplicas"}
MIN_REPLICA_KEYS = {"minReplicas", "minReplicaCount"}

# Roots scanned in --all mode (and used as a hint for manifest scope).
MANIFEST_ROOTS = (
    "deploy",
    "Infrastructure",
    "k8s",
    "helm",
    "gitops",
    "flux",
    "argocd",
    "argo",
    "pipelines",
    ".devops",
    "config",
)

# Directories that never count as live manifest surface.
_EXCLUDED_DIR_NAMES = {
    "archive",
    "retired",
    "_acr-ctx",
    ".wt-pr2",
    ".tmp",
    ".git",
    "node_modules",
    "__pycache__",
    "bin",
    "obj",
    "dist",
    "out",
    "artifacts",
    "generated",
    "estate",
    "production_zips",
    "staging_zips",
}

SDI_REQUIRED_KEYS = {
    "instructionId",
    "issuedBy",
    "authenticatedBy",
    "scope",
    "requestedReplicas",
    "issuedAt",
    "reason",
    "status",
}
SDI_OPTIONAL_KEYS = {"expiresAt", "restorationCondition"}
SDI_LIVE_STATUSES = {"issued", "active"}
SDI_TERMINAL_STATUSES = {"expired", "restored", "revoked"}
SDI_SCOPE_KINDS = {"desk", "node", "workload"}
SDI_ID_RE = re.compile(r"^sdi-[A-Za-z0-9][A-Za-z0-9._-]*$")

SCALE_REQUIRED_KEYS = {
    "schemaVersion",
    "instructionId",
    "issuedBy",
    "issuedAtUtc",
    "expiresAtUtc",
    "action",
    "targets",
    "approval",
}
SCALE_ACTIONS = {"suspend", "scale-down", "decommission", "reclaim"}
SCALE_ID_RE = re.compile(r"^SCALE-[A-Z0-9][A-Z0-9-]{2,63}$")

NONHUMAN_IDENTITY = re.compile(
    r"^(agent|service|system|svc[-_:]|automation|ci\b|ci[-_:]|bot\b|bot[-_:]"
    r"|github-actions|pipeline|workflow|scheduled|hpa\b|controller)",
    re.IGNORECASE,
)

SHADOW_DEFAULT_MODES = {
    "shadow",
    "dry-run",
    "dryrun",
    "dry_run",
    "observe",
    "observe-only",
}

LITERAL_KNOB_RE = re.compile(
    r"^\s*(replicas|replicaCount|desiredReplicas|minReplicas|minReplicaCount)"
    r"\s*:\s*(\d+)\s*(?:#.*)?$",
    re.MULTILINE,
)


@dataclass
class Finding:
    control: str
    detail: str


@dataclass
class Knob:
    """A single replica knob found in a manifest file."""

    file: str  # repo-relative path (posix)
    scope_key: str  # identity used to match old<->new revisions
    kind: str  # 'replica' | 'min'
    key: str  # e.g. 'spec.replicas' or 'hpa.minReplicas'
    value: int
    candidates: set[str] = field(default_factory=set)  # scope match candidates
    name: str | None = None  # workload/HPA name for typed docs
    namespace: str | None = None  # namespace for typed docs, None for values
    chart: str | None = None  # chart/parent dir name for values docs


@dataclass
class Instruction:
    """A validated, in-force human scale-control instruction."""

    path: str
    fmt: str  # 'sdi' | 'scale'
    instruction_id: str
    # sdi schema
    scope: dict[str, str] | None = None
    requested_replicas: int | None = None
    # scale schema
    targets: list[dict[str, str]] | None = None
    action: str | None = None
    human_identity: str = ""
    authority: str = ""

    def covers(self, knob: Knob) -> bool:
        if self.fmt == "sdi":
            scope = self.scope or {}
            selector = scope.get("selector", "")
            namespace = scope.get("namespace", "")
            if scope.get("kind") == "workload":
                # A namespaced instruction only binds knobs in its own
                # namespace — a bare-name candidate match can never waive it.
                ns_ok = (
                    not namespace
                    or namespace == knob.namespace
                    or knob.namespace is None
                )
                for candidate in knob.candidates:
                    if candidate == selector and ns_ok:
                        return True
                    if (
                        selector == "*"
                        and namespace
                        and candidate.startswith(f"{namespace}/")
                    ):
                        return True
                # namespace-wide wildcard also covers values-chart knobs whose
                # scope cannot be namespaced
                if selector == "*" and knob.namespace is None:
                    return True
                return knob.name is not None and selector == knob.name and ns_ok
            # desk/node scopes bind infra members, not workload knobs; only a
            # '*' selector can reach them
            return selector == "*"
        for target in self.targets or []:
            t_kind = target["kind"].lower()
            t_ns = target["namespace"]
            t_name = target["name"]
            if t_name != "*" and t_name not in knob.candidates:
                continue
            if t_name == "*" and t_ns and knob.namespace and t_ns != knob.namespace:
                continue
            for candidate in knob.candidates:
                if candidate == f"{t_kind}/{t_ns}/{t_name}":
                    return True
                if t_name == "*" and candidate == f"{t_kind}/{t_ns}":
                    return True
                if candidate == f"{t_ns}/{t_name}":
                    return True
            if t_name != "*" and t_name in {knob.name, knob.chart} - {None}:
                if not t_ns or not knob.namespace or t_ns == knob.namespace:
                    return True
        return False

    def authorizes(self, knob: Knob) -> bool:
        if not self.covers(knob):
            return False
        if self.fmt == "sdi":
            return (
                self.requested_replicas is not None
                and self.requested_replicas <= knob.value
            )
        return True  # SCALE instructions carry no depth limit


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


def _posix(path: Path) -> str:
    return path.as_posix()


def _rel(path: Path) -> str:
    try:
        return _posix(path.resolve().relative_to(REPO))
    except ValueError:
        return _posix(path)


def _excluded(rel_path: str) -> bool:
    parts = [p for p in rel_path.replace("\\", "/").split("/") if p]
    lowered = [p.lower() for p in parts]
    for part in lowered:
        if part in _EXCLUDED_DIR_NAMES or part.endswith("_zips"):
            return True
        if part.startswith("kapi-ctx"):
            return True
    if lowered and lowered[0] == ".github":
        return True
    if lowered and lowered[0] == "scripts":
        return True
    joined = "/".join(lowered)
    # runbook contracts and scale-control artifacts are verified by their own
    # dedicated checks — they are not deployment manifests.
    if joined.startswith("config/runbooks/") or joined.startswith(
        "config/scale-control/"
    ):
        return True
    if parts and parts[-1].startswith("rendered"):
        return True  # generated hydration output; sources are checked directly
    return False


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_ts(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _iter_docs(text: str, suffix: str) -> tuple[list[dict[str, Any]], str | None]:
    """Parse a manifest file into documents.

    Returns (docs, error). Helm templates containing ``{{`` markers are not
    YAML-parseable; callers fall back to a literal line scan for those.
    """
    try:
        if suffix == ".json":
            loaded = json.loads(text)
            docs = [loaded]
        else:
            docs = list(yaml.safe_load_all(text))
    except Exception as exc:  # noqa: BLE001 - report, never crash
        return [], str(exc)
    return [d for d in docs if isinstance(d, dict)], None


def _walk_values(node: object, prefix: str) -> Iterable[tuple[str, str, int]]:
    """Yield (dotted_path, key_name, int_value) for replica knobs in a values
    document (any nested mapping/list structure)."""
    if isinstance(node, dict):
        for key, value in node.items():
            if not isinstance(key, str):
                continue
            dotted = f"{prefix}.{key}" if prefix else key
            if key in (REPLICA_KEYS | MIN_REPLICA_KEYS) and _is_int(value):
                yield dotted, key, int(value)
            else:
                yield from _walk_values(value, dotted)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from _walk_values(item, f"{prefix}[{index}]")


def _chart_or_parent(rel_path: str) -> str | None:
    parts = rel_path.split("/")
    if "charts" in parts:
        idx = parts.index("charts")
        if idx + 1 < len(parts):
            return parts[idx + 1]
    if len(parts) >= 2:
        return parts[-2]
    return None


def _extract_knobs(rel_path: str, text: str) -> tuple[list[Knob], list[str]]:
    """Extract replica knobs from one manifest file.

    Returns (knobs, notes). Notes are informational (e.g. helm-template
    fallback); violations are computed by the caller.
    """
    knobs: list[Knob] = []
    notes: list[str] = []
    suffix = Path(rel_path).suffix.lower()

    docs, error = _iter_docs(text, suffix)
    if error is not None:
        if "{{" in text or "{%" in text:
            # Helm template: literal line scan only — templated values are
            # verified via their values files.
            chart = _chart_or_parent(rel_path)
            for match in LITERAL_KNOB_RE.finditer(text):
                key_name, raw = match.group(1), match.group(2)
                kind = "min" if key_name in MIN_REPLICA_KEYS else "replica"
                knobs.append(
                    Knob(
                        file=rel_path,
                        scope_key=f"{rel_path}::{key_name}",
                        kind=kind,
                        key=key_name,
                        value=int(raw),
                        candidates={rel_path, f"{rel_path}::{key_name}"},
                        chart=chart,
                    )
                )
            if not knobs:
                notes.append(f"{rel_path}: helm template, no literal replica knobs")
            return knobs, notes
        notes.append(f"UNPARSEABLE {rel_path}: {error}")
        return knobs, notes

    saw_typed = False
    expanded: list[dict[str, Any]] = []
    for doc in docs:
        if doc.get("kind") == "List" and isinstance(doc.get("items"), list):
            expanded.extend(i for i in doc["items"] if isinstance(i, dict))
        else:
            expanded.append(doc)
    for doc in expanded:
        kind = doc.get("kind")
        metadata = doc.get("metadata") if isinstance(doc.get("metadata"), dict) else {}
        name = str(metadata.get("name", ""))
        namespace = str(metadata.get("namespace", "") or "cluster")
        spec = doc.get("spec") if isinstance(doc.get("spec"), dict) else {}

        if (
            isinstance(kind, str)
            and kind in SCALABLE_KINDS
            and _is_int(spec.get("replicas"))
        ):
            saw_typed = True
            value = int(spec["replicas"])
            knobs.append(
                Knob(
                    file=rel_path,
                    scope_key=f"{kind}/{namespace}/{name}/spec.replicas",
                    kind="replica",
                    key="spec.replicas",
                    value=value,
                    candidates={
                        name,
                        f"{namespace}/{name}",
                        f"{kind.lower()}/{name}",
                        f"{kind.lower()}/{namespace}/{name}",
                        rel_path,
                    },
                    name=name,
                    namespace=namespace,
                )
            )
        elif (
            isinstance(kind, str)
            and kind == "HorizontalPodAutoscaler"
            and _is_int(spec.get("minReplicas"))
        ):
            saw_typed = True
            value = int(spec["minReplicas"])
            target = (
                spec.get("scaleTargetRef")
                if isinstance(spec.get("scaleTargetRef"), dict)
                else {}
            )
            target_name = str(target.get("name", ""))
            candidates = {
                name,
                f"{namespace}/{name}",
                f"hpa/{name}",
                f"hpa/{namespace}/{name}",
                rel_path,
            }
            if target_name:
                candidates.update(
                    {
                        target_name,
                        f"{namespace}/{target_name}",
                        f"deployment/{namespace}/{target_name}",
                    }
                )
            knobs.append(
                Knob(
                    file=rel_path,
                    scope_key=f"HPA/{namespace}/{name}/spec.minReplicas",
                    kind="min",
                    key="spec.minReplicas",
                    value=value,
                    candidates=candidates,
                    name=name,
                    namespace=namespace,
                )
            )
        elif (
            isinstance(kind, str)
            and kind == "ScaledObject"
            and _is_int(spec.get("minReplicaCount"))
        ):
            saw_typed = True
            value = int(spec["minReplicaCount"])
            knobs.append(
                Knob(
                    file=rel_path,
                    scope_key=f"ScaledObject/{namespace}/{name}/spec.minReplicaCount",
                    kind="min",
                    key="spec.minReplicaCount",
                    value=value,
                    candidates={
                        name,
                        f"{namespace}/{name}",
                        f"scaledobject/{namespace}/{name}",
                        rel_path,
                    },
                    name=name,
                    namespace=namespace,
                )
            )
        elif not isinstance(kind, str):
            # Values-style document (helm values, config maps of numbers, ARM
            # JSON): walk for replica-shaped keys.
            for dotted, key_name, value in _walk_values(doc, ""):
                knob_kind = "min" if key_name in MIN_REPLICA_KEYS else "replica"
                chart = _chart_or_parent(rel_path)
                candidates = {rel_path, f"{rel_path}::{dotted}"}
                if chart:
                    candidates.add(chart)
                knobs.append(
                    Knob(
                        file=rel_path,
                        scope_key=f"{rel_path}::{dotted}",
                        kind=knob_kind,
                        key=dotted,
                        value=value,
                        candidates=candidates,
                        chart=chart,
                    )
                )

    if not docs and not saw_typed and text.strip():
        if "{{" in text or "{%" in text:
            chart = _chart_or_parent(rel_path)
            for match in LITERAL_KNOB_RE.finditer(text):
                key_name, raw = match.group(1), match.group(2)
                knobs.append(
                    Knob(
                        file=rel_path,
                        scope_key=f"{rel_path}::{key_name}",
                        kind="min" if key_name in MIN_REPLICA_KEYS else "replica",
                        key=key_name,
                        value=int(raw),
                        candidates={rel_path},
                        chart=chart,
                    )
                )
    return knobs, notes


# --------------------------------------------------------------------------- #
# instructions
# --------------------------------------------------------------------------- #


def _is_schema_doc(payload: dict) -> bool:
    """True for JSON-schema definition files, not instruction artifacts."""
    return "$schema" in payload or ("$id" in payload and "properties" in payload)


def _human_identity_ok(value: object, field_name: str, defects: list[str]) -> str:
    if not isinstance(value, str) or not value.strip():
        defects.append(f"{field_name} must be a non-empty string")
        return ""
    text = value.strip()
    if NONHUMAN_IDENTITY.match(text):
        defects.append(f"{field_name} '{text}' is not a human identity")
        return ""
    return text


def _validate_sdi(
    rel: str, payload: dict
) -> tuple[Instruction | None, list[str], bool]:
    """Validate an sdi-* (reconciler-schema) instruction.

    Returns (instruction|None, defects, inactive). inactive=True for valid
    artifacts that carry no live authority (terminal status, lapsed, or
    EXAMPLE templates) — not findings, just not authorising.
    """
    defects: list[str] = []
    extra = set(payload) - SDI_REQUIRED_KEYS - SDI_OPTIONAL_KEYS
    if extra:
        defects.append(f"unsupported key(s): {sorted(extra)}")

    instruction_id = payload.get("instructionId")
    if not isinstance(instruction_id, str) or not SDI_ID_RE.fullmatch(
        instruction_id.strip()
    ):
        defects.append("instructionId must match ^sdi-[A-Za-z0-9][A-Za-z0-9._-]*$")
        instruction_id = ""
    else:
        instruction_id = instruction_id.strip()
        if Path(rel).stem != instruction_id:
            defects.append(
                f"filename stem must equal instructionId ({instruction_id!r})"
            )

    issued_by = payload.get("issuedBy")
    human = ""
    authority = ""
    if not isinstance(issued_by, dict):
        defects.append("issuedBy must be an object")
    else:
        extra_ib = set(issued_by) - {"humanIdentity", "authority"}
        if extra_ib:
            defects.append(f"issuedBy has unsupported key(s): {sorted(extra_ib)}")
        human = _human_identity_ok(
            issued_by.get("humanIdentity"), "issuedBy.humanIdentity", defects
        )
        authority = _human_identity_ok(
            issued_by.get("authority"), "issuedBy.authority", defects
        )

    authenticated_by = payload.get("authenticatedBy")
    if not isinstance(authenticated_by, str) or not authenticated_by.strip():
        defects.append("authenticatedBy must be a non-empty string")

    scope = payload.get("scope")
    scope_map: dict[str, str] | None = None
    if not isinstance(scope, dict):
        defects.append("scope must be an object {kind, selector, namespace?}")
    else:
        extra_scope = set(scope) - {"kind", "namespace", "selector"}
        if extra_scope:
            defects.append(f"scope has unsupported key(s): {sorted(extra_scope)}")
        s_kind = scope.get("kind")
        selector = scope.get("selector")
        namespace = scope.get("namespace")
        if s_kind not in SDI_SCOPE_KINDS:
            defects.append(f"scope.kind must be one of {sorted(SDI_SCOPE_KINDS)}")
        if not isinstance(selector, str) or not selector.strip():
            defects.append("scope.selector must be a non-empty string")
            selector = ""
        else:
            selector = selector.strip()
        if s_kind == "workload" and (
            not isinstance(namespace, str) or not namespace.strip()
        ):
            defects.append("scope.namespace is required for kind=workload")
            namespace = ""
        scope_map = {
            "kind": str(s_kind or ""),
            "selector": selector or "",
            "namespace": str(namespace or "").strip(),
        }

    requested = payload.get("requestedReplicas")
    if not _is_int(requested) or requested < 0:
        defects.append("requestedReplicas must be an integer >= 0")
        requested = None

    now = datetime.now(timezone.utc)
    issued_at = _parse_ts(payload.get("issuedAt"))
    if issued_at is None:
        defects.append("issuedAt must be an ISO-8601 timestamp")
    elif issued_at > now:
        defects.append("issuedAt is in the future")

    expires_raw = payload.get("expiresAt")
    expires_at = None
    if expires_raw is not None:
        expires_at = _parse_ts(expires_raw)
        if expires_at is None:
            defects.append("expiresAt must be null or an ISO-8601 timestamp")

    reason = payload.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        defects.append("reason must be a non-empty string")

    status = payload.get("status")
    if status not in SDI_LIVE_STATUSES | SDI_TERMINAL_STATUSES:
        defects.append(
            f"status must be one of {sorted(SDI_LIVE_STATUSES | SDI_TERMINAL_STATUSES)}"
        )

    if defects:
        return None, defects, False

    inactive = (
        status in SDI_TERMINAL_STATUSES
        or (expires_at is not None and expires_at <= now)
        or "EXAMPLE" in instruction_id.upper()
    )
    inst = Instruction(
        path=rel,
        fmt="sdi",
        instruction_id=instruction_id,
        scope=scope_map,
        requested_replicas=int(requested),
        human_identity=human,
        authority=authority,
    )
    return inst, [], inactive


def _validate_scale(
    rel: str, payload: dict
) -> tuple[Instruction | None, list[str], bool]:
    """Validate a SCALE-* (script-gate schema) instruction."""
    defects: list[str] = []
    extra = set(payload) - SCALE_REQUIRED_KEYS
    if extra:
        defects.append(f"unsupported key(s): {sorted(extra)}")

    instruction_id = payload.get("instructionId")
    if not isinstance(instruction_id, str) or not SCALE_ID_RE.fullmatch(
        instruction_id.strip()
    ):
        defects.append("instructionId must match ^SCALE-[A-Z0-9][A-Z0-9-]{2,63}$")
        instruction_id = ""
    else:
        instruction_id = instruction_id.strip()
        if Path(rel).stem != instruction_id:
            defects.append(
                f"filename stem must equal instructionId ({instruction_id!r})"
            )

    if payload.get("schemaVersion") != 1:
        defects.append("schemaVersion must be 1")

    issued_by = payload.get("issuedBy")
    human = ""
    if not isinstance(issued_by, dict) or not any(
        isinstance(issued_by.get(k), str) and issued_by[k].strip()
        for k in ("upn", "objectId", "name")
    ):
        defects.append("issuedBy must identify a human issuer (upn/objectId/name)")
    else:
        human = str(
            issued_by.get("upn") or issued_by.get("name") or issued_by.get("objectId")
        ).strip()
        if NONHUMAN_IDENTITY.match(human):
            defects.append(f"issuedBy '{human}' is not a human identity")
            human = ""

    approval = payload.get("approval")
    if (
        not isinstance(approval, dict)
        or not isinstance(approval.get("method"), str)
        or not approval["method"].strip()
        or not isinstance(approval.get("reference"), str)
        or not approval["reference"].strip()
    ):
        defects.append("approval requires non-empty method and reference")

    action = payload.get("action")
    if action not in SCALE_ACTIONS:
        defects.append(f"action must be one of {sorted(SCALE_ACTIONS)}")

    now = datetime.now(timezone.utc)
    issued_at = _parse_ts(payload.get("issuedAtUtc"))
    if issued_at is None:
        defects.append("issuedAtUtc must be an ISO-8601 timestamp")
    elif issued_at > now:
        defects.append("issuedAtUtc is in the future")

    expires_at = _parse_ts(payload.get("expiresAtUtc"))
    if expires_at is None:
        defects.append("expiresAtUtc must be an ISO-8601 timestamp")

    raw_targets = payload.get("targets")
    targets: list[dict[str, str]] = []
    if not isinstance(raw_targets, list) or not raw_targets:
        defects.append("targets must be a non-empty list")
    else:
        for index, item in enumerate(raw_targets):
            if not isinstance(item, dict) or set(item) - {"kind", "namespace", "name"}:
                defects.append(
                    f"targets[{index}] must be an object with only kind/namespace/name"
                )
                continue
            vals = {k: item.get(k) for k in ("kind", "namespace", "name")}
            if not all(isinstance(v, str) and v.strip() for v in vals.values()):
                defects.append(
                    f"targets[{index}] requires non-empty kind, namespace, name"
                )
                continue
            targets.append({k: str(v).strip() for k, v in vals.items()})

    if defects:
        return None, defects, False

    inactive = (expires_at is not None and expires_at <= now) or (
        "EXAMPLE" in instruction_id.upper()
    )
    inst = Instruction(
        path=rel,
        fmt="scale",
        instruction_id=instruction_id,
        targets=targets,
        action=str(action),
        human_identity=human,
        authority="scale-control script gate",
    )
    return inst, [], inactive


def _load_instructions(
    instructions_dir: Path,
) -> tuple[list[Instruction], list[Finding]]:
    instructions: list[Instruction] = []
    findings: list[Finding] = []
    if not instructions_dir.is_dir():
        # Directory not provisioned yet — zero instructions exist, so any
        # below-floor reduction will fail for lack of an artifact.
        return instructions, findings

    for path in sorted(instructions_dir.glob("*.json")):
        rel = _rel(path)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            findings.append(
                Finding(
                    "scale-control.instruction-schema",
                    f"{rel}: unreadable JSON — {exc}",
                )
            )
            continue
        if not isinstance(payload, dict):
            findings.append(
                Finding(
                    "scale-control.instruction-schema", f"{rel}: must be a JSON object"
                )
            )
            continue
        if _is_schema_doc(payload):
            continue

        if "targets" in payload or payload.get("schemaVersion") == 1:
            inst, defects, inactive = _validate_scale(rel, payload)
        else:
            inst, defects, inactive = _validate_sdi(rel, payload)

        if defects:
            findings.append(
                Finding(
                    "scale-control.instruction-schema",
                    f"{rel}: {'; '.join(defects)}",
                )
            )
            continue
        if inst is not None and not inactive:
            instructions.append(inst)
        # inactive artifacts (terminal status / lapsed / EXAMPLE templates)
        # are retained as audit records — they authorise nothing.
    return instructions, findings


def _authorising_instruction(
    knob: Knob, instructions: list[Instruction]
) -> tuple[Instruction | None, str]:
    """Return (instruction, reason). instruction=None when none authorises."""
    matched = [i for i in instructions if i.covers(knob)]
    if not matched:
        return None, "no in-force human instruction artifact matches this scope"
    for inst in matched:
        if inst.authorizes(knob):
            return inst, ""
    sdi_depths = [i.requested_replicas for i in matched if i.fmt == "sdi"]
    if sdi_depths:
        deepest = min(sdi_depths)
        return None, (
            f"matching instruction(s) authorise only down to {deepest} "
            f"replica(s), manifest sets {knob.value}"
        )
    return None, "matching instruction(s) do not authorise this reduction"


# --------------------------------------------------------------------------- #
# scale checks
# --------------------------------------------------------------------------- #


def check_scale_knobs(
    new_knobs: dict[str, Knob],
    old_knobs: dict[str, Knob],
    instructions: list[Instruction],
    floor: int,
) -> list[Finding]:
    findings: list[Finding] = []
    for key, knob in sorted(new_knobs.items()):
        old = old_knobs.get(key)
        where = f"{knob.file} [{knob.key}]"

        if knob.kind == "min":
            if knob.value < floor:
                findings.append(
                    Finding(
                        "scale.min-replicas-floor",
                        f"{where}: minReplicas={knob.value} is below floor {floor} "
                        f"(scope key {knob.scope_key})",
                    )
                )
            continue

        # replica-type knob
        if knob.value == 0 and (old is None or old.value > 0):
            findings.append(
                Finding(
                    "scale.scale-to-zero",
                    f"{where}: scale-to-zero introduced "
                    f"({'new manifest' if old is None else f'{old.value} -> 0'})",
                )
            )
            continue
        if old is not None and knob.value < old.value and knob.value < floor:
            inst, reason = _authorising_instruction(knob, instructions)
            if inst is None:
                findings.append(
                    Finding(
                        "scale.human-only-scale-down",
                        f"{where}: replicas reduced {old.value} -> {knob.value} "
                        f"below floor {floor} — {reason}",
                    )
                )
    return findings


# --------------------------------------------------------------------------- #
# runbook contract
# --------------------------------------------------------------------------- #


def _money_flag(doc: dict[str, Any]) -> bool:
    contract = doc.get("contract") if isinstance(doc.get("contract"), dict) else {}
    return contract.get("movesMoney") is True or doc.get("movesMoney") is True


def _lookup(doc: dict[str, Any], key: str) -> tuple[bool, object]:
    contract = doc.get("contract") if isinstance(doc.get("contract"), dict) else {}
    if key in contract:
        return True, contract[key]
    if key in doc:
        return True, doc[key]
    return False, None


def check_runbooks(runbooks_dir: Path) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    scanned = 0
    if not runbooks_dir.is_dir():
        findings.append(
            Finding(
                "runbook.dir-missing",
                f"{_rel(runbooks_dir)}: runbooks directory does not exist",
            )
        )
        return findings, scanned

    for path in sorted(runbooks_dir.glob("*.y*ml")):
        rel = _rel(path)
        scanned += 1
        try:
            docs = [
                d
                for d in yaml.safe_load_all(path.read_text(encoding="utf-8"))
                if isinstance(d, dict)
            ]
        except Exception as exc:  # noqa: BLE001
            findings.append(
                Finding("runbook.unparseable", f"{rel}: cannot parse — {exc}")
            )
            continue
        if not docs:
            findings.append(
                Finding("runbook.unparseable", f"{rel}: no YAML object documents")
            )
            continue

        for doc in docs:
            if not _money_flag(doc):
                continue

            # --- executable live posture -----------------------------------
            for key, expected, label in (
                ("observeOnly", False, "observe-only flag"),
                ("dryRunByDefault", False, "dry-run-by-default flag"),
            ):
                present, value = _lookup(doc, key)
                if not present:
                    findings.append(
                        Finding(
                            "runbook.missing-field",
                            f"{rel}: money runbook missing contract.{key} "
                            f"(must be {expected})",
                        )
                    )
                elif value is not expected:
                    findings.append(
                        Finding(
                            "runbook.shadow-default",
                            f"{rel}: contract.{key}={value!r}; money runbooks "
                            f"must declare {key}: {expected} ({label})",
                        )
                    )

            present, legacy = _lookup(doc, "dryRunDefault")
            if present and legacy is not False:
                findings.append(
                    Finding(
                        "runbook.shadow-default",
                        f"{rel}: legacy alias contract.dryRunDefault={legacy!r} "
                        "must be false on money runbooks",
                    )
                )

            for key in ("shadowModeOnly",):
                present, value = _lookup(doc, key)
                if present and value is True:
                    findings.append(
                        Finding(
                            "runbook.shadow-default",
                            f"{rel}: {key}=true on a money runbook",
                        )
                    )
            for key in ("mode", "defaultMode"):
                present, value = _lookup(doc, key)
                if (
                    present
                    and isinstance(value, str)
                    and value.strip().lower() in SHADOW_DEFAULT_MODES
                ):
                    findings.append(
                        Finding(
                            "runbook.shadow-default",
                            f"{rel}: {key}='{value}' is a shadow default on a "
                            "money runbook",
                        )
                    )

            # --- gates that must stay armed ---------------------------------
            for key in (
                "pnrPreflightRequired",
                "approvalEnvelopeRequired",
                "executionIntentRequired",
            ):
                present, value = _lookup(doc, key)
                if not present:
                    findings.append(
                        Finding(
                            "runbook.missing-field",
                            f"{rel}: money runbook missing contract.{key} "
                            "(must be true)",
                        )
                    )
                elif value is not True:
                    findings.append(
                        Finding(
                            "runbook.gate-disarmed",
                            f"{rel}: contract.{key}={value!r}; must remain true "
                            "on money runbooks",
                        )
                    )
    return findings, scanned


# --------------------------------------------------------------------------- #
# git plumbing + CLI
# --------------------------------------------------------------------------- #


def _git(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )


def _merge_base(ref: str) -> str | None:
    proc = _git(["merge-base", ref, "HEAD"])
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return None


def _changed_files(base: str) -> list[str] | None:
    proc = _git(
        ["diff", "--name-only", "--diff-filter=ACMR", "--no-renames", base, "HEAD"]
    )
    if proc.returncode != 0:
        return None
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _base_file_text(base: str, rel_path: str) -> str | None:
    proc = _git(["show", f"{base}:{rel_path}"])
    if proc.returncode != 0:
        return None
    return proc.stdout


def _all_manifest_files() -> list[str]:
    files: list[str] = []
    for root in MANIFEST_ROOTS:
        root_path = REPO / root
        if not root_path.is_dir():
            continue
        for path in root_path.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in MANIFEST_EXTENSIONS:
                continue
            rel = _rel(path)
            if not _excluded(rel):
                files.append(rel)
    return sorted(files)


def _load_floor_map(path: Path) -> tuple[dict[str, int], list[Finding]]:
    """Optional config/scale-control/floors.yaml: {default: N, scopes: {prefix: N}}."""
    findings: list[Finding] = []
    floors: dict[str, int] = {}
    if not path.is_file():
        return floors, findings
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        findings.append(
            Finding("scale-control.floors", f"{_rel(path)}: unreadable — {exc}")
        )
        return floors, findings
    if not isinstance(payload, dict):
        findings.append(
            Finding("scale-control.floors", f"{_rel(path)}: must be a YAML object")
        )
        return floors, findings
    scopes = payload.get("scopes", {})
    if not isinstance(scopes, dict):
        findings.append(
            Finding("scale-control.floors", f"{_rel(path)}: 'scopes' must be a map")
        )
        return floors, findings
    for prefix, value in scopes.items():
        if not isinstance(prefix, str) or not _is_int(value) or value < 1:
            findings.append(
                Finding(
                    "scale-control.floors",
                    f"{_rel(path)}: invalid scope floor {prefix!r}: {value!r}",
                )
            )
            continue
        floors[prefix] = int(value)
    return floors, findings


def _floor_for(knob: Knob, floor_map: dict[str, int], default: int) -> int:
    for prefix, floor in sorted(floor_map.items(), key=lambda kv: -len(kv[0])):
        if knob.file.startswith(prefix) or prefix in knob.candidates:
            return floor
    return default


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--base-ref", help="git ref to diff against (CI mode)")
    mode.add_argument("--files", nargs="*", help="explicit changed manifest paths")
    mode.add_argument(
        "--all",
        action="store_true",
        help="scan every in-scope manifest (absolute checks only, no baseline)",
    )
    parser.add_argument(
        "--replica-floor",
        type=int,
        default=DEFAULT_REPLICA_FLOOR,
        help="minimum permitted replica count (default: %(default)s, "
        "env KORENET_REPLICA_FLOOR)",
    )
    parser.add_argument("--instructions-dir", default=DEFAULT_INSTRUCTIONS_DIR)
    parser.add_argument("--runbooks-dir", default=DEFAULT_RUNBOOKS_DIR)
    parser.add_argument("--floors-file", default=DEFAULT_FLOORS_FILE)
    args = parser.parse_args(argv[1:])

    findings: list[Finding] = []
    notes: list[str] = []

    # ---------------- runbook contract (always, whole directory) -----------
    rb_findings, rb_scanned = check_runbooks(REPO / args.runbooks_dir)
    findings.extend(rb_findings)

    # ---------------- instruction artifacts -------------------------------
    instructions, inst_findings = _load_instructions(REPO / args.instructions_dir)
    findings.extend(inst_findings)

    floor_map, floor_findings = _load_floor_map(REPO / args.floors_file)
    findings.extend(floor_findings)

    # ---------------- manifest change scan ---------------------------------
    if args.base_ref:
        base = _merge_base(args.base_ref) or args.base_ref
        changed = _changed_files(base)
        if changed is None:
            findings.append(
                Finding(
                    "scale.baseline",
                    f"cannot diff against base ref {args.base_ref!r} "
                    "(fetch-depth too shallow?)",
                )
            )
            changed = []
    elif args.files is not None:
        base = None
        changed = [f.replace("\\", "/") for f in args.files]
    elif args.all:
        base = None
        changed = _all_manifest_files()
    else:
        print(
            "error: one of --base-ref, --files or --all is required "
            "(fail-closed: no implicit scope)",
            file=sys.stderr,
        )
        return 2

    scanned = 0
    for rel in changed or []:
        if _excluded(rel):
            continue
        suffix = Path(rel).suffix.lower()
        if suffix not in MANIFEST_EXTENSIONS:
            continue
        path = REPO / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            findings.append(Finding("scale.unreadable", f"{rel}: cannot read — {exc}"))
            continue

        knobs, file_notes = _extract_knobs(rel, text)
        for note in file_notes:
            if note.startswith("UNPARSEABLE"):
                findings.append(Finding("scale.unparseable", note))
            else:
                notes.append(note)
        if not knobs:
            continue
        scanned += 1

        old_knobs: dict[str, Knob] = {}
        if args.base_ref and base:
            old_text = _base_file_text(base, rel)
            if old_text is not None:
                old_knobs = {k.scope_key: k for k in _extract_knobs(rel, old_text)[0]}

        new_knobs = {k.scope_key: k for k in knobs}
        for key, knob in new_knobs.items():
            knob_floor = _floor_for(knob, floor_map, args.replica_floor)
            knob_findings = check_scale_knobs(
                {key: knob},
                {k: v for k, v in old_knobs.items() if k == key},
                instructions,
                knob_floor,
            )
            findings.extend(knob_findings)

    # ---------------- report -----------------------------------------------
    print(f"runbook contract: {rb_scanned} file(s) scanned")
    print(f"scale-control instructions loaded: {len(instructions)}")
    print(f"manifest files with replica knobs scanned: {scanned}")
    for note in notes:
        print(f"note: {note}")

    if findings:
        print("\nVIOLATIONS:")
        for finding in findings:
            print(f"  FAIL [{finding.control}] {finding.detail}")
        print(f"\n{len(findings)} violation(s); refusing to pass")
        return 1
    print("\nall scale-target and money-runbook checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
