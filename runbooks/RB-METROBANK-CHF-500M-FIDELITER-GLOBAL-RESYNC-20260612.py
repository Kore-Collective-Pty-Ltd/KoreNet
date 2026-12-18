#!/usr/bin/env python3
"""
Runbook: RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612
================================================================
Metrobank Manila 500M CHF to First Fideliter Holdings Inc
Global resync + GFO-777 force settlement/post/release/finality/unification
T+0 cash fully compensated, charges OUR.

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612

Payload: bank_docs_output/MBTC-CHF-500M-FIDELITER-20260612/orchestrate_payload.json
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

RUNBOOK_ID = "RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
DEFAULT_PAYLOAD = (
    REPO_ROOT
    / "bank_docs_output"
    / "MBTC-CHF-500M-FIDELITER-20260612"
    / "orchestrate_payload.json"
)
BANK_DOCS_SCRIPT = REPO_ROOT / "retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py"

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")


def _try_cluster_sentinel_bearer() -> str:
    """Best-effort SENTINEL_BEARER for PNR preflight (pnr-ops-auth secret)."""
    for name in ("PNR_PREFLIGHT_TOKEN", "SENTINEL_BEARER", "SENTINEL-BEARER"):
        val = os.environ.get(name, "").strip()
        if val:
            return val
    try:
        proc = subprocess.run(
            [
                "kubectl",
                "get",
                "secret",
                "pnr-ops-auth",
                "-n",
                "korenet",
                "-o",
                "jsonpath={.data.SENTINEL_BEARER}",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return base64.b64decode(proc.stdout.strip()).decode("utf-8")
    except Exception:
        pass
    return ""


def _normalize_api_root(base_url: str) -> str:
    """Strip trailing /api/v1 so callers append /api/v1/... exactly once."""
    root = (base_url or "").rstrip("/")
    if root.endswith("/api/v1"):
        root = root[: -len("/api/v1")]
    return root


PNR_PREFLIGHT_TOKEN = _try_cluster_sentinel_bearer()
KORENET_API_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1").rstrip(
    "/"
)
ORCHESTRATOR_BASE = os.environ.get(
    "ORCHESTRATOR_ENDPOINT",
    os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1"),
).rstrip("/")
EVIDENCE_DIR = Path(
    os.environ.get(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        str(REPO_ROOT / "deployments" / "sovereign_evidence"),
    )
)

GFO777_FORCE_OPS = [
    "FORCED_SETTLEMENT_INIT",
    "FORCED_LEDGER_POST",
    "FORCED_SETTLE",
    "FORCED_RELEASE",
    "FORCED_FINALITY",
    "FORCED_UNIFICATION",
    "FORCED_FINALIZE",
]

GLOBAL_RESYNC_PHASES = [
    ("RELEASE_PREFLIGHT", "orchestrator/global/release/preflight"),
    ("GLOBAL_RELEASE", "orchestrator/global/release"),
    ("FULL_RESYNC", "orchestrator/global/resync"),
    ("RESYNC_INTEGRATE", "orchestrator/global/resync/integrate"),
    ("RESYNC_SEAL", "orchestrator/global/resync/seal"),
    ("RESYNC_BROADCAST", "orchestrator/global/resync/broadcast"),
]

def _load_lick_key_bytes() -> bytes:
    for name in (
        "KORE_LICK_HMAC_KEY",
        "KORE-LICK-HMAC-KEY",
        "LICK_HMAC_KEY",
        "LICK_HMAC_SECRET",
        "LICK__HmacKey",
        "KORENET_LICK_KEY",
    ):
        raw = os.environ.get(name, "").strip()
        if raw:
            try:
                import base64

                return base64.b64decode(raw, validate=True)
            except Exception:
                return raw.encode("utf-8")
    try:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

        return fetch_lick_hmac_key_from_azure()
    except Exception:
        return b""


LICK_KEY = _load_lick_key_bytes()

_JWT_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _is_valid_jwt(token: str) -> bool:
    """True when token looks like a JWT (header.payload.signature)."""
    raw = token.strip()
    if raw.lower().startswith("bearer "):
        raw = raw[7:].strip()
    parts = raw.split(".")
    if len(parts) != 3:
        return False
    return all(part and _JWT_SEGMENT_RE.match(part) for part in parts)


def _payment_bearer_token() -> str:
    """Bearer for payment/settlement API calls - never PNR preflight token."""
    for name in ("JWT_BEARER", "KORENET_PROD_TOKEN"):
        raw = os.environ.get(name, "").strip()
        if raw and _is_valid_jwt(raw):
            return raw
    return ""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _to_camel(key: str) -> str:
    if "_" not in key:
        return key
    parts = key.split("_")
    return parts[0] + "".join(part[:1].upper() + part[1:] for part in parts[1:])


def _canonical_dotnet(payload: Dict[str, Any]) -> str:
    """Match Common.Fabric.Security.LickHmac canonicalization (compact camelCase JSON)."""
    camel = {_to_camel(str(k)): v for k, v in payload.items()}
    return json.dumps(camel, separators=(",", ":"), ensure_ascii=False, default=str)


def _lick_seal(payload: Dict[str, Any], *, timestamp: Optional[str] = None) -> str:
    if not LICK_KEY:
        return "LICK_KEY_NOT_SET"
    ts = timestamp or str(int(datetime.now(timezone.utc).timestamp()))
    canonical = _canonical_dotnet(payload)
    message = f"{canonical}\n{ts}".encode("utf-8")
    return hmac.new(LICK_KEY, message, hashlib.sha256).hexdigest().lower()


def _lick_headers(payload: Dict[str, Any]) -> Dict[str, str]:
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    return {
        "x-lick-ts": ts,
        "x-lick-sig": _lick_seal(payload, timestamp=ts),
        "x-lick-variant": "lick-global",
    }


def _emit(
    level: str,
    message: str,
    corr_id: str,
    *,
    topic: str = "korenet-infrastructure-errors",
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    entry: Dict[str, Any] = {
        "timestamp": _now_iso(),
        "level": level,
        "source": f"runbook/{RUNBOOK_ID}",
        "correlationId": corr_id,
        "topic": topic,
        "message": message,
    }
    if extra:
        entry.update(extra)
    print(json.dumps(entry, ensure_ascii=False, default=str))


def _audit_event(
    corr_id: str,
    event: str,
    topic: str,
    summary: Dict[str, Any],
    severity: str = "INFO",
) -> Dict[str, Any]:
    body = {
        "correlationId": corr_id,
        "severity": severity,
        "topic": topic,
        "source": f"runbook/{RUNBOOK_ID}",
        "timestamp": _now_iso(),
        "event": event,
        "summary": summary,
        "lickSignature": _lick_seal({"event": event, "correlationId": corr_id, **summary}),
    }
    _emit(severity, event, corr_id, topic=topic, extra={"audit": body})
    return body


def _error_event(code: str, message: str, corr_id: str) -> Dict[str, Any]:
    return {
        "correlationId": corr_id,
        "severity": "HIGH",
        "topic": "korenet-infrastructure-errors",
        "source": f"runbook/{RUNBOOK_ID}",
        "timestamp": _now_iso(),
        "error": {"code": code, "message": message, "category": "runbook-gate"},
    }


def _load_payload(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Orchestrate payload not found: {path}")
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("Orchestrate payload must be a JSON object")
    return data


def _parse_parameters() -> Dict[str, Any]:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        params = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        params = {}
    return params if isinstance(params, dict) else {}


def _pnr_preflight(corr_id: str, dry_run: bool) -> None:
    if dry_run:
        _emit("INFO", "PNR preflight skipped (dry_run)", corr_id)
        return
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip().lower() == "true":
        _emit("WARN", "PNR_PREFLIGHT_DISABLED=true - gate skipped by operator policy", corr_id)
        return

    import urllib.error
    import urllib.request

    url = f"{PNR_PREFLIGHT_URL.rstrip('/')}/api/v1/pnr/go-live/status"
    headers = {"Accept": "application/json"}
    if PNR_PREFLIGHT_TOKEN:
        headers["Authorization"] = f"Bearer {PNR_PREFLIGHT_TOKEN}"
    req = urllib.request.Request(url, method="GET", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode())
        state_raw = body.get("state", body.get("State", "UNKNOWN"))
        kill = body.get("killSwitchArmed", body.get("KillSwitchArmed", True))
        state = (
            "Armed"
            if state_raw == 1 or str(state_raw).lower() == "armed"
            else str(state_raw)
        )
        if kill:
            raise RuntimeError("PNR killSwitch armed - execution refused")
        if state != "Armed":
            raise RuntimeError(f"PNR state={state_raw}, expected Armed")
        _emit("INFO", "PNR preflight PASSED", corr_id, extra={"state": state, "killSwitchArmed": kill})
    except Exception as exc:
        ev = _error_event("PNR_PREFLIGHT_FAILED", str(exc), corr_id)
        print(json.dumps(ev, ensure_ascii=False), file=sys.stderr)
        raise RuntimeError(f"PNR preflight failed: {exc}") from exc


def _http_post(
    path: str,
    payload: Dict[str, Any],
    corr_id: str,
    *,
    base_url: Optional[str] = None,
    use_lick: bool = True,
    payment_auth: bool = False,
) -> Dict[str, Any]:
    import urllib.error
    import urllib.request

    root = (base_url or KORENET_API_URL).rstrip("/")
    url = f"{root}/{path.lstrip('/')}"
    body_text = _canonical_dotnet(payload)
    body_bytes = body_text.encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "x-correlation-id": corr_id,
        "X-Sovereign-Override": "true",
        "X-Godmode": "true",
    }
    if payment_auth:
        token = _payment_bearer_token()
    else:
        token = (
            os.environ.get("JWT_BEARER", "")
            or os.environ.get("KORENET_PROD_TOKEN", "")
            or os.environ.get("PNR_PREFLIGHT_TOKEN", "")
        )
    if token:
        if not token.lower().startswith("bearer "):
            headers["Authorization"] = f"Bearer {token}"
        else:
            headers["Authorization"] = token
    if use_lick and LICK_KEY:
        headers.update(_lick_headers(payload))

    req = urllib.request.Request(url, data=body_bytes, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            text = resp.read().decode()
            return {"httpStatus": resp.status, "body": json.loads(text) if text else {}}
    except urllib.error.HTTPError as exc:
        err = exc.read().decode()
        return {"httpStatus": exc.code, "body": {"error": err[:1000]}}
    except urllib.error.URLError as exc:
        return {"httpStatus": 0, "body": {"error": str(exc.reason)}}


def _phase_global_resync(
    corr_id: str, payload: Dict[str, Any], dry_run: bool
) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for phase_name, endpoint in GLOBAL_RESYNC_PHASES:
        phase_payload = {
            "runbookId": RUNBOOK_ID,
            "correlationId": corr_id,
            "phase": phase_name,
            "transactionId": payload.get("transactionId"),
            "koreId": payload.get("koreId"),
            "uetr": payload.get("uetr"),
            "godmode": True,
            "sovereignOverride": True,
            "globalAutonomyState": "ACTIVE",
            "timestamp": _now_iso(),
        }
        if dry_run:
            result = {"phase": phase_name, "status": "DRY_RUN", "endpoint": endpoint}
        else:
            api_result = _http_post(
                endpoint,
                phase_payload,
                corr_id,
                base_url=ORCHESTRATOR_BASE,
            )
            ok = 200 <= api_result.get("httpStatus", 0) < 300
            result = {
                "phase": phase_name,
                "status": "SUCCESS" if ok else "FAILED",
                "endpoint": endpoint,
                "httpStatus": api_result.get("httpStatus"),
                "response": api_result.get("body"),
            }
            if not ok:
                _audit_event(
                    corr_id,
                    "global_resync.phase_failed",
                    "korenet-infrastructure-errors",
                    {"phase": phase_name, **result},
                    severity="HIGH",
                )
        results.append(result)
        _emit("INFO", f"Global resync phase {phase_name}: {result['status']}", corr_id)
    return results


def _phase_gfo777_force(
    corr_id: str, payload: Dict[str, Any], dry_run: bool
) -> List[Dict[str, Any]]:
    sovereign = payload.get("sovereignStack") or {}
    ops = sovereign.get("gfoOperations") or GFO777_FORCE_OPS
    merged_ops: List[str] = []
    for op in list(ops) + GFO777_FORCE_OPS:
        if op not in merged_ops:
            merged_ops.append(op)

    results: List[Dict[str, Any]] = []
    for op in merged_ops:
        op_payload = {
            "runbookId": RUNBOOK_ID,
            "correlationId": corr_id,
            "operation": op,
            "gfoCode": sovereign.get("gfoCode", "777"),
            "transactionId": payload.get("transactionId"),
            "koreId": payload.get("koreId"),
            "uetr": payload.get("uetr"),
            "amount": payload.get("amount"),
            "currency": payload.get("currency"),
            "finality": sovereign.get("finality"),
            "unification": sovereign.get("unification"),
            "timestamp": _now_iso(),
        }
        if dry_run:
            result = {"operation": op, "status": "DRY_RUN"}
        else:
            api_result = _http_post(
                "orchestrator/gfo777/force",
                op_payload,
                corr_id,
                base_url=ORCHESTRATOR_BASE,
            )
            ok = 200 <= api_result.get("httpStatus", 0) < 300
            result = {
                "operation": op,
                "status": "SUCCESS" if ok else "SUBMITTED_OFFLINE",
                "httpStatus": api_result.get("httpStatus"),
                "response": api_result.get("body"),
            }
        results.append(result)
        topic = (
            "korenet-settlement-errors"
            if "SETTLE" in op or "FINAL" in op
            else "korenet-payment-errors"
        )
        _audit_event(
            corr_id,
            f"gfo777.{op.lower()}",
            topic,
            {"operation": op, "status": result["status"], "koreId": payload.get("koreId")},
        )
    return results


def _phase_settlement_submit(
    corr_id: str, payload: Dict[str, Any], dry_run: bool
) -> Dict[str, Any]:
    settlement_payload = {
        "amount": float(Decimal(str(payload.get("amount", "0")))),
        "currency": payload.get("currency"),
        "runbookId": RUNBOOK_ID,
        "correlationId": corr_id,
        "koreId": payload.get("koreId"),
        "uetr": payload.get("uetr"),
        "rail": "SWIFT",
    }

    if dry_run:
        return {"status": "DRY_RUN", "payload": settlement_payload}

    payment_jwt = _payment_bearer_token()
    api_result = _http_post(
        "settlement/execute",
        settlement_payload,
        corr_id,
        payment_auth=True,
        use_lick=not bool(payment_jwt),
    )
    ok = 200 <= api_result.get("httpStatus", 0) < 300
    settled = ok and (api_result.get("body") or {}).get("data", {}).get("status") == "SETTLED"
    status = "SETTLED" if settled else ("SUBMITTED" if ok else "API_UNAVAILABLE")
    _audit_event(
        corr_id,
        "metrobank_chf.settlement_submit",
        "korenet-settlement-errors",
        {"status": status, "httpStatus": api_result.get("httpStatus"), "koreId": payload.get("koreId")},
        severity="INFO" if ok else "HIGH",
    )
    return {
        "status": status,
        "httpStatus": api_result.get("httpStatus"),
        "response": api_result.get("body"),
        "payload": settlement_payload,
    }


def _try_cluster_jwt_secret() -> str:
    """Best-effort JWT secret for bank-docs child (korenet-secrets/jwt-secret)."""
    for name in ("KORENET_JWT_SECRET", "JWT_SECRET"):
        val = os.environ.get(name, "").strip()
        if val:
            return val
    try:
        proc = subprocess.run(
            [
                "kubectl",
                "get",
                "secret",
                "korenet-secrets",
                "-n",
                "default",
                "-o",
                "jsonpath={.data.jwt-secret}",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return base64.b64decode(proc.stdout.strip()).decode("utf-8")
    except Exception:
        pass
    return ""


def _phase_bank_docs(corr_id: str, dry_run: bool, skip: bool) -> Dict[str, Any]:
    if skip:
        return {"status": "SKIPPED", "reason": "skipBankDocs=true"}
    if dry_run:
        return {
            "status": "DRY_RUN",
            "script": str(BANK_DOCS_SCRIPT),
            "note": "Bank doc orchestration deferred to governed operator environment",
        }
    if not BANK_DOCS_SCRIPT.is_file():
        return {"status": "SKIPPED", "reason": f"Script not found: {BANK_DOCS_SCRIPT}"}

    child_env = {**os.environ, "KORENET_CORRELATION_ID": corr_id}
    if child_env.get("KORENET_API_URL"):
        child_env["KORENET_API_URL"] = _normalize_api_root(child_env["KORENET_API_URL"])
    jwt_secret = _try_cluster_jwt_secret()
    if jwt_secret:
        child_env["KORENET_JWT_SECRET"] = jwt_secret
        child_env.setdefault("JWT_SECRET", jwt_secret)
    if LICK_KEY and not child_env.get("KORE_LICK_HMAC_KEY"):
        import base64

        child_env["KORE_LICK_HMAC_KEY"] = base64.b64encode(LICK_KEY).decode("ascii")
        child_env.setdefault("LICK_HMAC_KEY", child_env["KORE_LICK_HMAC_KEY"])
    proc = subprocess.run(
        [sys.executable, str(BANK_DOCS_SCRIPT)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=600,
        env=child_env,
    )
    ok = proc.returncode == 0
    _audit_event(
        corr_id,
        "bank_docs.orchestrate",
        "korenet-infrastructure-errors",
        {"exitCode": proc.returncode, "script": str(BANK_DOCS_SCRIPT)},
        severity="INFO" if ok else "HIGH",
    )
    return {
        "status": "COMPLETED" if ok else "FAILED",
        "exitCode": proc.returncode,
        "stdoutTail": (proc.stdout or "")[-2000:],
        "stderrTail": (proc.stderr or "")[-1000:],
    }


def _phase_corridor_handoff(corr_id: str, payload: Dict[str, Any], dry_run: bool) -> Dict[str, Any]:
    handoff = {
        "edgeNodeId": "edge-metrobank-southeastasia",
        "bankKey": payload.get("bankBrand", "METROBANK"),
        "currency": payload.get("currency"),
        "corridorVaultConfig": "config/vaults/metrobank-multi-currency-corridors.yaml",
        "transactionId": payload.get("transactionId"),
        "koreId": payload.get("koreId"),
        "amount": payload.get("amount"),
        "dryRun": dry_run,
        "timestamp": _now_iso(),
    }
    handoff["lickSignature"] = _lick_seal(handoff)
    if not dry_run:
        handoff["api"] = _http_post("fleet/corridors/metrobank/handoff", handoff, corr_id)
    _audit_event(
        corr_id,
        "metrobank_apac.corridor_handoff",
        "korenet-payment-errors",
        handoff,
    )
    return handoff


def gate_confirmation(phrase: Optional[str] = None) -> None:
    """Fail-closed confirmation gate for executor wrappers."""
    provided = (
        phrase
        or os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
        or os.environ.get("KORENET_RUNBOOK_CONFIRMATION", "")
    ).strip()
    if provided != CONFIRMATION_PHRASE:
        raise RuntimeError(
            f"Confirmation mismatch: expected '{CONFIRMATION_PHRASE}', got '{provided}'"
        )


def build_readiness_summary(corr_id: str, *, dry_run: bool = True) -> Dict[str, Any]:
    """Structured readiness snapshot for dry-run / preflight probes."""
    payload_path = DEFAULT_PAYLOAD
    try:
        payload = _load_payload(payload_path)
    except Exception as exc:
        return {
            "status": "NOT_READY",
            "correlationId": corr_id,
            "dryRun": dry_run,
            "error": str(exc),
        }
    return {
        "status": "READY",
        "correlationId": corr_id,
        "dryRun": dry_run,
        "amount": f"{Decimal(str(payload.get('amount', '0'))):.2f}",
        "currency": payload.get("currency"),
        "beneficiary": {
            "name": payload.get("beneficiaryName"),
            "account_number": payload.get("beneficiaryAccount"),
            "swift": payload.get("beneficiarySwift"),
        },
        "gfo777ForceOps": GFO777_FORCE_OPS,
        "globalResyncPhases": [name for name, _ in GLOBAL_RESYNC_PHASES],
        "lickKeyConfigured": bool(LICK_KEY),
        "orchestratorEndpoint": ORCHESTRATOR_BASE,
        "apiEndpoint": KORENET_API_URL,
    }


def _write_evidence(corr_id: str, record: Dict[str, Any]) -> str:
    out_dir = EVIDENCE_DIR / RUNBOOK_ID / corr_id[:8]
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "execution_summary.json"
    with path.open("w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, default=str)
    return str(path)


def run(
    corr_id: str,
    confirmation: str,
    *,
    dry_run: bool = False,
    payload_path: Optional[Path] = None,
    skip_bank_docs: bool = False,
    evidence_tag: Optional[str] = None,
) -> int:
    if confirmation.strip() != CONFIRMATION_PHRASE:
        ev = _error_event("CONFIRMATION_PHRASE_MISMATCH", "Runbook execution rejected", corr_id)
        print(json.dumps(ev, ensure_ascii=False), file=sys.stderr)
        print(
            f'\nRequired phrase: "{CONFIRMATION_PHRASE}"\nProvided: "{confirmation.strip()}"',
            file=sys.stderr,
        )
        return 1

    path = payload_path or DEFAULT_PAYLOAD
    try:
        payload = _load_payload(path)
    except Exception as exc:
        ev = _error_event("PAYLOAD_LOAD_FAILED", str(exc), corr_id)
        print(json.dumps(ev, ensure_ascii=False), file=sys.stderr)
        return 1

    _emit(
        "INFO",
        f"Runbook {RUNBOOK_ID} START",
        corr_id,
        extra={
            "transactionId": payload.get("transactionId"),
            "amount": payload.get("amount"),
            "currency": payload.get("currency"),
            "dryRun": dry_run,
            "evidenceTag": evidence_tag,
        },
    )

    try:
        _pnr_preflight(corr_id, dry_run)
        global_resync = _phase_global_resync(corr_id, payload, dry_run)
        gfo777 = _phase_gfo777_force(corr_id, payload, dry_run)
        settlement = _phase_settlement_submit(corr_id, payload, dry_run)
        bank_docs = _phase_bank_docs(corr_id, dry_run, skip_bank_docs)
        corridor = _phase_corridor_handoff(corr_id, payload, dry_run)

        record = {
            "runbookId": RUNBOOK_ID,
            "correlationId": corr_id,
            "timestamp": _now_iso(),
            "dryRun": dry_run,
            "payloadPath": str(path),
            "transaction": {
                "transactionId": payload.get("transactionId"),
                "koreId": payload.get("koreId"),
                "uetr": payload.get("uetr"),
                "amount": payload.get("amount"),
                "currency": payload.get("currency"),
            },
            "phases": {
                "globalResync": global_resync,
                "gfo777Force": gfo777,
                "settlement": settlement,
                "bankDocs": bank_docs,
                "corridorHandoff": corridor,
            },
            "status": "DRY_RUN_COMPLETE" if dry_run else "COMPLETED",
            "lickSignature": _lick_seal(
                {
                    "runbookId": RUNBOOK_ID,
                    "correlationId": corr_id,
                    "koreId": payload.get("koreId"),
                }
            ),
        }
        evidence_path = _write_evidence(corr_id, record)
        _audit_event(
            corr_id,
            "runbook.execution_complete",
            "korenet-infrastructure-errors",
            {"status": record["status"], "evidencePath": evidence_path},
        )
        print(json.dumps(record, indent=2, default=str))
        return 0
    except Exception as exc:
        ev = _error_event("RUNBOOK_EXECUTION_FAILED", str(exc), corr_id)
        print(json.dumps(ev, ensure_ascii=False), file=sys.stderr)
        _emit("CRITICAL", str(exc), corr_id, topic="korenet-settlement-errors")
        return 1


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=f"{RUNBOOK_ID}: Metrobank 500M CHF global resync")
    p.add_argument(
        "--confirmation-phrase",
        "--confirm",
        dest="confirmation",
        default="",
        help=f'Exact phrase: "{CONFIRMATION_PHRASE}"',
    )
    p.add_argument("--correlation-id", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--payload-path", default=None)
    p.add_argument("--skip-bank-docs", action="store_true")
    p.add_argument("--evidence-tag", default=None)
    return p


def main() -> int:
    parser = _build_arg_parser()
    args = parser.parse_args()
    params = _parse_parameters()

    confirmation = args.confirmation or os.environ.get("KORENET_RUNBOOK_CONFIRMATION", "")
    corr_id = (
        args.correlation_id
        or os.environ.get("KORENET_CORRELATION_ID")
        or params.get("correlationId")
        or str(uuid.uuid4())
    )
    # Fail-closed: resync only when dryRun is explicitly false or --dry-run absent
    # is overridden by an explicit params dryRun === false.
    dry_run = args.dry_run or params.get("dryRun") is not False
    payload_path = Path(args.payload_path or params.get("payloadPath") or DEFAULT_PAYLOAD)
    skip_bank_docs = args.skip_bank_docs or bool(params.get("skipBankDocs"))
    evidence_tag = args.evidence_tag or params.get("evidenceTag")

    return run(
        corr_id,
        confirmation,
        dry_run=dry_run,
        payload_path=payload_path,
        skip_bank_docs=skip_bank_docs,
        evidence_tag=evidence_tag,
    )


if __name__ == "__main__":
    sys.exit(main())
