#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Execute RB-KORENET-GO-LIVE-PROD-001 - KoreNet production go-live gate."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import base64
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

RUNBOOK_ID = "RB-KORENET-GO-LIVE-PROD-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
PLAN_DIR = "korenet_go_live_prod_001"


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    return default


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def http_json(
    method: str,
    url: str,
    *,
    bearer_token: Optional[str] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if bearer_token:
        headers["Authorization"] = f"Bearer {bearer_token}"
    req = Request(url, method=method, headers=headers, data=b"")
    with urlopen(req, timeout=timeout) as response:
        body = response.read().decode("utf-8")
        if not body.strip():
            return {"status": response.status}
        parsed = json.loads(body)
        if isinstance(parsed, dict):
            return parsed
        return {"status": response.status, "body": parsed}


def jwt_key_bytes(secret: str) -> bytes:
    if secret.startswith("base64:"):
        return base64.b64decode(secret[len("base64:") :])
    return secret.encode("utf-8")


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def derive_key_id(secret: str) -> str:
    return b64url(hashlib.sha256(jwt_key_bytes(secret)).digest()[:8])


def mint_service_jwt() -> str:
    secret = (
        os.getenv("KORENET_JWT_SECRET")
        or os.getenv("JWT__SecretKey")
        or os.getenv("JwtValidation__SecretKey")
        or os.getenv("JWT_SECRET")
    )
    if not secret:
        raise RuntimeError(
            "No JWT secret in environment. Set JWT__SecretKey or KORENET_API_BEARER_TOKEN."
        )
    issuer = os.getenv("JwtValidation__Issuer") or os.getenv("JWT__Issuer") or "korenet.cloud"
    audience = os.getenv("JwtValidation__Audience") or os.getenv("JWT__Audience") or "api.korenet.cloud"
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT", "kid": derive_key_id(secret)}
    payload = {
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "kors-golive-service",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "kors-golive-service",
        "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": "superadmin",
        "service": "kors-golive",
        "auth_time": str(now),
        "iat": now,
        "nbf": now,
        "exp": now + 3600,
        "iss": issuer,
        "aud": audience,
    }
    signing_input = f"{b64url(json.dumps(header, separators=(',', ':')).encode())}.{b64url(json.dumps(payload, separators=(',', ':')).encode())}"
    signature = hmac.new(jwt_key_bytes(secret), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{b64url(signature)}"


def resolve_bearer_token(explicit: Optional[str] = None) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    for env_name in ("JWT_BEARER", "KORENET_API_BEARER_TOKEN", "KORENET_BEARER_TOKEN"):
        bearer = os.getenv(env_name)
        if bearer and bearer.strip():
            return bearer.strip()
    return mint_service_jwt()


def check_pnr_status(pnr_base_url: str, bearer_token: Optional[str]) -> Dict[str, Any]:
    base = pnr_base_url.rstrip("/")
    url = f"{base}/api/v1/pnr/go-live/status"
    try:
        status = http_json("GET", url, bearer_token=bearer_token, timeout=30)
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        return {
            "reachable": False,
            "allowed": False,
            "reason": "PNR_PREFLIGHT_HTTP_ERROR",
            "detail": f"HTTP {exc.code}: {detail}",
        }
    except URLError as exc:
        return {
            "reachable": False,
            "allowed": False,
            "reason": "PNR_PREFLIGHT_NETWORK_ERROR",
            "detail": str(exc.reason),
        }

    state = status.get("state") or status.get("State")
    kill_switch = status.get("killSwitchArmed")
    if kill_switch is None:
        kill_switch = status.get("KillSwitchArmed")

    # PNR reports Armed as enum int 1 (or string "Armed"/"1"); match the
    # canonical encoding accepted by rb_master_sovereign_armable_001.gate_pnr.
    armed = state == 1 or str(state).strip().lower() in ("armed", "1")
    allowed = armed and kill_switch is False
    return {
        "reachable": True,
        "allowed": allowed,
        "state": state,
        "killSwitchArmed": kill_switch,
        "rawStatus": status,
    }


def invoke_golive_stage(
    golive_base_url: str,
    stage: str,
    bearer_token: Optional[str],
) -> Dict[str, Any]:
    base = golive_base_url.rstrip("/")
    url = f"{base}/{stage}"
    try:
        payload = http_json("POST", url, bearer_token=bearer_token, timeout=600)
        return {"stage": stage, "ok": True, "response": payload}
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:2000]
        return {
            "stage": stage,
            "ok": False,
            "httpStatus": exc.code,
            "detail": detail,
        }
    except URLError as exc:
        return {"stage": stage, "ok": False, "detail": str(exc.reason)}


def invoke_golive_execute(
    golive_base_url: str,
    bearer_token: Optional[str],
) -> Dict[str, Any]:
    """Dispatch the detached KORS go-live pipeline and poll execute/status
    until a terminal state. The pipeline intentionally outlives the dispatch
    request — a proxy/client timeout must never cancel a sovereign run, so
    POST /execute returns 202 + runId and the terminal state (with the final
    report) is read back via GET /execute/status."""
    base = golive_base_url.rstrip("/")
    try:
        start = http_json("POST", f"{base}/execute", bearer_token=bearer_token, timeout=120)
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:2000]
        return {"stage": "execute", "ok": False, "httpStatus": exc.code, "detail": detail}
    except URLError as exc:
        return {"stage": "execute", "ok": False, "detail": str(exc.reason)}

    # Backward compatibility: a synchronous implementation may return the
    # report inline instead of 202 + runId.
    run_id = start.get("runId") or start.get("run_id")
    if not run_id:
        return {"stage": "execute", "ok": True, "response": start, "mode": "inline"}

    status_url = f"{base}/execute/status?runId={run_id}"
    deadline = time.time() + int(os.getenv("GOLIVE_EXECUTE_TIMEOUT_SECONDS", "1500"))
    poll_secs = max(5, int(os.getenv("GOLIVE_EXECUTE_POLL_SECONDS", "30")))

    while time.time() < deadline:
        time.sleep(poll_secs)
        try:
            state = http_json("GET", status_url, bearer_token=bearer_token, timeout=60)
        except (HTTPError, URLError) as exc:
            continue
        status = str(state.get("status") or "").upper()
        if status == "RUNNING":
            continue
        if status in ("SUCCEEDED", "COMPLETED"):
            return {
                "stage": "execute",
                "ok": True,
                "response": state,
                "runId": run_id,
                "mode": "detached",
            }
        return {
            "stage": "execute",
            "ok": False,
            "runId": run_id,
            "status": status or "UNKNOWN",
            "detail": state.get("error") or json.dumps(state)[:2000],
        }

    return {
        "stage": "execute",
        "ok": False,
        "runId": run_id,
        "status": "RUNNING",
        "detail": (
            "Go-live pipeline still RUNNING past the dispatcher window "
            f"({os.getenv('GOLIVE_EXECUTE_TIMEOUT_SECONDS', '1500')}s); runId={run_id} — "
            "detached execution continues server-side; collect terminal state "
            "via GET /api/v1/golive/execute/status."
        ),
    }


def main() -> int:
    repo_root = Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parents[1]))
    writable_root = Path(
        os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR", repo_root / "deployments" / "sovereign_evidence")
    )
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    runbook_id = os.getenv("KORENET_RUNBOOK_ID", RUNBOOK_ID)
    confirmation_phrase = os.getenv("KORENET_CONFIRMATION_PHRASE", "")

    if runbook_id != RUNBOOK_ID:
        raise RuntimeError(f"Unexpected runbook id: {runbook_id}")

    if confirmation_phrase != EXPECTED_CONFIRMATION:
        raise RuntimeError("Confirmation phrase mismatch in dispatcher script")

    parameters_raw = os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        parameters = json.loads(parameters_raw)
        if not isinstance(parameters, dict):
            raise ValueError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    except Exception as exc:
        raise RuntimeError(f"Invalid KORENET_RUNBOOK_PARAMETERS: {exc}") from exc

    dry_run = parse_bool(parameters.get("dryRun") or parameters.get("dry_run"), False)
    require_pnr = parse_bool(parameters.get("requirePnrCheck") or parameters.get("require_pnr_check"), False)
    skip_pnr = parse_bool(parameters.get("skipPnrCheck") or parameters.get("skip_pnr_check"), False)

    repo_evidence_root = repo_root / "deployments" / "sovereign_evidence" / PLAN_DIR
    runbook_plan_path = repo_evidence_root / "runbook_plan.json"
    runbook_request_path = repo_evidence_root / "runbook_registration_request.json"

    if not runbook_plan_path.exists() or not runbook_request_path.exists():
        raise RuntimeError(f"Required runbook artifacts missing under {repo_evidence_root}")

    runbook_plan = load_json(runbook_plan_path)
    runbook_request = load_json(runbook_request_path)

    api_base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
    golive_base = os.getenv("GOLIVE_API_URL", "https://kors-golive.korenet.cloud/api/v1/golive")
    pnr_base = os.getenv("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
    bearer_token = resolve_bearer_token(
        os.getenv("KORENET_API_BEARER_TOKEN") or os.getenv("KORENET_BEARER_TOKEN")
    )

    pnr_token = os.getenv("PNR_PREFLIGHT_TOKEN")
    pnr_result: Dict[str, Any] = {
        "skipped": True,
        "allowed": True,
        "reason": "delegated_to_runbook_executor_gate",
    }
    if require_pnr and not skip_pnr:
        pnr_result = check_pnr_status(pnr_base, pnr_token or bearer_token)
        if not pnr_result.get("allowed"):
            raise RuntimeError(
                f"PNR preflight blocked execution: {pnr_result.get('reason', 'unknown')} "
                f"({pnr_result.get('detail', '')})"
            )

    validate_result: Dict[str, Any]
    execute_result: Optional[Dict[str, Any]] = None
    overall_status = "VALIDATED"

    validate_result = invoke_golive_stage(golive_base, "validate", bearer_token)
    if not validate_result.get("ok"):
        raise RuntimeError(
            f"KORS validate failed: {validate_result.get('detail', validate_result)}"
        )

    if dry_run:
        note = "Dry run completed. KORS validate succeeded; execute stage skipped."
    else:
        execute_result = invoke_golive_execute(golive_base, bearer_token)
        if not execute_result.get("ok"):
            overall_status = "EXECUTE_HALTED"
            note = (
                "KORS Section 1 validate succeeded; execute stage halted fail-closed. "
                f"Detail: {execute_result.get('detail', execute_result)}"
            )
        else:
            overall_status = "COMPLETED"
            note = "Production go-live pipeline executed via KORS validate + execute."

    exec_seed = f"{RUNBOOK_ID}|{correlation_id}|{overall_status}"
    exec_id = hashlib.sha256(exec_seed.encode("utf-8")).hexdigest()[:16].upper()
    execution_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    evidence_root = writable_root / PLAN_DIR
    out_dir = evidence_root / "executions" / f"exec_{execution_stamp}_{exec_id}"
    out_dir.mkdir(parents=True, exist_ok=True)

    execution_summary = {
        "success": overall_status == "COMPLETED",
        "status": overall_status,
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "execId": exec_id,
        "timestamp": now_utc_iso(),
        "operation": runbook_plan.get("operation"),
        "title": runbook_request.get("runbook", {}).get("title"),
        "dryRun": dry_run,
        "pnrPreflight": pnr_result,
        "korsValidate": validate_result,
        "korsExecute": execute_result,
        "parameters": parameters,
        "note": note,
        "auditTrail": [
            {
                "timestamp": now_utc_iso(),
                "action": "EXECUTE_APPROVED" if overall_status == "COMPLETED" else (
                    "VALIDATED_DRY_RUN" if dry_run else "EXECUTE_HALTED"
                ),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "outcome": overall_status,
                "detail": note,
            }
        ],
    }

    summary_path = out_dir / "execution_summary.json"
    summary_path.write_text(json.dumps(execution_summary, indent=2), encoding="utf-8")

    # stdout is captured by the executor's spawnSync with a 1MB maxBuffer —
    # the terminal-state payload (full report + markdown) can exceed that and
    # get the child SIGKILLed after the work is already done. Keep stdout
    # bounded; the full-fidelity record lives in execution_summary.json.
    print(json.dumps({
        k: execution_summary[k]
        for k in (
            "success", "status", "runbookId", "correlationId", "execId",
            "timestamp", "operation", "title", "dryRun", "note",
        )
        if k in execution_summary
    }, indent=2))
    return 0 if overall_status in ("COMPLETED", "VALIDATED") else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"success": False, "error": str(exc), "runbookId": RUNBOOK_ID}), file=sys.stderr)
        raise SystemExit(1) from exc
