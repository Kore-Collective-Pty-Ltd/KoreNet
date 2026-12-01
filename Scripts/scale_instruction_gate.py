#!/usr/bin/env python3
"""Fail-closed validator for SCALE-* human instruction artifacts."""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
INSTRUCTIONS_DIR = REPO_ROOT / "config" / "scale-control" / "instructions"
SCALE_ID_RE = re.compile(r"^SCALE-[A-Z0-9][A-Z0-9-]{2,63}$")
SCALE_ACTIONS = {"suspend", "scale-down", "decommission", "reclaim"}
REQUIRED_KEYS = {
    "schemaVersion",
    "instructionId",
    "issuedBy",
    "issuedAtUtc",
    "expiresAtUtc",
    "action",
    "targets",
    "approval",
}
NONHUMAN_IDENTITY = re.compile(
    r"^(agent|service|system|svc[-_:]|automation|ci\b|ci[-_:]|bot\b|bot[-_:]"
    r"|github-actions|pipeline|workflow|scheduled|hpa\b|controller)",
    re.IGNORECASE,
)


class ScaleInstructionError(RuntimeError):
    """Raised when an instruction artifact does not authorise execution."""


def _timestamp(value: object, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ScaleInstructionError(f"{field} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as error:
        raise ScaleInstructionError(
            f"{field} must be an ISO-8601 timestamp"
        ) from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ScaleInstructionError(f"{field} must be a non-empty string")
    return value.strip()


def _validate(payload: object, *, filename_stem: str) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ScaleInstructionError("instruction artifact must be a JSON object")
    missing = sorted(REQUIRED_KEYS - set(payload))
    if missing:
        raise ScaleInstructionError(f"instruction artifact missing key(s): {missing}")
    extra = sorted(set(payload) - REQUIRED_KEYS)
    if extra:
        raise ScaleInstructionError(f"instruction artifact unsupported key(s): {extra}")
    if payload.get("schemaVersion") != 1:
        raise ScaleInstructionError("schemaVersion must be 1")

    instruction_id = payload.get("instructionId")
    if not isinstance(instruction_id, str) or not SCALE_ID_RE.fullmatch(
        instruction_id.strip()
    ):
        raise ScaleInstructionError(
            "instructionId must match ^SCALE-[A-Z0-9][A-Z0-9-]{2,63}$"
        )
    instruction_id = instruction_id.strip()
    if instruction_id != filename_stem:
        raise ScaleInstructionError(
            f"filename stem must equal instructionId ({instruction_id!r})"
        )
    if "EXAMPLE" in instruction_id.upper():
        raise ScaleInstructionError("example instruction artifacts never authorise")

    issued_by = payload.get("issuedBy")
    if not isinstance(issued_by, dict):
        raise ScaleInstructionError(
            "issuedBy must identify a human issuer (upn/objectId/name)"
        )
    identities = [
        issued_by.get(key)
        for key in ("upn", "name", "objectId")
        if isinstance(issued_by.get(key), str) and issued_by[key].strip()
    ]
    if not identities:
        raise ScaleInstructionError(
            "issuedBy must identify a human issuer (upn/objectId/name)"
        )
    human = str(identities[0]).strip()
    if NONHUMAN_IDENTITY.match(human):
        raise ScaleInstructionError(f"issuedBy {human!r} is not a human identity")

    approval = payload.get("approval")
    if not isinstance(approval, dict) or set(approval) - {"method", "reference"}:
        raise ScaleInstructionError(
            "approval must be an object with only method and reference"
        )
    _text(approval.get("method"), "approval.method")
    _text(approval.get("reference"), "approval.reference")

    action = payload.get("action")
    if action not in SCALE_ACTIONS:
        raise ScaleInstructionError(f"action must be one of {sorted(SCALE_ACTIONS)}")

    now = datetime.now(timezone.utc)
    if _timestamp(payload.get("issuedAtUtc"), "issuedAtUtc") > now:
        raise ScaleInstructionError("issuedAtUtc is in the future")
    if _timestamp(payload.get("expiresAtUtc"), "expiresAtUtc") <= now:
        raise ScaleInstructionError("instruction artifact is expired")

    targets = payload.get("targets")
    if not isinstance(targets, list) or not targets:
        raise ScaleInstructionError("targets must be a non-empty list")
    for index, target in enumerate(targets):
        field = f"targets[{index}]"
        if not isinstance(target, dict) or set(target) - {"kind", "namespace", "name"}:
            raise ScaleInstructionError(
                f"{field} must be an object with only kind/namespace/name"
            )
        kind = _text(target.get("kind"), f"{field}.kind")
        namespace = _text(target.get("namespace"), f"{field}.namespace")
        name = _text(target.get("name"), f"{field}.name")
        if name == "*" and (kind == "*" or namespace == "*"):
            raise ScaleInstructionError(
                f"{field}.name wildcard requires concrete kind and namespace scope"
            )
    return payload


def load_instruction(
    instruction_id: object, *, instructions_dir: Path | None = None
) -> dict[str, Any]:
    """Load and validate an in-force SCALE-* instruction artifact.

    Every failure raises ScaleInstructionError; callers must treat any error
    as a refusal. Expired and example artifacts are audit records only.
    """
    if not isinstance(instruction_id, str) or not SCALE_ID_RE.fullmatch(
        instruction_id.strip()
    ):
        raise ScaleInstructionError(
            "instructionId must match ^SCALE-[A-Z0-9][A-Z0-9-]{2,63}$"
        )
    instruction_id = instruction_id.strip()
    directory = instructions_dir or INSTRUCTIONS_DIR
    path = directory / f"{instruction_id}.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ScaleInstructionError(
            f"instruction artifact {instruction_id!r} is missing"
        ) from error
    except (OSError, json.JSONDecodeError) as error:
        raise ScaleInstructionError(
            f"instruction artifact {instruction_id!r} is unreadable: {error}"
        ) from error
    return _validate(payload, filename_stem=path.stem)


def assert_target_allowed(
    instruction: dict[str, Any],
    *,
    kind: str,
    namespace: str,
    name: str,
    replicas: int | None = None,
) -> None:
    """Require an instruction target list to cover one Kubernetes object.

    ``replicas`` is accepted for scale-down callers. SCALE-* artifacts carry
    no replica-depth field, so target coverage is their authority boundary.
    """
    del replicas
    kind_text = _text(kind, "target kind")
    namespace_text = _text(namespace, "target namespace")
    name_text = _text(name, "target name")
    targets = instruction.get("targets") if isinstance(instruction, dict) else None
    if not isinstance(targets, list):
        raise ScaleInstructionError("instruction artifact has no target list")

    for target in targets:
        if not isinstance(target, dict):
            continue
        if target.get("kind", "").lower() != kind_text.lower():
            continue
        if target.get("namespace") != namespace_text:
            continue
        if target.get("name") in {name_text, "*"}:
            return
    raise ScaleInstructionError(
        f"target {kind_text}/{namespace_text}/{name_text} is outside instruction scope"
    )


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: scale_instruction_gate.py <SCALE-INSTRUCTION-ID>", file=sys.stderr)
        return 2
    try:
        instruction = load_instruction(args[0])
    except ScaleInstructionError as error:
        print(f"scale-control instruction refused: {error}", file=sys.stderr)
        return 1
    print(json.dumps(instruction, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
