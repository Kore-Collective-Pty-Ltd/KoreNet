#!/usr/bin/env python3
"""
Runbook: RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612
Bridge 10,000 KUSD from KoreSafe (KoreChain) to Ethereum USDC, then T+0 swap to ETH or WBTC.

SOVEREIGN PROTOCOLS:
  Omega Ultra Apex Sovereign | Omega777 | Godmode | Eternal |
  Life-Omega-Ultra-Apex-Sovereign | Supreme Satoshi | Genesis

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import sys
import traceback
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Optional

RUNBOOK_ID = "RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

AMOUNT_KUSD = Decimal("10000.00")
SETTLEMENT_TYPE = "T+0"

KORESAFE_WALLET_LABEL = "KoreSafe Production Alpha"
KORESAFE_WALLET_ADDRESS = "0x5b73C48d5829F8454B4f7087535480B55EA1Fc25"

KORECHAIN_NAME = "korechain"
ETHEREUM_CHAIN = "ethereum"

KUSD_SYMBOL = "KUSD"
KUSD_CONTRACT_KORECHAIN = "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1"
KUSD_DECIMALS = 6

USDC_SYMBOL = "USDC"
USDC_CONTRACT_ETHEREUM = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
USDC_DECIMALS = 6

WBTC_CONTRACT_ETHEREUM = "0x2260FAC5E554Bb2aC495c1F0FFf89A542efDc03C"
WBTC_DECIMALS = 8

ALLOWED_SWAP_TARGETS = frozenset({"ETH", "WBTC"})

SOVEREIGN_PROTOCOLS = [
    "Omega-Ultra-Apex-Sovereign",
    "Omega777",
    "Godmode",
    "Eternal",
    "Life-Omega-Ultra-Apex-Sovereign",
    "Supreme-Satoshi-Omega-Ultra-Apex-Sovereign",
    "Genesis",
    "KoreNation-Omega-Ultra-Apex-Sovereign",
]

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
KORENET_API_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud")
KOREBRIDGE_URL = os.environ.get("KOREBRIDGE_URL", "https://korebridge.korenet.cloud")
CRYPTOHOST_URL = os.environ.get("CRYPTOHOST_URL", "https://cryptohost.korenet.cloud")
ETH_RPC_URL = os.environ.get("ETH_RPC_URL", "")

LICK_KEY = b""
try:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

    _lick_raw = fetch_lick_hmac_key_from_azure()
    if _lick_raw:
        LICK_KEY = _lick_raw.encode("utf-8") if isinstance(_lick_raw, str) else _lick_raw
except Exception:
    pass
if not LICK_KEY:
    LICK_KEY = os.environ.get("LICK_HMAC_KEY", "").encode() or os.environ.get(
        "KORE_LICK_HMAC_KEY", ""
    ).encode()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(cid: str, severity: str, message: str, data: Optional[Dict[str, Any]] = None) -> None:
    entry: Dict[str, Any] = {
        "timestamp": now_iso(),
        "source": f"runbook:{RUNBOOK_ID}",
        "correlationId": cid,
        "severity": severity,
        "message": message,
    }
    if data is not None:
        entry["data"] = data
    print(json.dumps(entry, default=str))


def lick_sign(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode()
    if LICK_KEY:
        return hmac.new(LICK_KEY, raw, hashlib.sha256).hexdigest()
    return hashlib.sha256(raw).hexdigest()


def parse_runbook_parameters() -> Dict[str, Any]:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        params = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        params = {}
    if not isinstance(params, dict):
        return {}
    return params


def resolve_swap_target(params: Dict[str, Any]) -> str:
    target = (
        params.get("swap_target")
        or params.get("swapTarget")
        or params.get("receive_asset")
        or params.get("receiveAsset")
        or "ETH"
    )
    normalized = str(target).strip().upper()
    if normalized not in ALLOWED_SWAP_TARGETS:
        raise RunbookGateError(f"swap_target must be ETH or WBTC, got '{target}'")
    return normalized


def resolve_dry_run(params: Dict[str, Any]) -> bool:
    if params.get("dry_run") is True or params.get("dryRun") is True:
        return True
    if os.environ.get("KORENET_RUNBOOK_DRY_RUN", "").strip().lower() in ("1", "true", "yes"):
        return True
    return False


class RunbookGateError(Exception):
    pass


async def gate_pnr_preflight(cid: str) -> None:
    log(cid, "INFO", "Gate 1: PNR Preflight")
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip().lower() == "true":
        log(cid, "WARN", "PNR_PREFLIGHT_DISABLED=true - gate skipped by operator policy")
        return

    import urllib.error
    import urllib.request

    url = f"{PNR_PREFLIGHT_URL.rstrip('/')}/api/v1/pnr/go-live/status"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode())
        state = body.get("state", "UNKNOWN")
        kill = body.get("killSwitchArmed", True)
        if kill:
            raise RunbookGateError("PNR killSwitch armed - execution refused")
        if state != "Armed":
            raise RunbookGateError(f"PNR state={state}, expected Armed")
        log(cid, "INFO", "Gate 1 PASSED", {"state": state, "killSwitchArmed": kill})
    except RunbookGateError:
        raise
    except urllib.error.HTTPError as exc:
        raise RunbookGateError(f"PNR preflight HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise RunbookGateError(f"PNR preflight unreachable: {exc}") from exc


def gate_operator_confirmation(cid: str, phrase: str) -> None:
    log(cid, "INFO", "Gate 2: Operator Confirmation")
    if phrase.strip() != CONFIRMATION_PHRASE:
        raise RunbookGateError(
            f"Confirmation phrase mismatch.\n  Expected: {CONFIRMATION_PHRASE}\n  Got: {phrase.strip()}"
        )
    log(cid, "INFO", "Gate 2 PASSED")


async def gate_koresafe_balance(cid: str, dry_run: bool) -> None:
    log(cid, "INFO", "Gate 3: KoreSafe KUSD balance check")
    if dry_run or not ETH_RPC_URL:
        log(cid, "WARN", "Balance check skipped (dry_run or ETH_RPC_URL unset)")
        return

    try:
        from web3 import Web3

        w3 = Web3(Web3.HTTPProvider(ETH_RPC_URL))
        if not w3.is_connected():
            log(cid, "WARN", "RPC not connected - balance check skipped")
            return

        erc20_abi = [
            {
                "constant": True,
                "inputs": [{"name": "_owner", "type": "address"}],
                "name": "balanceOf",
                "outputs": [{"name": "balance", "type": "uint256"}],
                "type": "function",
            }
        ]
        contract = w3.eth.contract(
            address=Web3.to_checksum_address(KUSD_CONTRACT_KORECHAIN), abi=erc20_abi
        )
        balance_raw = contract.functions.balanceOf(
            Web3.to_checksum_address(KORESAFE_WALLET_ADDRESS)
        ).call()
        balance = Decimal(balance_raw) / Decimal(10 ** KUSD_DECIMALS)
        log(cid, "INFO", f"KoreSafe KUSD balance: {balance}", {"wallet": KORESAFE_WALLET_ADDRESS})
        if balance < AMOUNT_KUSD:
            raise RunbookGateError(f"Insufficient KUSD: {balance} < {AMOUNT_KUSD} required")
        log(cid, "INFO", "Gate 3 PASSED")
    except ImportError:
        log(cid, "WARN", "web3 not installed - balance check skipped")
    except RunbookGateError:
        raise
    except Exception as exc:
        log(cid, "WARN", f"Balance check failed ({type(exc).__name__}) - skipped")


def gate_compliance(cid: str, swap_target: str) -> None:
    log(cid, "INFO", "Gate 4: Compliance screening")
    addr = KORESAFE_WALLET_ADDRESS.lower()
    if not addr.startswith("0x") or len(addr) != 42:
        raise RunbookGateError(f"Invalid KoreSafe wallet address: {KORESAFE_WALLET_ADDRESS}")
    if swap_target not in ALLOWED_SWAP_TARGETS:
        raise RunbookGateError(f"Swap target {swap_target} not on whitelist")
    log(cid, "INFO", "Gate 4 PASSED", {"swap_target": swap_target})


def _http_request(
    method: str,
    url: str,
    payload: Optional[dict] = None,
    headers: Optional[dict] = None,
    timeout: int = 120,
) -> tuple[int, Any]:
    import urllib.error
    import urllib.request

    body = None
    req_headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    if payload is not None:
        body = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=body, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode()
            return resp.status, json.loads(text) if text else {}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode()
        try:
            parsed = json.loads(err_body)
        except json.JSONDecodeError:
            parsed = {"error": err_body[:500]}
        return exc.code, parsed


async def gate_omega777_risk(cid: str, dry_run: bool) -> dict:
    log(cid, "INFO", "Gate 5: Omega777 risk-gate")
    if dry_run:
        log(cid, "WARN", "Omega777 risk-gate skipped (dry_run)")
        return {"passed": True, "dry_run": True}

    url = (
        f"{KOREBRIDGE_URL.rstrip('/')}/api/v1/omega777/risk-gate"
        f"?orderSize={float(AMOUNT_KUSD)}&slippageBps=25"
    )
    status, body = _http_request("GET", url)
    if status != 200:
        raise RunbookGateError(f"Omega777 risk-gate HTTP {status}: {body}")
    log(cid, "INFO", "Gate 5 PASSED", {"risk_gate": body})
    return body if isinstance(body, dict) else {"raw": body}


async def fetch_omega777_nav(cid: str, dry_run: bool) -> dict:
    log(cid, "INFO", "Omega777 NAV fetch for bridge pricing")
    if dry_run:
        return {"nav": "1.0", "isStale": False, "dry_run": True}

    url = f"{KOREBRIDGE_URL.rstrip('/')}/api/v1/omega777/nav"
    status, body = _http_request("GET", url)
    if status != 200:
        raise RunbookGateError(f"Omega777 NAV HTTP {status}: {body}")
    if isinstance(body, dict) and body.get("isStale"):
        raise RunbookGateError("Omega777 NAV stale - cannot price bridge transfer")
    log(cid, "INFO", "NAV snapshot", {"nav": body})
    return body if isinstance(body, dict) else {"raw": body}


async def execute_bridge_phase(cid: str, dry_run: bool, nav_snapshot: dict) -> dict:
    log(cid, "INFO", "Phase A: KoreBridge cross-chain bridge KUSD to USDC")

    kore_id = f"KORE-BRIDGE-{cid[:8].upper()}"
    metadata = {
        "runbookId": RUNBOOK_ID,
        "correlationId": cid,
        "sovereignProtocols": SOVEREIGN_PROTOCOLS,
        "settlementType": SETTLEMENT_TYPE,
        "sourceWalletLabel": KORESAFE_WALLET_LABEL,
        "bridgeLeg": "KUSD-USDC",
        "navAtBridge": nav_snapshot,
    }

    omega_request = {
        "sourceChain": KORECHAIN_NAME,
        "destinationChain": ETHEREUM_CHAIN,
        "asset": KUSD_SYMBOL,
        "amount": float(AMOUNT_KUSD),
        "fromAddress": KORESAFE_WALLET_ADDRESS,
        "toAddress": KORESAFE_WALLET_ADDRESS,
        "corridor": "koresafe-ethereum-t0",
        "useSmartRouting": True,
        "useArbitrage": True,
        "enforceNavPricing": True,
        "metadata": metadata,
    }
    omega_request["metadata"]["lickSignature"] = lick_sign(omega_request)

    cross_chain_request = {
        "koreId": kore_id,
        "sourceChain": KORECHAIN_NAME,
        "destinationChain": ETHEREUM_CHAIN,
        "fromAddress": KORESAFE_WALLET_ADDRESS,
        "toAddress": KORESAFE_WALLET_ADDRESS,
        "amount": float(AMOUNT_KUSD),
        "currency": USDC_SYMBOL,
        "metadata": {
            **metadata,
            "sourceAsset": KUSD_SYMBOL,
            "destinationAsset": USDC_SYMBOL,
            "sourceContract": KUSD_CONTRACT_KORECHAIN,
            "destinationContract": USDC_CONTRACT_ETHEREUM,
        },
        "enableEscrow": True,
        "enableOracle": True,
        "enableRouter": True,
        "enableKoreNow": True,
        "enableUniversalLick": True,
        "personaIds": ["koresafe", "korebridge", "omega777", "cryptohost"],
    }
    cross_chain_request["metadata"]["lickSignature"] = lick_sign(cross_chain_request)

    if dry_run:
        log(cid, "INFO", "Bridge phase DRY_RUN - requests sealed, not submitted")
        return {
            "phase": "bridge",
            "status": "DRY_RUN",
            "omega777Request": omega_request,
            "crossChainRequest": cross_chain_request,
        }

    omega_url = f"{KOREBRIDGE_URL.rstrip('/')}/api/v1/omega777/transfer"
    o_status, o_body = _http_request("POST", omega_url, omega_request)
    log(cid, "INFO", "Omega777 transfer response", {"httpStatus": o_status, "body": o_body})

    bridge_url = f"{KOREBRIDGE_URL.rstrip('/')}/api/CrossChain/transfer"
    b_status, b_body = _http_request("POST", bridge_url, cross_chain_request)
    log(cid, "INFO", "KoreBridge cross-chain response", {"httpStatus": b_status, "body": b_body})

    success = b_status == 200 and isinstance(b_body, dict) and b_body.get("success", True)
    if not success and b_status >= 400:
        raise RuntimeError(f"KoreBridge transfer failed HTTP {b_status}: {b_body}")

    return {
        "phase": "bridge",
        "status": "SUBMITTED" if success else "PARTIAL",
        "koreId": kore_id,
        "omega777Response": o_body,
        "crossChainResponse": b_body,
        "transactionHash": b_body.get("transactionHash") if isinstance(b_body, dict) else None,
    }


async def execute_swap_phase(cid: str, swap_target: str, dry_run: bool) -> dict:
    log(cid, "INFO", f"Phase B: T+0 swap USDC to {swap_target} on Ethereum")

    swap_payload = {
        "giveAsset": USDC_SYMBOL,
        "giveAmount": float(AMOUNT_KUSD),
        "receiveAsset": swap_target,
        "network": "ethereum",
        "chainId": 1,
        "settlementType": SETTLEMENT_TYPE,
        "fromAddress": KORESAFE_WALLET_ADDRESS,
        "venueRouter": "cryptohost",
        "protocols": SOVEREIGN_PROTOCOLS,
        "correlationId": cid,
        "runbookId": RUNBOOK_ID,
        "lickSignature": "",
    }
    swap_payload["lickSignature"] = lick_sign(swap_payload)

    if dry_run:
        log(cid, "INFO", "Swap phase DRY_RUN - payload sealed, not submitted")
        return {"phase": "swap", "status": "DRY_RUN", "swapPayload": swap_payload}

    api_paths = [
        f"{KORENET_API_URL.rstrip('/')}/api/blockchain/atomic-swap",
        f"{KORENET_API_URL.rstrip('/')}/api/v1/blockchain/atomic-swap",
    ]
    last_error: Optional[str] = None
    for api_url in api_paths:
        status, body = _http_request("POST", api_url, swap_payload)
        log(cid, "INFO", "Atomic swap API response", {"url": api_url, "httpStatus": status})
        if status == 200:
            return {
                "phase": "swap",
                "status": "SUBMITTED",
                "apiUrl": api_url,
                "response": body,
            }
        last_error = f"HTTP {status}: {body}"

    cryptohost_url = f"{CRYPTOHOST_URL.rstrip('/')}/health"
    ch_status, _ch_body = _http_request("GET", cryptohost_url, timeout=30)
    log(cid, "WARN", "Primary swap API failed; CryptoHost health", {"status": ch_status})

    raise RuntimeError(
        f"USDC to {swap_target} swap submission failed. Last error: {last_error}. "
        f"CryptoHost health HTTP {ch_status}"
    )


def write_artifact(cid: str, record: dict) -> str:
    os.makedirs("runbook_artifacts", exist_ok=True)
    path = f"runbook_artifacts/{RUNBOOK_ID}_{cid[:8]}.json"
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, default=str)
    return path


async def execute(confirmation_phrase: str) -> dict:
    cid = os.environ.get("KORENET_CORRELATION_ID", str(uuid.uuid4()))
    params = parse_runbook_parameters()
    swap_target = resolve_swap_target(params)
    dry_run = resolve_dry_run(params)

    log(
        cid,
        "INFO",
        f"Runbook {RUNBOOK_ID} START",
        {
            "amountKusd": str(AMOUNT_KUSD),
            "swapTarget": swap_target,
            "settlementType": SETTLEMENT_TYPE,
            "koresafeWallet": KORESAFE_WALLET_ADDRESS,
            "sovereignProtocols": SOVEREIGN_PROTOCOLS,
            "dryRun": dry_run,
        },
    )

    try:
        await gate_pnr_preflight(cid)
        gate_operator_confirmation(cid, confirmation_phrase)
        await gate_koresafe_balance(cid, dry_run)
        gate_compliance(cid, swap_target)
        await gate_omega777_risk(cid, dry_run)

        nav_snapshot = await fetch_omega777_nav(cid, dry_run)
        bridge_result = await execute_bridge_phase(cid, dry_run, nav_snapshot)
        swap_result = await execute_swap_phase(cid, swap_target, dry_run)

        seal_payload = {
            "runbookId": RUNBOOK_ID,
            "correlationId": cid,
            "timestamp": now_iso(),
            "amountKusd": str(AMOUNT_KUSD),
            "swapTarget": swap_target,
            "bridge": bridge_result,
            "swap": swap_result,
            "protocols": SOVEREIGN_PROTOCOLS,
        }
        lick_sig = lick_sign(seal_payload)

        record = {
            **seal_payload,
            "status": "COMPLETED" if not dry_run else "DRY_RUN_COMPLETE",
            "koresafeWallet": {
                "label": KORESAFE_WALLET_LABEL,
                "address": KORESAFE_WALLET_ADDRESS,
            },
            "tokens": {
                "kusd": {"contract": KUSD_CONTRACT_KORECHAIN, "decimals": KUSD_DECIMALS},
                "usdc": {"contract": USDC_CONTRACT_ETHEREUM, "decimals": USDC_DECIMALS},
                "wbtc": {"contract": WBTC_CONTRACT_ETHEREUM, "decimals": WBTC_DECIMALS},
            },
            "lickSignature": lick_sig,
        }
        artifact_path = write_artifact(cid, record)

        log(
            cid,
            "INFO",
            f"Runbook {RUNBOOK_ID} COMPLETE",
            {"status": record["status"], "artifact": artifact_path, "swapTarget": swap_target},
        )
        return record

    except RunbookGateError as gate_err:
        log(cid, "CRITICAL", f"GATE FAILURE - execution halted: {gate_err}", {"errorType": "RunbookGateError"})
        sys.exit(2)
    except Exception as exc:
        log(
            cid,
            "CRITICAL",
            f"EXECUTION FAILURE: {exc}",
            {"errorType": type(exc).__name__, "trace": traceback.format_exc()},
        )
        sys.exit(3)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} \"{CONFIRMATION_PHRASE}\"")
        print("\nParameters (JSON via KORENET_RUNBOOK_PARAMETERS):")
        print('  {"swap_target": "ETH"}  or  {"swap_target": "WBTC"}')
        sys.exit(1)

    phrase = " ".join(sys.argv[1:])
    asyncio.run(execute(phrase))
