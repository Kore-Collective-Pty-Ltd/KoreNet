#!/usr/bin/env python3
"""Bundle the FNB-countersigned transport certificate into fnb-edge-secrets.

Model: KoreNet issues the key + CSR (generated 2026-10-10, subject
CN=fnb.edge.korenet.cloud); FNB countersigns the CSR and returns a signed
client certificate. This script combines the bank-signed certificate with
the private key held ONLY in Key Vault (koreconfigsa/fnb-transport-key-pem —
the key never leaves the vault) into the PKCS#12 bundle the fnb-edge
transport expects, and writes the resulting secret entries.

Usage (once FNB returns the signed certificate PEM):
    python Scripts/fnb_transport_cert_bundle.py \
        --signed-cert path/to/fnb-signed-cert.pem \
        --cert-password <pkcs12-password> \
        --apply

Dry-run (default) verifies the chain pairing without writing anything.
--apply writes transportCertPfxBase64 + transportCertPassword into the
fnb-edge-secrets k8s secret and mirrors the pfx into Key Vault.
"""
from __future__ import annotations

import argparse
import base64
import subprocess
import sys
from pathlib import Path

KV = "koreconfigsa"
KEY_SECRET = "fnb-transport-key-pem"
KUBE_CTX = "akskoreneet"
NS = "default"
SECRET_NAME = "fnb-edge-secrets"


def _kv_secret(name: str) -> str:
    res = subprocess.run(
        f'az keyvault secret show --vault-name {KV} --name "{name}" --query value -o tsv',
        capture_output=True, text=True, shell=True, timeout=90,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise SystemExit(f"FAIL-CLOSED: Key Vault secret {name} unreadable: {res.stderr.strip()[:160]}")
    return res.stdout.strip()


def _kv_set(name: str, value: str) -> None:
    res = subprocess.run(
        ["az", "keyvault", "secret", "set", "--vault-name", KV,
         "--name", name, "--value", value],
        capture_output=True, text=True, timeout=90,
    )
    if res.returncode != 0:
        raise SystemExit(f"FAIL-CLOSED: could not write KV secret {name}: {res.stderr.strip()[:160]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--signed-cert", required=True,
                    help="PEM file containing the FNB-countersigned client certificate")
    ap.add_argument("--cert-password", required=True,
                    help="password for the generated PKCS#12 bundle")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.serialization import pkcs12

    cert_pem = Path(args.signed_cert).read_bytes()
    cert = x509.load_pem_x509_certificate(cert_pem)

    key_pem = _kv_secret(KEY_SECRET).encode()
    key = serialization.load_pem_private_key(key_pem, password=None)

    # The private key MUST correspond to the certificate's public key —
    # if FNB signed a different CSR the pairing fails closed here.
    cert_pub = cert.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    key_pub = key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    if cert_pub != key_pub:
        print("FAIL-CLOSED: signed certificate does not match the vaulted private key — "
              "FNB signed a different CSR", file=sys.stderr)
        return 2

    bundle = pkcs12.serialize_key_and_certificates(
        name=b"fnb-transport",
        key=key,
        cert=cert,
        cas=None,
        encryption_algorithm=serialization.BestAvailableEncryption(
            args.cert_password.encode()),
    )
    pfx_b64 = base64.b64encode(bundle).decode()

    print(f"cert subject : {cert.subject.rfc4514_string()}")
    print(f"cert issuer  : {cert.issuer.rfc4514_string()}")
    print(f"serial       : {cert.serial_number}")
    print(f"valid        : {cert.not_valid_before_utc} -> {cert.not_valid_after_utc}")
    print(f"pfx size     : {len(bundle)} bytes")

    if not args.apply:
        print("DRY-RUN: pairing verified; pass --apply to write secrets")
        return 0

    _kv_set("fnb-transport-cert-pfx-base64", pfx_b64)
    res = subprocess.run(
        ["kubectl", "--context", KUBE_CTX, "-n", NS, "create", "secret",
         "generic", SECRET_NAME,
         f"--from-literal=transportCertPfxBase64={pfx_b64}",
         f"--from-literal=transportCertPassword={args.cert_password}",
         "--dry-run=client", "-o", "yaml"],
        capture_output=True, text=True, timeout=60,
    )
    if res.returncode != 0:
        raise SystemExit(f"FAIL-CLOSED: secret render failed: {res.stderr.strip()[:160]}")
    applied = subprocess.run(
        ["kubectl", "--context", KUBE_CTX, "-n", NS, "apply", "-f", "-"],
        input=res.stdout, capture_output=True, text=True, timeout=60,
    )
    print(applied.stdout.strip() or applied.stderr.strip())
    print("Wrote fnb-edge-secrets/{transportCertPfxBase64,transportCertPassword} "
          "and KV fnb-transport-cert-pfx-base64.")
    print("NOTE: clientId/clientSecret/trustedTopology/apNumber keys are NOT "
          "touched — add production OAuth creds separately; all keys are "
          "optional in the deployment spec.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
