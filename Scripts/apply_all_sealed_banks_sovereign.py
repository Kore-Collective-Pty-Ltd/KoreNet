#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stamp seals on all primary corridors; deploy edges; run sovereign API activations."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_infrastructure.sovereign.sealed_bank_registry import (  # noqa: E402
    corridor_activation_rows,
    deployment_config_for_swift,
    primary_corridors,
    stamp_all_primary_corridor_seals,
    swifts_missing_from_legacy_target,
    unique_swifts,
    vault_id_for,
)
from korenet_lick_client import (  # noqa: E402
    lick_headers_for_method,
    load_dotenv,
    post_json_headers_and_data,
    try_load_production_lick_key,
)

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
VERIFY_SSL = os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in ("0", "false", "no")

K8S_MANIFESTS = [
    "local-edge-nodes-us-correspondents.yaml",
    "local-edge-nodes-emea-correspondents.yaml",
    "local-edge-nodes-apac-correspondents.yaml",
    "local-edge-nodes-usa-canada-uae.yaml",
    "local-edge-nodes-southafrica-banks.yaml",
]


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
        "X-Sovereign-Seal": "1",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _jwt_token() -> Optional[str]:
    try:
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        return os.getenv("KORENET_JWT_TOKEN")


def _req(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    try:
        if method == "GET":
            signed = lick_headers_for_method(headers, method, None)
            resp = requests.get(url, headers=signed, timeout=180, verify=VERIFY_SSL)
        elif body is not None:
            signed, raw = post_json_headers_and_data(headers, body)
            resp = requests.post(url, headers=signed, data=raw, timeout=180, verify=VERIFY_SSL)
        else:
            signed = lick_headers_for_method(headers, method, None)
            resp = requests.post(url, headers=signed, timeout=180, verify=VERIFY_SSL)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:1500]}
        return {"path": path, "ok": resp.ok, "status_code": resp.status_code, "body": data}
    except Exception as exc:
        return {"path": path, "ok": False, "error": str(exc)}


def _sov_api_for_swift(swift: str, correlation_id: str, headers: Dict[str, str]) -> Dict[str, Any]:
    corridors = [c for c in primary_corridors() if str(c.get("swift", "")).upper() == swift.upper()]
    if not corridors:
        return {"swift": swift, "ok": False, "reason": "not_in_primary_corridors"}
    vault_id = vault_id_for(swift, str(corridors[0].get("currency", "USD")))
    deploy_path = deployment_config_for_swift(swift)
    out: Dict[str, Any] = {"swift": swift, "vaultId": vault_id, "correlationId": correlation_id}
    if deploy_path and deploy_path.is_file():
        config = json.loads(deploy_path.read_text(encoding="utf-8"))
        out["deploymentId"] = config.get("deploymentId", deploy_path.stem)
        out["deploymentConfigPath"] = str(deploy_path)
        out["store"] = _req("POST", "/api/vault/store-deployment-config", headers, config)
        out["validate"] = _req("POST", "/api/DeploymentConfig/validate", headers, config)
    else:
        out["deploymentConfigPath"] = None
    seen_kip: set[tuple[str, str]] = set()
    for c in corridors:
        ccy = str(c.get("currency", "USD")).upper()
        vid = vault_id_for(swift, ccy)
        pair_key = (vid, ccy)
        if pair_key in seen_kip:
            continue
        seen_kip.add(pair_key)
        out.setdefault("kipVerify", []).append(
            _req(
                "POST",
                "/api/v1/kip/vault-pairing-verify",
                headers,
                {
                    "correlationId": f"{correlation_id}-{ccy}",
                    "koreId": vid,
                    "uetr": f"SOV-SEAL-{swift}-{ccy}",
                    "primaryVaultId": vid,
                    "swiftCode": swift,
                    "pairingId": str(c.get("bank_pairing_id", f"PAIR-{swift}")),
                    "sovereignSeal": True,
                    "ackRequired": True,
                },
            )
        )
    mc_path = corridors[0].get("multi_currency_config")
    if mc_path and (REPO_ROOT / str(mc_path)).is_file():
        try:
            import yaml  # type: ignore

            mc = yaml.safe_load((REPO_ROOT / str(mc_path)).read_text(encoding="utf-8"))
            for corridor in mc.get("corridors") or []:
                if not isinstance(corridor, dict):
                    continue
                ccy = str(corridor.get("currency", "")).upper()
                vid = str(corridor.get("vault_id", "")) or vault_id_for(swift, ccy)
                pair_key = (vid, ccy)
                if not ccy or pair_key in seen_kip:
                    continue
                seen_kip.add(pair_key)
                out.setdefault("kipVerify", []).append(
                    _req(
                        "POST",
                        "/api/v1/kip/vault-pairing-verify",
                        headers,
                        {
                            "correlationId": f"{correlation_id}-{ccy}",
                            "koreId": vid,
                            "uetr": f"SOV-SEAL-{swift}-{ccy}",
                            "primaryVaultId": vid,
                            "swiftCode": swift,
                            "pairingId": str(
                                corridor.get("bank_pairing_id", f"PAIR-{swift}-{ccy}")
                            ),
                            "sovereignSeal": True,
                            "ackRequired": True,
                        },
                    )
                )
        except Exception:
            pass
    kip = out.get("kipVerify") or []
    out["ok"] = any(k.get("ok") for k in kip) or out.get("store", {}).get("ok", False)
    return out


def main() -> int:
    load_dotenv()
    try_load_production_lick_key()
    parser = argparse.ArgumentParser(description="Apply sovereign stack to all sealed primary corridors")
    parser.add_argument("--stamp-seals", action="store_true", help="Stamp sovereign_seal on all primaryCorridors")
    parser.add_argument("--skip-kubectl", action="store_true")
    parser.add_argument("--skip-api", action="store_true")
    parser.add_argument("--skip-edge-gen", action="store_true")
    parser.add_argument("--swift", action="append", help="Limit to specific SWIFT codes")
    parser.add_argument(
        "--seal-gaps-only",
        action="store_true",
        help="Only banks missing from legacy TARGET_CORRIDORS (+ CITI/MSNY deploy repair)",
    )
    parser.add_argument("--correlation-prefix", default="SOV-SEAL-FLEET")
    args = parser.parse_args()

    report: Dict[str, Any] = {}

    if args.stamp_seals:
        report["stampedPrimaryCorridors"] = stamp_all_primary_corridor_seals()

    if not args.skip_edge_gen:
        gen = subprocess.run(
            [sys.executable, str(REPO_ROOT / "Scripts" / "generate_sa_edge_routing_artifacts.py")],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        report["generateEdgeArtifacts"] = gen.returncode == 0

    if not args.skip_kubectl:
        kubectl_results = []
        for mf in K8S_MANIFESTS:
            path = REPO_ROOT / "k8s-deploy" / mf
            if path.is_file():
                r = subprocess.run(
                    ["kubectl", "apply", "-f", str(path), "-n", "korenet"],
                    capture_output=True,
                    text=True,
                )
                kubectl_results.append({"manifest": mf, "ok": r.returncode == 0})
        report["kubectl"] = kubectl_results

        helm = subprocess.run(
            [
                "helm",
                "upgrade",
                "korenet-akskoreneet",
                str(REPO_ROOT / "Infrastructure/helm/KoreNet-umbrella/charts/korenet-api"),
                "-n",
                "korenet",
                "--reuse-values",
                "--set",
                "regionalEdgeRouting.enabled=true",
                "--set",
                "emergencyPayrollPairing.enabled=true",
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        report["helmUpgrade"] = helm.returncode == 0

    if args.swift:
        swifts = args.swift
    elif args.seal_gaps_only:
        swifts = swifts_missing_from_legacy_target() + [
            s for s in ("CITIUS33", "MSNYUS33") if s not in swifts_missing_from_legacy_target()
        ]
    else:
        swifts = unique_swifts()
    report["sealedSwiftCount"] = len(swifts)
    report["activationRows"] = len(corridor_activation_rows())

    if not args.skip_api:
        token = _jwt_token()
        api_results = []
        for swift in swifts:
            cid = f"{args.correlation_prefix}-{swift}"
            h = _headers(cid, token)
            api_results.append(_sov_api_for_swift(swift, cid, h))
            act = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "Scripts" / "run_targeted_corridor_activations.py"),
                    "--swift-filter",
                    swift,
                    "--correlation-id",
                    cid,
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=900,
            )
            api_results[-1]["corridorActivation"] = {
                "ok": act.returncode == 0,
                "stdout": (act.stdout or "")[-800:],
            }
        report["api"] = api_results

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
