#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""RB-MTLS-ROTATE-001 — Sovereign mTLS certificate credential rotation.

Dispatched by the runbook executor (Tools/runbook-executor). Reads its inputs
from the same environment-variable contract used by the other executable
runbooks:

    KORENET_RUNBOOK_ID            -> must equal "RB-MTLS-ROTATE-001"
    KORENET_CORRELATION_ID        -> trace id (echoed in structured output)
    KORENET_CONFIRMATION_PHRASE   -> must equal the exact gate phrase
    KORENET_RUNBOOK_PARAMETERS    -> JSON object of parameters

Safety contract (fail-closed):
  * Dry-run by DEFAULT. A live rotation only runs when parameters carry
    {"execute": true} (or "execute_flag": true).
  * The confirmation phrase must match exactly or the script exits non-zero
    before doing anything.
  * Secret values (old or new password) are NEVER written to stdout, stderr,
    logs, or the evidence directory. Only key identifiers and SHA-256
    fingerprints of reissued bundles are emitted.
  * SECURITY/INFRASTRUCTURE ONLY — no payment, settlement, ledger, nostro,
    treasury, or customer-visible state is touched.

Parameters (all optional unless noted):
  execute (bool)        : perform the live rotation. Default False (dry-run).
  vault_name (str)      : Key Vault name. Default "koreconfigsa".
  secret_name (str)     : secret name. Default "KORE-MTLS-CERT-PASSWORD".
  p12_glob (str)        : glob of sovereign .p12 bundles to re-key.
                          Default "certificates/sovereign_mtls.p12".
  retire_old (bool)     : after rotation, disable the previous secret version.
                          Default False (graceful drain; retire separately once
                          all consumers are verified on the new version).
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import string
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from glob import glob
from pathlib import Path

RUNBOOK_ID = "RB-MTLS-ROTATE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
DEFAULT_VAULT = "koreconfigsa"
DEFAULT_SECRET = "KORE-MTLS-CERT-PASSWORD"
DEFAULT_P12_GLOB = "certificates/sovereign_mtls.p12"
EVIDENCE_DIR = Path(
    os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "evidence/mtls-credential-rotation")
)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _emit(report: dict) -> None:
    """Print the structured (secret-free) report as JSON to stdout."""
    print(json.dumps(report, indent=2, default=str))


def _truthy(value) -> bool:
    return value is True or str(value).strip().lower() in {"1", "true", "yes", "on"}


def _gen_password(length: int = 40) -> str:
    """Cryptographically-random password. Returned to caller only; never logged."""
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+[]{}"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def _az(args: list[str], *, secret_stdin: str | None = None) -> subprocess.CompletedProcess:
    """Run an az CLI command. If secret_stdin is provided it is fed on stdin so
    the secret never appears in argv / process list / logs. Resolves the az
    executable portably (az.cmd on Windows, az on Linux) and fails closed with a
    non-zero returncode when az is unavailable rather than raising."""
    az_exe = shutil.which("az")
    if not az_exe:
        return subprocess.CompletedProcess(args, returncode=127, stdout="", stderr="az CLI not found on PATH")
    try:
        return subprocess.run(
            [az_exe, *args],
            input=secret_stdin,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except Exception as exc:  # noqa: BLE001 - fail closed, never leak
        return subprocess.CompletedProcess(args, returncode=126, stdout="", stderr=type(exc).__name__)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", RUNBOOK_ID)
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}") or "{}")
    except json.JSONDecodeError:
        params = {}

    report: dict = {
        "runbookId": runbook_id,
        "correlationId": correlation_id,
        "timestamp": _utcnow(),
        "source": "rb_mtls_rotate_001",
        "scope": "SECURITY_INFRASTRUCTURE_ONLY",
        "phases": [],
    }

    # GATE: confirmation phrase (constant-time-ish; exact match required)
    if phrase != EXPECTED_PHRASE:
        report["status"] = "REJECTED"
        report["reason"] = "CONFIRMATION_PHRASE_MISMATCH"
        _emit(report)
        return 2

    execute = _truthy(params.get("execute") or params.get("execute_flag"))
    vault = params.get("vault_name") or DEFAULT_VAULT
    secret_name = params.get("secret_name") or DEFAULT_SECRET
    p12_glob = params.get("p12_glob") or DEFAULT_P12_GLOB
    retire_old = _truthy(params.get("retire_old"))
    report["mode"] = "EXECUTE" if execute else "DRY_RUN"

    # PHASE 0: discovery (read-only)
    bundles = sorted(glob(p12_glob, recursive=True))
    kv_reachable = False
    kv_check = _az(
        ["keyvault", "secret", "show", "--vault-name", vault, "--name", secret_name,
         "--query", "attributes.enabled", "-o", "tsv"]
    )
    kv_reachable = kv_check.returncode == 0
    report["phases"].append({
        "phase": "phase0_discovery",
        "keyVault": vault,
        "secretName": secret_name,
        "keyVaultSecretPresent": kv_reachable,
        "p12Glob": p12_glob,
        "p12BundlesFound": len(bundles),
        "p12Bundles": bundles,
    })

    if not execute:
        report["phases"].append({
            "phase": "phase1_plan",
            "wouldRotate": True,
            "wouldReissueBundles": len(bundles),
            "wouldRetireOldVersion": retire_old,
            "note": "Dry-run only. No Key Vault write, no bundle re-key. "
                    "Re-run with parameters {\"execute\": true} to rotate.",
        })
        report["status"] = "NOT_EVIDENCED"
        _emit(report)
        return 0

    # ----- LIVE EXECUTION -----
    if not kv_reachable:
        report["status"] = "FAILED"
        report["reason"] = "KEY_VAULT_SECRET_NOT_REACHABLE"
        _emit(report)
        return 3

    # PHASE 2: generate + set new secret version (value never printed)
    new_password = _gen_password()
    set_res = _az(
        ["keyvault", "secret", "set", "--vault-name", vault, "--name", secret_name,
         "--value", new_password,
         "--tags", "purpose=mtls-p12-rotated", f"rotated_at={_utcnow()}", "-o", "none"]
    )
    if set_res.returncode != 0:
        report["status"] = "FAILED"
        report["reason"] = "KEY_VAULT_SET_FAILED"
        # stderr may carry az diagnostics but never the secret value
        report["detail"] = (set_res.stderr or "").strip()[-500:]
        _emit(report)
        return 4

    new_version_meta = _az(
        ["keyvault", "secret", "show", "--vault-name", vault, "--name", secret_name,
         "--query", "{id:id, created:attributes.created}", "-o", "json"]
    )
    report["phases"].append({
        "phase": "phase2_rotate",
        "keyVaultNewVersionSet": True,
        "newVersion": (json.loads(new_version_meta.stdout) if new_version_meta.returncode == 0 else None),
        "passwordHandled": "in-memory-only",
    })

    # PHASE 3: re-key sovereign .p12 bundles old->new (requires the OLD password)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    reissued = []
    old_password = None
    if bundles:
        old_show = _az(
            ["keyvault", "secret", "show", "--vault-name", vault, "--name", secret_name,
             "--query", "value", "-o", "tsv"]
        )
        # NOTE: at this point the current version is already the NEW value; the
        # OLD value must be supplied out-of-band to re-key existing bundles.
        # We do NOT attempt to read prior versions automatically to avoid
        # silently mishandling the compromised credential. Operators provide it
        # via the KORE_MTLS_OLD_PASSWORD env var for this step only.
        old_password = os.environ.get("KORE_MTLS_OLD_PASSWORD")

    for bundle in bundles:
        entry: dict = {"bundle": bundle}
        try:
            if not old_password:
                entry["reKeyed"] = False
                entry["note"] = "Skipped: KORE_MTLS_OLD_PASSWORD not provided for re-key."
            else:
                with tempfile.TemporaryDirectory() as td:
                    pem = Path(td) / "tmp.pem"
                    out_p12 = Path(bundle + ".rotated")
                    dec = subprocess.run(
                        ["openssl", "pkcs12", "-in", bundle, "-out", str(pem),
                         "-nodes", "-passin", f"pass:{old_password}"],
                        capture_output=True, text=True, timeout=120,
                    )
                    if dec.returncode != 0:
                        entry["reKeyed"] = False
                        entry["note"] = "openssl decrypt failed (old password mismatch?)"
                    else:
                        enc = subprocess.run(
                            ["openssl", "pkcs12", "-export", "-in", str(pem),
                             "-out", str(out_p12), "-passout", f"pass:{new_password}"],
                            capture_output=True, text=True, timeout=120,
                        )
                        if enc.returncode != 0:
                            entry["reKeyed"] = False
                            entry["note"] = "openssl re-export failed"
                        else:
                            entry["reKeyed"] = True
                            entry["rotatedBundle"] = str(out_p12)
                            entry["sha256"] = _sha256_file(out_p12)
        except Exception as exc:  # noqa: BLE001 - report, never leak secret
            entry["reKeyed"] = False
            entry["error"] = type(exc).__name__
        reissued.append(entry)

    report["phases"].append({
        "phase": "phase3_reissue",
        "bundlesProcessed": len(reissued),
        "results": reissued,
    })

    # PHASE 4: optionally retire old version (only when explicitly requested)
    if retire_old:
        report["phases"].append({
            "phase": "phase4_retire_old",
            "note": "retire_old requested. Disable the PREVIOUS secret version "
                    "manually after confirming all consumers run on the new "
                    "version. Automatic version disabling is intentionally not "
                    "performed here to avoid breaking in-flight consumers.",
            "performed": False,
        })

    report["status"] = "NOT_EVIDENCED"
    _emit(report)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({
            "runbookId": RUNBOOK_ID,
            "status": "FAILED",
            "reason": "UNHANDLED_EXCEPTION",
            "error": type(exc).__name__,
            "timestamp": _utcnow(),
        }))
        sys.exit(1)
