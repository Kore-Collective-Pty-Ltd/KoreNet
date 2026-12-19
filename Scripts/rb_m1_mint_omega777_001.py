#!/usr/bin/env python3
"""RB-M1-MINT-OMEGA777-001 — governed M1 mint to the OMEGA777 bound KoreChain address.

Mints the declaration-specified M1 amount (KUSDv2 carrier token, 6 decimals) to
the vault's bound KoreChain deposit address using the chain's mint authority
key held in Key Vault custody (koreconfigsa/KORECHAIN-M1-MINT-AUTHORITY-KEY).

Hard rules:
  * FIAT-BACKED ORDERING: refuses unless the fiat vault leg already holds the
    exact declared USD balance (1:1 backing established before issuance).
  * Amount and recipient come ONLY from the vault declaration, never parameters.
  * mint(address,uint256,string) on the pinned KUSDv2 contract, chainId 7777,
    with a provenance string naming this runbook and the correlation id.
  * The minting key never appears in logs, parameters or evidence — only the
    derived address is recorded.
  * Post-mint balanceOf verification is mandatory; mismatch = FAILED.
  * Idempotent: if the bound address already holds exactly the declared amount
    and no further mint is required, completes without sending a transaction.

Kore Collective (Pty) Ltd · 2020/118214/07
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

RUNBOOK_ID = "RB-M1-MINT-OMEGA777-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "MINT_DECLARED_M1_TO_BOUND_KORECHAIN_ADDRESS"
DECLARATION_ROOT = "config/vaults/"

CHAIN_ID = 7777
RPC_URL = os.environ.get("KORECHAIN_RPC_URL", "https://rpc.korenet.cloud")
TOKEN_CONTRACT = "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9"
MINT_SELECTOR = "0xd3fc9864"  # mint(address,uint256,string) — canonical on-chain usage
KEY_VAULT_URL = os.environ.get("KORENET_KEYVAULT_URL", "https://koreconfigsa.vault.azure.net/")
MINT_KEY_SECRET = "KORECHAIN-M1-MINT-AUTHORITY-KEY"
MINT_AUTHORITY_ADDRESS = "0xfe0df97e10f04cb100065334cd2117f01baf6f90"

FIAT_CHECK_SQL = r"""
SELECT v.Balance
  FROM fabric.Vaults v
 WHERE v.Id = ?
"""


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "vault.m1.mint",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": True,
                **extra,
            },
            indent=2,
            default=str,
        )
    )


def fail(correlation_id: str, reason: str, **extra: Any) -> None:
    emit("FAILED", correlation_id, reason, **extra)
    raise SystemExit(1)


def parse_parameters(correlation_id: str) -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        fail(correlation_id, "invalid runbook parameters", error=str(exc))
    if not isinstance(parameters, dict):
        fail(correlation_id, "runbook parameters must be an object")
    return parameters


def validate_gate(parameters: dict[str, Any], correlation_id: str) -> bool:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        fail(correlation_id, "runbook id mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        fail(correlation_id, "confirmation phrase mismatch")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        fail(correlation_id, "executionIntentObject is required")
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
    ):
        fail(correlation_id, "execution intent mismatch")
    return parameters.get("execute") is True


def load_declaration(ref: str, correlation_id: str) -> dict[str, Any]:
    normalised = ref.replace("\\", "/")
    if not normalised.startswith(DECLARATION_ROOT) or ".." in normalised:
        fail(correlation_id, "declaration reference must be under config/vaults/")
    candidates = [normalised]
    if os.path.exists("/workspace"):
        candidates.insert(0, os.path.join("/workspace", normalised))
    path = next((c for c in candidates if os.path.exists(c)), None)
    if path is None:
        fail(correlation_id, "declaration file not found", reference=normalised)
    try:
        import yaml

        with open(path, encoding="utf-8") as fh:
            return yaml.safe_load(fh)
    except Exception as exc:
        fail(correlation_id, "declaration parse failure", error=str(exc))
    return {}


def resolve_targets(decl: dict[str, Any], correlation_id: str) -> tuple[str, Decimal, Decimal, str]:
    """Return (fiat_vault_id, declared_m1, declared_usd, bound_address)."""
    try:
        vaults = decl["vaults"] if "vaults" in decl else decl["inventory"]["vaults"]
    except Exception:
        vaults = None
    if not isinstance(vaults, list):
        # declaration shape: top-level 'inventory' list per omega777 yaml
        inv = decl.get("inventory") or decl.get("vaults")
        if isinstance(inv, dict):
            vaults = inv.get("vaults")
    if not isinstance(vaults, list):
        fail(correlation_id, "declaration vault inventory not resolvable")
    m1_entry = None
    fiat_entry = None
    for v in vaults:
        if not isinstance(v, dict):
            continue
        cur = str(v.get("currency", "")).upper()
        vid = str(v.get("vault_id", ""))
        if cur == "M1" and "M1" in vid:
            m1_entry = v
        if cur == "USD" and "USD" in vid:
            fiat_entry = v
    if m1_entry is None or fiat_entry is None:
        fail(correlation_id, "declaration must carry both M1 and USD vault entries")
    declared_m1 = Decimal(str(m1_entry.get("declared_balance_m1")))
    declared_usd = Decimal(str(fiat_entry.get("declared_balance_usd", fiat_entry.get("declared_balance"))))
    if declared_m1 != declared_usd:
        fail(correlation_id, "declaration M1/USD amounts diverge — 1:1 invariant broken",
             declaredM1=str(declared_m1), declaredUsd=str(declared_usd))
    addresses = decl.get("wallet", {}).get("addresses") or decl.get("addresses") or []
    bound = None
    if isinstance(addresses, dict):
        addresses = [addresses]
    for a in addresses:
        if isinstance(a, dict) and "korechain" in str(a.get("chain", a.get("network", ""))).lower():
            bound = a.get("deposit") or a.get("address")
    if bound is None:
        # fall back: scan whole declaration for the deposit pattern
        txt = json.dumps(decl)
        import re

        m = re.search(r'"deposit":\s*"(0x[0-9a-fA-F]{40})"', txt)
        if m:
            bound = m.group(1)
    if not bound:
        fail(correlation_id, "bound KoreChain deposit address not resolvable from declaration")
    return str(fiat_entry.get("vault_id")), declared_m1, declared_usd, bound


def sql_connect(correlation_id: str):
    try:
        import pyodbc
    except ImportError:
        fail(correlation_id, "pyodbc unavailable in executor image")
    server = os.environ.get("KORENET_SQL_SERVER", "korenet-sql-server.database.windows.net")
    database = os.environ.get("KORENET_SQL_DATABASE", "korenet-sql-db")
    client_id = os.environ.get("AZURE_CLIENT_ID")
    client_secret = os.environ.get("AZURE_CLIENT_SECRET")
    tenant_id = os.environ.get("AZURE_TENANT_ID")
    if not all([client_id, client_secret, tenant_id]):
        fail(correlation_id, "Azure SP credentials not in environment")
    import struct

    try:
        from azure.identity import ClientSecretCredential

        cred = ClientSecretCredential(tenant_id=tenant_id, client_id=client_id, client_secret=client_secret)
        token = cred.get_token("https://database.windows.net/.default").token
    except Exception as exc:
        fail(correlation_id, "SQL token acquisition failed", error=str(exc))
    token_bytes = token.encode("utf-16-le")
    token_struct = struct.pack(f"<I{len(token_bytes)}s", len(token_bytes), token_bytes)
    conn_str = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{server},1433;Database={database};Encrypt=yes;TrustServerCertificate=no;"
    )
    try:
        return pyodbc.connect(conn_str, attrs_before={1256: token_struct})
    except Exception as exc:
        fail(correlation_id, "SQL connection failed", error=str(exc))
    return None


def verify_fiat_backing(conn, fiat_vault_id: str, expected_usd: Decimal, correlation_id: str) -> None:
    row = conn.cursor().execute(FIAT_CHECK_SQL, fiat_vault_id).fetchone()
    if row is None:
        fail(correlation_id, "fiat vault row absent — creation gate incomplete", fiatVault=fiat_vault_id)
    balance = Decimal(str(row[0]))
    if balance != expected_usd:
        fail(
            correlation_id,
            "fiat backing invariant unmet — refusing to mint unbacked M1",
            fiatVault=fiat_vault_id,
            fiatBalance=str(balance),
            requiredExact=str(expected_usd),
        )


def kv_mint_key(correlation_id: str) -> str:
    try:
        from azure.identity import ClientSecretCredential
        from azure.keyvault.secrets import SecretClient

        cred = ClientSecretCredential(
            tenant_id=os.environ["AZURE_TENANT_ID"],
            client_id=os.environ["AZURE_CLIENT_ID"],
            client_secret=os.environ["AZURE_CLIENT_SECRET"],
        )
        client = SecretClient(vault_url=KEY_VAULT_URL, credential=cred)
        value = client.get_secret(MINT_KEY_SECRET).value
    except Exception as exc:
        fail(correlation_id, "mint authority key not retrievable from custody", error=type(exc).__name__)
    key = (value or "").strip().replace("0x", "")
    if len(key) != 64:
        fail(correlation_id, "custody key malformed")
    return key


def rpc(method: str, params: list, correlation_id: str):
    import urllib.request

    req = urllib.request.Request(
        RPC_URL,
        data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        return json.loads(urllib.request.urlopen(req, timeout=60).read())
    except Exception as exc:
        fail(correlation_id, "chain RPC unreachable", error=str(exc), rpc=RPC_URL)
    return {}


def encode_mint_calldata(recipient: str, amount_raw: int, provenance: str) -> str:
    recipient_word = recipient.lower().replace("0x", "").rjust(64, "0")
    amount_word = hex(amount_raw)[2:].rjust(64, "0")
    encoded = provenance.encode()
    offset_word = hex(0x60)[2:].rjust(64, "0")
    length_word = hex(len(encoded))[2:].rjust(64, "0")
    data_hex = encoded.hex()
    data_hex += "0" * ((64 - len(data_hex) % 64) % 64)
    return MINT_SELECTOR + recipient_word + amount_word + offset_word + length_word + data_hex


def main() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID") or os.environ.get("CORRELATION_ID") or "unknown"
    parameters = parse_parameters(correlation_id)
    execute = validate_gate(parameters, correlation_id)

    decl_ref = parameters.get("vaultDeclarationRef") or "config/vaults/omega777-barclays-tokenisation-m1-vault.yaml"
    decl = load_declaration(decl_ref, correlation_id)
    fiat_vault_id, declared_m1, declared_usd, bound = resolve_targets(decl, correlation_id)

    amount_raw = int(declared_m1 * Decimal(1_000_000))  # 6 decimals, exact
    emit(
        "GATE_PASSED",
        correlation_id,
        "intent validated; resolving preconditions",
        declaredM1=str(declared_m1),
        amountRaw=str(amount_raw),
        boundAddress=bound,
        tokenContract=TOKEN_CONTRACT,
        chainId=CHAIN_ID,
    )

    # 1) fiat backing must already be in place (owner-specified ordering: fiat first, mint 1:1)
    conn = sql_connect(correlation_id)
    verify_fiat_backing(conn, fiat_vault_id, declared_usd, correlation_id)

    # 2) idempotency: already at target?
    bal_data = "0x70a08231" + bound.lower().replace("0x", "").rjust(64, "0")
    res = rpc("eth_call", [{"to": TOKEN_CONTRACT, "data": bal_data}, "latest"], correlation_id)
    current = int(res.get("result", "0x0"), 16) if res.get("result") else 0
    if current == amount_raw:
        emit(
            "COMPLETED",
            correlation_id,
            "bound address already holds exactly the declared amount — no transaction sent",
            boundAddress=bound,
            balanceRaw=str(current),
            idempotent=True,
        )
        return
    if current != 0:
        fail(
            correlation_id,
            "bound address holds an unexpected non-zero balance — refusing to mint",
            boundAddress=bound,
            balanceRaw=str(current),
        )

    if not execute:
        emit(
            "DRY_RUN",
            correlation_id,
            "preconditions verified; execute=false so no transaction sent",
            declaredM1=str(declared_m1),
            boundAddress=bound,
        )
        return

    # 3) custody key + derivation check
    key = kv_mint_key(correlation_id)
    try:
        from eth_account import Account

        acct = Account.from_key(key)
    except Exception as exc:
        fail(correlation_id, "custody key unusable", error=type(exc).__name__)
    if acct.address.lower() != MINT_AUTHORITY_ADDRESS.lower():
        fail(correlation_id, "custody key does not derive to the mint authority address", derived=acct.address)

    # 4) simulate first — a reverting mint must never be broadcast
    provenance = f"M1_ISSUANCE_OMEGA777-BARCGB22_{RUNBOOK_ID}_{correlation_id[:8]}"
    calldata = encode_mint_calldata(bound, amount_raw, provenance)
    sim = rpc(
        "eth_call",
        [{"from": acct.address, "to": TOKEN_CONTRACT, "data": calldata}, "latest"],
        correlation_id,
    )
    if "error" in sim:
        fail(correlation_id, "mint simulation reverted — refusing broadcast", error=str(sim["error"])[:200])

    # 5) sign + broadcast
    chain_id_res = rpc("eth_chainId", [], correlation_id)
    live_chain = int(chain_id_res.get("result", "0x0"), 16)
    if live_chain != CHAIN_ID:
        fail(correlation_id, "chain id mismatch", expected=CHAIN_ID, actual=live_chain)
    nonce_res = rpc("eth_getTransactionCount", [acct.address, "latest"], correlation_id)
    nonce = int(nonce_res.get("result", "0x0"), 16)
    gas_price_res = rpc("eth_gasPrice", [], correlation_id)
    gas_price = int(gas_price_res.get("result", "0x0"), 16)
    est = rpc("eth_estimateGas", [{"from": acct.address, "to": TOKEN_CONTRACT, "data": calldata}], correlation_id)
    if "error" in est:
        fail(correlation_id, "gas estimation failed", error=str(est["error"])[:200])
    gas = int(est.get("result", "0x0"), 16) * 2  # headroom
    tx = {
        "chainId": CHAIN_ID,
        "nonce": nonce,
        "gasPrice": gas_price,
        "gas": gas,
        "to": TOKEN_CONTRACT,
        "value": 0,
        "data": calldata,
    }
    signed = acct.sign_transaction(tx)
    send = rpc("eth_sendRawTransaction", [signed.rawTransaction.hex()], correlation_id)
    if "error" in send:
        fail(correlation_id, "broadcast rejected", error=str(send["error"])[:300])
    tx_hash = send.get("result")
    emit(
        "BROADCAST",
        correlation_id,
        "mint transaction broadcast; awaiting receipt",
        txHash=tx_hash,
        provenance=provenance,
    )

    # 6) receipt + post-mint verification
    import time

    receipt = None
    for _ in range(60):
        r = rpc("eth_getTransactionReceipt", [tx_hash], correlation_id)
        if r.get("result"):
            receipt = r["result"]
            break
        time.sleep(2)
    if receipt is None:
        fail(correlation_id, "receipt timeout — transaction state unknown", txHash=tx_hash)
    if int(receipt.get("status", "0x0"), 16) != 1:
        fail(correlation_id, "mint transaction reverted on-chain", txHash=tx_hash)

    res2 = rpc("eth_call", [{"to": TOKEN_CONTRACT, "data": bal_data}, "latest"], correlation_id)
    post = int(res2.get("result", "0x0"), 16) if res2.get("result") else 0
    if post != amount_raw:
        fail(
            correlation_id,
            "post-mint balance mismatch",
            txHash=tx_hash,
            expectedRaw=str(amount_raw),
            actualRaw=str(post),
        )

    emit(
        "COMPLETED",
        correlation_id,
        "M1 mint executed and verified on-chain",
        txHash=tx_hash,
        blockNumber=int(receipt.get("blockNumber", "0x0"), 16),
        boundAddress=bound,
        mintedRaw=str(amount_raw),
        mintedM1=str(declared_m1),
        postBalanceRaw=str(post),
        provenance=provenance,
        fiatBackingVerified=True,
        fiatVault=fiat_vault_id,
    )


if __name__ == "__main__":
    main()
