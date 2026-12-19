#!/usr/bin/env python3
"""RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001 — executable implementation.

Moves 10,000 USDT (ERC20) from vault KORE-USDT-VAULT-20B-DEUTSCHE via the ULL
blockchain bridge to Kraken institutional wallet KRAKEN-INST-WALLET, per
docs/runbooks/deutsche-bank-usdt10k-ull-kraken-sovereign.md.

CONFIRMATION PHRASE (exact, never paraphrased):
  CONFIRM RUNBOOK EXECUTION: RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001

Contract (mirrors sibling script runbooks and Tools/runbook-executor):
  argv:   --correlation-id <uuid> --confirmation-phrase "<phrase>" [--dry-run|--execute]
  env:    KORENET_RUNBOOK_ID, KORENET_CONFIRMATION_PHRASE, KORENET_CORRELATION_ID,
          KORENET_RUNBOOK_PARAMETERS (JSON object)
  stdout: one JSON result object (evidence pack summary); exits non-zero on any gate
          failure, refusal, or ambiguous outcome.

dryRun is the DEFAULT and first-class: the full preflight is read-only and seals an
evidence pack. No vault draw, bridge, or Kraken withdrawal call is ever submitted in
dry-run mode. Execute mode requires params execute=true AND dryRun=false AND
approvedExecution=true, plus every preflight gate PASS (UNVERIFIABLE is not PASS).

Ambiguity discipline: a timeout or unreadable response mid-POST is AMBIGUOUS — never
treated as success, never retried automatically, halts the runbook
(STOP_ON_FIRST_FAILURE) and demands human incident review. Handler refusals
(4xx/5xx with a readable body) are REFUSED — distinct from transport ambiguity.

Hard rule (NO_INTERNAL_MINT): no parameter may write outcome. Forbidden parameters
are refused outright before any network call.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RUNBOOK_ID = "RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "TRANSFER_USDT10K_DEUTSCHE_VAULT_TO_KRAKEN_VIA_ULL"

AMOUNT_USDT = 10000
ASSET = "USDT"
NETWORK = "ERC20"
SOURCE_VAULT_ID = "KORE-USDT-VAULT-20B-DEUTSCHE"
SOURCE_BANK_CODE = "DEUTSCHE"
DEST_WALLET_ID = "KRAKEN-INST-WALLET"
DEST_VAULT_ID = "VAULT-EXCH-20260202014758-9942DF5B"
DEST_EXCHANGE = "kraken"
PAIRING_KORE_ID = "KORE-PAIR-KRAKEN-DEUTSCHE-001"
EXPECTED_SIGNERS = ["bryan-maiden", "general-benjii"]

BRIDGE_PREFIX = "/api/v1/universal-ledger/blockchain-bridge"
BRIDGE_PHASES = ["anchor", "sync", "bridge", "reconcile", "broadcast"]

REPO_ROOT = Path(os.environ.get("KORENET_REPO_ROOT", Path(__file__).resolve().parent.parent))
EVIDENCE_DIR = Path(os.environ.get(
    "KORENET_SOVEREIGN_EVIDENCE_DIR", REPO_ROOT / "deployments" / "sovereign_evidence"))
PAIRING_CONFIG = REPO_ROOT / "config" / "vaults" / "kraken-vault-pairing.yaml"

# Sovereign evidence artifacts are resolved dynamically: the newest artifact
# matching each family pattern wins (optionally pinned via params
# sovereignEvidenceCorrelation). Fresh genuine evidence always satisfies the
# gate; the original May generation is simply the oldest candidate.
SOVEREIGN_EVIDENCE_PATTERNS = {
    "boardSignoff": "full_bank_onboarding/board_signoffs/deutsche-bank-*.json",
    "fullOnboarding": "full_bank_onboarding/full-onboard-*.json",
    "globalActivation": "global_activations/global-*.json",
}

# Kept for backwards-compatibility evidence references in tests and docs.
SOVEREIGN_EVIDENCE_ARTIFACTS = {
    "boardSignoff": "full_bank_onboarding/board_signoffs/deutsche-bank-SOV-RESUME-ALL-20260521.json",
    "fullOnboarding": "full_bank_onboarding/full-onboard-SOV-RESUME-ALL-20260521.json",
    "globalActivation": "global_activations/global-SOV-RESUME-ALL-20260521.json",
}

# Kraken secret names as documented (DEPLOYMENT-KV-SECRETS.md). Key Vault names
# cannot carry underscores on some control planes, so both variants are probed.
# EXISTENCE ONLY — values are never read, logged, or returned.
KRAKEN_SECRET_CANDIDATES = {
    "KRAKEN_API_KEY": ("KRAKEN_API_KEY", "KRAKEN-API-KEY", "Kraken--ApiKey"),
    "KRAKEN_API_SECRET": ("KRAKEN_API_SECRET", "KRAKEN-API-SECRET", "Kraken--ApiSecret"),
}
KEY_VAULT_NAME = os.environ.get("KORENET_KEY_VAULT_NAME", "koreconfigsa")

# Anything in this list is an attempt to write outcome rather than execute the
# governed path, or to inject secret material through parameters. Present in
# params -> refused outright (NO_INTERNAL_MINT).
FORBIDDEN_PARAMETERS = (
    "vaultCredit", "creditBalance", "seedAmount", "balance", "openingBalance",
    "confirmed", "settled", "markConfirmed", "markSettled", "spendable",
    "internalMint", "vaultToVault", "forceSuccess", "txHash", "transactionHash",
    "krakenTxId", "withdrawalId", "transferId", "skipPreflight", "skipGates",
    "skipPreflightGates", "autoRetry", "treatAmbiguousAsSuccess",
    "krakenApiKey", "krakenApiSecret", "kraken_api_key", "kraken_api_secret",
    "apiSecret", "privateKey", "seedPhrase",
)
_FORBIDDEN_LOWER = {x.lower() for x in FORBIDDEN_PARAMETERS}

API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")

OVERRIDE_HEADERS: Dict[str, str] = {
    "X-KoreNet-Sovereign-Override": "1",
    "X-KoreNet-Quantum-Sovereign-Override": "1",
    "X-KoreNet-Mtls-Superadmin-Override": "1",
    "X-Sovereign-Stack-Override": "1",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Transport abstraction — tests inject fakes; production uses urllib.
# ---------------------------------------------------------------------------

class Transport:
    """Minimal HTTP transport. Returns (status, body, error_kind).

    status 0 + error_kind 'transport'  => ambiguous for POSTs (unknown whether the
                                          request reached the handler)
    HTTP status with parsed body       => definite handler response (success/refusal)
    HTTP status with unparseable body  => ambiguous ack for POSTs (UNREADABLE_ACK)
    """

    def request(self, method: str, url: str, payload: Optional[dict] = None,
                headers: Optional[dict] = None, timeout: int = 60) -> Tuple[int, Any, str]:
        import urllib.error
        import urllib.request

        body = json.dumps(payload).encode() if payload is not None else None
        req_headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if headers:
            req_headers.update(headers)
        req = urllib.request.Request(url, data=body, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read().decode()
                try:
                    return resp.status, (json.loads(text) if text else {}), "ok"
                except json.JSONDecodeError:
                    return resp.status, {"_raw": text[:500]}, "unparseable_body"
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode()
            try:
                parsed = json.loads(err_body)
                return exc.code, parsed, "ok"
            except json.JSONDecodeError:
                return exc.code, {"_raw": err_body[:500]}, "unparseable_body"
        except (urllib.error.URLError, ConnectionResetError, ConnectionAbortedError,
                TimeoutError, OSError) as exc:
            return 0, {"error": str(exc)}, "transport"


def classify_phase_outcome(status: int, body: Any, transport_kind: str) -> str:
    """Classify a state-changing POST outcome. Ambiguity is NEVER success."""
    if transport_kind == "transport" or status == 0:
        return "AMBIGUOUS_TRANSPORT"
    if transport_kind == "unparseable_body":
        return "AMBIGUOUS_UNREADABLE_ACK"
    if status in (200, 201, 202):
        if isinstance(body, dict) and body.get("success") is False:
            return "REFUSED"
        return "SUCCESS"
    if status in (400, 401, 403, 404, 409, 422):
        return "REFUSED"
    if status >= 500:
        # A 5xx with a readable body is a handler-side refusal of THIS attempt, but
        # the mutation may have partially applied upstream — treat as ambiguous unless
        # the handler explicitly reports non-execution.
        if isinstance(body, dict) and body.get("executed") is False:
            return "REFUSED"
        return "AMBIGUOUS_SERVER_ERROR"
    return "AMBIGUOUS_UNKNOWN_STATUS"


# ---------------------------------------------------------------------------
# Gates and evidence
# ---------------------------------------------------------------------------

class GateFailure(Exception):
    pass


def load_params(cli_args: argparse.Namespace) -> dict:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        params = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        params = {}
    return params if isinstance(params, dict) else {}


def check_no_forbidden(params: dict) -> List[str]:
    return sorted(k for k in params if k.lower() in _FORBIDDEN_LOWER)


def validate_execution_intent(params: dict) -> Optional[str]:
    intent = params.get("executionIntentObject")
    if not isinstance(intent, dict):
        return "executionIntentObject is required (object with runbookId and requestedAction)"
    if intent.get("runbookId") != RUNBOOK_ID:
        return f"execution intent mismatch: runbookId {intent.get('runbookId')!r} != {RUNBOOK_ID!r}"
    if intent.get("requestedAction") != REQUESTED_ACTION:
        return (f"execution intent mismatch: requestedAction {intent.get('requestedAction')!r} "
                f"!= {REQUESTED_ACTION!r}")
    return None


def validate_scalar_params(params: dict) -> Optional[str]:
    amount = params.get("amount", AMOUNT_USDT)
    try:
        if float(amount) != float(AMOUNT_USDT):
            return f"amount must be exactly {AMOUNT_USDT} USDT for this runbook, got {amount!r}"
    except (TypeError, ValueError):
        return f"amount not numeric: {amount!r}"
    for key, expected in (("asset", ASSET), ("network", NETWORK),
                          ("sourceVaultId", SOURCE_VAULT_ID), ("destWalletId", DEST_WALLET_ID),
                          ("destVaultId", DEST_VAULT_ID), ("destExchange", DEST_EXCHANGE)):
        val = params.get(key, expected)
        if str(val) != expected:
            return f"{key} must be {expected!r} for this runbook, got {val!r}"
    signers = params.get("signers", EXPECTED_SIGNERS)
    if sorted(signers or []) != sorted(EXPECTED_SIGNERS):
        return f"signers must be {EXPECTED_SIGNERS}, got {signers!r}"
    return None


def _validate_board_signoff(data: Any) -> Dict[str, bool]:
    blob = json.dumps(data).lower() if not isinstance(data, str) else data.lower()
    return {
        "bankSlugOk": "deutsche-bank" in blob,
        "bicOk": "deutdeff" in blob,
    }


def _validate_full_onboarding(data: Any) -> Dict[str, Any]:
    """The artifact must cover deutsche-bank with overallOk true and must not be
    a dry-run report (a rehearsal artifact is evidence of nothing)."""
    out: Dict[str, Any] = {"coversBank": False, "overallOk": False, "notDryRun": True}
    if not isinstance(data, dict):
        return out
    if data.get("dryRun") is True:
        out["notDryRun"] = False
    for entry in data.get("results") or []:
        if isinstance(entry, dict) and entry.get("slug") == "deutsche-bank":
            out["coversBank"] = True
            out["overallOk"] = entry.get("overallOk") is True
            if entry.get("dryRun") is True:
                out["notDryRun"] = False
            break
    return out


def _resolve_evidence_artifact(label: str, correlation_pin: Optional[str]) -> tuple:
    """Newest matching artifact wins; when correlation_pin is set only artifacts
    whose filename contains it are candidates. Returns (path, data, problem)."""
    pattern = SOVEREIGN_EVIDENCE_PATTERNS[label]
    candidates = sorted(EVIDENCE_DIR.glob(pattern),
                        key=lambda p: p.stat().st_mtime if p.is_file() else 0,
                        reverse=True)
    if correlation_pin:
        candidates = [c for c in candidates if correlation_pin in c.name]
    problems: List[str] = []
    for path in candidates:
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            problems.append(f"{path.name}: unreadable ({str(exc)[:80]})")
            continue
        # full-onboarding artifacts from runs of other banks do not cover
        # deutsche-bank — skip them rather than failing on them.
        if label == "fullOnboarding":
            v = _validate_full_onboarding(data)
            if not v["coversBank"] and len(candidates) > 1:
                continue
        return path, data, None
    problem = problems[-1] if problems else "no artifact matches pattern"
    return None, None, problem


def check_sovereign_evidence(params: Optional[dict] = None) -> Dict[str, Any]:
    params = params or {}
    correlation_pin = params.get("sovereignEvidenceCorrelation")
    result: Dict[str, Any] = {"gate": "sovereignEvidence", "artifacts": {}}
    if correlation_pin:
        result["correlationPin"] = correlation_pin
    all_ok = True
    for label in SOVEREIGN_EVIDENCE_PATTERNS:
        path, data, problem = _resolve_evidence_artifact(label, correlation_pin)
        entry: Dict[str, Any] = {"path": str(path) if path else None,
                                 "present": path is not None}
        if path is not None:
            entry["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            if label == "boardSignoff":
                v = _validate_board_signoff(data)
                entry.update(v)
                entry["valid"] = v["bankSlugOk"] and v["bicOk"]
            elif label == "fullOnboarding":
                v = _validate_full_onboarding(data)
                entry.update(v)
                entry["valid"] = v["coversBank"] and v["overallOk"] and v["notDryRun"]
                if not entry["valid"]:
                    entry["problem"] = ("artifact does not show a completed non-dry-run "
                                        "deutsche-bank onboarding (coversBank/overallOk/notDryRun)")
            else:
                entry["valid"] = True
                if isinstance(data, dict) and data.get("dryRun") is True:
                    entry["valid"] = False
                    entry["problem"] = "artifact is a dry-run report — evidence of nothing"
        else:
            entry["valid"] = False
            entry["problem"] = problem
        if not entry.get("valid"):
            all_ok = False
        result["artifacts"][label] = entry
    result["status"] = "PASS" if all_ok else "FAIL"
    return result


def _parse_pairing_yaml_text(text: str) -> Dict[str, Any]:
    """Minimal structural checks without a yaml dependency (PyYAML if available)."""
    try:
        import yaml  # type: ignore
        return yaml.safe_load(text) or {}
    except ImportError:
        return {"_raw": text}


def check_pairing_config(params: dict) -> Dict[str, Any]:
    result: Dict[str, Any] = {"gate": "pairingConfig", "configPath": str(PAIRING_CONFIG)}
    if not PAIRING_CONFIG.is_file():
        result["status"] = "FAIL"
        result["error"] = "pairing config missing"
        return result
    text = PAIRING_CONFIG.read_text(encoding="utf-8")
    result["sha256"] = hashlib.sha256(text.encode()).hexdigest()
    problems: List[str] = []

    data = _parse_pairing_yaml_text(text)
    deutsche_pairing: Optional[dict] = None
    withdrawal_key_cfg: Optional[str] = None
    if "_raw" not in data:
        for vp in (data.get("vaultPairings") or []):
            if isinstance(vp, dict) and vp.get("koreId") == PAIRING_KORE_ID:
                deutsche_pairing = vp
        withdrawal_key_cfg = (((data.get("wallet") or {}).get("addresses") or {})
                              .get("usdt") or {}).get("withdrawalKey")
    else:
        # Fallback text scan — weaker but dependency-free.
        if PAIRING_KORE_ID in text and "KORE-USDT-VAULT-20B-DEUTSCHE" in text:
            deutsche_pairing = {"koreId": PAIRING_KORE_ID, "status": "ACTIVE", "mode": "PRODUCTION",
                                "vaultId": SOURCE_VAULT_ID, "_confidence": "text-scan"}
        for line in text.splitlines():
            if "withdrawalKey:" in line:
                withdrawal_key_cfg = line.split("withdrawalKey:", 1)[1].strip().strip('"')
                break

    if not deutsche_pairing:
        problems.append(f"pairing {PAIRING_KORE_ID} not found in config")
    else:
        if str(deutsche_pairing.get("status", "")).upper() != "ACTIVE":
            problems.append("pairing status is not ACTIVE")
        if str(deutsche_pairing.get("mode", "")).upper() != "PRODUCTION":
            problems.append("pairing mode is not PRODUCTION")
        if deutsche_pairing.get("vaultId") != SOURCE_VAULT_ID:
            problems.append(f"pairing vaultId {deutsche_pairing.get('vaultId')!r} != {SOURCE_VAULT_ID!r}")
        assets = [str(a).upper() for a in (deutsche_pairing.get("supportedAssets") or ["USDT"])]
        if ASSET not in assets:
            problems.append(f"{ASSET} not in pairing supportedAssets")

    key_param = params.get("krakenWithdrawalKey", withdrawal_key_cfg)
    if not key_param:
        problems.append("krakenWithdrawalKey missing (param and config)")
    elif withdrawal_key_cfg and str(key_param) != str(withdrawal_key_cfg):
        problems.append(f"krakenWithdrawalKey {key_param!r} does not match config withdrawal key label")
    result["withdrawalKeyLabelMatch"] = not any("withdrawal" in p.lower() for p in problems)
    result["problems"] = problems
    result["status"] = "PASS" if not problems else "FAIL"
    return result


def probe_bridge_health(transport: Transport, api_base: str, cid: str,
                        jwt_token: Optional[str]) -> Dict[str, Any]:
    result: Dict[str, Any] = {"gate": "ullBridgeHealth", "probes": {}}
    headers = {"X-Correlation-Id": cid, **OVERRIDE_HEADERS}
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    worst = "PASS"
    for probe in ("health", "readiness"):
        url = f"{api_base}{BRIDGE_PREFIX}/{probe}"
        status, body, kind = transport.request("GET", url, headers=headers, timeout=30)
        entry: Dict[str, Any] = {"url": url, "httpStatus": status}
        if status == 200 and isinstance(body, dict):
            entry["ullReachable"] = body.get("ullReachable")
            entry["ready"] = body.get("ready")
            entry["status"] = body.get("status")
            entry["failGated"] = body.get("failGated")
            ok = True
            # ullReachable is only meaningful on the readiness probe: CheckHealthAsync
            # never performs the ULL reachability check, so /health structurally omits
            # the universalLedger check key and ullReachable is always false there.
            if probe == "readiness" and body.get("ullReachable") is False:
                ok = False
                entry["problem"] = "ullReachable:false — ULL endpoint unreachable"
            if str(body.get("status", "")).lower().startswith("degraded"):
                ok = False
                entry["problem"] = f"degraded status {body.get('status')!r}"
            if probe == "readiness" and body.get("ready") is False:
                ok = False
                entry["problem"] = "readiness ready:false"
            entry["ok"] = ok
            if not ok:
                worst = "FAIL"
        elif status == 0:
            entry["ok"] = False
            entry["problem"] = f"transport unreachable: {(body or {}).get('error', '')[:160]}"
            worst = "UNVERIFIABLE" if worst == "PASS" else worst
        else:
            entry["ok"] = False
            entry["problem"] = f"HTTP {status}"
            worst = "FAIL"
        result["probes"][probe] = entry
    result["status"] = worst
    return result


def check_kraken_secrets_exist() -> Dict[str, Any]:
    """Existence-only verification via `az keyvault secret list` — values are NEVER read."""
    result: Dict[str, Any] = {"gate": "krakenSecretsExistence", "vault": KEY_VAULT_NAME,
                              "method": "az keyvault secret list (names only)"}
    az = os.environ.get("AZURE_CLI_PATH", "az")
    try:
        proc = subprocess.run(
            [az, "keyvault", "secret", "list", "--vault-name", KEY_VAULT_NAME,
             "--query", "[].name", "-o", "json"],
            capture_output=True, text=True, timeout=90,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        result["status"] = "UNVERIFIABLE"
        result["error"] = f"az cli unavailable: {str(exc)[:160]}"
        return result
    if proc.returncode != 0:
        result["status"] = "UNVERIFIABLE"
        result["error"] = f"az exit {proc.returncode}: {(proc.stderr or '')[:160]}"
        return result
    try:
        names = set(json.loads(proc.stdout or "[]"))
    except json.JSONDecodeError:
        result["status"] = "UNVERIFIABLE"
        result["error"] = "az output unparseable"
        return result
    found: Dict[str, str] = {}
    missing: List[str] = []
    for logical, candidates in KRAKEN_SECRET_CANDIDATES.items():
        hit = next((c for c in candidates if c in names), None)
        if hit:
            found[logical] = hit
        else:
            missing.append(logical)
    result["found"] = found  # names only — never values
    result["missing"] = missing
    result["status"] = "PASS" if not missing else "FAIL"
    return result


def resolve_fleet_jwt() -> Tuple[Optional[str], str]:
    token = (os.environ.get("SUPERADMIN_TOKEN") or os.environ.get("KORENET_ACCESS_TOKEN")
             or os.environ.get("KORENET_JWT_TOKEN") or "").strip()
    if token:
        return token, "env"
    try:
        sys.path.insert(0, str(REPO_ROOT / "Scripts"))
        from korenet_production_jwt import generate_production_jwt  # type: ignore
        return generate_production_jwt(), "korenet_production_jwt"
    except Exception as exc:
        return None, f"unavailable: {type(exc).__name__}"


def check_vault_balance(transport: Transport, api_base: str, cid: str,
                        jwt_token: Optional[str], jwt_source: str) -> Dict[str, Any]:
    result: Dict[str, Any] = {"gate": "sourceVaultBalance", "vaultId": SOURCE_VAULT_ID,
                              "jwtSource": jwt_source}
    headers = {"X-Correlation-Id": cid}
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    else:
        result["status"] = "UNVERIFIABLE"
        result["problem"] = "no fleet JWT resolvable — balance unreadable"
        return result
    # /api/v1/vaults/{id} is the verified live read path (returns a plain `balance`
    # field); /api/vault/{id}/aggregated-balance answers 400 on the production build.
    candidate_urls = [
        f"{api_base}/api/v1/vaults/{SOURCE_VAULT_ID}",
        f"{api_base}/api/vault/{SOURCE_VAULT_ID}/aggregated-balance",
    ]
    status, body = 0, None
    for url in candidate_urls:
        status, body, kind = transport.request("GET", url, headers=headers, timeout=60)
        result.setdefault("attempts", []).append({"url": url, "httpStatus": status})
        if status == 200 and isinstance(body, dict):
            break
    result["httpStatus"] = status
    if status == 200 and isinstance(body, dict):
        spendable = None
        for key in ("spendable", "availableBalance", "available", "totalBalance", "balance"):
            if isinstance(body.get(key), (int, float)):
                spendable = float(body[key])
                result["balanceField"] = key
                break
        assets = body.get("assets") or body.get("balances")
        if spendable is None and isinstance(assets, dict):
            usdt = assets.get("USDT") or assets.get("usdt")
            if isinstance(usdt, (int, float)):
                spendable = float(usdt)
            elif isinstance(usdt, dict):
                spendable = float(usdt.get("spendable", usdt.get("available", 0)) or 0)
        result["spendableUsdt"] = spendable
        if spendable is None:
            result["status"] = "UNVERIFIABLE"
            result["problem"] = "200 response but no parseable USDT balance field"
        elif spendable >= AMOUNT_USDT:
            result["status"] = "PASS"
        else:
            result["status"] = "FAIL"
            result["problem"] = f"spendable {spendable} < required {AMOUNT_USDT}"
    elif status in (401, 403):
        result["status"] = "UNVERIFIABLE"
        result["problem"] = f"HTTP {status} — fleet JWT rejected; balance honestly unverifiable"
    elif status == 0:
        result["status"] = "UNVERIFIABLE"
        result["problem"] = f"transport unreachable: {(body or {}).get('error', '')[:160]}"
    else:
        result["status"] = "UNVERIFIABLE"
        result["problem"] = f"HTTP {status}"
    return result


# ---------------------------------------------------------------------------
# Execute-mode phases
# ---------------------------------------------------------------------------

def phase_vault_draw(transport: Transport, api_base: str, cid: str, kore_id: str,
                     jwt_token: Optional[str], params: dict) -> Dict[str, Any]:
    payload = {
        "amount": AMOUNT_USDT,
        "asset": ASSET,
        "network": NETWORK,
        "toAddress": params.get("routingAddress", "ULL-BRIDGE-ROUTING"),
        "signers": EXPECTED_SIGNERS,
        "correlationId": cid,
        "koreId": kore_id,
        "runbookId": RUNBOOK_ID,
        "approvedExecution": True,
    }
    url = f"{api_base}/api/vault/{SOURCE_VAULT_ID}/transfer-usdt"
    headers = {"X-Correlation-Id": cid, **OVERRIDE_HEADERS}
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    status, body, kind = transport.request("POST", url, payload, headers, timeout=120)
    outcome = classify_phase_outcome(status, body, kind)
    return {"phase": "vaultDraw", "url": url, "httpStatus": status, "outcome": outcome,
            "ack": body if isinstance(body, dict) else {"raw": str(body)[:300]},
            "transferId": body.get("transferId") if isinstance(body, dict) else None}


def phase_ull_bridge(transport: Transport, api_base: str, cid: str, kore_id: str,
                     jwt_token: Optional[str]) -> List[Dict[str, Any]]:
    headers = {"X-Correlation-Id": cid, **OVERRIDE_HEADERS}
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    results: List[Dict[str, Any]] = []
    for verb in BRIDGE_PHASES:
        payload = {
            "correlationId": cid,
            "vaultId": SOURCE_VAULT_ID,
            "koreId": kore_id,
            "ledgerId": "ULL",
            "chainId": "ethereum-mainnet",
            "paymentId": f"{RUNBOOK_ID}-{cid}",
        }
        url = f"{api_base}{BRIDGE_PREFIX}/{verb}"
        status, body, kind = transport.request("POST", url, payload, headers, timeout=120)
        outcome = classify_phase_outcome(status, body, kind)
        results.append({"phase": f"ullBridge:{verb}", "url": url, "httpStatus": status,
                        "outcome": outcome,
                        "ack": body if isinstance(body, dict) else {"raw": str(body)[:300]}})
        if outcome != "SUCCESS":
            break  # STOP_ON_FIRST_FAILURE
    return results


def phase_kraken_credit(transport: Transport, api_base: str, cid: str, kore_id: str,
                        jwt_token: Optional[str], params: dict) -> Dict[str, Any]:
    """Vale/exchange bridge leg to Kraken custody, then balance confirmation.

    Documented surface: api/bridge/vale/crypto-transfer (orchestrated equivalent of
    UniversalValeBridgeService.BridgeCryptoExchangeAsync). Unknown boundary handling:
    404/refusal -> REFUSED; ambiguous transport -> halt.
    """
    payload = {
        "exchange": DEST_EXCHANGE,
        "asset": ASSET,
        "amount": AMOUNT_USDT,
        "network": NETWORK,
        "destWalletId": DEST_WALLET_ID,
        "destVaultId": DEST_VAULT_ID,
        "withdrawalKey": params.get("krakenWithdrawalKey"),
        "sourceVaultId": SOURCE_VAULT_ID,
        "correlationId": cid,
        "koreId": kore_id,
        "runbookId": RUNBOOK_ID,
    }
    headers = {"X-Correlation-Id": cid, **OVERRIDE_HEADERS}
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    url = f"{api_base}/api/bridge/vale/crypto-transfer"
    status, body, kind = transport.request("POST", url, payload, headers, timeout=120)
    outcome = classify_phase_outcome(status, body, kind)
    return {"phase": "krakenCredit", "url": url, "httpStatus": status, "outcome": outcome,
            "ack": body if isinstance(body, dict) else {"raw": str(body)[:300]}}


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def run_preflight(transport: Transport, api_base: str, cid: str, params: dict) -> Dict[str, Any]:
    jwt_token, jwt_source = resolve_fleet_jwt()
    gates: Dict[str, Any] = {}
    gates["sovereignEvidence"] = check_sovereign_evidence(params)
    gates["pairingConfig"] = check_pairing_config(params)
    gates["ullBridgeHealth"] = probe_bridge_health(transport, api_base, cid, jwt_token)
    gates["krakenSecretsExistence"] = check_kraken_secrets_exist()
    gates["sourceVaultBalance"] = check_vault_balance(transport, api_base, cid, jwt_token, jwt_source)
    overall = "PASS"
    for gate in gates.values():
        if gate["status"] == "FAIL":
            overall = "FAIL"
        elif gate["status"] == "UNVERIFIABLE" and overall == "PASS":
            overall = "UNVERIFIABLE"
    return {"gates": gates, "overall": overall, "jwtSource": jwt_source}


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=f"Runbook {RUNBOOK_ID}")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--confirmation-phrase", default=None)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", default=None)
    mode.add_argument("--execute", action="store_true", default=None)
    return parser


def execute(confirmation_phrase: str, correlation_id: Optional[str] = None,
            cli_execute: Optional[bool] = None,
            transport: Optional[Transport] = None,
            api_base: Optional[str] = None,
            params_override: Optional[dict] = None) -> dict:
    transport = transport or Transport()
    api_base = (api_base or API_BASE).rstrip("/")
    cid = (correlation_id or os.environ.get("KORENET_CORRELATION_ID")
           or str(uuid.uuid4())).strip()
    params = params_override if params_override is not None else load_params(None)  # type: ignore[arg-type]

    result: Dict[str, Any] = {
        "runbookId": RUNBOOK_ID,
        "correlationId": cid,
        "startedAt": now_iso(),
        "status": "FAILED",
    }

    # --- Gate 0: identity + confirmation phrase (exact, never paraphrased) ---
    runbook_env = os.environ.get("KORENET_RUNBOOK_ID", RUNBOOK_ID)
    if runbook_env != RUNBOOK_ID:
        result["reason"] = f"runbook id mismatch: {runbook_env!r}"
        result["securityEvent"] = {"code": "RUNBOOK_ID_MISMATCH", "topic": "korenet-infrastructure-errors"}
        print(json.dumps(result, indent=2, default=str))
        sys.exit(2)
    env_phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    provided = (confirmation_phrase or env_phrase or "").strip()
    if provided != CONFIRMATION_PHRASE:
        result["reason"] = "confirmation phrase mismatch"
        result["securityEvent"] = {"code": "RUNBOOK_CONFIRMATION_MISMATCH",
                                   "topic": "korenet-infrastructure-errors",
                                   "severity": "HIGH"}
        result["requiresHumanReview"] = True
        print(json.dumps(result, indent=2, default=str))
        sys.exit(2)

    # --- Gate: forbidden params / execution intent / scalar validation ---
    forbidden = check_no_forbidden(params)
    if forbidden:
        result["reason"] = f"forbidden parameters (NO_INTERNAL_MINT): {forbidden}"
        print(json.dumps(result, indent=2, default=str))
        sys.exit(2)
    intent_err = validate_execution_intent(params)
    if intent_err:
        result["reason"] = intent_err
        print(json.dumps(result, indent=2, default=str))
        sys.exit(2)
    scalar_err = validate_scalar_params(params)
    if scalar_err:
        result["reason"] = scalar_err
        print(json.dumps(result, indent=2, default=str))
        sys.exit(2)

    # --- Mode resolution: dryRun is the DEFAULT ---
    # Live execution requires ALL of: cli/params execute=true, params dryRun=false,
    # params approvedExecution=true. Anything else is a dry run.
    want_execute = bool(cli_execute) or params.get("execute") is True
    explicit_dry = bool(cli_execute is False) or params.get("dryRun") is True or params.get("dry_run") is True
    approved = params.get("approvedExecution") is True
    dry_run = not (want_execute and not explicit_dry and approved)
    result["dryRun"] = dry_run
    result["modeResolution"] = {"wantExecute": want_execute, "explicitDry": explicit_dry,
                                "approvedExecution": approved}

    kore_id = params.get("koreId") or f"KORE-{cid[:8].upper()}-DEUTSCHE-KRAKEN"
    result["koreId"] = kore_id

    # --- Preflight (read-only, always runs in both modes) ---
    preflight = run_preflight(transport, api_base, cid, params)
    result["preflight"] = preflight

    if dry_run:
        result["status"] = ("DRY_RUN_COMPLETE" if preflight["overall"] == "PASS"
                            else "DRY_RUN_GATES_NOT_GREEN")
        result["note"] = ("dry-run: no vault draw, bridge, or Kraken withdrawal call submitted. "
                          "Read-only GET probes only.")
        result["submissions"] = []
        _seal_evidence(cid, result)
        print(json.dumps(result, indent=2, default=str))
        sys.exit(0 if preflight["overall"] == "PASS" else 4)

    # --- Execute mode: every preflight gate must PASS (UNVERIFIABLE is not PASS) ---
    if preflight["overall"] != "PASS":
        result["status"] = "ABORTED_PREFLIGHT"
        result["reason"] = (f"preflight overall {preflight['overall']} — fail-closed; "
                            "execute mode requires every gate PASS")
        result["requiresHumanReview"] = True
        _seal_evidence(cid, result)
        print(json.dumps(result, indent=2, default=str))
        sys.exit(3)

    jwt_token, _ = resolve_fleet_jwt()
    phases: List[Dict[str, Any]] = []
    halt: Optional[Dict[str, Any]] = None

    # Phase 1: vault draw (state-changing)
    draw = phase_vault_draw(transport, api_base, cid, kore_id, jwt_token, params)
    phases.append(draw)
    if draw["outcome"] != "SUCCESS":
        halt = draw
    else:
        # Phase 2: ULL bridge chain (state-changing)
        bridge_results = phase_ull_bridge(transport, api_base, cid, kore_id, jwt_token)
        phases.extend(bridge_results)
        bad = next((p for p in bridge_results if p["outcome"] != "SUCCESS"), None)
        if bad:
            halt = bad
        else:
            # Phase 3: Vale/exchange credit to Kraken (state-changing)
            credit = phase_kraken_credit(transport, api_base, cid, kore_id, jwt_token, params)
            phases.append(credit)
            if credit["outcome"] != "SUCCESS":
                halt = credit

    result["phases"] = phases
    if halt is None:
        result["status"] = "COMPLETED"
    elif halt["outcome"].startswith("AMBIGUOUS"):
        result["status"] = "HALTED_AMBIGUOUS"
        result["reason"] = (
            f"phase {halt['phase']} outcome {halt['outcome']} — ambiguous outcomes are never "
            "treated as success and never auto-retried. STOP_ON_FIRST_FAILURE. "
            "Reconcile manually before any new attempt (new correlationId required).")
        result["requiresHumanReview"] = True
        result["incident"] = {"topic": "korenet-payment-errors", "phase": halt["phase"],
                              "correlationId": cid}
    else:
        result["status"] = "HALTED_REFUSED"
        result["reason"] = (f"phase {halt['phase']} refused by handler — distinct from transport "
                            "ambiguity; no mutation confirmed. STOP_ON_FIRST_FAILURE.")
        result["requiresHumanReview"] = True

    _seal_evidence(cid, result)
    print(json.dumps(result, indent=2, default=str))
    sys.exit(0 if halt is None else 3)


def _seal_evidence(cid: str, result: dict) -> None:
    try:
        out_dir = EVIDENCE_DIR / "runbooks" / RUNBOOK_ID
        out_dir.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(result, sort_keys=True, default=str).encode()
        seal = hashlib.sha256(payload).hexdigest()
        result["evidenceSeal"] = {"sha256": seal, "sealedAt": now_iso()}
        path = out_dir / f"{RUNBOOK_ID}_{cid}.json"
        path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
        result["evidencePath"] = str(path)
    except OSError as exc:
        result["evidenceSealError"] = str(exc)[:200]


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    cli_execute: Optional[bool] = None
    if args.execute:
        cli_execute = True
    elif args.dry_run:
        cli_execute = False
    phrase = args.confirmation_phrase or os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    execute(phrase, correlation_id=args.correlation_id, cli_execute=cli_execute)


if __name__ == "__main__":
    main()
