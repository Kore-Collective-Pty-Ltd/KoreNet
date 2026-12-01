#!/usr/bin/env python3
"""Mint an RS256 approval envelope for runbooks_execute via Azure Key Vault.

Replicates the verifier's canonicalization exactly
(Tools/runbook-executor/src/approvalEnvelope.ts):
  - parametersSha256 = sha256hex(canonicalJSON(parameters))
  - signing payload  = canonicalJSON(envelope without signature)
  - signature        = RS256 (RSASSA-PKCS1-v1_5 over sha256(payload)),
                       minted by `az keyvault key sign --digest <b64 sha256>`

Envelope lifetime is capped at 300s by the verifier — mint immediately
before calling runbooks_execute.

Usage:
  python Scripts/mint_approval_envelope.py --runbook-id RB-SVC-ROLLOUT-RESTART-001 \
      --parameters '{"serviceId":"fabric-data",...}' \
      --reason "owner-approved rollout ceremony 2026-11-22" \
      --correlation-id <uuid> [--authority-id bryan-maiden] [--lifetime 240]

HARDENING (audit fix): this script no longer mints for ANY --runbook-id.
  - --runbook-id must appear in config/runbooks/approval-mint-allowlist.txt
    (derived from the config/runbooks registry; see
    Scripts/build_approval_mint_allowlist.py for the derivation rule).
  - --reason and --correlation-id are mandatory and recorded in the output.
  - Runbooks flagged disabledForExecution or movesMoney in their registry
    YAML additionally require --i-understand-money-movement.
  - WARNING: the minted envelope ASSERTS human authority
    ('sovereign-signer'). Key Vault RBAC is not a human signature. Mint only
    for legitimate, owner-authorised ceremonies.

Prints JSON: {"correlationId": ..., "reason": ..., "parameters": ...,
              "approvalEnvelope": {...}}
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import secrets
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    import yaml
except ImportError:  # registry flags cannot be verified -> fail closed
    yaml = None

VAULT = "koreconfigsa"
KEY = "rb-approval-bryan-maiden"
AUTHORITY_ID = "bryan-maiden"
AUTHORITY_ROLE = "sovereign-signer"
SOURCE_CHANNEL = "sovereign-quorum-approvals"

REPO_ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST_PATH = REPO_ROOT / "config" / "runbooks" / "approval-mint-allowlist.txt"
REGISTRY_DIR = REPO_ROOT / "config" / "runbooks"


def canonicalize(v) -> str:
    # Matches canonicalize() in approvalEnvelope.ts (sorted keys, JSON.stringify
    # semantics, undefined dropped). ASCII-only payloads assumed.
    if v is None or isinstance(v, bool) or isinstance(v, str):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    if isinstance(v, (int, float)):
        return json.dumps(v, separators=(",", ":"))
    if isinstance(v, list):
        return "[" + ",".join(canonicalize(x) for x in v) + "]"
    if isinstance(v, dict):
        parts = [
            json.dumps(k, ensure_ascii=False) + ":" + canonicalize(v[k])
            for k in sorted(v)
            if v[k] is not None
        ]
        return "{" + ",".join(parts) + "}"
    raise TypeError(f"unsupported canonical JSON value: {type(v)}")


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def kv_sign_digest(digest: bytes) -> str:
    b64 = base64.b64encode(digest).decode()
    cmd = (
        "az keyvault key sign "
        f"--vault-name {VAULT} --name {KEY} --algorithm RS256 "
        f'--digest "{b64}" --query signature -o tsv'
    )
    out = subprocess.run(
        cmd, shell=True, check=True, capture_output=True, text=True,
    )
    return out.stdout.strip()


def load_allowlist() -> set:
    """Runbook ids permitted to request an approval envelope (fail closed)."""
    if not ALLOWLIST_PATH.is_file():
        raise SystemExit(
            f"refusing: allowlist not found at {ALLOWLIST_PATH}; "
            "run Scripts/build_approval_mint_allowlist.py to generate it"
        )
    ids = set()
    for line in ALLOWLIST_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            ids.add(line.upper())
    if not ids:
        raise SystemExit(f"refusing: allowlist {ALLOWLIST_PATH} is empty")
    return ids


def _walk_scalars(o, acc):
    """Collect scalar fields from a parsed YAML doc; outermost wins."""
    if isinstance(o, dict):
        for k, v in o.items():
            acc.setdefault(k.lower(), v)
            _walk_scalars(v, acc)
    elif isinstance(o, list):
        for v in o:
            _walk_scalars(v, acc)


def _truthy(v) -> bool:
    return v is True or (isinstance(v, str) and v.lower() == "true")


def find_runbook_flags(runbook_id: str) -> dict:
    """Locate the registry YAML for runbook_id and return its posture flags.

    Matches on the runbookId field inside the file (cheap substring pre-filter,
    then full YAML parse). Fails closed: returns None if no registry entry can
    be found or parsed, so callers must refuse rather than guess.
    """
    if yaml is None:
        return None
    needle = runbook_id.lower()
    candidates = []
    try:
        files = sorted(REGISTRY_DIR.glob("*.yaml")) + sorted(
            REGISTRY_DIR.glob("*.yml")
        )
    except OSError:
        return None
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if needle in text.lower():
            candidates.append(path)
    # Prefer an exact runbookId field match; fall back to filename stem match.
    stem = runbook_id.lower()
    for path in candidates:
        try:
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        acc = {}
        _walk_scalars(doc, acc)
        rid = acc.get("runbookid")
        rid = rid if isinstance(rid, str) else path.stem
        if rid.strip().upper() == runbook_id.upper():
            return {
                "disabledForExecution": _truthy(acc.get("disabledforexecution"))
                or _truthy(acc.get("disabledforexecutionbydefault")),
                "movesMoney": _truthy(acc.get("movesmoney")),
            }
    for path in candidates:
        if path.stem.lower() == stem:
            try:
                doc = yaml.safe_load(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            acc = {}
            _walk_scalars(doc, acc)
            return {
                "disabledForExecution": _truthy(acc.get("disabledforexecution"))
                or _truthy(acc.get("disabledforexecutionbydefault")),
                "movesMoney": _truthy(acc.get("movesmoney")),
            }
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runbook-id", required=True)
    ap.add_argument("--parameters", required=True, help="exact parameters JSON for runbooks_execute")
    ap.add_argument("--reason", required=True,
                    help="human-readable justification recorded with the mint; required for audit")
    ap.add_argument("--correlation-id", required=True,
                    help="correlation id shared with runbooks_execute; required")
    ap.add_argument("--authority-id", default=AUTHORITY_ID)
    ap.add_argument("--lifetime", type=int, default=240, help="seconds; verifier max 300")
    ap.add_argument("--i-understand-money-movement", action="store_true",
                    help="required to mint for runbooks flagged movesMoney or disabledForExecution")
    args = ap.parse_args()

    runbook_id = args.runbook_id.strip().upper()
    if not runbook_id:
        raise SystemExit("refusing: --runbook-id is empty")
    if not args.reason.strip():
        raise SystemExit("refusing: --reason must be a non-empty justification")
    if not args.correlation_id.strip():
        raise SystemExit("refusing: --correlation-id must be a non-empty id")

    allowlist = load_allowlist()
    if runbook_id not in allowlist:
        raise SystemExit(
            f"refusing: {runbook_id} is not in {ALLOWLIST_PATH.name}; "
            "only registry-approved executable/ACTIVE runbooks may be minted"
        )

    flags = find_runbook_flags(runbook_id)
    if flags is None:
        raise SystemExit(
            f"refusing: cannot locate/parse registry YAML for {runbook_id}; "
            "posture flags unverifiable"
        )
    gated = flags["disabledForExecution"] or flags["movesMoney"]
    if gated and not args.i_understand_money_movement:
        which = [k for k, v in flags.items() if v]
        raise SystemExit(
            f"refusing: {runbook_id} is flagged {which} in the runbook registry; "
            "re-run with --i-understand-money-movement only if this ceremony "
            "is genuinely authorised to move money / override a disabled runbook"
        )

    print(
        "WARNING: the approval envelope minted by this script ASSERTS human "
        "authority ('sovereign-signer'). Key Vault RBAC is not a human "
        "signature; mint only for legitimate, owner-authorised ceremonies.",
        file=sys.stderr,
    )

    parameters = json.loads(args.parameters)
    correlation_id = args.correlation_id.strip()
    if "correlationId" in parameters:
        parameters["correlationId"] = correlation_id
    now = datetime.now(timezone.utc)
    issued_at = now
    expires_at = now + timedelta(seconds=min(args.lifetime, 290))
    nonce = secrets.token_urlsafe(24)

    unsigned = {
        "version": 1,
        "algorithm": "RS256",
        "authorityId": args.authority_id,
        "authorityRole": AUTHORITY_ROLE,
        "sourceChannel": SOURCE_CHANNEL,
        "runbookId": runbook_id,
        "correlationId": correlation_id,
        "parametersSha256": sha256_hex(canonicalize(parameters)),
        "nonce": nonce,
        "issuedAt": issued_at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{issued_at.microsecond // 1000:03d}Z",
        "expiresAt": expires_at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{expires_at.microsecond // 1000:03d}Z",
    }

    payload = canonicalize(unsigned)
    digest = hashlib.sha256(payload.encode("utf-8")).digest()
    unsigned["signature"] = kv_sign_digest(digest)

    print(json.dumps({
        "correlationId": correlation_id,
        "reason": args.reason.strip(),
        "parameters": parameters,
        "approvalEnvelope": unsigned,
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
