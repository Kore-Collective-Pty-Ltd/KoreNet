"""Provision and resolve hash-pinned ledger devices and adapters."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


MANIFEST_SCHEMA = "korenet-ledger-adapter-manifest/v1"
REGISTRY_SCHEMA = "korenet-ledger-device-registry/v1"
DEVICE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class ProvisioningError(RuntimeError):
    """Raised when a device cannot be safely provisioned or resolved."""


@dataclass(frozen=True)
class ProvisionedDevice:
    device_id: str
    display_name: str
    adapter_id: str
    command: tuple[str, ...]
    profile_path: Path
    auth_policy_path: Path | None
    state_file: Path
    token_env: str


def default_registry_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KoreNet" / "LedgerDeviceSync"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "korenet" / "ledger-device-sync"
    return base / "devices.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_json(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProvisioningError(f"cannot read {label}: {exc}") from exc
    if not isinstance(value, dict):
        raise ProvisioningError(f"{label} must be a JSON object")
    return value


def _write_json_atomic(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=path.name, suffix=".tmp", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            descriptor = -1
            json.dump(value, stream, indent=2, sort_keys=True)
        os.replace(temporary, path)
    except Exception:
        if descriptor >= 0:
            os.close(descriptor)
        temporary.unlink(missing_ok=True)
        raise


def load_manifest(path: Path) -> dict[str, Any]:
    manifest = _read_json(path, "adapter manifest")
    if manifest.get("schemaVersion") != MANIFEST_SCHEMA:
        raise ProvisioningError("unsupported adapter manifest schema")
    adapter_id = manifest.get("adapterId")
    launch = manifest.get("launch")
    if not isinstance(adapter_id, str) or not DEVICE_ID_PATTERN.fullmatch(adapter_id):
        raise ProvisioningError("adapterId is invalid")
    if not isinstance(launch, dict):
        raise ProvisioningError("adapter manifest launch is required")
    if not isinstance(launch.get("executable"), str) or not launch["executable"].strip():
        raise ProvisioningError("adapter launch executable is required")
    if not isinstance(launch.get("artifact"), str) or Path(launch["artifact"]).is_absolute():
        raise ProvisioningError("adapter artifact must be a relative path")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", str(launch.get("sha256", ""))):
        raise ProvisioningError("adapter artifact sha256 is required")
    arguments = launch.get("arguments")
    if not isinstance(arguments, list) or not all(isinstance(item, str) for item in arguments):
        raise ProvisioningError("adapter launch arguments must be a string array")
    allowed = {"{artifact}", "{profile}"}
    for argument in arguments:
        for placeholder in re.findall(r"\{[^}]+\}", argument):
            if placeholder not in allowed:
                raise ProvisioningError(f"unsupported adapter argument placeholder: {placeholder}")
    artifact = (path.parent / launch["artifact"]).resolve()
    if not artifact.is_file() or _sha256(artifact).lower() != launch["sha256"].lower():
        raise ProvisioningError("adapter artifact is missing or does not match its manifest hash")
    return manifest


def _empty_registry() -> dict[str, Any]:
    return {"schemaVersion": REGISTRY_SCHEMA, "devices": {}}


def load_registry(path: Path) -> dict[str, Any]:
    if not path.exists():
        return _empty_registry()
    registry = _read_json(path, "device registry")
    if registry.get("schemaVersion") != REGISTRY_SCHEMA or not isinstance(registry.get("devices"), dict):
        raise ProvisioningError("device registry schema is invalid")
    return registry


def discover_adapters(catalog_dirs: list[Path] | None = None) -> list[dict[str, str]]:
    directories = catalog_dirs or [Path(__file__).parent / "adapters", Path(sys.prefix) / "adapters"]
    discovered: dict[str, dict[str, str]] = {}
    for directory in directories:
        if not directory.exists():
            continue
        for path in sorted(directory.rglob("*.adapter.json")):
            manifest = load_manifest(path)
            discovered[manifest["adapterId"]] = {
                "adapterId": manifest["adapterId"],
                "displayName": str(manifest.get("displayName", manifest["adapterId"])),
                "manifestPath": str(path.resolve()),
            }
    return [discovered[key] for key in sorted(discovered)]


def provision_device(
    registry_path: Path,
    device_id: str,
    display_name: str,
    manifest_path: Path,
    profile_path: Path,
    auth_policy_path: Path | None,
    token_env: str,
) -> ProvisionedDevice:
    if not DEVICE_ID_PATTERN.fullmatch(device_id):
        raise ProvisioningError("device ID must use letters, digits, dot, underscore, or hyphen")
    if not display_name.strip():
        raise ProvisioningError("display name is required")
    if not re.fullmatch(r"[A-Z][A-Z0-9_]{2,127}", token_env):
        raise ProvisioningError("token environment-variable name is invalid")
    manifest_path = manifest_path.resolve()
    profile_path = profile_path.resolve()
    manifest = load_manifest(manifest_path)
    profile = _read_json(profile_path, "adapter profile")
    if profile.get("deviceId") != device_id:
        raise ProvisioningError("adapter profile deviceId does not match the provisioned device")
    if auth_policy_path is not None:
        auth_policy_path = auth_policy_path.resolve()
        policy = _read_json(auth_policy_path, "authentication policy")
        if policy.get("deviceId") != device_id:
            raise ProvisioningError("authentication policy deviceId does not match the provisioned device")

    device_dir = registry_path.parent / "devices" / device_id
    device_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(device_dir, 0o700)
    profile_snapshot = device_dir / "adapter-profile.json"
    shutil.copyfile(profile_path, profile_snapshot)
    os.chmod(profile_snapshot, 0o600)
    auth_snapshot: Path | None = None
    if auth_policy_path is not None:
        auth_snapshot = device_dir / "auth-policy.json"
        shutil.copyfile(auth_policy_path, auth_snapshot)
        os.chmod(auth_snapshot, 0o600)
    artifact = (manifest_path.parent / manifest["launch"]["artifact"]).resolve()
    arguments = [
        argument.replace("{artifact}", str(artifact)).replace("{profile}", str(profile_snapshot))
        for argument in manifest["launch"]["arguments"]
    ]
    command = [manifest["launch"]["executable"], *arguments]
    record = {
        "deviceId": device_id,
        "displayName": display_name.strip(),
        "adapterId": manifest["adapterId"],
        "manifestPath": str(manifest_path),
        "manifestSha256": _sha256(manifest_path),
        "adapterArtifactPath": str(artifact),
        "adapterArtifactSha256": _sha256(artifact),
        "command": command,
        "profilePath": str(profile_snapshot),
        "profileSha256": _sha256(profile_snapshot),
        "authPolicyPath": str(auth_snapshot) if auth_snapshot else None,
        "authPolicySha256": _sha256(auth_snapshot) if auth_snapshot else None,
        "stateFile": str(device_dir / "cursor"),
        "tokenEnvironmentVariable": token_env,
        "provisionedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    registry = load_registry(registry_path)
    registry["devices"][device_id] = record
    _write_json_atomic(registry_path, registry)
    return resolve_device(registry_path, device_id)


def resolve_device(registry_path: Path, device_id: str) -> ProvisionedDevice:
    record = load_registry(registry_path)["devices"].get(device_id)
    if not isinstance(record, dict):
        raise ProvisioningError(f"device is not provisioned: {device_id}")
    device_dir = (registry_path.parent / "devices" / device_id).resolve()
    expected_profile = device_dir / "adapter-profile.json"
    expected_auth = device_dir / "auth-policy.json"
    expected_state = device_dir / "cursor"
    if Path(str(record.get("profilePath"))).resolve() != expected_profile:
        raise ProvisioningError("provisioned profile path is outside the device registry")
    if record.get("authPolicyPath") and Path(str(record["authPolicyPath"])).resolve() != expected_auth:
        raise ProvisioningError("provisioned authentication policy path is outside the device registry")
    if Path(str(record.get("stateFile"))).resolve() != expected_state:
        raise ProvisioningError("provisioned state path is outside the device registry")
    checks = (
        ("manifest", record.get("manifestPath"), record.get("manifestSha256")),
        ("adapter artifact", record.get("adapterArtifactPath"), record.get("adapterArtifactSha256")),
        ("profile", record.get("profilePath"), record.get("profileSha256")),
    )
    for label, path_value, expected_hash in checks:
        path = Path(str(path_value))
        if not path.is_file() or _sha256(path) != expected_hash:
            raise ProvisioningError(f"provisioned {label} is missing or has drifted")
    auth_path = Path(record["authPolicyPath"]) if record.get("authPolicyPath") else None
    if auth_path is not None and (
        not auth_path.is_file() or _sha256(auth_path) != record.get("authPolicySha256")
    ):
        raise ProvisioningError("provisioned authentication policy is missing or has drifted")
    manifest_path = Path(record["manifestPath"])
    manifest = load_manifest(manifest_path)
    artifact = Path(record["adapterArtifactPath"]).resolve()
    manifest_artifact = (manifest_path.parent / manifest["launch"]["artifact"]).resolve()
    if artifact != manifest_artifact:
        raise ProvisioningError("provisioned adapter artifact does not match its manifest")
    command = (
        manifest["launch"]["executable"],
        *(
            argument.replace("{artifact}", str(artifact)).replace("{profile}", str(expected_profile))
            for argument in manifest["launch"]["arguments"]
        ),
    )
    return ProvisionedDevice(
        device_id,
        str(record["displayName"]),
        str(record["adapterId"]),
        command,
        expected_profile,
        auth_path,
        expected_state,
        str(record["tokenEnvironmentVariable"]),
    )


def remove_device(registry_path: Path, device_id: str) -> None:
    registry = load_registry(registry_path)
    if device_id not in registry["devices"]:
        raise ProvisioningError(f"device is not provisioned: {device_id}")
    del registry["devices"][device_id]
    _write_json_atomic(registry_path, registry)
    shutil.rmtree(registry_path.parent / "devices" / device_id, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Provision ledger devices and hash-pinned adapters")
    parser.add_argument("--registry", type=Path, default=default_registry_path())
    subparsers = parser.add_subparsers(dest="operation", required=True)
    provision = subparsers.add_parser("provision")
    provision.add_argument("--device-id", required=True)
    provision.add_argument("--name", required=True)
    provision.add_argument("--manifest", required=True, type=Path)
    provision.add_argument("--profile", required=True, type=Path)
    provision.add_argument("--auth-policy", type=Path)
    provision.add_argument("--token-env", default="KORENET_LEDGER_ACCESS_TOKEN")
    subparsers.add_parser("list")
    adapters = subparsers.add_parser("adapters")
    adapters.add_argument("--catalog-dir", type=Path, action="append")
    show = subparsers.add_parser("show")
    show.add_argument("--device-id", required=True)
    remove = subparsers.add_parser("remove")
    remove.add_argument("--device-id", required=True)
    args = parser.parse_args(argv)
    try:
        if args.operation == "provision":
            device = provision_device(
                args.registry, args.device_id, args.name, args.manifest,
                args.profile, args.auth_policy, args.token_env,
            )
            print(json.dumps({"status": "provisioned", "deviceId": device.device_id, "adapterId": device.adapter_id}))
        elif args.operation == "list":
            registry = load_registry(args.registry)
            devices = [
                {"deviceId": key, "displayName": value.get("displayName"), "adapterId": value.get("adapterId")}
                for key, value in sorted(registry["devices"].items())
            ]
            print(json.dumps({"devices": devices}, indent=2))
        elif args.operation == "adapters":
            print(json.dumps({"adapters": discover_adapters(args.catalog_dir)}, indent=2))
        elif args.operation == "show":
            device = resolve_device(args.registry, args.device_id)
            print(json.dumps({
                "deviceId": device.device_id,
                "displayName": device.display_name,
                "adapterId": device.adapter_id,
                "profilePath": str(device.profile_path),
                "authPolicyPath": str(device.auth_policy_path) if device.auth_policy_path else None,
                "stateFile": str(device.state_file),
                "tokenEnvironmentVariable": device.token_env,
            }, indent=2))
        else:
            remove_device(args.registry, args.device_id)
            print(json.dumps({"status": "removed", "deviceId": args.device_id}))
        return 0
    except ProvisioningError as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())