#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""RB-VZ-MTLS-CERT-REISSUE-001 — re-issue Vector Zulu's mTLS client cert.

Dispatched by the runbook executor (Tools/runbook-executor). Reads its inputs from
the standard environment-variable contract:

    KORENET_RUNBOOK_ID            -> must equal "RB-VZ-MTLS-CERT-REISSUE-001"
    KORENET_CORRELATION_ID        -> trace id (echoed in structured output)
    KORENET_CONFIRMATION_PHRASE   -> must equal the exact gate phrase
    KORENET_RUNBOOK_PARAMETERS    -> JSON object of parameters

Purpose:
  Vector Zulu's client certificate was mis-issued off a second, non-deployed
  "KoreNet mTLS CA G2" (SKI 37:19:FB:E4...). The api.korenet.cloud edge trusts a
  DIFFERENT G2 CA (SKI B9:91:59:F7...). This runbook re-issues VZ a client cert by
  signing VZ's own CSR off the DEPLOYED G2 CA, so the new cert chains to what the
  edge actually trusts.

Safety contract (fail-closed):
  * Dry-run by DEFAULT. A live signing only runs when parameters carry
    {"execute": true}.
  * The confirmation phrase must match exactly or the script exits non-zero
    before doing anything.
  * The CA (cert + key) is fetched from Azure Key Vault AT RUNTIME via `az`
    (workload identity). The CA private key is NEVER printed, logged, or written
    to the evidence output — only key identifiers and SHA-256 fingerprints of the
    PUBLIC signed cert are emitted.
  * HARD GUARD: the fetched CA's Subject Key Identifier MUST equal the expected
    deployed G2 CA SKI (default B9:91:59:F7...). If it does not, the runbook
    refuses to sign (prevents re-issuing off the wrong CA again).
  * We only SIGN VZ's supplied CSR. We never generate or hold VZ's private key.
  * SECURITY / INFRASTRUCTURE ONLY — no payment, settlement, ledger, nostro,
    treasury, or customer-visible state. movesMoney=false, setsCustomerVisible=false.

Parameters:
  execute (bool)     : perform the live signing. Default False (dry-run).
  csr (str)          : REQUIRED for execute — path to VZ's CSR PEM (VZ supplies it).
  days (int)         : cert validity in days. Default 365.
  vault_name (str)   : Key Vault name. Default "koreconfigsa".
  ca_cert_secret (str): REQUIRED for execute — Key Vault secret holding the DEPLOYED
                        G2 CA certificate (PEM). No default is guessed (fail-closed).
  ca_key_secret (str) : REQUIRED for execute — Key Vault secret holding the DEPLOYED
                        G2 CA private key (PEM). No default is guessed (fail-closed).
  expected_ca_ski (str): expected deployed CA SKI guard. Default the B9:91:59:F7 CA.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-VZ-MTLS-CERT-REISSUE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
DEFAULT_VAULT = "koreconfigsa"
DEFAULT_EXPECTED_SKI = "B9:91:59:F7:4C:8D:57:C4:E9:EB:E2:92:4A:AC:00:22:91:C8:07:FE"

EVIDENCE_DIR = Path(
    os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "evidence/vz-mtls-cert-reissue")
)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _emit(report: dict) -> None:
    print(json.dumps(report, indent=2, default=str))


def _truthy(value) -> bool:
    return value is True or str(value).strip().lower() in {"1", "true", "yes", "on"}


def _openssl(args: list[str], stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["openssl", *args], input=stdin, capture_output=True, text=True)


def _cert_ski(pem_path: str) -> str | None:
    p = _openssl(["x509", "-in", pem_path, "-noout", "-ext", "subjectKeyIdentifier"])
    if p.returncode != 0:
        p = _openssl(["x509", "-in", pem_path, "-noout", "-text"])
    m = re.search(r"([0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){15,})", p.stdout or "")
    return m.group(1).upper() if m else None


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    corr = os.environ.get("KORENET_CORRELATION_ID", "")
    rid = os.environ.get("KORENET_RUNBOOK_ID", "")
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}") or "{}")
    except json.JSONDecodeError as exc:
        _emit({"runbookId": RUNBOOK_ID, "correlationId": corr, "status": "FAILED",
               "reason": f"parameters not valid JSON: {exc}", "timestamp": _utcnow()})
        return 2

    if rid != RUNBOOK_ID:
        _emit({"runbookId": RUNBOOK_ID, "correlationId": corr, "status": "REJECTED",
               "reason": f"runbook id mismatch: got '{rid}'", "timestamp": _utcnow()})
        return 3
    if phrase != EXPECTED_PHRASE:
        _emit({"runbookId": RUNBOOK_ID, "correlationId": corr, "status": "REJECTED",
               "reason": "confirmation phrase mismatch", "timestamp": _utcnow()})
        return 4

    execute = _truthy(params.get("execute", False))
    days = int(params.get("days", 365))
    vault = str(params.get("vault_name", DEFAULT_VAULT))
    csr = params.get("csr")
    ca_cert_secret = params.get("ca_cert_secret")
    ca_key_secret = params.get("ca_key_secret")
    expected_ski = str(params.get("expected_ca_ski", DEFAULT_EXPECTED_SKI)).upper()

    report = {
        "runbookId": RUNBOOK_ID,
        "correlationId": corr,
        "mode": "APPLY" if execute else "DRY-RUN",
        "movesMoney": False,
        "setsCustomerVisible": False,
        "vault": vault,
        "expectedCaSki": expected_ski,
        "timestamp": _utcnow(),
    }

    # --- DRY-RUN: validate inputs + report the plan; NEVER touch the CA key ---
    if not execute:
        report["status"] = "DRY-RUN"
        checks = {}
        checks["csr_provided"] = bool(csr)
        if csr and Path(str(csr)).is_file():
            v = _openssl(["req", "-in", str(csr), "-noout", "-verify"])
            checks["csr_valid"] = v.returncode == 0
            subj = _openssl(["req", "-in", str(csr), "-noout", "-subject"])
            checks["csr_subject"] = (subj.stdout or "").strip()
        elif csr:
            checks["csr_valid"] = False
            checks["csr_note"] = "csr path not found on disk"
        checks["ca_cert_secret_provided"] = bool(ca_cert_secret)
        checks["ca_key_secret_provided"] = bool(ca_key_secret)
        report["checks"] = checks
        report["plan"] = (
            "With execute=true: fetch CA cert+key from Key Vault, HARD-GUARD that the "
            f"CA SKI == {expected_ski}, sign the supplied CSR for {days} days, verify the "
            "new cert chains to the CA, and emit ONLY the public cert path + SHA-256 "
            "fingerprint. The CA private key is never printed or persisted to evidence."
        )
        _emit(report)
        return 0

    # --- EXECUTE: fail-closed on any missing required input ---
    missing = [k for k, v in (("csr", csr), ("ca_cert_secret", ca_cert_secret),
                              ("ca_key_secret", ca_key_secret)) if not v]
    if missing:
        report["status"] = "REJECTED"
        report["reason"] = f"execute=true requires: {', '.join(missing)} (no defaults are guessed)"
        _emit(report)
        return 5
    if not Path(str(csr)).is_file():
        report["status"] = "REJECTED"
        report["reason"] = f"CSR path not found: {csr}"
        _emit(report)
        return 6

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        ca_cert = os.path.join(tmp, "ca.pem")
        ca_key = os.path.join(tmp, "ca.key")  # sensitive; tmp only, never emitted
        # Fetch CA material from Key Vault via az (workload identity at runtime).
        for secret, out in ((ca_cert_secret, ca_cert), (ca_key_secret, ca_key)):
            dl = subprocess.run(
                ["az", "keyvault", "secret", "download", "--vault-name", vault,
                 "--name", str(secret), "--file", out],
                capture_output=True, text=True,
            )
            if dl.returncode != 0:
                report["status"] = "FAILED"
                report["reason"] = f"Key Vault download failed for secret '{secret}' (stderr suppressed)"
                _emit(report)
                return 7

        # HARD GUARD: the CA must be the deployed one.
        actual_ski = _cert_ski(ca_cert)
        report["fetchedCaSki"] = actual_ski
        if actual_ski != expected_ski:
            report["status"] = "REJECTED"
            report["reason"] = (
                f"CA SKI guard failed: fetched {actual_ski} != expected {expected_ski}. "
                "Refusing to sign off a non-deployed CA."
            )
            _emit(report)
            return 8

        # Sign VZ's CSR off the deployed CA.
        out_cert = str(EVIDENCE_DIR / f"vector-zulu-client-{datetime.now(timezone.utc):%Y%m%d%H%M%S}.crt")
        serial = os.path.join(tmp, "ca.srl")
        sign = _openssl([
            "x509", "-req", "-in", str(csr),
            "-CA", ca_cert, "-CAkey", ca_key, "-CAcreateserial", "-CAserial", serial,
            "-days", str(days), "-sha256", "-out", out_cert,
        ])
        if sign.returncode != 0:
            report["status"] = "FAILED"
            report["reason"] = "openssl signing failed (CA key material suppressed from output)"
            _emit(report)
            return 9

        verify = _openssl(["verify", "-CAfile", ca_cert, out_cert])
        report["signedCertPath"] = out_cert
        report["signedCertSha256"] = _sha256_file(out_cert)
        report["chainVerified"] = verify.returncode == 0
        report["status"] = "COMPLETED" if verify.returncode == 0 else "FAILED"
        report["delivery"] = (
            "Deliver the PUBLIC signed cert above to VZ via the secure provisioning "
            "channel (never inside a welcome zip). VZ keeps its own private key."
        )
        _emit(report)
        return 0 if verify.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
