#!/usr/bin/env python3
"""Sync vendor-attested device records to KoreNet's shadow ledger."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from bridge_auth import AuthorizationBundleFile, AuthorizationError, authorize, load_auth_policy
from device_provisioning import ProvisioningError, default_registry_path, resolve_device


HASH_RE = re.compile(r"^[0-9a-fA-F]{64}$")
ENTRY_FIELDS = (
    "entryId", "entryType", "accountId", "amount", "currency",
    "debitAccount", "creditAccount", "reference", "createdAt", "contentHash",
)


class SyncError(RuntimeError):
    pass


def canonical_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode()


def normalize_amount(value: object) -> str:
    if not isinstance(value, str):
        raise SyncError("amount must be a JSON string so precision cannot be lost")
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise SyncError("amount is not a decimal") from exc
    if not amount.is_finite() or amount < 0:
        raise SyncError("amount must be finite and non-negative")
    return format(amount, "f")


def hash_material(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "accountId": entry["accountId"],
        "amount": normalize_amount(entry["amount"]),
        "createdAt": entry["createdAt"],
        "creditAccount": entry["creditAccount"],
        "currency": entry["currency"],
        "debitAccount": entry["debitAccount"],
        "description": entry.get("description"),
        "entryId": entry["entryId"],
        "entryType": entry["entryType"],
        "reference": entry["reference"],
    }


def validate_envelope(value: object) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("schemaVersion") != "korenet-ledger-device/v1":
        raise SyncError("unsupported adapter envelope schema")
    device = value.get("device")
    if not isinstance(device, dict) or not all(
        isinstance(device.get(key), str) and device[key].strip()
        for key in ("deviceId", "manufacturer", "model", "firmwareVersion")
    ):
        raise SyncError("incomplete device identity")
    attestation = value.get("attestation")
    if not isinstance(attestation, dict) or attestation.get("verified") is not True:
        raise SyncError("device attestation was not verified by the configured vendor adapter")
    for key in ("verifier", "algorithm", "keyId", "evidenceHash"):
        if not isinstance(attestation.get(key), str) or not attestation[key].strip():
            raise SyncError(f"attestation is missing {key}")
    if not HASH_RE.fullmatch(attestation["evidenceHash"]):
        raise SyncError("attestation evidenceHash must be SHA-256 hex")
    entries = value.get("entries")
    if not isinstance(entries, list):
        raise SyncError("entries must be an array")
    for entry in entries:
        if not isinstance(entry, dict):
            raise SyncError("each entry must be an object")
        missing = [key for key in ENTRY_FIELDS if key not in entry]
        if missing:
            raise SyncError(f"entry is missing: {', '.join(missing)}")
        if any(
            key != "amount" and (not isinstance(entry[key], str) or not entry[key].strip())
            for key in ENTRY_FIELDS
        ):
            raise SyncError("entry string fields cannot be blank")
        normalize_amount(entry["amount"])
        if len(entry["currency"].strip()) != 3:
            raise SyncError("currency must be a three-letter code")
        expected = hashlib.sha256(canonical_json(hash_material(entry))).hexdigest()
        if not hmac.compare_digest(expected, entry["contentHash"].lower()):
            raise SyncError(f"content hash mismatch for {entry['entryId']}")
    cursor = value.get("nextCursor")
    if cursor is not None and (not isinstance(cursor, str) or not cursor.strip()):
        raise SyncError("nextCursor must be a non-empty string")
    return value


def _execute_adapter(argv: list[str]) -> dict[str, Any]:
    try:
        result = subprocess.run(
            argv, capture_output=True, text=True, timeout=120, check=False, shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SyncError(f"device adapter failed: {exc}") from exc
    if result.returncode:
        raise SyncError(f"device adapter rejected export: {result.stderr.strip() or result.returncode}")
    try:
        return validate_envelope(json.loads(result.stdout))
    except json.JSONDecodeError as exc:
        raise SyncError("device adapter returned invalid JSON") from exc


def run_adapter(
    command: tuple[str, ...],
    cursor: str | None,
    auth_policy_path: Path | None = None,
) -> dict[str, Any]:
    argv = [*command, "export", "--format", "korenet-ledger-device/v1"]
    if cursor:
        argv.extend(("--cursor", cursor))
    try:
        if auth_policy_path is None:
            return _execute_adapter(argv)
        policy = load_auth_policy(auth_policy_path)
        bundle = authorize(policy)
        with AuthorizationBundleFile(bundle) as bundle_path:
            envelope = _execute_adapter([*argv, "--authorization-file", str(bundle_path)])
        if envelope["device"]["deviceId"] != policy.device_id:
            raise SyncError("authenticated device does not match exported device identity")
        return envelope
    except AuthorizationError as exc:
        raise SyncError(str(exc)) from exc


def request_body(payload: dict[str, Any], amount: str) -> bytes:
    marker = "__KORENET_EXACT_DECIMAL__"
    encoded = canonical_json({**payload, "amount": marker}).decode()
    return encoded.replace(json.dumps(marker), amount, 1).encode()


def post_entry(endpoint: str, token: str, envelope: dict[str, Any], entry: dict[str, Any], allow_http: bool) -> None:
    if not endpoint.lower().startswith("https://") and not allow_http:
        raise SyncError("KoreNet endpoint must use HTTPS")
    device, attestation = envelope["device"], envelope["attestation"]
    payload = {
        "entryId": entry["entryId"].strip(),
        "entryType": entry["entryType"].strip(),
        "accountId": entry["accountId"].strip(),
        "currency": entry["currency"].strip().upper(),
        "debitAccount": entry["debitAccount"].strip(),
        "creditAccount": entry["creditAccount"].strip(),
        "reference": entry["reference"].strip(),
        "description": entry.get("description"),
        "ledgerHash": entry["contentHash"].lower(),
        "createdAt": entry["createdAt"],
        "metadata": {
            "source": "ledger-device",
            "deviceId": device["deviceId"],
            "deviceManufacturer": device["manufacturer"],
            "deviceModel": device["model"],
            "deviceFirmwareVersion": device["firmwareVersion"],
            "attestationVerifier": attestation["verifier"],
            "attestationAlgorithm": attestation["algorithm"],
            "attestationKeyId": attestation["keyId"],
            "attestationEvidenceHash": attestation["evidenceHash"].lower(),
            "movementExecuted": "false",
        },
    }
    material = f"{device['deviceId']}:{entry['entryId']}:{entry['contentHash'].lower()}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Correlation-ID": str(uuid.uuid4()),
        "X-Idempotency-Key": "ledger-device-" + hashlib.sha256(material.encode()).hexdigest(),
        "X-KoreNet-Ledger-Mode": "SHADOW",
    }
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/api/v1/ledger/entries",
        data=request_body(payload, normalize_amount(entry["amount"])),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            acknowledgement = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise SyncError(f"KoreNet rejected {entry['entryId']}: HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise SyncError(f"KoreNet request failed for {entry['entryId']}: {exc}") from exc
    if acknowledgement.get("entryId") != entry["entryId"].strip() or acknowledgement.get("executionMode") != "SHADOW":
        raise SyncError(f"invalid KoreNet acknowledgement for {entry['entryId']}")


def sync_envelope(
    endpoint: str,
    token: str,
    envelope: dict[str, Any],
    state_file: Path,
    allow_http: bool,
) -> int:
    for entry in envelope["entries"]:
        post_entry(endpoint, token, envelope, entry, allow_http)
    if envelope.get("nextCursor"):
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(envelope["nextCursor"], encoding="utf-8")
    return len(envelope["entries"])


def sync_once(
    endpoint: str,
    token: str,
    command: tuple[str, ...],
    state_file: Path,
    allow_http: bool,
    auth_policy_path: Path | None = None,
) -> int:
    cursor = state_file.read_text(encoding="utf-8").strip() if state_file.exists() else None
    envelope = run_adapter(command, cursor, auth_policy_path)
    return sync_envelope(endpoint, token, envelope, state_file, allow_http)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync an attested ledger device to KoreNet SHADOW ledger")
    parser.add_argument("--endpoint", required=True)
    adapter_source = parser.add_mutually_exclusive_group(required=True)
    adapter_source.add_argument("--adapter-command")
    adapter_source.add_argument("--provisioned-device")
    parser.add_argument("--registry", type=Path, default=default_registry_path())
    parser.add_argument("--auth-policy", type=Path, help="multi-source authentication policy JSON")
    parser.add_argument("--token-env", default="KORENET_LEDGER_ACCESS_TOKEN")
    parser.add_argument("--state-file", type=Path, default=Path.home() / ".local/state/korenet/ledger-device.cursor")
    parser.add_argument("--poll-seconds", type=int, default=0, help="0 runs once")
    parser.add_argument("--allow-http", action="store_true", help="local development only")
    args = parser.parse_args(argv)
    if args.poll_seconds < 0:
        parser.error("--poll-seconds cannot be negative")
    try:
        if args.provisioned_device:
            provisioned = resolve_device(args.registry, args.provisioned_device)
            command = provisioned.command
            state_file = provisioned.state_file
            auth_policy = provisioned.auth_policy_path
            token_env = provisioned.token_env
        else:
            command = tuple(shlex.split(args.adapter_command, posix=os.name != "nt"))
            if not command:
                raise SyncError("--adapter-command cannot be empty")
            state_file = args.state_file
            auth_policy = args.auth_policy
            token_env = args.token_env
        token = os.environ.get(token_env, "").strip()
        if not token:
            raise SyncError(f"{token_env} is not set")
        while True:
            count = sync_once(
                args.endpoint,
                token,
                command,
                state_file,
                args.allow_http,
                auth_policy,
            )
            print(json.dumps({"status": "synced", "entries": count, "executionMode": "SHADOW"}))
            if not args.poll_seconds:
                return 0
            time.sleep(args.poll_seconds)
    except (KeyboardInterrupt, ProvisioningError, SyncError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())