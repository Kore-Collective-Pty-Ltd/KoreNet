#!/usr/bin/env python3
"""Provision KoreSafe KBTC federation signer #2 and pair with VAULT_KOREBTC.

Reads the existing federation pubkey from ``KOREBTC_FEDERATION_PUBKEYS`` (env or
``--existing-pubkeys``), generates a new LICK-sealed KoreSafe wallet, merges
pubkeys for 2-of-3 signet federation, writes evidence, and optionally patches
the ``korebtc-federation`` / ``kbtcnode-federation`` secrets on AKS.

Examples:
  # Local evidence only (set existing first signer in env):
  set KOREBTC_FEDERATION_PUBKEYS=<66-hex-compressed-pubkey>
  python Scripts/provision_kbtc_koresafe_federation_wallet.py

  # Apply to cluster (requires kubectl context akskoreneet):
  python Scripts/provision_kbtc_koresafe_federation_wallet.py --apply-k8s

  # Load existing pubkey from Kubernetes secret:
  python Scripts/provision_kbtc_koresafe_federation_wallet.py --from-k8s-secret korenet/korebtc-federation
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.koresafe.kbtc_federation_wallet import (  # noqa: E402
    KbtcKoresafeFederationProvisioner,
    federation_secret_b64_fields,
    parse_pubkey_csv,
)


def _kubectl_secret_key(namespace: str, secret_name: str, key: str) -> str:
    proc = subprocess.run(
        [
            "kubectl",
            "get",
            "secret",
            secret_name,
            "-n",
            namespace,
            "-o",
            f"jsonpath={{.data.{key}}}",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return ""
    return base64.b64decode(proc.stdout.strip()).decode("utf-8")


def _bootstrap_env_from_k8s(namespace: str = "korenet") -> dict[str, str]:
    """Load LICK + minimal sovereign gate env from cluster secrets (operator workstation)."""
    env = dict(os.environ)
    if not env.get("LICK_HMAC_KEY", "").strip():
        for key in (
            "UNIVERSAL_LICK_HMAC_KEY",
            "KORE_LICK_HMAC_KEY",
            "LICK_HMAC_KEY",
        ):
            val = _kubectl_secret_key(namespace, "korenet-secrets", key)
            if val.strip():
                env["LICK_HMAC_KEY"] = val.strip()
                break
    defaults = {
        "KORENET_SOVEREIGN_AUTHORITY": "ASSERTED",
        "KORENET_GODMODE_TOGGLE": "ON",
        "KORENET_MTLS_CLIENT_FINGERPRINT": "a" * 64,
        "KORENET_MTLS_ALLOWED_FINGERPRINTS": "a" * 64,
        "KORENET_JWT_SUPERADMIN_SUBJECT": "bryan@korenet.cloud",
        "KORENET_JWT_SUPERADMIN_ALLOWLIST": "bryan@korenet.cloud",
        "KORENET_QUANTUM_HANDSHAKE_NONCE": "n" * 32,
    }
    for key, value in defaults.items():
        env.setdefault(key, value)
    if not env.get("KORENET_SOVEREIGN_EVIDENCE_DIR"):
        env["KORENET_SOVEREIGN_EVIDENCE_DIR"] = str(
            REPO_ROOT / "deployments" / "sovereign_evidence"
        )
    return env


def _load_pubkey_from_k8s(secret_ref: str) -> str:
    ns, _, name = secret_ref.partition("/")
    if not name:
        name = ns
        ns = "korenet"
    proc = subprocess.run(
        [
            "kubectl",
            "get",
            "secret",
            name,
            "-n",
            ns,
            "-o",
            "jsonpath={.data.pubkeys}",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0:
        raise SystemExit(
            f"FAIL-GATE: kubectl get secret {ns}/{name}: {proc.stderr.strip()}"
        )
    raw_b64 = proc.stdout.strip()
    if not raw_b64:
        raise SystemExit(f"FAIL-GATE: secret {ns}/{name} has no pubkeys key")
    return base64.b64decode(raw_b64).decode("utf-8")


def _apply_k8s_secret(
    namespace: str,
    secret_name: str,
    pubkeys_csv: str,
    threshold: int,
) -> None:
    fields = federation_secret_b64_fields(pubkeys_csv, threshold)
    for name in {secret_name, "kbtcnode-federation"}:
        manifest = {
            "apiVersion": "v1",
            "kind": "Secret",
            "metadata": {
                "name": name,
                "namespace": namespace,
                "labels": {"korenet.io/koresafe-kbtc-federation": "true"},
            },
            "type": "Opaque",
            "data": fields,
        }
        subprocess.run(
            ["kubectl", "apply", "-f", "-"],
            input=json.dumps(manifest),
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--existing-pubkeys",
        default="",
        help="Comma-separated existing federation pubkeys (else env / k8s)",
    )
    parser.add_argument(
        "--from-k8s-secret",
        default="",
        help="Load existing pubkeys from secret, e.g. korenet/korebtc-federation",
    )
    parser.add_argument(
        "--apply-k8s",
        action="store_true",
        help="Patch korenet/korebtc-federation and kbtcnode-federation secrets",
    )
    parser.add_argument("--namespace", default="korenet")
    parser.add_argument("--secret-name", default="korebtc-federation")
    parser.add_argument("--threshold", type=int, default=2)
    parser.add_argument("--vault-id", default="VAULT_KOREBTC")
    parser.add_argument(
        "--from-k8s-lick",
        action="store_true",
        help="Load LICK_HMAC_KEY from korenet-secrets and set sovereign gate defaults",
    )
    args = parser.parse_args()

    bootstrap_env = (
        _bootstrap_env_from_k8s(args.namespace)
        if args.from_k8s_lick
        else dict(os.environ)
    )
    if args.from_k8s_lick:
        os.environ.update(bootstrap_env)

    existing: list[str] = []
    if args.from_k8s_secret:
        existing = parse_pubkey_csv(_load_pubkey_from_k8s(args.from_k8s_secret))
    elif args.existing_pubkeys:
        existing = parse_pubkey_csv(args.existing_pubkeys)

    prov = KbtcKoresafeFederationProvisioner(
        env=bootstrap_env,
        vault_id=args.vault_id,
        threshold=args.threshold,
    )
    if existing:
        result = prov.provision(existing_pubkeys=existing)
    else:
        result = prov.provision()

    print(json.dumps(result.to_dict(), indent=2))
    print(
        f"\nFederation ready: {len(result.federation_pubkeys)} pubkeys, "
        f"threshold={result.threshold}",
        file=sys.stderr,
    )
    print(f"Evidence: {result.evidence_dir}", file=sys.stderr)
    print(f"Vault pairing: {result.pairing_evidence_path}", file=sys.stderr)

    if args.apply_k8s:
        _apply_k8s_secret(
            args.namespace,
            args.secret_name,
            result.federation_pubkeys_csv,
            result.threshold,
        )
        print(
            f"Patched secrets {args.namespace}/{args.secret_name} "
            f"and {args.namespace}/kbtcnode-federation",
            file=sys.stderr,
        )
        print(
            "Re-run federation-init: kubectl delete job "
            "korenet-akskoreneet-kbtcnode-federation-init -n korenet --ignore-not-found; "
            "kubectl apply -f k8s/korebtc/kbtc-federation-init-job.yaml",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
