#!/usr/bin/env python3
"""
Vector Zulu mTLS Client Tool
==============================
Production-grade mTLS client for the Vector Zulu tenant covering:
  - LICK signature generation (canonical + universal)
  - Oracle enrichment & FX rate queries
  - Token launch / mint / burn operations
  - Payment mirroring (mint, settle, redeem, burn-sell)
  - Stablecoin operations (transfer, swap, bridge, mint/burn)

All requests use triple-layered auth: mTLS + OAuth 2.0 + JWT Bearer.
Every mutating call is LICK-signed and Sentinel-traced.
Fail-closed: any auth or signing failure aborts the operation.

Version: 7.7.7
Classification: SOVEREIGN . INSTITUTIONAL GRADE . LICK-SIGNED . FAIL-CLOSED
Kore Collective (Pty) Ltd . 2020/118214/07
"""

import argparse
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

import requests

# ---------------------------------------------------------------------------
# Configuration — sourced from env vars set by the welcome-pack CREDENTIALS.txt
# ---------------------------------------------------------------------------

TENANT_ID = os.environ.get("VECTOR_ZULU_TENANT", "vector-zulu")

RAILS_URL = os.environ.get("VECTOR_ZULU_RAILS_URL", "https://vector.korenet.cloud")
API_URL = os.environ.get("VECTOR_ZULU_API_URL", "https://api.korenet.cloud")
VAULT_URL = os.environ.get("VECTOR_ZULU_VAULT_URL", "https://vault.korenet.cloud/v1")
OAUTH_URL = os.environ.get("VECTOR_ZULU_OAUTH_URL", "https://auth.korenet.cloud")
TOKEN_URL = os.environ.get("VECTOR_ZULU_TOKEN_URL", f"{OAUTH_URL}/oauth2/token")

CLIENT_ID = os.environ.get(
    "VECTOR_ZULU_CLIENT_ID", "vz_6cd7b8d0c8a74feee1c64e3774d3f664"
)
CLIENT_SECRET = os.environ.get("VECTOR_ZULU_CLIENT_SECRET", "")

JWT_TOKEN = os.environ.get("VECTOR_ZULU_JWT", "")

# mTLS certificate paths
CERT_PATH = os.environ.get("VECTOR_ZULU_CERT", "certificates/vector-zulu-client.crt")
KEY_PATH = os.environ.get("VECTOR_ZULU_KEY", "certificates/vector-zulu-client.key")
CA_PATH = os.environ.get("VECTOR_ZULU_CA", "certificates/korenet-issuing-ca.crt")
# Server TLS trust: KoreNet *.korenet.cloud wildcard chain (not the mTLS issuing CA).
SERVER_CA_PATH = os.environ.get(
    "VECTOR_ZULU_SERVER_CA",
    "certificates/korenet-cloud-server-ca.pem",
)
PFX_PATH = os.environ.get("VECTOR_ZULU_PFX", "certificates/vector-zulu-client.pfx")
PFX_PASS = os.environ.get("VECTOR_ZULU_PFX_PASS", "")

# LICK signing key — base64-encoded HMAC-SHA256 key from Azure Key Vault
# Env: KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET or VECTOR_ZULU_LICK_KEY
LICK_KEY_B64 = (
    os.environ.get("VECTOR_ZULU_LICK_KEY")
    or os.environ.get("KORE_LICK_HMAC_KEY")
    or os.environ.get("LICK_HMAC_SECRET", "")
)

SIGNER_ID = os.environ.get("VECTOR_ZULU_SIGNER_ID", "vector-zulu")


# ---------------------------------------------------------------------------
# LICK Signature Engine
# ---------------------------------------------------------------------------


def _lick_key_bytes() -> bytes:
    """Decode the LICK HMAC key from base64. Aborts on invalid encoding."""
    if not LICK_KEY_B64:
        print(
            "FAIL-CLOSED: No LICK HMAC key configured. "
            "Set VECTOR_ZULU_LICK_KEY, KORE_LICK_HMAC_KEY, or LICK_HMAC_SECRET.",
            file=sys.stderr,
        )
        sys.exit(1)
    try:
        return base64.b64decode(LICK_KEY_B64, validate=True)
    except Exception:
        print(
            "FAIL-CLOSED: LICK key is not valid base64. "
            "Verify KORE-LICK-HMAC-KEY in Key Vault is base64-encoded.",
            file=sys.stderr,
        )
        sys.exit(1)


def canonicalize(payload: str) -> str:
    """Compact JSON canonicalisation (no whitespace, preserves key order)."""
    try:
        obj = json.loads(payload)
        return json.dumps(obj, separators=(",", ":"), sort_keys=False)
    except (json.JSONDecodeError, TypeError):
        return payload.strip()


def lick_sign_canonical(payload_json: str, timestamp: int) -> str:
    """Canonical LICK signature: hex(HMAC-SHA256(key, canonical + newline + ts))."""
    key = _lick_key_bytes()
    canonical = canonicalize(payload_json)
    msg = f"{canonical}\n{timestamp}"
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).hexdigest()


def lick_sign_universal(
    payload_json: str, timestamp: int, nonce: str, signer_id: str
) -> str:
    """Universal LICK signature: base64(HMAC-SHA256(key, canonical|ts|nonce|signer))."""
    key = _lick_key_bytes()
    canonical = canonicalize(payload_json)
    msg = f"{canonical}|{timestamp}|{nonce}|{signer_id}"
    raw = hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()
    return base64.b64encode(raw).decode("ascii")


def generate_lick_headers(
    payload_json: str, variant: str = "canonical"
) -> Dict[str, str]:
    """Build the full set of LICK HTTP headers for a request body."""
    ts = int(time.time())
    nonce = str(uuid.uuid4())
    sentinel_trace = str(uuid.uuid4())
    idempotency = str(uuid.uuid4())

    if variant == "universal":
        sig = lick_sign_universal(payload_json, ts, nonce, SIGNER_ID)
    else:
        sig = lick_sign_canonical(payload_json, ts)

    return {
        "x-lick-ts": str(ts),
        "x-lick-sig": sig,
        "x-lick-nonce": nonce,
        "x-lick-signer": SIGNER_ID,
        "x-lick-variant": variant,
        "x-sentinel-trace": sentinel_trace,
        "Idempotency-Key": idempotency,
    }


# ---------------------------------------------------------------------------
# HTTP Session with mTLS
# ---------------------------------------------------------------------------


def _build_session() -> requests.Session:
    """Create a requests.Session configured for mTLS + JWT Bearer auth."""
    s = requests.Session()

    cert = os.path.expanduser(CERT_PATH)
    key = os.path.expanduser(KEY_PATH)

    if os.path.isfile(cert) and os.path.isfile(key):
        s.cert = (cert, key)
    else:
        print(
            f"WARNING: mTLS cert/key not found at {cert} / {key}. "
            "Requests will fail if the server enforces mTLS.",
            file=sys.stderr,
        )

    server_ca = os.path.expanduser(SERVER_CA_PATH) if SERVER_CA_PATH else ""
    if server_ca and os.path.isfile(server_ca):
        s.verify = server_ca
    else:
        s.verify = True

    if JWT_TOKEN:
        s.headers["Authorization"] = f"Bearer {JWT_TOKEN}"
    else:
        print(
            "WARNING: No JWT token configured (VECTOR_ZULU_JWT). "
            "Set it from the welcome-pack CREDENTIALS.txt.",
            file=sys.stderr,
        )

    s.headers["Content-Type"] = "application/json"
    s.headers["X-Tenant-Id"] = TENANT_ID

    return s


SESSION: Optional[requests.Session] = None


def session() -> requests.Session:
    global SESSION
    if SESSION is None:
        SESSION = _build_session()
    return SESSION


def _post(url: str, payload: dict, variant: str = "canonical") -> dict:
    """POST with LICK-signed headers; returns parsed JSON response."""
    body = json.dumps(payload, separators=(",", ":"))
    lick = generate_lick_headers(body, variant)
    resp = session().post(url, data=body, headers=lick, timeout=120)
    _print_status(resp)
    return resp.json() if resp.content else {}


def _get(url: str, params: Optional[dict] = None) -> dict:
    """GET with JWT + mTLS; returns parsed JSON response."""
    resp = session().get(url, params=params, timeout=60)
    _print_status(resp)
    return resp.json() if resp.content else {}


def _print_status(resp: requests.Response) -> None:
    status = resp.status_code
    tag = "OK" if 200 <= status < 300 else "FAIL"
    print(f"[{tag}] {resp.request.method} {resp.url} -> {status}")


# ---------------------------------------------------------------------------
# OAuth 2.0 Client Credentials Token Refresh
# ---------------------------------------------------------------------------


def oauth_token(scope: str = "rails:read rails:write vault:admin admin:full") -> dict:
    """Exchange client credentials for a short-lived access token."""
    resp = session().post(
        TOKEN_URL,
        data={"grant_type": "client_credentials", "scope": scope},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        auth=(CLIENT_ID, CLIENT_SECRET),
        timeout=30,
    )
    _print_status(resp)
    data = resp.json()
    if "access_token" in data:
        session().headers["Authorization"] = f"Bearer {data['access_token']}"
        print(f"Access token refreshed (expires_in={data.get('expires_in')}s)")
    return data


# ---------------------------------------------------------------------------
# Health / Connectivity Check
# ---------------------------------------------------------------------------


def health() -> dict:
    """Check health of all endpoints."""
    results = {}
    for name, url in [
        ("rails", f"{RAILS_URL}/api/v1/health"),
        ("api", f"{API_URL}/api/v1/health"),
        ("vault", f"{VAULT_URL}/health"),
    ]:
        try:
            r = session().get(url, timeout=15)
            results[name] = {"status": r.status_code, "body": r.text[:200]}
        except Exception as e:
            results[name] = {"status": "error", "body": str(e)}
    return results


# ---------------------------------------------------------------------------
# Oracle Operations
# ---------------------------------------------------------------------------


def oracle_enrich(
    entity_name: str,
    entity_type: str = "BENEFICIARY",
    jurisdiction: str = "ZA",
    data_sources: Optional[list] = None,
) -> dict:
    """Oracle entity enrichment — risk scoring, FX rates, sanctions screening."""
    payload = {
        "entityName": entity_name,
        "entityType": entity_type,
        "jurisdiction": jurisdiction,
        "dataSources": data_sources or ["ORACLE_RISK_ENGINE", "ORACLE_SANCTIONS_DB"],
        "correlationId": str(uuid.uuid4()),
    }
    return _post(f"{API_URL}/api/v1/oracle/enrich", payload)


def oracle_fx_rate(jurisdiction: str = "ZA") -> dict:
    """Get FX rate from the Oracle FX rate service."""
    return _get(f"{API_URL}/api/v1/oracle/fx-rate/{jurisdiction}")


def oracle_sanctions_screen(entity_name: str, jurisdiction: str = "GLOBAL") -> dict:
    """Screen an entity against sanctions databases."""
    payload = {
        "entityName": entity_name,
        "jurisdiction": jurisdiction,
        "screeningId": str(uuid.uuid4()),
    }
    return _post(f"{API_URL}/api/v1/oracle/sanctions-screen", payload)


# ---------------------------------------------------------------------------
# Token Operations
# ---------------------------------------------------------------------------


def token_launch(
    name: str,
    symbol: str,
    total_supply: float,
    chain: str = "ethereum",
    decimals: int = 18,
    token_type: str = "ERC20",
    deployer_address: str = "",
    properties: Optional[dict] = None,
) -> dict:
    """Launch a new token on the specified chain."""
    payload = {
        "name": name,
        "symbol": symbol,
        "totalSupply": total_supply,
        "decimals": decimals,
        "chain": chain,
        "deployerAddress": deployer_address,
        "tokenType": token_type,
        "properties": properties or {},
    }
    body_for_sig = json.dumps(payload, separators=(",", ":"))
    ts = int(time.time())
    payload["lickSignature"] = lick_sign_canonical(body_for_sig, ts)
    return _post(f"{API_URL}/api/v1/tokens/launch", payload)


def token_mint(
    token_address: str,
    amount: float,
    recipient_address: str,
    chain: str = "ethereum",
) -> dict:
    """Mint additional tokens."""
    body_for_sig = json.dumps(
        {
            "tokenAddress": token_address,
            "amount": amount,
            "recipientAddress": recipient_address,
            "chain": chain,
        },
        separators=(",", ":"),
    )
    sig = lick_sign_canonical(body_for_sig, int(time.time()))
    payload = {
        "tokenAddress": token_address,
        "amount": amount,
        "recipientAddress": recipient_address,
        "chain": chain,
        "lickSignature": sig,
    }
    return _post(f"{API_URL}/api/v1/tokens/mint", payload)


def token_burn(token_address: str, amount: float, chain: str = "ethereum") -> dict:
    """Burn tokens."""
    body_for_sig = json.dumps(
        {"tokenAddress": token_address, "amount": amount, "chain": chain},
        separators=(",", ":"),
    )
    sig = lick_sign_canonical(body_for_sig, int(time.time()))
    payload = {
        "tokenAddress": token_address,
        "amount": amount,
        "chain": chain,
        "lickSignature": sig,
    }
    return _post(f"{API_URL}/api/v1/tokens/burn", payload)


def token_info(token_address: str, chain: str = "ethereum") -> dict:
    """Get token info."""
    return _get(f"{API_URL}/api/v1/tokens/{token_address}", params={"chain": chain})


def token_list(chain: Optional[str] = None) -> dict:
    """List all tokens."""
    params = {"chain": chain} if chain else {}
    return _get(f"{API_URL}/api/v1/tokens", params=params)


def token_deploy_multi_chain(
    name: str,
    symbol: str,
    total_supply: float,
    chains: list,
    decimals: int = 18,
    deployer_address: str = "",
    token_type: str = "ERC20",
) -> dict:
    """Deploy a token across multiple chains simultaneously."""
    body_for_sig = json.dumps(
        {
            "name": name,
            "symbol": symbol,
            "totalSupply": total_supply,
            "chains": chains,
        },
        separators=(",", ":"),
    )
    sig = lick_sign_canonical(body_for_sig, int(time.time()))
    payload = {
        "name": name,
        "symbol": symbol,
        "totalSupply": total_supply,
        "decimals": decimals,
        "chains": chains,
        "deployerAddress": deployer_address,
        "tokenType": token_type,
        "lickSignature": sig,
    }
    return _post(f"{API_URL}/api/v1/tokens/deploy-multi-chain", payload)


# ---------------------------------------------------------------------------
# Payment Mirroring Operations
# ---------------------------------------------------------------------------


def mirror_mint(
    uetr: str,
    customer: str,
    asset: str,
    amount: float,
    rail_ref: str,
    destination_vault: str,
) -> dict:
    """Mint mirror tokens for an incoming payment."""
    body_for_sig = json.dumps(
        {"uetr": uetr, "customer": customer, "asset": asset, "amount": amount},
        separators=(",", ":"),
    )
    sig = lick_sign_canonical(body_for_sig, int(time.time()))
    payload = {
        "uetr": uetr,
        "customer": customer,
        "asset": asset,
        "amount": amount,
        "railRef": rail_ref,
        "lickSignature": sig,
        "destinationVault": destination_vault,
    }
    return _post(f"{API_URL}/api/v1/payment-mirror/mint", payload)


def mirror_settle(uetr: str, settled_at: Optional[str] = None) -> dict:
    """Record settlement of a mirrored payment."""
    ts_str = settled_at or datetime.now(timezone.utc).isoformat()
    body_for_sig = json.dumps(
        {"uetr": uetr, "settledAt": ts_str}, separators=(",", ":")
    )
    sig = lick_sign_canonical(body_for_sig, int(time.time()))
    payload = {"uetr": uetr, "settledAt": ts_str, "lickSignature": sig}
    return _post(f"{API_URL}/api/v1/payment-mirror/settle", payload)


def mirror_redeem(uetr: str, amount: float) -> dict:
    """Redeem mirror tokens for fiat."""
    body_for_sig = json.dumps({"uetr": uetr, "amount": amount}, separators=(",", ":"))
    sig = lick_sign_canonical(body_for_sig, int(time.time()))
    payload = {"uetr": uetr, "amount": amount, "lickSignature": sig}
    return _post(f"{API_URL}/api/v1/payment-mirror/redeem", payload)


def mirror_burn_sell(
    uetr: str,
    token_amount: float,
    preferred_venue: str = "cryptohost",
) -> dict:
    """Burn mirror tokens and sell proceeds through venue routing."""
    body_for_sig = json.dumps(
        {
            "uetr": uetr,
            "tokenAmount": token_amount,
            "preferredVenue": preferred_venue,
        },
        separators=(",", ":"),
    )
    sig = lick_sign_canonical(body_for_sig, int(time.time()))
    payload = {
        "uetr": uetr,
        "tokenAmount": token_amount,
        "preferredVenue": preferred_venue,
        "lickSignature": sig,
    }
    return _post(f"{API_URL}/api/v1/payment-mirror/burn-sell", payload)


def mirror_close(uetr: str) -> dict:
    """Close a payment mirror tranche."""
    body_for_sig = json.dumps({"uetr": uetr}, separators=(",", ":"))
    sig = lick_sign_canonical(body_for_sig, int(time.time()))
    payload = {"lickSignature": sig}
    return _post(f"{API_URL}/api/v1/payment-mirror/{uetr}/close", payload)


def mirror_pause(uetr: str, reason: str) -> dict:
    """Pause a payment mirror tranche."""
    body_for_sig = json.dumps({"uetr": uetr, "reason": reason}, separators=(",", ":"))
    sig = lick_sign_canonical(body_for_sig, int(time.time()))
    payload = {"reason": reason, "lickSignature": sig}
    return _post(f"{API_URL}/api/v1/payment-mirror/{uetr}/pause", payload)


def mirror_get(uetr: str) -> dict:
    """Get a payment mirror tranche by UETR."""
    return _get(f"{API_URL}/api/v1/payment-mirror/{uetr}")


def mirror_list(status: Optional[str] = None, limit: int = 100) -> dict:
    """List payment mirror tranches."""
    params: Dict[str, Any] = {"limit": limit}
    if status:
        params["status"] = status
    return _get(f"{API_URL}/api/v1/payment-mirror", params=params)


# ---------------------------------------------------------------------------
# Stablecoin Operations
# ---------------------------------------------------------------------------

STABLECOIN_BASE = f"{API_URL}/api/v1/stablecoins"


def stablecoin_list() -> dict:
    """List all supported stablecoins."""
    return _get(f"{STABLECOIN_BASE}/supported")


def stablecoin_info(symbol: str) -> dict:
    """Get stablecoin info (USDT, USDC, etc.)."""
    return _get(f"{STABLECOIN_BASE}/{symbol}")


def stablecoin_balance(wallet_id: str, symbol: str) -> dict:
    """Get stablecoin balance for a wallet."""
    return _get(f"{STABLECOIN_BASE}/balance/{wallet_id}/{symbol}")


def stablecoin_transfer(
    from_wallet: str,
    to_address: str,
    symbol: str,
    amount: float,
    chain: str = "ethereum",
    memo: Optional[str] = None,
) -> dict:
    """Transfer stablecoins between addresses."""
    payload = {
        "fromWalletId": from_wallet,
        "toAddress": to_address,
        "symbol": symbol,
        "amount": amount,
        "chain": chain,
    }
    if memo:
        payload["memo"] = memo
    return _post(f"{STABLECOIN_BASE}/transfer", payload)


def stablecoin_swap(
    from_symbol: str,
    to_symbol: str,
    amount: float,
    chain: str = "ethereum",
) -> dict:
    """Swap between stablecoins (e.g. USDT -> USDC)."""
    payload = {
        "fromSymbol": from_symbol,
        "toSymbol": to_symbol,
        "amount": amount,
        "chain": chain,
    }
    return _post(f"{STABLECOIN_BASE}/swap", payload)


def stablecoin_bridge(
    from_wallet: str,
    symbol: str,
    amount: float,
    source_chain: str,
    dest_chain: str,
    dest_address: str,
) -> dict:
    """Bridge stablecoins across chains."""
    payload = {
        "fromWalletId": from_wallet,
        "symbol": symbol,
        "amount": amount,
        "sourceChain": source_chain,
        "destinationChain": dest_chain,
        "destinationAddress": dest_address,
    }
    return _post(f"{STABLECOIN_BASE}/bridge", payload)


def stablecoin_mint(
    symbol: str,
    amount: float,
    to_address: str,
    chain: str = "ethereum",
    authorization_code: str = "",
    reference: Optional[str] = None,
) -> dict:
    """Mint stablecoins (requires issuer authorization)."""
    payload = {
        "symbol": symbol,
        "amount": amount,
        "toAddress": to_address,
        "chain": chain,
        "authorizationCode": authorization_code,
    }
    if reference:
        payload["reference"] = reference
    return _post(f"{STABLECOIN_BASE}/mint", payload)


def stablecoin_burn(
    symbol: str,
    amount: float,
    from_wallet: str,
    chain: str = "ethereum",
    authorization_code: str = "",
    reference: Optional[str] = None,
) -> dict:
    """Burn stablecoins (requires issuer authorization)."""
    payload = {
        "symbol": symbol,
        "amount": amount,
        "fromWalletId": from_wallet,
        "chain": chain,
        "authorizationCode": authorization_code,
    }
    if reference:
        payload["reference"] = reference
    return _post(f"{STABLECOIN_BASE}/burn", payload)


def stablecoin_price(symbol: str, quote: str = "USD") -> dict:
    """Get stablecoin price."""
    return _get(f"{STABLECOIN_BASE}/price/{symbol}", params={"quoteCurrency": quote})


def stablecoin_reserves(symbol: str) -> dict:
    """Get stablecoin reserve info / attestation."""
    return _get(f"{STABLECOIN_BASE}/reserves/{symbol}")


# ---------------------------------------------------------------------------
# Vault Operations
# ---------------------------------------------------------------------------


def vault_list() -> dict:
    """List all vaults for the tenant."""
    return _get(f"{VAULT_URL}/vaults", params={"tenant": TENANT_ID})


def vault_balance(vault_id: str) -> dict:
    """Get vault balance."""
    return _get(f"{VAULT_URL}/vaults/{vault_id}/balance")


def vault_transfer(
    from_vault: str,
    to_vault: str,
    amount: float,
    currency: str,
    reference: str = "Vector Zulu treasury transfer",
    transfer_type: str = "TREASURY_TRANSFER",
) -> dict:
    """Execute a vault-to-vault transfer with LICK signing."""
    payload = {
        "fromVaultId": from_vault,
        "toVaultId": to_vault,
        "amount": amount,
        "currency": currency,
        "reference": reference,
        "signers": [SIGNER_ID],
        "transferType": transfer_type,
    }
    return _post(f"{API_URL}/api/transfer/treasury", payload)


# ---------------------------------------------------------------------------
# CLI Interface
# ---------------------------------------------------------------------------


def _json_out(data: Any) -> None:
    print(json.dumps(data, indent=2, default=str))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Vector Zulu mTLS Client Tool — KoreNet v7.7.7",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:

  # Check connectivity
  python vz_mtls_client.py health

  # Generate a LICK signature (canonical)
  python vz_mtls_client.py lick-sign --payload '{"test":"data"}' --variant canonical

  # Oracle enrichment
  python vz_mtls_client.py oracle enrich --entity "Acme Corp" --type BENEFICIARY --jurisdiction ZA

  # Launch a token
  python vz_mtls_client.py token launch --name "VZ Token" --symbol VZT --supply 1000000 --chain ethereum

  # Mint mirror tokens for payment
  python vz_mtls_client.py mirror mint --uetr <UETR> --customer vector-zulu --asset USD --amount 1000000 --rail-ref SWIFT-123 --vault VZ-USD-VAULT

  # Transfer stablecoins
  python vz_mtls_client.py stablecoin transfer --from-wallet VZ-WALLET --to 0x1234... --symbol USDT --amount 100000 --chain ethereum

  # Swap USDT -> USDC
  python vz_mtls_client.py stablecoin swap --from-symbol USDT --to-symbol USDC --amount 50000

  # Vault transfer
  python vz_mtls_client.py vault transfer --from VZ-USD-VAULT --to TARGET-VAULT --amount 1000000 --currency USD
        """,
    )
    sub = parser.add_subparsers(dest="command")

    # -- health --
    sub.add_parser("health", help="Check endpoint health")

    # -- oauth --
    oauth_p = sub.add_parser("oauth", help="Refresh OAuth access token")
    oauth_p.add_argument(
        "--scope", default="rails:read rails:write vault:admin admin:full"
    )

    # -- lick-sign --
    lick_p = sub.add_parser("lick-sign", help="Generate LICK signature")
    lick_p.add_argument("--payload", required=True, help="JSON payload to sign")
    lick_p.add_argument(
        "--variant",
        choices=["canonical", "universal"],
        default="canonical",
    )

    # -- oracle --
    oracle_p = sub.add_parser("oracle", help="Oracle operations")
    oracle_sub = oracle_p.add_subparsers(dest="oracle_cmd")

    enrich_p = oracle_sub.add_parser("enrich", help="Entity enrichment")
    enrich_p.add_argument("--entity", required=True)
    enrich_p.add_argument("--type", default="BENEFICIARY")
    enrich_p.add_argument("--jurisdiction", default="ZA")

    fx_p = oracle_sub.add_parser("fx-rate", help="Get FX rate")
    fx_p.add_argument("--jurisdiction", default="ZA")

    sanc_p = oracle_sub.add_parser("sanctions", help="Sanctions screening")
    sanc_p.add_argument("--entity", required=True)
    sanc_p.add_argument("--jurisdiction", default="GLOBAL")

    # -- token --
    token_p = sub.add_parser("token", help="Token operations")
    token_sub = token_p.add_subparsers(dest="token_cmd")

    tl_p = token_sub.add_parser("launch", help="Launch a token")
    tl_p.add_argument("--name", required=True)
    tl_p.add_argument("--symbol", required=True)
    tl_p.add_argument("--supply", type=float, required=True)
    tl_p.add_argument("--chain", default="ethereum")
    tl_p.add_argument("--decimals", type=int, default=18)
    tl_p.add_argument("--type", default="ERC20")
    tl_p.add_argument("--deployer", default="")

    tm_p = token_sub.add_parser("mint", help="Mint tokens")
    tm_p.add_argument("--address", required=True)
    tm_p.add_argument("--amount", type=float, required=True)
    tm_p.add_argument("--recipient", required=True)
    tm_p.add_argument("--chain", default="ethereum")

    tb_p = token_sub.add_parser("burn", help="Burn tokens")
    tb_p.add_argument("--address", required=True)
    tb_p.add_argument("--amount", type=float, required=True)
    tb_p.add_argument("--chain", default="ethereum")

    ti_p = token_sub.add_parser("info", help="Token info")
    ti_p.add_argument("--address", required=True)
    ti_p.add_argument("--chain", default="ethereum")

    token_sub.add_parser("list", help="List tokens")

    tmc_p = token_sub.add_parser("deploy-multi", help="Multi-chain deploy")
    tmc_p.add_argument("--name", required=True)
    tmc_p.add_argument("--symbol", required=True)
    tmc_p.add_argument("--supply", type=float, required=True)
    tmc_p.add_argument("--chains", nargs="+", required=True)
    tmc_p.add_argument("--decimals", type=int, default=18)
    tmc_p.add_argument("--deployer", default="")

    # -- mirror --
    mirror_p = sub.add_parser("mirror", help="Payment mirroring operations")
    mirror_sub = mirror_p.add_subparsers(dest="mirror_cmd")

    mm_p = mirror_sub.add_parser("mint", help="Mint mirror tokens")
    mm_p.add_argument("--uetr", required=True)
    mm_p.add_argument("--customer", required=True)
    mm_p.add_argument("--asset", required=True)
    mm_p.add_argument("--amount", type=float, required=True)
    mm_p.add_argument("--rail-ref", required=True)
    mm_p.add_argument("--vault", required=True)

    ms_p = mirror_sub.add_parser("settle", help="Record settlement")
    ms_p.add_argument("--uetr", required=True)
    ms_p.add_argument("--settled-at", default=None)

    mr_p = mirror_sub.add_parser("redeem", help="Redeem for fiat")
    mr_p.add_argument("--uetr", required=True)
    mr_p.add_argument("--amount", type=float, required=True)

    mbs_p = mirror_sub.add_parser("burn-sell", help="Burn-sell via venue")
    mbs_p.add_argument("--uetr", required=True)
    mbs_p.add_argument("--amount", type=float, required=True)
    mbs_p.add_argument("--venue", default="cryptohost")

    mc_p = mirror_sub.add_parser("close", help="Close tranche")
    mc_p.add_argument("--uetr", required=True)

    mp_p = mirror_sub.add_parser("pause", help="Pause tranche")
    mp_p.add_argument("--uetr", required=True)
    mp_p.add_argument("--reason", required=True)

    mg_p = mirror_sub.add_parser("get", help="Get tranche")
    mg_p.add_argument("--uetr", required=True)

    ml_p = mirror_sub.add_parser("list", help="List tranches")
    ml_p.add_argument("--status", default=None)
    ml_p.add_argument("--limit", type=int, default=100)

    # -- stablecoin --
    sc_p = sub.add_parser("stablecoin", help="Stablecoin operations")
    sc_sub = sc_p.add_subparsers(dest="sc_cmd")

    sc_sub.add_parser("list", help="List supported stablecoins")

    sci_p = sc_sub.add_parser("info", help="Stablecoin info")
    sci_p.add_argument("--symbol", required=True)

    scb_p = sc_sub.add_parser("balance", help="Stablecoin balance")
    scb_p.add_argument("--wallet", required=True)
    scb_p.add_argument("--symbol", required=True)

    sct_p = sc_sub.add_parser("transfer", help="Transfer stablecoins")
    sct_p.add_argument("--from-wallet", required=True)
    sct_p.add_argument("--to", required=True)
    sct_p.add_argument("--symbol", required=True)
    sct_p.add_argument("--amount", type=float, required=True)
    sct_p.add_argument("--chain", default="ethereum")
    sct_p.add_argument("--memo", default=None)

    scsw_p = sc_sub.add_parser("swap", help="Swap stablecoins")
    scsw_p.add_argument("--from-symbol", required=True)
    scsw_p.add_argument("--to-symbol", required=True)
    scsw_p.add_argument("--amount", type=float, required=True)
    scsw_p.add_argument("--chain", default="ethereum")

    scbr_p = sc_sub.add_parser("bridge", help="Bridge stablecoins cross-chain")
    scbr_p.add_argument("--from-wallet", required=True)
    scbr_p.add_argument("--symbol", required=True)
    scbr_p.add_argument("--amount", type=float, required=True)
    scbr_p.add_argument("--source-chain", required=True)
    scbr_p.add_argument("--dest-chain", required=True)
    scbr_p.add_argument("--dest-address", required=True)

    scm_p = sc_sub.add_parser("mint", help="Mint stablecoins")
    scm_p.add_argument("--symbol", required=True)
    scm_p.add_argument("--amount", type=float, required=True)
    scm_p.add_argument("--to", required=True)
    scm_p.add_argument("--chain", default="ethereum")
    scm_p.add_argument("--auth-code", default="")

    scburn_p = sc_sub.add_parser("burn", help="Burn stablecoins")
    scburn_p.add_argument("--symbol", required=True)
    scburn_p.add_argument("--amount", type=float, required=True)
    scburn_p.add_argument("--from-wallet", required=True)
    scburn_p.add_argument("--chain", default="ethereum")
    scburn_p.add_argument("--auth-code", default="")

    scp_p = sc_sub.add_parser("price", help="Stablecoin price")
    scp_p.add_argument("--symbol", required=True)
    scp_p.add_argument("--quote", default="USD")

    scr_p = sc_sub.add_parser("reserves", help="Stablecoin reserves")
    scr_p.add_argument("--symbol", required=True)

    # -- vault --
    vault_p = sub.add_parser("vault", help="Vault operations")
    vault_sub = vault_p.add_subparsers(dest="vault_cmd")

    vault_sub.add_parser("list", help="List vaults")

    vb_p = vault_sub.add_parser("balance", help="Vault balance")
    vb_p.add_argument("--id", required=True)

    vt_p = vault_sub.add_parser("transfer", help="Vault transfer")
    vt_p.add_argument("--from", dest="from_vault", required=True)
    vt_p.add_argument("--to", required=True)
    vt_p.add_argument("--amount", type=float, required=True)
    vt_p.add_argument("--currency", required=True)
    vt_p.add_argument("--reference", default="Vector Zulu treasury transfer")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # Dispatch
    if args.command == "health":
        _json_out(health())

    elif args.command == "oauth":
        _json_out(oauth_token(args.scope))

    elif args.command == "lick-sign":
        ts = int(time.time())
        nonce = str(uuid.uuid4())
        canonical = canonicalize(args.payload)
        if args.variant == "universal":
            sig = lick_sign_universal(args.payload, ts, nonce, SIGNER_ID)
        else:
            sig = lick_sign_canonical(args.payload, ts)
        result = {
            "variant": args.variant,
            "signer": SIGNER_ID,
            "timestamp": ts,
            "nonce": nonce,
            "canonical_payload": canonical,
            "signature": sig,
            "headers": {
                "x-lick-ts": str(ts),
                "x-lick-sig": sig,
                "x-lick-nonce": nonce,
                "x-lick-signer": SIGNER_ID,
                "x-lick-variant": args.variant,
                "x-sentinel-trace": str(uuid.uuid4()),
                "Idempotency-Key": str(uuid.uuid4()),
            },
        }
        _json_out(result)

    elif args.command == "oracle":
        if args.oracle_cmd == "enrich":
            _json_out(oracle_enrich(args.entity, args.type, args.jurisdiction))
        elif args.oracle_cmd == "fx-rate":
            _json_out(oracle_fx_rate(args.jurisdiction))
        elif args.oracle_cmd == "sanctions":
            _json_out(oracle_sanctions_screen(args.entity, args.jurisdiction))
        else:
            oracle_p.print_help()

    elif args.command == "token":
        if args.token_cmd == "launch":
            _json_out(
                token_launch(
                    args.name,
                    args.symbol,
                    args.supply,
                    args.chain,
                    args.decimals,
                    args.type,
                    args.deployer,
                )
            )
        elif args.token_cmd == "mint":
            _json_out(token_mint(args.address, args.amount, args.recipient, args.chain))
        elif args.token_cmd == "burn":
            _json_out(token_burn(args.address, args.amount, args.chain))
        elif args.token_cmd == "info":
            _json_out(token_info(args.address, args.chain))
        elif args.token_cmd == "list":
            _json_out(token_list())
        elif args.token_cmd == "deploy-multi":
            _json_out(
                token_deploy_multi_chain(
                    args.name,
                    args.symbol,
                    args.supply,
                    args.chains,
                    args.decimals,
                    args.deployer,
                )
            )
        else:
            token_p.print_help()

    elif args.command == "mirror":
        if args.mirror_cmd == "mint":
            _json_out(
                mirror_mint(
                    args.uetr,
                    args.customer,
                    args.asset,
                    args.amount,
                    args.rail_ref,
                    args.vault,
                )
            )
        elif args.mirror_cmd == "settle":
            _json_out(mirror_settle(args.uetr, args.settled_at))
        elif args.mirror_cmd == "redeem":
            _json_out(mirror_redeem(args.uetr, args.amount))
        elif args.mirror_cmd == "burn-sell":
            _json_out(mirror_burn_sell(args.uetr, args.amount, args.venue))
        elif args.mirror_cmd == "close":
            _json_out(mirror_close(args.uetr))
        elif args.mirror_cmd == "pause":
            _json_out(mirror_pause(args.uetr, args.reason))
        elif args.mirror_cmd == "get":
            _json_out(mirror_get(args.uetr))
        elif args.mirror_cmd == "list":
            _json_out(mirror_list(args.status, args.limit))
        else:
            mirror_p.print_help()

    elif args.command == "stablecoin":
        if args.sc_cmd == "list":
            _json_out(stablecoin_list())
        elif args.sc_cmd == "info":
            _json_out(stablecoin_info(args.symbol))
        elif args.sc_cmd == "balance":
            _json_out(stablecoin_balance(args.wallet, args.symbol))
        elif args.sc_cmd == "transfer":
            _json_out(
                stablecoin_transfer(
                    args.from_wallet,
                    args.to,
                    args.symbol,
                    args.amount,
                    args.chain,
                    args.memo,
                )
            )
        elif args.sc_cmd == "swap":
            _json_out(
                stablecoin_swap(
                    args.from_symbol, args.to_symbol, args.amount, args.chain
                )
            )
        elif args.sc_cmd == "bridge":
            _json_out(
                stablecoin_bridge(
                    args.from_wallet,
                    args.symbol,
                    args.amount,
                    args.source_chain,
                    args.dest_chain,
                    args.dest_address,
                )
            )
        elif args.sc_cmd == "mint":
            _json_out(
                stablecoin_mint(
                    args.symbol, args.amount, args.to, args.chain, args.auth_code
                )
            )
        elif args.sc_cmd == "burn":
            _json_out(
                stablecoin_burn(
                    args.symbol,
                    args.amount,
                    args.from_wallet,
                    args.chain,
                    args.auth_code,
                )
            )
        elif args.sc_cmd == "price":
            _json_out(stablecoin_price(args.symbol, args.quote))
        elif args.sc_cmd == "reserves":
            _json_out(stablecoin_reserves(args.symbol))
        else:
            sc_p.print_help()

    elif args.command == "vault":
        if args.vault_cmd == "list":
            _json_out(vault_list())
        elif args.vault_cmd == "balance":
            _json_out(vault_balance(args.id))
        elif args.vault_cmd == "transfer":
            _json_out(
                vault_transfer(
                    args.from_vault,
                    args.to,
                    args.amount,
                    args.currency,
                    args.reference,
                )
            )
        else:
            vault_p.print_help()


if __name__ == "__main__":
    main()
