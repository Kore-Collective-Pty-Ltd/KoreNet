#!/usr/bin/env python3
"""Read-only entitlement and gateway-binding readiness verifier.

Compares config/entitlements/korenet-entitlement-registry.yaml with the live
Entra application and the Sovereign Gateway deployment. It never mutates
anything, never reads Secret data (existence only) and never records
principal names.

  python Scripts/verify_entitlement_readiness.py --output report.json
  python Scripts/verify_entitlement_readiness.py --snapshot snapshot.json

Exit 0 = no BLOCKED or FAILED items, 2 = at least one, 1 = collection error.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "config" / "entitlements" / "korenet-entitlement-registry.yaml"
MANIFEST = REPO / "deploy" / "k8s" / "mcp-sovereign-gateway" / "deployment.yaml"
NAMESPACE = "korenet-copilot"
DEPLOYMENT = "mcp-sovereign-gateway"
TIERS = {"read", "write", "admin", "execute", "financial"}
DEFAULT_ROLE_ID = "00000000-0000-0000-0000-000000000000"


def validate_registry(registry: dict) -> None:
    contracts = registry["existingContracts"]
    ids: set[str] = set()
    for cap in registry["capabilities"]:
        if cap["id"] in ids:
            raise ValueError(f"duplicate capability {cap['id']}")
        ids.add(cap["id"])
        if cap["tier"] not in TIERS:
            raise ValueError(f"unknown tier for {cap['id']}")
        if cap["binding"] is not None and cap["binding"] not in contracts:
            raise ValueError(f"{cap['id']} binds unknown contract {cap['binding']}")
    for pair in registry["separationOfDuties"]:
        if len(pair) != 2 or pair[0] == pair[1] or not set(pair) <= ids:
            raise ValueError(f"invalid separation-of-duties pair {pair}")
    policy = registry["policy"]
    if (
        policy["capabilityIsGrant"]
        or policy["koreIdImpliesEntitlement"]
        or policy["selfGrantAllowed"]
        or policy["chatFinancialExecution"] != "PROHIBITED"
    ):
        raise ValueError("registry policy must remain default-deny")


def evaluate_capabilities(registry: dict, snapshot: dict) -> list[dict]:
    app = snapshot["application"]
    scopes = {s["value"]: s for s in app.get("scopes", [])}
    roles = {r["value"]: r for r in app.get("appRoles", [])}
    assigned = {a["appRoleId"] for a in snapshot.get("appRoleAssignments", [])}
    consented = {
        value
        for grant in snapshot.get("consentGrants", [])
        for value in grant.get("scope", "").split()
    }
    env = snapshot.get("liveEnv", {})

    results = []
    for cap in registry["capabilities"]:
        item = {"id": cap["id"], "tier": cap["tier"], "binding": cap["binding"]}
        if cap["binding"] is None:
            item.update(
                status="NOT_VERIFIED", reason="PROPOSED: no contract provisioned"
            )
            results.append(item)
            continue
        contract = registry["existingContracts"][cap["binding"]]
        defined = (scopes if contract["entra"] == "delegatedScope" else roles).get(
            cap["binding"]
        )
        if not defined or not defined.get("enabled"):
            item.update(
                status="BLOCKED", reason=f"{contract['entra']} not defined in Entra"
            )
        elif contract["entra"] == "appRole":
            if defined["id"] in assigned:
                item.update(status="VERIFIED", reason="role defined and assigned")
            else:
                item.update(
                    status="IMPLEMENTED_NOT_DEPLOYED",
                    reason="role defined, no assignment",
                )
        elif contract.get("consent") == "Admin" and cap["binding"] not in consented:
            item.update(
                status="IMPLEMENTED_NOT_DEPLOYED",
                reason="scope defined, no admin consent grant",
            )
        elif (
            cap["binding"] == "KoreNet.Execute"
            and env.get("KORENET_BOB_EXECUTE_ENABLED") != "true"
        ):
            item.update(
                status="IMPLEMENTED_NOT_DEPLOYED",
                reason="consented, gateway execution binding disabled",
            )
        else:
            item.update(status="VERIFIED", reason="scope defined and enabled")
        results.append(item)
    return results


def _env_signature(entry: dict) -> str:
    if "value" in entry:
        return f"value:{entry['value']}"
    source = entry.get("valueFrom", {})
    for key in ("secretKeyRef", "configMapKeyRef", "fieldRef"):
        if key in source:
            ref = source[key]
            return f"{key}:{ref.get('name', ref.get('fieldPath'))}/{ref.get('key', '')}"
    return "value:"


def required_objects(pod_spec: dict) -> set[tuple[str, str]]:
    """Secrets/ConfigMaps whose absence stops a pod from starting."""
    needed: set[tuple[str, str]] = set()
    for volume in pod_spec.get("volumes", []):
        secret, config = volume.get("secret"), volume.get("configMap")
        if secret and not secret.get("optional"):
            needed.add(("secret", secret["secretName"]))
        if config and not config.get("optional"):
            needed.add(("configmap", config["name"]))
    for container in pod_spec.get("containers", []):
        for entry in container.get("env", []):
            for key, kind in (
                ("secretKeyRef", "secret"),
                ("configMapKeyRef", "configmap"),
            ):
                ref = entry.get("valueFrom", {}).get(key)
                if ref and not ref.get("optional"):
                    needed.add((kind, ref["name"]))
        for source in container.get("envFrom", []):
            for key, kind in (("secretRef", "secret"), ("configMapRef", "configmap")):
                ref = source.get(key)
                if ref and not ref.get("optional"):
                    needed.add((kind, ref["name"]))
    return needed


def evaluate_drift(manifest_spec: dict, live_spec: dict, present: set) -> dict:
    declared = manifest_spec["containers"][0]
    running = live_spec["containers"][0]
    want = {e["name"]: _env_signature(e) for e in declared.get("env", [])}
    have = {e["name"]: _env_signature(e) for e in running.get("env", [])}
    missing_objects = sorted(
        f"{k}/{n}" for k, n in required_objects(manifest_spec) - present
    )
    drift = {
        "envMissingInLive": sorted(want.keys() - have.keys()),
        "envOnlyInLive": sorted(have.keys() - want.keys()),
        "envDifferent": sorted(
            n for n in want.keys() & have.keys() if want[n] != have[n]
        ),
        "imageDiffers": declared.get("image") != running.get("image"),
        "requiredObjectsMissing": missing_objects,
    }
    if missing_objects:
        drift["status"] = "BLOCKED"
        drift["reason"] = "applying the manifest would stall: required objects missing"
    elif any(
        (
            drift["envMissingInLive"],
            drift["envOnlyInLive"],
            drift["envDifferent"],
            drift["imageDiffers"],
        )
    ):
        drift["status"] = "IMPLEMENTED_NOT_DEPLOYED"
        drift["reason"] = "live deployment differs from repository manifest"
    else:
        drift["status"] = "VERIFIED"
        drift["reason"] = "live env and image match the manifest"
    return drift


def findings(snapshot: dict) -> list[dict]:
    found = []
    preauthorized = snapshot["application"].get("preAuthorizedScopes", [])
    if (
        not snapshot.get("appRoleAssignmentRequired")
        and "KoreNet.Write" in preauthorized
    ):
        found.append(
            {
                "id": "ENTRA-OPEN-WRITE",
                "severity": "MEDIUM",
                "status": "NOT_VERIFIED",
                "detail": "Assignment is not required and pre-authorized clients receive KoreNet.Write, "
                "so tenant users outside the assignment list can obtain Write tokens. Per-operation "
                "checks still apply. Owner decision: require assignment.",
            }
        )
    assigned = snapshot.get("appRoleAssignments", [])
    if assigned and all(a["appRoleId"] == DEFAULT_ROLE_ID for a in assigned):
        found.append(
            {
                "id": "ENTRA-DEFAULT-ROLE-ONLY",
                "severity": "LOW",
                "status": "NOT_VERIFIED",
                "detail": f"{len(assigned)} assignments, all the default role; none carries an operation role.",
            }
        )
    return found


def build_report(registry: dict, snapshot: dict, manifest_spec: dict) -> dict:
    validate_registry(registry)
    capabilities = evaluate_capabilities(registry, snapshot)
    drift = evaluate_drift(
        manifest_spec,
        snapshot["liveSpec"],
        {tuple(o) for o in snapshot["presentObjects"]},
    )
    counts: dict[str, int] = {}
    for item in capabilities:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {
        "schema": "korenet.entitlement-readiness/v1",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "observedAt": snapshot.get("observedAt"),
        "capabilityCounts": counts,
        "capabilities": capabilities,
        "gatewayBinding": drift,
        "findings": findings(snapshot),
    }


def manifest_pod_spec(path: Path = MANIFEST) -> dict:
    for doc in yaml.safe_load_all(path.read_text(encoding="utf-8")):
        if (
            doc
            and doc.get("kind") == "Deployment"
            and doc["metadata"]["name"] == DEPLOYMENT
        ):
            return doc["spec"]["template"]["spec"]
    raise ValueError("gateway Deployment not found in manifest")


def manifest_objects(path: Path = MANIFEST) -> set[tuple[str, str]]:
    """Secrets/ConfigMaps the manifest itself creates."""
    return {
        (doc["kind"].lower(), doc["metadata"]["name"])
        for doc in yaml.safe_load_all(path.read_text(encoding="utf-8"))
        if doc and doc.get("kind") in ("Secret", "ConfigMap")
    }


def _run(command: list[str]) -> subprocess.CompletedProcess:
    executable = shutil.which(command[0])
    if not executable:
        raise RuntimeError(f"{command[0]} not found on PATH")
    return subprocess.run(
        [executable, *command[1:]],
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )


def _json(command: list[str]) -> Any:
    result = _run(command)
    if result.returncode:
        raise RuntimeError(
            f"{' '.join(command[:4])} failed: {result.stderr.strip()[:300]}"
        )
    return json.loads(result.stdout)


def _graph_list(url: str) -> list:
    items: list = []
    for _ in range(50):
        # az on Windows is a .cmd shim, so '&' in a nextLink would be split by cmd.exe.
        page = _json(
            [
                "az",
                "rest",
                "--method",
                "get",
                "--url",
                url.replace("&", "^^^&") if sys.platform == "win32" else url,
                "-o",
                "json",
            ]
        )
        items.extend(page["value"])
        url = page.get("@odata.nextLink")
        if not url:
            return items
    raise RuntimeError(
        "Graph paging limit exceeded; refusing to evaluate a partial list"
    )


def _exists(context: str, kind: str, name: str) -> bool:
    result = _run(
        [
            "kubectl",
            "--context",
            context,
            "-n",
            NAMESPACE,
            "get",
            kind,
            name,
            "-o",
            "name",
        ]
    )
    if result.returncode == 0:
        return True
    if "NotFound" in result.stderr:
        return False
    raise RuntimeError(f"cannot check {kind}/{name}: {result.stderr.strip()[:200]}")


def collect_live(registry: dict, manifest_spec: dict, context: str) -> dict:
    app_id = registry["resourceAppId"]
    account = _json(["az", "account", "show", "-o", "json"])
    if account["tenantId"] != registry["tenantId"]:
        raise RuntimeError("Azure CLI is signed in to the wrong tenant")
    app = _json(["az", "ad", "app", "show", "--id", app_id, "-o", "json"])
    sp = _json(["az", "ad", "sp", "show", "--id", app_id, "-o", "json"])
    graph = "https://graph.microsoft.com/v1.0"
    assignments = _graph_list(f"{graph}/servicePrincipals/{sp['id']}/appRoleAssignedTo")
    grants = _graph_list(
        f"{graph}/oauth2PermissionGrants?$filter=resourceId eq '{sp['id']}'"
    )
    live = _json(
        [
            "kubectl",
            "--context",
            context,
            "-n",
            NAMESPACE,
            "get",
            "deploy",
            DEPLOYMENT,
            "-o",
            "json",
        ]
    )
    live_spec = live["spec"]["template"]["spec"]

    api = app.get("api") or {}
    scope_names = {s["id"]: s["value"] for s in api.get("oauth2PermissionScopes", [])}
    return {
        "observedAt": datetime.now(timezone.utc).isoformat(),
        "application": {
            "scopes": [
                {"value": s["value"], "enabled": s["isEnabled"]}
                for s in api.get("oauth2PermissionScopes", [])
            ],
            "appRoles": [
                {"id": r["id"], "value": r["value"], "enabled": r["isEnabled"]}
                for r in app.get("appRoles", [])
            ],
            "preAuthorizedScopes": sorted(
                {
                    scope_names.get(i, i)
                    for p in api.get("preAuthorizedApplications", [])
                    for i in p.get("delegatedPermissionIds", [])
                }
            ),
        },
        "appRoleAssignmentRequired": sp.get("appRoleAssignmentRequired", False),
        "appRoleAssignments": [
            {"appRoleId": a["appRoleId"], "principalType": a["principalType"]}
            for a in assignments
        ],
        "consentGrants": [
            {"scope": g.get("scope", ""), "consentType": g["consentType"]}
            for g in grants
        ],
        "liveEnv": {
            e["name"]: e["value"]
            for e in live_spec["containers"][0].get("env", [])
            if e["name"].startswith("KORENET_") and "value" in e
        },
        # Only env names/references and literal values; never Secret data.
        "liveSpec": {
            "containers": [
                {k: live_spec["containers"][0].get(k) for k in ("image", "env")}
            ]
        },
        "presentObjects": sorted(
            [kind, name]
            for kind, name in required_objects(manifest_spec)
            if (kind, name) in manifest_objects() or _exists(context, kind, name)
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", default="akskoreneet")
    parser.add_argument(
        "--snapshot", type=Path, help="evaluate a saved snapshot offline"
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    registry = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    manifest_spec = manifest_pod_spec()
    try:
        snapshot = (
            json.loads(args.snapshot.read_text(encoding="utf-8"))
            if args.snapshot
            else collect_live(registry, manifest_spec, args.context)
        )
        report = build_report(registry, snapshot, manifest_spec)
    except (
        RuntimeError,
        ValueError,
        KeyError,
        OSError,
        subprocess.TimeoutExpired,
    ) as exc:
        print(
            json.dumps({"status": "FAILED", "error": str(exc)[:400]}), file=sys.stderr
        )
        return 1

    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    statuses = [c["status"] for c in report["capabilities"]] + [
        report["gatewayBinding"]["status"]
    ]
    return 2 if {"BLOCKED", "FAILED"} & set(statuses) else 0


if __name__ == "__main__":
    raise SystemExit(main())
