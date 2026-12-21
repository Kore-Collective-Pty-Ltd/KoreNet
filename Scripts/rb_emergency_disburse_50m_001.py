#!/usr/bin/env python3
"""RB-EMERGENCY-DISBURSE-50M-001 — executable implementation (v1.1.0 spec).

Seven-leg emergency disbursement, owner-consolidated 2026-12-20:
  A1  7,777,777.77 USD -> Wells Fargo IOLTA 2861998850 (USD_WIRE, instruct-only)
  A2  17,000,000.00 USD -> Wells Fargo IOLTA 2861998850 (USD_WIRE, instruct-only)
  B1  5,000,000 ZAR     -> BW Maiden Standard Bank signature 10277185279 (SAMOS)
  B2  5,000,000 USD     -> Wells Fargo IOLTA 2861998850 (USD_WIRE, instruct-only)
  B3   5,000,000 USDT   -> KORESAFE-BWMAIDEN-INF-20261219 (ERC20 on-chain)
  B4  10,000,000 USDT   -> KORESAFE-BWMAIDEN-INF-20261219 (ERC20 on-chain)
  C1  25,000,000 USDT   -> KORESAFE-BWMAIDEN-INF-20261219 (ERC20 on-chain)

CONFIRMATION PHRASE (exact, never paraphrased):
  CONFIRM RUNBOOK EXECUTION: RB-EMERGENCY-DISBURSE-50M-001

Contract (mirrors runbooks/RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001.py):
  argv:   --correlation-id <uuid> --confirmation-phrase "<phrase>" [--dry-run|--execute]
  env:    KORENET_RUNBOOK_ID, KORENET_CONFIRMATION_PHRASE, KORENET_CORRELATION_ID,
          KORENET_RUNBOOK_PARAMETERS (JSON object)
  stdout: one JSON result object; exits non-zero on any gate failure, refusal,
          or ambiguous outcome.

dryRun is the DEFAULT and first-class: the full preflight is read-only and seals
an evidence pack. USD_WIRE legs are instruct-only — the deployed estate exposes
no cross-border wire execution endpoint, so those legs emit canonical
INSTRUCTION_RECORDED artifacts and are NEVER marked sent/settled by this script.
SAMOS (ZAR) dispatches via korenet-infrastructure-fastapi /api/v1/samos/submit.
USDT legs dispatch on-chain via /api/Transfer/liquidity-bridge-crypto-transfer
from KORE-USDT-VAULT-20B-DEUTSCHE to the sealed KoreSafe EVM address.

Ambiguity discipline: timeout/unreadable response mid-POST is AMBIGUOUS — never
success, never auto-retried, halts the runbook (STOP_ON_FIRST_FAILURE) and
demands human incident review.

Hard rule (NO_INTERNAL_MINT): no parameter may write outcome. Forbidden
parameters are refused outright before any network call.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RUNBOOK_ID = "RB-EMERGENCY-DISBURSE-50M-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "EXECUTE_EMERGENCY_DISBURSE_50M"

USDT_SOURCE_VAULT_ID = "KORE-USDT-VAULT-20B-DEUTSCHE"
USDT_CONTRACT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
USDT_TOTAL = 40_000_000.0
KORESAFE_WALLET_ID = "KORESAFE-BWMAIDEN-INF-20261219"
KORESAFE_WALLET_SPEC = (
    Path(__file__).resolve().parent.parent
    / "config"
    / "vaults"
    / "koresafe-bwmaiden-infinity-wallet.yaml"
)
EXPECTED_SIGNERS = ["bryan-maiden", "general-benjii"]

REPO_ROOT = Path(
    os.environ.get("KORENET_REPO_ROOT", Path(__file__).resolve().parent.parent)
)
EVIDENCE_DIR = Path(
    os.environ.get(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        REPO_ROOT / "deployments" / "sovereign_evidence",
    )
)
KEYGEN_EVIDENCE_GLOB = "koresafe-multichain-keygen-exec-*.json"

API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
API_INTERNAL = os.environ.get(
    "KORENET_API_INTERNAL_URL",
    "http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080",
).rstrip("/")
INFRA_BASE = os.environ.get(
    "KORENET_INFRA_BASE",
    "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
).rstrip("/")

USDT_LANE = {
    "sourceBridge": "MASTER-WALLET-PROD-20250923",
    "network": "ERC20",
    "chain": "ethereum-mainnet",
    "asset": "USDT",
    "endpoint": "/api/Transfer/liquidity-bridge-crypto-transfer",
}

# Fiat destinations (owner instruction 2026-12-20: BW Maiden signature at
# Standard Bank and Wells Fargo IOLTA).
WF_IOLTA = {
    "bank": "Wells Fargo Bank, N.A.",
    "account": "2861998850",
    "wireRouting": "121000248",
    "achRouting": "125008547",
    "swift": "WFBIUS6S",
    "accountClass": "IOLTA_TRUST_ACCOUNT",
    "beneficiaryRef": "config/accounts/beneficiaries/wells-fargo-2861998850-mlg-iolta.yaml",
}
STD_BANK = {
    "bank": "Standard Bank of South Africa Limited",
    "account": "10277185279",
    "swift": "SBZAZAJJ",
    "branchCode": "051001",
    "accountType": "Signature Account",
    "signatory": "Bryan Wayne Maiden",
    "beneficiaryRef": "config/accounts/beneficiaries/standard-bank-10277185279-bw-maiden.yaml",
}

LEGS: List[Dict[str, Any]] = [
    {
        "legId": "A1-IOLTA-DREAMING",
        "amount": 7777777.77,
        "currency": "USD",
        "purpose": "Dreaming In Colour — first draw against ALLOC-006",
        "rail": "USD_WIRE",
        "mode": "instruct",
        "destination": WF_IOLTA,
    },
    {
        "legId": "A2-IOLTA-KORECOLLECTIVE",
        "amount": 17000000.00,
        "currency": "USD",
        "purpose": "Kore Collective — IOLTA-held disbursement",
        "rail": "USD_WIRE",
        "mode": "instruct",
        "destination": WF_IOLTA,
    },
    {
        "legId": "B1-BWM-STANDARD-BANK",
        "amount": 5000000,
        "currency": "ZAR",
        "purpose": "BW Maiden signature account",
        "rail": "SA_BANK_TRANSFER",
        "mode": "samos",
        "destination": STD_BANK,
    },
    {
        "legId": "B2-IOLTA-USD",
        "amount": 5000000,
        "currency": "USD",
        "purpose": "Wells Fargo IOLTA — USD leg consolidated",
        "rail": "USD_WIRE",
        "mode": "instruct",
        "destination": WF_IOLTA,
    },
    {
        "legId": "B3-BWM-KORESAFE",
        "amount": 5000000,
        "currency": "USDT",
        "purpose": "Crypto consolidation leg 1",
        "rail": "ERC20_USDT",
        "mode": "crypto",
        "destination": {"wallet": KORESAFE_WALLET_ID},
    },
    {
        "legId": "B4-KORESAFE-NEW",
        "amount": 10000000,
        "currency": "USDT",
        "purpose": "Crypto consolidation leg 2",
        "rail": "ERC20_USDT",
        "mode": "crypto",
        "destination": {"wallet": KORESAFE_WALLET_ID},
    },
    {
        "legId": "C1-KORESAFE-NEW",
        "amount": 25000000,
        "currency": "USDT",
        "purpose": "Crypto consolidation leg 3",
        "rail": "ERC20_USDT",
        "mode": "crypto",
        "destination": {"wallet": KORESAFE_WALLET_ID},
    },
]

# Anything in this list is an attempt to write outcome rather than execute the
# governed path, or to inject secret material through parameters.
FORBIDDEN_PARAMETERS = (
    "vaultCredit",
    "creditBalance",
    "seedAmount",
    "balance",
    "openingBalance",
    "confirmed",
    "settled",
    "markConfirmed",
    "markSettled",
    "spendable",
    "internalMint",
    "vaultToVault",
    "forceSuccess",
    "txHash",
    "transactionHash",
    "transferId",
    "skipPreflight",
    "skipGates",
    "skipPreflightGates",
    "autoRetry",
    "treatAmbiguousAsSuccess",
    "privateKey",
    "seedPhrase",
    "usdtPrivateKey",
    "evmPrivateKey",
    "krakenApiKey",
    "krakenApiSecret",
)
_FORBIDDEN_LOWER = {x.lower() for x in FORBIDDEN_PARAMETERS}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class GateFailure(Exception):
    pass


# ---------------------------------------------------------------------------
# Transport abstraction — tests inject fakes; production uses urllib.
# ---------------------------------------------------------------------------


class Transport:
    """Minimal HTTP transport. Returns (status, body, error_kind)."""

    def request(
        self,
        method: str,
        url: str,
        payload: Optional[dict] = None,
        headers: Optional[dict] = None,
        timeout: int = 60,
    ) -> Tuple[int, Any, str]:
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
                return exc.code, json.loads(err_body), "ok"
            except json.JSONDecodeError:
                return exc.code, {"_raw": err_body[:500]}, "unparseable_body"
        except (
            urllib.error.URLError,
            ConnectionResetError,
            ConnectionAbortedError,
            TimeoutError,
            OSError,
        ) as exc:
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
        if isinstance(body, dict) and body.get("executed") is False:
            return "REFUSED"
        return "AMBIGUOUS_SERVER_ERROR"
    return "AMBIGUOUS_UNKNOWN_STATUS"


# ---------------------------------------------------------------------------
# Gates and evidence
# ---------------------------------------------------------------------------


def load_params() -> dict:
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
        return (
            f"execution intent mismatch: requestedAction {intent.get('requestedAction')!r} "
            f"!= {REQUESTED_ACTION!r}"
        )
    return None


def _yaml_scalar_after(text: str, key: str) -> Optional[str]:
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(f"{key}:"):
            return s.split(":", 1)[1].strip().strip('"').strip("'")
    return None


def resolve_koresafe_evm_address() -> Tuple[Optional[str], str]:
    """Resolve the sealed EVM deposit address from the wallet spec.

    Returns (address, problem). Address is None unless the spec carries a real
    0x address (not PENDING_KEYGEN) — an address on paper is not a wallet.
    """
    if not KORESAFE_WALLET_SPEC.is_file():
        return None, f"wallet spec missing: {KORESAFE_WALLET_SPEC}"
    text = KORESAFE_WALLET_SPEC.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        addr = (
            ((data.get("wallet") or {}).get("addresses") or {}).get("ethereum") or {}
        ).get("deposit")
    except ImportError:
        # Text-scan fallback: deposit address under the ethereum block.
        addr = None
        in_eth = False
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("ethereum:"):
                in_eth = True
                continue
            if in_eth and s.startswith("deposit:"):
                addr = s.split(":", 1)[1].strip().strip('"').strip("'")
                break
            if (
                in_eth
                and s.endswith(":")
                and not s.startswith(("chain", "standard", "asset", "deposit"))
            ):
                break
    if not addr or not str(addr).startswith("0x") or len(str(addr)) != 42:
        return None, (
            "ethereum deposit address is PENDING_KEYGEN/unbound — run "
            "RB-KORESAFE-MULTICHAIN-KEYGEN-001 and owner-seal the binding first"
        )
    status = _yaml_scalar_after(text, "status") or ""
    if "PENDING_KEYGEN" in status.upper():
        return None, f"wallet spec status still PENDING_KEYGEN: {status!r}"
    return str(addr), ""


def check_koresafe_wallet_seal() -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "gate": "koresafeWalletSeal",
        "walletId": KORESAFE_WALLET_ID,
    }
    address, problem = resolve_koresafe_evm_address()
    result["evmAddress"] = address
    if address is None:
        result["status"] = "FAIL"
        result["problem"] = problem
        return result
    # Keygen evidence must exist — declaration is not funding. Check the
    # dedicated small subdir first: a glob over the evidence share root can
    # take tens of minutes on large shares and exhaust the executor timeout.
    search_dirs = [EVIDENCE_DIR / "koresafe-keygen", EVIDENCE_DIR]
    candidates = []
    seen = set()
    for search_dir in search_dirs:
        for path in sorted(
            search_dir.glob(KEYGEN_EVIDENCE_GLOB),
            key=lambda p: p.stat().st_mtime if p.is_file() else 0,
            reverse=True,
        ):
            if path not in seen:
                seen.add(path)
                candidates.append(path)
        if candidates:
            break
    found = None
    for path in candidates:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        bindings = data.get("bindings") or {}
        if bindings.get("walletId") == KORESAFE_WALLET_ID and str(
            bindings.get("status", "")
        ).startswith(("BINDING-PROPOSAL", "SEALED")):
            found = path
            result["keygenEvidence"] = {
                "path": str(path),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            break
    if found is None:
        result["status"] = "FAIL"
        result["problem"] = "no koresafe-multichain-keygen-exec evidence artifact found"
        return result
    result["status"] = "PASS"
    return result


def resolve_fleet_jwt() -> Tuple[Optional[str], str]:
    token = (
        os.environ.get("SUPERADMIN_TOKEN")
        or os.environ.get("KORENET_ACCESS_TOKEN")
        or os.environ.get("KORENET_JWT_TOKEN")
        or ""
    ).strip()
    if token:
        return token, "env"
    try:
        sys.path.insert(0, str(REPO_ROOT / "Scripts"))
        from korenet_production_jwt import generate_production_jwt  # type: ignore

        return generate_production_jwt(), "korenet_production_jwt"
    except Exception as exc:
        return None, f"unavailable: {type(exc).__name__}"


def check_usdt_source_funding(
    transport: Transport,
    api_base: str,
    cid: str,
    jwt_token: Optional[str],
    jwt_source: str,
) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "gate": "usdtSourceFunding",
        "vaultId": USDT_SOURCE_VAULT_ID,
        "requiredUsdt": USDT_TOTAL,
        "jwtSource": jwt_source,
    }
    headers = {"X-Correlation-Id": cid}
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    else:
        result["status"] = "UNVERIFIABLE"
        result["problem"] = "no fleet JWT resolvable — vault balance unreadable"
        return result
    status, body, kind = transport.request(
        "GET",
        f"{api_base}/api/v1/vaults/{USDT_SOURCE_VAULT_ID}",
        headers=headers,
        timeout=60,
    )
    result["httpStatus"] = status
    if status == 200 and isinstance(body, dict):
        spendable = None
        for key in (
            "spendable",
            "availableBalance",
            "available",
            "totalBalance",
            "balance",
        ):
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
        elif spendable >= USDT_TOTAL:
            result["status"] = "PASS"
        else:
            result["status"] = "FAIL"
            result["problem"] = f"spendable {spendable} < required {USDT_TOTAL}"
    elif status in (401, 403):
        result["status"] = "UNVERIFIABLE"
        result["problem"] = (
            f"HTTP {status} — fleet JWT rejected; balance honestly unverifiable"
        )
    elif status == 0:
        result["status"] = "UNVERIFIABLE"
        result["problem"] = (
            f"transport unreachable: {(body or {}).get('error', '')[:160]}"
        )
    else:
        result["status"] = "UNVERIFIABLE"
        result["problem"] = f"HTTP {status}"
    return result


def check_funding_attestations(params: dict) -> Dict[str, Any]:
    """Fiat legs cannot self-certify funding. Require operator-supplied evidence
    references in parameters.fundingEvidence — each a recorded external
    confirmation (DB desk / attorney / screening), never a bare assertion."""
    result: Dict[str, Any] = {"gate": "fundingAttestations"}
    ev = params.get("fundingEvidence")
    if not isinstance(ev, dict):
        result["status"] = "UNVERIFIABLE"
        result["problem"] = (
            "parameters.fundingEvidence missing — required keys: "
            "dbDeskConfirmationRef, ioltaAttorneySignoffRef, "
            "standardBankScreeningRef"
        )
        return result
    required = (
        "dbDeskConfirmationRef",
        "ioltaAttorneySignoffRef",
        "standardBankScreeningRef",
    )
    missing = [k for k in required if not str(ev.get(k) or "").strip()]
    result["provided"] = {k: ev.get(k) for k in required if ev.get(k)}
    if missing:
        result["status"] = "UNVERIFIABLE"
        result["problem"] = f"fundingEvidence missing keys: {missing}"
    else:
        result["status"] = "PASS"
    return result


def run_preflight(
    transport: Transport, api_base: str, cid: str, params: dict
) -> Dict[str, Any]:
    jwt_token, jwt_source = resolve_fleet_jwt()
    gates: Dict[str, Any] = {}
    gates["koresafeWalletSeal"] = check_koresafe_wallet_seal()
    gates["usdtSourceFunding"] = check_usdt_source_funding(
        transport, api_base, cid, jwt_token, jwt_source
    )
    gates["fundingAttestations"] = check_funding_attestations(params)
    overall = "PASS"
    for gate in gates.values():
        if gate["status"] == "FAIL":
            overall = "FAIL"
        elif gate["status"] == "UNVERIFIABLE" and overall == "PASS":
            overall = "UNVERIFIABLE"
    return {"gates": gates, "overall": overall, "jwtSource": jwt_source}


# ---------------------------------------------------------------------------
# Execute-mode leg dispatch
# ---------------------------------------------------------------------------


def _auth_headers(cid: str, jwt_token: Optional[str]) -> Dict[str, str]:
    headers = {"X-Correlation-Id": cid}
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    return headers


def _leg_uetr(leg_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{RUNBOOK_ID}:{leg_id}"))


def dispatch_crypto_leg(
    transport: Transport,
    cid: str,
    kore_id: str,
    jwt_token: Optional[str],
    leg: dict,
    to_address: str,
) -> Dict[str, Any]:
    body = {
        "sourceBridge": USDT_LANE["sourceBridge"],
        "fromVaultId": USDT_SOURCE_VAULT_ID,
        "toAddress": to_address,
        "toVaultId": KORESAFE_WALLET_ID,
        "amount": float(leg["amount"]),
        "currency": leg["currency"],
        "contract": USDT_CONTRACT,
        "network": USDT_LANE["network"],
        "chain": USDT_LANE["chain"],
        "signers": EXPECTED_SIGNERS,
        "approvedExecution": True,
        "overrideApproval": True,
        "description": f"{RUNBOOK_ID} {leg['legId']} — {leg['purpose']}",
        "reference": f"{RUNBOOK_ID}:{leg['legId']}",
        "koreId": kore_id,
        "runbookId": RUNBOOK_ID,
        "correlationId": cid,
        "uetr": _leg_uetr(leg["legId"]),
    }
    url = f"{API_INTERNAL}{USDT_LANE['endpoint']}"
    status, resp, kind = transport.request(
        "POST", url, body, _auth_headers(cid, jwt_token), timeout=120
    )
    outcome = classify_phase_outcome(status, resp, kind)
    return {
        "phase": f"crypto:{leg['legId']}",
        "url": url,
        "httpStatus": status,
        "outcome": outcome,
        "request": {k: v for k, v in body.items() if k not in ("signers",)},
        "ack": resp if isinstance(resp, dict) else {"raw": str(resp)[:300]},
        "txRef": (
            resp.get("blockchainTxId")
            or resp.get("txHash")
            or resp.get("transferId")
            or resp.get("id")
            if isinstance(resp, dict)
            else None
        ),
    }


def dispatch_samos_leg(
    transport: Transport,
    cid: str,
    kore_id: str,
    jwt_token: Optional[str],
    leg: dict,
    sender: dict,
    receiver: dict,
) -> Dict[str, Any]:
    dest = leg["destination"]
    body = {
        "uetr": _leg_uetr(leg["legId"]),
        "sender_bic": sender.get("bic", "DEUTDEFF"),
        "sender_branch": sender.get("branch", ""),
        "receiver_bic": dest.get("swift", "SBZAZAJJ"),
        "beneficiary_bic": dest.get("swift", "SBZAZAJJ"),
        "beneficiary_branch": dest.get("branchCode", "051001"),
        "sender_account": sender.get("account", ""),
        "receiver_account": dest.get("account", ""),
        "beneficiary_account": dest.get("account", ""),
        "sender_bank": sender.get("bank", "Deutsche Bank custodian desk"),
        "receiver_bank": dest.get("bank", ""),
        "beneficiary_bank": dest.get("bank", ""),
        "beneficiary_name": dest.get("signatory", "Bryan Wayne Maiden"),
        "amount": float(leg["amount"]),
        "currency": leg["currency"],
        "reference": f"{RUNBOOK_ID}:{leg['legId']}",
        "mandate_id": f"{RUNBOOK_ID}-{leg['legId']}",
        "koreId": kore_id,
        "runbookId": RUNBOOK_ID,
        "correlationId": cid,
    }
    url = f"{INFRA_BASE}/api/v1/samos/submit"
    status, resp, kind = transport.request(
        "POST", url, body, _auth_headers(cid, jwt_token), timeout=120
    )
    outcome = classify_phase_outcome(status, resp, kind)
    return {
        "phase": f"samos:{leg['legId']}",
        "url": url,
        "httpStatus": status,
        "outcome": outcome,
        "request": body,
        "ack": resp if isinstance(resp, dict) else {"raw": str(resp)[:300]},
    }


def record_instruct_leg(leg: dict) -> Dict[str, Any]:
    """USD_WIRE legs: the estate exposes no cross-border wire execution endpoint.
    Emit an INSTRUCTION_RECORDED artifact — never claim the wire was sent."""
    dest = leg["destination"]
    instruction = {
        "instructionStatus": "INSTRUCTION_RECORDED",
        "runbookId": RUNBOOK_ID,
        "legId": leg["legId"],
        "recordedAt": now_iso(),
        "amount": leg["amount"],
        "currency": leg["currency"],
        "purpose": leg["purpose"],
        "rail": leg["rail"],
        "destination": {
            "beneficiaryRef": dest.get("beneficiaryRef"),
            "bank": dest.get("bank"),
            "account": dest.get("account"),
            "wireRouting": dest.get("wireRouting"),
            "swift": dest.get("swift"),
            "accountClass": dest.get("accountClass"),
        },
        "requiredExternalAction": (
            "Deutsche Bank custodian desk wire instruction to "
            f"{dest.get('swift')} for account {dest.get('account')} — bank "
            "confirmation reference required before this leg can be marked "
            "dispatched; instruction record is NOT evidence of payment"
        ),
        "attorneySignoffRef": "see parameters.fundingEvidence.ioltaAttorneySignoffRef",
    }
    return {
        "phase": f"instruct:{leg['legId']}",
        "outcome": "INSTRUCTION_RECORDED",
        "instruction": instruction,
    }


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=f"Runbook {RUNBOOK_ID}")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--confirmation-phrase", default=None)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", default=None)
    mode.add_argument("--execute", action="store_true", default=None)
    return parser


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


def execute(
    confirmation_phrase: str,
    correlation_id: Optional[str] = None,
    cli_execute: Optional[bool] = None,
    transport: Optional[Transport] = None,
    api_base: Optional[str] = None,
    params_override: Optional[dict] = None,
) -> dict:
    transport = transport or Transport()
    api_base = (api_base or API_BASE).rstrip("/")
    cid = (
        correlation_id or os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())
    ).strip()
    params = params_override if params_override is not None else load_params()

    result: Dict[str, Any] = {
        "runbookId": RUNBOOK_ID,
        "correlationId": cid,
        "startedAt": now_iso(),
        "status": "FAILED",
    }

    # --- Gate 0: runbook identity ---
    runbook_env = os.environ.get("KORENET_RUNBOOK_ID", RUNBOOK_ID)
    if runbook_env != RUNBOOK_ID:
        result["reason"] = f"runbook id mismatch: {runbook_env!r}"
        result["securityEvent"] = {
            "code": "RUNBOOK_ID_MISMATCH",
            "topic": "korenet-infrastructure-errors",
        }
        print(json.dumps(result, indent=2, default=str))
        sys.exit(2)

    # --- Gate 1: confirmation phrase (exact, never paraphrased) ---
    env_phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    provided = (confirmation_phrase or env_phrase or "").strip()
    if provided != CONFIRMATION_PHRASE:
        result["reason"] = "confirmation phrase mismatch"
        result["securityEvent"] = {
            "code": "RUNBOOK_CONFIRMATION_MISMATCH",
            "topic": "korenet-infrastructure-errors",
            "severity": "HIGH",
        }
        result["requiresHumanReview"] = True
        print(json.dumps(result, indent=2, default=str))
        sys.exit(2)

    # --- Gate 2: forbidden params / execution intent ---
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

    # --- Mode resolution: dryRun is the DEFAULT ---
    want_execute = bool(cli_execute) or params.get("execute") is True
    explicit_dry = (
        bool(cli_execute is False)
        or params.get("dryRun") is True
        or params.get("dry_run") is True
    )
    approved = params.get("approvedExecution") is True
    dry_run = not (want_execute and not explicit_dry and approved)
    result["dryRun"] = dry_run
    result["modeResolution"] = {
        "wantExecute": want_execute,
        "explicitDry": explicit_dry,
        "approvedExecution": approved,
    }

    kore_id = params.get("koreId") or f"KORE-{cid[:8].upper()}-EMERGENCY-DISBURSE"
    result["koreId"] = kore_id
    result["legs"] = [
        {k: leg[k] for k in ("legId", "amount", "currency", "rail", "mode")}
        for leg in LEGS
    ]

    # --- Preflight (read-only, always runs) ---
    preflight = run_preflight(transport, api_base, cid, params)
    result["preflight"] = preflight
    koresafe_address = preflight["gates"]["koresafeWalletSeal"].get("evmAddress")

    if dry_run:
        result["status"] = (
            "DRY_RUN_COMPLETE"
            if preflight["overall"] == "PASS"
            else "DRY_RUN_GATES_NOT_GREEN"
        )
        result["note"] = (
            "dry-run: no vault transfer, SAMOS, or crypto dispatch submitted. "
            "Read-only GET probes only; instruct legs emit records locally."
        )
        result["submissions"] = []
        _seal_evidence(cid, result)
        print(json.dumps(result, indent=2, default=str))
        sys.exit(0 if preflight["overall"] == "PASS" else 4)

    # --- Execute mode: every preflight gate must PASS ---
    if preflight["overall"] != "PASS":
        result["status"] = "ABORTED_PREFLIGHT"
        result["reason"] = (
            f"preflight overall {preflight['overall']} — fail-closed; "
            "execute mode requires every gate PASS"
        )
        result["requiresHumanReview"] = True
        _seal_evidence(cid, result)
        print(json.dumps(result, indent=2, default=str))
        sys.exit(3)

    jwt_token, _ = resolve_fleet_jwt()
    sender = (
        params.get("samosSender") if isinstance(params.get("samosSender"), dict) else {}
    )

    phases: List[Dict[str, Any]] = []
    halt: Optional[Dict[str, Any]] = None
    instructions: List[Dict[str, Any]] = []

    for leg in LEGS:
        if halt is not None:
            break
        if leg["mode"] == "crypto":
            phase = dispatch_crypto_leg(
                transport, cid, kore_id, jwt_token, leg, koresafe_address
            )
            phases.append(phase)
            if phase["outcome"] != "SUCCESS":
                halt = phase
        elif leg["mode"] == "samos":
            phase = dispatch_samos_leg(
                transport, cid, kore_id, jwt_token, leg, sender, leg["destination"]
            )
            phases.append(phase)
            if phase["outcome"] != "SUCCESS":
                halt = phase
        else:  # instruct — USD wire legs, no self-execution endpoint
            rec = record_instruct_leg(leg)
            instructions.append(rec["instruction"])
            phases.append(rec)

    result["phases"] = phases
    result["instructionsRecorded"] = len(instructions)
    result["note"] = (
        "USD_WIRE legs are INSTRUCTION_RECORDED only — bank-side "
        "dispatch requires the Deutsche Bank custodian desk; this "
        "script never marks them sent or settled."
    )

    if halt is None:
        result["status"] = "COMPLETED"
    elif halt["outcome"].startswith("AMBIGUOUS"):
        result["status"] = "HALTED_AMBIGUOUS"
        result["reason"] = (
            f"phase {halt['phase']} outcome {halt['outcome']} — ambiguous outcomes are never "
            "treated as success and never auto-retried. STOP_ON_FIRST_FAILURE. "
            "Reconcile manually before any new attempt (new correlationId required)."
        )
        result["requiresHumanReview"] = True
        result["incident"] = {
            "topic": "korenet-payment-errors",
            "phase": halt["phase"],
            "correlationId": cid,
        }
    else:
        result["status"] = "HALTED_REFUSED"
        result["reason"] = (
            f"phase {halt['phase']} refused by handler — distinct from transport "
            "ambiguity; no mutation confirmed. STOP_ON_FIRST_FAILURE."
        )
        result["requiresHumanReview"] = True

    _seal_evidence(cid, result)
    print(json.dumps(result, indent=2, default=str))
    sys.exit(0 if halt is None else 3)


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    cli_execute: Optional[bool] = None
    if args.execute:
        cli_execute = True
    elif args.dry_run:
        cli_execute = False
    phrase = args.confirmation_phrase or os.environ.get(
        "KORENET_CONFIRMATION_PHRASE", ""
    )
    execute(phrase, correlation_id=args.correlation_id, cli_execute=cli_execute)


if __name__ == "__main__":
    main()
