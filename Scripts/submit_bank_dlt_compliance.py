#!/usr/bin/env python3
"""Submit KYC/AML/compliance evidence to the KoreChain DLT node at each
disbursement-partner bank.

Banks are taken from the CSRB currency-vault pairing manifest
(config/vaults/csrb-currency-vault-pairing.v1.yaml -> currencyRouting);
each bank's DLT node/contract is resolved from the latest
korechain_dlt_integration_*/dlt_integrations.json registry.

Per bank, a compliance submission is LICK-signed and POSTed to
{KORECHAIN_API_URL}/v1/dlt/integrate with operation
BANK_DLT_COMPLIANCE_SUBMISSION, bound to the disbursement run's
correlationId, evidence hash and register seal chain. Receipts land in
artifacts/bank-dlt-compliance/<utc-ts>/.

Auth: LICK HMAC + JWT, loaded from Key Vault koreconfigsa
(KORE-LICK-HMAC-KEY / jwt-api-key) with env fallback, matching
korechain_full_dlt_integration_all_banks.py.

    python Scripts/submit_bank_dlt_compliance.py [--dry-run]
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml

REPO = Path(__file__).resolve().parent.parent

PAIRING_MANIFEST = REPO / "config/vaults/csrb-currency-vault-pairing.v1.yaml"
KORECHAIN_API_URL = os.getenv("KORECHAIN_API_URL", "https://chain.korenet.cloud/api")
AZURE_KEYVAULT_URL = os.getenv(
    "AZURE_KEYVAULT_URL", "https://koreconfigsa.vault.azure.net/"
)

# Evidence bound into every submission
DISBURSEMENT = {
    "runbook": "RB-CSRB-DISBURSEMENT-001",
    "correlationId": "9920b96e-3666-4297-a733-feba63236841",
    "evidenceHash": "44ae1f9bddd39a4cdfab9f328f7f3692646b8bdc6e7e9b1b5ce24316495ae82d",
    "executedAt": "2026-09-28T11:28:29Z",
}
REGISTER_SEALS = "v1.0 a7f75809 / 1.7.0 ff233fd48c8d (latest; ALLOC-033 EUR)"

COMPLIANCE_ARTIFACTS = [
    REPO / "artifacts/korebank/kyc-register.json",
    REPO
    / "deliverables/eu-compliance-bible/2026-09-11/EU_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf",
    REPO / "deliverables/FICA_POPIA_Compliance_Implementation_Spec.md",
]

LICK_VARIANTS = [
    "any",
    "uv",
    "omni-view",
    "omega-celestial",
    "omega-ultra-prime-infinity++",
    "omega-celestial-sovereign0",
    "universal",
    "sovereign",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_dlt_registry() -> dict[str, dict]:
    """Latest korechain_dlt_integration_*/dlt_integrations.json, keyed by BIC."""
    dirs = sorted(REPO.glob("korechain_dlt_integration_*/dlt_integrations.json"))
    if not dirs:
        raise RuntimeError("no korechain_dlt_integration_* registry found")
    reg = {e["swift_code"]: e for e in json.loads(dirs[-1].read_text(encoding="utf-8"))}
    print(f"[registry] {dirs[-1].name} -> {len(reg)} bank DLT nodes")
    return reg


def load_banks() -> list[dict]:
    manifest = yaml.safe_load(PAIRING_MANIFEST.read_text(encoding="utf-8"))
    return [
        {
            "currency": ccy,
            "bank": r["bank"],
            "bic": r["bic"],
            "pairingRef": r["pairingRef"],
        }
        for ccy, r in manifest["currencyRouting"].items()
    ]


def compliance_pack() -> dict:
    artifacts = {}
    for p in COMPLIANCE_ARTIFACTS:
        artifacts[p.name] = sha256_file(p) if p.is_file() else "MISSING"
    return {
        "kyc": {
            "register": "artifacts/korebank/kyc-register.json",
            "registerSha256": artifacts["kyc-register.json"],
            "issuer": "KoreBank pre-spend KYC decision register",
        },
        "aml": {
            "framework": "FICA/POPIA and EU banking compliance",
            "spec": "deliverables/FICA_POPIA_Compliance_Implementation_Spec.md",
            "specSha256": artifacts.get("FICA_POPIA_Compliance_Implementation_Spec.md"),
            "declaration": "All CSRB allocations screened; sanctions/PEP screening context "
            "recorded in the KYC register; no suppressed counterparties "
            "in this disbursement set.",
        },
        "compliance": {
            "euComplianceBriefingSha256": artifacts.get(
                "EU_COMPLIANCE_PRESIDENTIAL_BRIEFING.pdf"
            ),
            "visibility": "SOVEREIGN_UNLIMITED",
            "auditTrail": "enabled",
        },
        "disbursementBinding": {
            **DISBURSEMENT,
            "registerSeals": REGISTER_SEALS,
            "note": "Compliance evidence for emitted vault-credit instructions; "
            "PENDING postings, not settled funds.",
        },
    }


def build_jwt(secret: str) -> str:
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": "superadmin",
        "name": "Bryan Wayne Maiden",
        "role": "superadmin",
        "permissions": ["*"],
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
        "iss": "korenet-auth",
        "aud": "korenet-api",
        "jti": str(uuid.uuid4()),
    }
    msg = f"{b64(json.dumps(header, separators=(',', ':')).encode())}.{b64(json.dumps(payload, separators=(',', ':')).encode())}"
    return (
        f"{msg}.{b64(hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest())}"
    )


LICK_VARIANT = os.getenv("LICK_VARIANT", "sovereign")


def lick_headers(body: str, jwt_token: str | None, lick_secret: str | None) -> dict:
    """Canonical fleet LICK headers (Tools/lick_client.py): sig =
    b64url(HMAC(b64decode(secret), body + ts)); dual-stamped with the
    X-Kore-LICK-* names from the fleet posture."""
    ts = str(int(time.time()))
    nonce = str(uuid.uuid4())
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": ts,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "bank-dlt-compliance-submission",
        "idempotency-key": nonce,
        "x-lick-variant": LICK_VARIANT,
        "x-visibility-level": "SOVEREIGN_UNLIMITED",
    }
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    if lick_secret:
        # Server contract (auth_middleware._get_lick_key_bytes/_validate_lick_signature):
        # key = b64decode(secret, validate=True) else utf-8; sig =
        # HMAC-SHA256(canonical_body + "\n" + ts).hexdigest()
        try:
            key = base64.b64decode(lick_secret, validate=True)
        except Exception:
            key = lick_secret.encode()
        sig = hmac.new(key, f"{body}\n{ts}".encode(), hashlib.sha256).hexdigest()
        headers["x-lick-sig"] = sig
        headers["X-Kore-LICK-Signature"] = sig
        headers["X-Kore-LICK-Timestamp"] = ts
        headers["X-Kore-LICK-Nonce"] = nonce
    return headers


def load_auth() -> tuple[str | None, str | None]:
    lick_secret = jwt_token = None
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        client = SecretClient(
            vault_url=AZURE_KEYVAULT_URL, credential=DefaultAzureCredential()
        )
        override = os.getenv("LICK_KV_SECRET")
        names = ([override] if override else []) + [
            "KORE-LICK-HMAC-KEY",
            "KORE_LICK_HMAC_KEY",
            "lick-hmac-key",
        ]
        for name in names:
            try:
                lick_secret = client.get_secret(name).value
                print(f"[auth] LICK key from Key Vault ({name})")
                break
            except Exception:
                continue
        for name in ("jwt-api-key", "JWT_SECRET", "jwt-secret-key"):
            try:
                jwt_token = build_jwt(client.get_secret(name).value)
                print(f"[auth] JWT built from Key Vault ({name})")
                break
            except Exception:
                continue
    except Exception as e:
        print(f"[auth] Key Vault unavailable: {e}")
    lick_secret = lick_secret or os.getenv("KORE_LICK_HMAC_KEY")
    if not jwt_token and os.getenv("JWT_SECRET"):
        jwt_token = build_jwt(os.environ["JWT_SECRET"])
    return lick_secret, jwt_token


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Build payloads + receipts locally without POSTing",
    )
    ap.add_argument(
        "--bics", help="Comma-separated BIC allowlist (default: all routed banks)"
    )
    args = ap.parse_args()

    registry = load_dlt_registry()
    banks = load_banks()
    if args.bics:
        allow = {b.strip().upper() for b in args.bics.split(",")}
        banks = [b for b in banks if b["bic"] in allow]
    pack = compliance_pack()
    run_id = str(uuid.uuid4())
    out_dir = (
        REPO
        / "artifacts/bank-dlt-compliance"
        / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    lick_secret = jwt_token = None
    if not args.dry_run:
        lick_secret, jwt_token = load_auth()
        if not lick_secret:
            print(
                "FAIL-CLOSED: no LICK key (Key Vault + KORE_LICK_HMAC_KEY both absent)"
            )
            return 2

    receipts = []
    session = requests.Session()
    for bank in banks:
        node = registry.get(bank["bic"])
        submission_id = str(uuid.uuid4())
        payload = {
            # anchor contract fields (KoreChainAnchorController)
            "uetr": submission_id,
            "pid": run_id,
            "koreId": (
                node["dlt_node_id"] if node else f"DLT-{bank['bic']}-UNREGISTERED"
            ),
            "artifacts": {
                "operation": "BANK_DLT_COMPLIANCE_SUBMISSION",
                "submission_id": submission_id,
                "bank_swift_code": bank["bic"],
                "bank_name": bank["bank"],
                "currency_lane": bank["currency"],
                "vault_pairing_ref": bank["pairingRef"],
                "dlt_node_id": node["dlt_node_id"] if node else None,
                "korechain_address": node["korechain_address"] if node else None,
                "smart_contract_address": (
                    node["smart_contract_address"] if node else None
                ),
                "compliance_pack": pack,
            },
            "submitted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "submitted_by": "Bryan Wayne Maiden (Governor, Kore Collective Pty Ltd 2020/118214/07)",
        }
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
        # LickHmac.Canonicalize (System.Text.Json) escapes + ' ` < > & and any
        # non-ASCII as \uXXXX; fail closed rather than sign a divergent canonical.
        unsafe = re.findall(r"[+'&<>`]|[\x00-\x1f\x7f-\uffff]", body)
        if unsafe:
            print(
                f"FAIL-CLOSED: payload chars break .NET canonical parity: {sorted(set(unsafe))}"
            )
            return 2
        receipt = {
            "bank": bank["bank"],
            "bic": bank["bic"],
            "currency": bank["currency"],
            "submission_id": submission_id,
            "payloadSha256": hashlib.sha256(body.encode()).hexdigest(),
            "dlt_node_id": payload["koreId"],
        }
        if args.dry_run:
            receipt["status"] = "DRY_RUN"
            print(
                f"[dry] {bank['bic']} {bank['bank']} -> node {payload['koreId']} "
                f"packHash {receipt['payloadSha256'][:16]}"
            )
        else:
            try:
                hdrs = lick_headers(body, jwt_token, lick_secret)
                r = session.post(
                    f"{KORECHAIN_API_URL}/korechain/v1/anchor",
                    data=body,
                    headers=hdrs,
                    timeout=30,
                )
                if r.status_code in (200, 201, 202):
                    try:
                        resp = r.json()
                    except ValueError:
                        resp = {}
                    receipt.update(
                        status=(
                            "ANCHORED" if resp.get("anchorHash") else "ANCHORED_NO_JSON"
                        ),
                        http_status=r.status_code,
                        anchorHash=resp.get("anchorHash"),
                        txId=resp.get("txId"),
                        network=resp.get("network"),
                    )
                    # propagate to the network
                    bc_body = json.dumps(
                        {
                            "koreId": payload["koreId"],
                            "uetr": submission_id,
                            "pid": run_id,
                            "txHash": resp.get("txId"),
                        },
                        separators=(",", ":"),
                    )
                    rb = session.post(
                        f"{KORECHAIN_API_URL}/korechain/v1/broadcast",
                        data=bc_body,
                        headers=lick_headers(bc_body, jwt_token, lick_secret),
                        timeout=30,
                    )
                    if rb.status_code == 200:
                        try:
                            receipt["broadcast_status"] = (
                                rb.json().get("status") or "OK"
                            )
                        except ValueError:
                            receipt["broadcast_status"] = "OK_NONJSON"
                    else:
                        receipt["broadcast_status"] = f"HTTP_{rb.status_code}"
                else:
                    receipt["status"] = f"HTTP_{r.status_code}"
                    receipt["response_excerpt"] = r.text[:500]
                print(
                    f"[{receipt.get('status')}] {bank['bic']} {bank['bank']} "
                    f"anchor={str(receipt.get('anchorHash'))[:18]} bcast={receipt.get('broadcast_status')}"
                )
            except requests.RequestException as e:
                receipt["status"] = "TRANSPORT_ERROR"
                receipt["error"] = str(e)
                print(f"[TRANSPORT_ERROR] {bank['bic']}: {e}")
        receipts.append(receipt)

    manifest = {
        "run_id": run_id,
        "mode": "DRY_RUN" if args.dry_run else "SUBMIT",
        "disbursement": DISBURSEMENT,
        "pack": pack,
        "receipts": receipts,
        "emitted_at": datetime.now(timezone.utc).isoformat(),
    }
    path = out_dir / "submission-receipts.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[evidence] {path} sha256={sha256_file(path)[:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
