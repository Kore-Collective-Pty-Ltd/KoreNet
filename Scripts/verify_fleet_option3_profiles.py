#!/usr/bin/env python3
"""Validate Option 3 fleet inventory + adapter profiles.

Default mode performs static consistency checks only.
Use --live to additionally probe host root/health endpoints.
"""

from __future__ import annotations

import argparse
import json
import ssl
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
INVENTORY_PATH = ROOT / "config" / "fleet" / "service-inventory.option3.yaml"
PROFILES_PATH = ROOT / "config" / "fleet" / "service-adapter-profiles.option3.yaml"
CONTRACT_PATH = ROOT / "config" / "fleet" / "hybrid-shared-contract.option3.yaml"


@dataclass
class ProbeResult:
    host: str
    path: str
    status_code: int | None
    ok: bool
    error: str | None = None


def _read_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _service_map(inventory: dict[str, Any]) -> dict[str, dict[str, Any]]:
    services = inventory.get("services") or []
    return {svc["key"]: svc for svc in services}


def run_static_checks(
    inventory: dict[str, Any], profiles: dict[str, Any], contract: dict[str, Any]
) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    service_map = _service_map(inventory)
    service_keys = set(service_map)

    unresolved = []
    for key, svc in service_map.items():
        expected = svc.get("expected") or {}
        if svc.get("namespace") == "unresolved":
            unresolved.append(key)
        if expected.get("root") == "unknown" or expected.get("health") == "unknown":
            unresolved.append(key)
    if unresolved:
        errors.append(
            f"Unresolved service mappings remain: {sorted(set(unresolved))}"
        )

    profile_defs = profiles.get("profiles") or {}
    profile_names = set(profile_defs)

    # adapter profile service keys must exist in inventory
    for profile_name, profile_data in profile_defs.items():
        for service in profile_data.get("services") or []:
            if service not in service_keys:
                errors.append(
                    f"Profile '{profile_name}' references unknown service '{service}'"
                )

    # services that reference profile-like hints must map to known profiles
    for key, svc in service_map.items():
        hints = svc.get("adapterHints") or []
        for hint in hints:
            if hint.endswith("-adapter") or hint in profile_names:
                if hint not in profile_names:
                    errors.append(
                        f"Service '{key}' has adapter hint '{hint}' not present in profiles"
                    )

    # contract + profiles cross-check
    contract_profiles = contract.get("serviceAdapters") or {}
    contract_profile_names = set(contract_profiles)
    missing_in_contract = sorted(profile_names - contract_profile_names)
    if missing_in_contract:
        errors.append(
            "Profiles missing from shared contract: " + ", ".join(missing_in_contract)
        )

    # wave assignments should point to existing services/profiles
    wave_assignments = profiles.get("waveAssignments") or {}
    for wave, wave_data in wave_assignments.items():
        for profile in wave_data.get("primaryProfiles") or []:
            if profile not in profile_names:
                errors.append(
                    f"Wave '{wave}' references unknown profile '{profile}'"
                )
        for service in wave_data.get("services") or []:
            if service not in service_keys:
                errors.append(
                    f"Wave '{wave}' references unknown service '{service}'"
                )

    summary = {
        "services": len(service_map),
        "profiles": len(profile_names),
        "waves": len(wave_assignments),
        "errors": len(errors),
    }
    return errors, summary


def _probe_status(url: str, timeout: float, insecure: bool) -> tuple[int | None, str | None]:
    ctx = None
    if insecure:
        ctx = ssl._create_unverified_context()  # noqa: SLF001
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return int(resp.status), None
    except urllib.error.HTTPError as http_err:
        return int(http_err.code), None
    except Exception as ex:  # pragma: no cover - network/environment dependent
        return None, str(ex)


def run_live_checks(
    inventory: dict[str, Any], timeout: float, insecure: bool
) -> tuple[list[str], dict[str, list[dict[str, Any]]]]:
    errors: list[str] = []
    probes: dict[str, list[dict[str, Any]]] = {}

    for service in inventory.get("services") or []:
        host = service.get("host")
        key = service.get("key")
        expected = service.get("expected") or {}

        if not host or host in ("n/a", "null"):
            continue
        if expected.get("root") in ("n/a", "unknown"):
            continue

        root_expected = int(expected["root"])
        health_expected = int(expected["health"])

        root_status, root_err = _probe_status(
            f"https://{host}/", timeout=timeout, insecure=insecure
        )
        health_status, health_err = _probe_status(
            f"https://{host}/health", timeout=timeout, insecure=insecure
        )

        root_ok = root_status == root_expected
        health_ok = health_status == health_expected

        probes[key] = [
            ProbeResult(host=host, path="/", status_code=root_status, ok=root_ok, error=root_err).__dict__,
            ProbeResult(host=host, path="/health", status_code=health_status, ok=health_ok, error=health_err).__dict__,
        ]

        if not root_ok:
            errors.append(
                f"{key}: expected /={root_expected}, got {root_status} ({root_err or 'ok'})"
            )
        if not health_ok:
            errors.append(
                f"{key}: expected /health={health_expected}, got {health_status} ({health_err or 'ok'})"
            )

    return errors, probes


def _append_github_summary(path: Path, result: dict[str, Any]) -> None:
    static = result.get("static") or {}
    static_summary = static.get("summary") or {}
    static_errors = static.get("errors") or []

    lines: list[str] = []
    lines.append("## Fleet Option3 Verification")
    lines.append("")
    lines.append(f"- Mode: `{result.get('mode', 'static')}`")
    lines.append(f"- Services: `{static_summary.get('services', 0)}`")
    lines.append(f"- Profiles: `{static_summary.get('profiles', 0)}`")
    lines.append(f"- Waves: `{static_summary.get('waves', 0)}`")
    lines.append(f"- Static errors: `{len(static_errors)}`")

    if "live" in result:
        live = result.get("live") or {}
        live_errors = live.get("errors") or []
        lines.append(f"- Services probed: `{live.get('servicesProbed', 0)}`")
        lines.append(f"- Probe count: `{live.get('probeCount', 0)}`")
        lines.append(f"- Live errors: `{len(live_errors)}`")

    if static_errors:
        lines.append("")
        lines.append("### Static failures")
        for err in static_errors[:20]:
            lines.append(f"- {err}")

    live_errors = (result.get("live") or {}).get("errors") or []
    if live_errors:
        lines.append("")
        lines.append("### Live probe failures")
        for err in live_errors[:20]:
            lines.append(f"- {err}")

    lines.append("")
    lines.append(
        "✅ Verification passed" if not (static_errors or live_errors) else "❌ Verification failed"
    )
    lines.append("")

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify option-3 fleet inventory/profile consistency")
    parser.add_argument("--live", action="store_true", help="Run live host probes against expected root/health status")
    parser.add_argument("--timeout", type=float, default=10.0, help="HTTP timeout in seconds for live probes")
    parser.add_argument("--insecure", action="store_true", help="Disable TLS certificate validation for live probes")
    parser.add_argument("--github-summary", help="Optional path to append a markdown summary (e.g., $GITHUB_STEP_SUMMARY)")
    args = parser.parse_args()

    inventory = _read_yaml(INVENTORY_PATH)
    profiles = _read_yaml(PROFILES_PATH)
    contract = _read_yaml(CONTRACT_PATH)

    static_errors, static_summary = run_static_checks(inventory, profiles, contract)

    result: dict[str, Any] = {
        "mode": "live" if args.live else "static",
        "static": {
            "summary": static_summary,
            "errors": static_errors,
        },
    }

    live_errors: list[str] = []
    if args.live:
        live_errors, live_probes = run_live_checks(
            inventory=inventory,
            timeout=args.timeout,
            insecure=args.insecure,
        )
        result["live"] = {
            "errors": live_errors,
            "probeCount": sum(len(v) for v in live_probes.values()),
            "servicesProbed": len(live_probes),
            "probes": live_probes,
        }

    print(json.dumps(result, indent=2))

    if args.github_summary:
        _append_github_summary(Path(args.github_summary), result)

    if static_errors or live_errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
