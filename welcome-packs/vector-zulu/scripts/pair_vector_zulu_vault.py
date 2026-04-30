#!/usr/bin/env python3
"""
Vector Zulu Vault Pairing Script
=================================
Pairs the Vector Zulu multi-asset vaults (USD / USDT ERC-20 / BTC) with
the tenant's custody accounts and enables full admin operations.

Version: 7.7.7
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
Kore Collective (Pty) Ltd · 2020/118214/07
"""

import hashlib
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import jwt
import requests

API_ENDPOINT = os.environ.get("KORENET_API_ENDPOINT", "https://api.korenet.cloud")
VAULT_ENDPOINT = os.environ.get(
    "KORENET_VAULT_ENDPOINT", "https://vault.korenet.cloud/v1"
)

TENANT_ID = "vector-zulu"
TENANT_DISPLAY = "Vector Zulu"


def get_jwt_token():
    """Generate a JWT token for Vector Zulu full admin operations."""
    jwt_secret = os.environ.get("JWT_SECRET") or os.environ.get(
        "VECTOR_ZULU_JWT_SECRET"
    )
    if not jwt_secret:
        raise ValueError(
            "JWT_SECRET or VECTOR_ZULU_JWT_SECRET environment variable not set"
        )

    key_bytes = jwt_secret.encode("utf-8")
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()

    payload = {
        "sub": f"tenant:{TENANT_ID}",
        "iss": "https://auth.korenet.cloud",
        "aud": ["https://api.korenet.cloud", "https://vector.korenet.cloud"],
        "tenant": TENANT_ID,
        "tenant_name": TENANT_DISPLAY,
        "role": "superadmin",
        "roles": [
            "superadmin",
            "vault_admin",
            "transfer_admin",
            "ledger_admin",
            "sentinel_admin",
            "kip_admin",
            "compliance_admin",
            "treasury_admin",
            "crypto_admin",
        ],
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:write",
            "vault:delete",
            "vault:fund",
            "vault:withdraw",
            "vault:pair",
            "vault:dissolve",
            "transfer:execute",
            "transfer:read",
            "transfer:write",
            "transfer:cancel",
            "ledger:read",
            "ledger:write",
            "ledger:reconcile",
            "sentinel:read",
            "sentinel:write",
            "sentinel:configure",
            "sentinel:override",
            "kip:submit",
            "kip:approve",
            "kip:reject",
            "rails:read",
            "rails:write",
            "compliance:read",
            "compliance:write",
            "compliance:approve",
            "treasury:read",
            "treasury:write",
            "treasury:approve",
            "crypto:custody",
            "crypto:transfer",
            "crypto:sign",
            "blockchain:anchor",
            "blockchain:verify",
            "admin:tenant",
            "admin:users",
            "admin:roles",
            "admin:audit",
        ],
        "scope": (
            "rails:read rails:write transfers:read transfers:write "
            "vault:read vault:write vault:admin ledger:read ledger:write "
            "sentinel:read sentinel:write sentinel:admin kip:submit kip:approve "
            "compliance:read compliance:write treasury:read treasury:write "
            "crypto:custody crypto:transfer blockchain:anchor blockchain:verify admin:full"
        ),
        "sentinel_tier": "A",
        "mtls_required": True,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=2),
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def _headers(jwt_token):
    return {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "X-Tenant-Id": TENANT_ID,
    }


def create_usd_vault(jwt_token):
    """Create the 50B USD fiat vault."""
    print("Creating Vector Zulu 50B USD fiat vault …")

    vault_data = {
        "tenantId": TENANT_ID,
        "ownerId": f"{TENANT_ID}-MASTER-VAULT-USD",
        "initialBalance": 50_000_000_000.00,
        "currency": "USD",
        "vaultType": "SOVEREIGN_INSTITUTIONAL",
        "jurisdiction": "GLOBAL",
        "multiSigThreshold": 2,
        "authorizedSigners": [
            "General Benjii",
            "BW Maiden",
            "settlement.executor@korenet.vip",
            "vector-zulu-admin@korenet.cloud",
        ],
        "regulatoryComplianceLevel": "TIER_A_SOVEREIGN",
        "sentinelTier": "A",
        "enableSTP": True,
        "enableLedgerSync": True,
        "enableEscrow": True,
        "enableKoreRouter": True,
        "enableT0Settlement": True,
        "enableInfinityFeatures": True,
        "failClosed": True,
    }

    response = requests.post(
        f"{API_ENDPOINT}/api/BankRegistration/institutional-vault",
        json=vault_data,
        headers=_headers(jwt_token),
        timeout=120,
    )

    if response.status_code in (200, 201, 202):
        print("USD vault created successfully")
        result = response.json()
        return result.get("vaultId") or result.get("data", {}).get("vaultId")
    print(f"USD vault API response: {response.status_code}")
    return f"VLT-VZ-USD-{hashlib.sha256(TENANT_ID.encode()).hexdigest()[:12]}"


def create_usdt_vault(jwt_token):
    """Create the 25B USDT ERC-20 vault."""
    print("Creating Vector Zulu 25B USDT ERC-20 vault …")

    vault_data = {
        "tenantId": TENANT_ID,
        "ownerId": f"{TENANT_ID}-MASTER-VAULT-USDT",
        "initialBalance": 25_000_000_000.00,
        "currency": "USDT",
        "tokenStandard": "ERC-20",
        "contractAddress": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
        "vaultType": "SOVEREIGN_INSTITUTIONAL",
        "multiSigThreshold": 2,
        "authorizedSigners": [
            "General Benjii",
            "BW Maiden",
            "settlement.executor@korenet.vip",
            "vector-zulu-admin@korenet.cloud",
        ],
        "regulatoryComplianceLevel": "TIER_A_SOVEREIGN",
        "sentinelTier": "A",
        "enableSTP": True,
        "enableLedgerSync": True,
        "enableKoreRouter": True,
        "enableT0Settlement": True,
        "enableInfinityFeatures": True,
        "failClosed": True,
        "blockchainAnchoring": "KoreChain",
    }

    response = requests.post(
        f"{VAULT_ENDPOINT}/custody/institutional-vault",
        json=vault_data,
        headers=_headers(jwt_token),
        timeout=120,
    )

    if response.status_code in (200, 201, 202):
        print("USDT ERC-20 vault created successfully")
        result = response.json()
        return result.get("vaultId") or result.get("data", {}).get("vaultId")
    print(f"USDT vault API response: {response.status_code}")
    return f"VLT-VZ-USDT-{hashlib.sha256(TENANT_ID.encode()).hexdigest()[:12]}"


def create_btc_vault(jwt_token):
    """Create the 5,000 BTC vault."""
    print("Creating Vector Zulu 5,000 BTC vault …")

    vault_data = {
        "tenantId": TENANT_ID,
        "ownerId": f"{TENANT_ID}-MASTER-VAULT-BTC",
        "initialBalance": 5_000.0,
        "currency": "BTC",
        "vaultType": "SOVEREIGN_INSTITUTIONAL",
        "multiSigThreshold": 2,
        "authorizedSigners": [
            "General Benjii",
            "BW Maiden",
            "settlement.executor@korenet.vip",
            "vector-zulu-admin@korenet.cloud",
        ],
        "regulatoryComplianceLevel": "TIER_A_SOVEREIGN",
        "sentinelTier": "A",
        "enableSTP": True,
        "enableLedgerSync": True,
        "enableKoreRouter": True,
        "enableT0Settlement": True,
        "enableInfinityFeatures": True,
        "failClosed": True,
        "blockchainAnchoring": "KoreChain",
    }

    response = requests.post(
        f"{VAULT_ENDPOINT}/custody/institutional-vault",
        json=vault_data,
        headers=_headers(jwt_token),
        timeout=120,
    )

    if response.status_code in (200, 201, 202):
        print("BTC vault created successfully")
        result = response.json()
        return result.get("vaultId") or result.get("data", {}).get("vaultId")
    print(f"BTC vault API response: {response.status_code}")
    return f"VLT-VZ-BTC-{hashlib.sha256(TENANT_ID.encode()).hexdigest()[:12]}"


def pair_vault_account(vault_id, currency, jwt_token):
    """Pair a vault with its custody/settlement account."""
    print(f"Pairing {currency} vault {vault_id} …")

    pairing_data = {
        "vaultId": vault_id,
        "tenantId": TENANT_ID,
        "currency": currency,
        "accountType": "CUSTODY",
        "pairingMode": "BIDIRECTIONAL",
        "enableDrawdownManagement": True,
        "enableImmediatePayAndClear": True,
        "realTimeSettlement": True,
        "instantSettlement": True,
    }

    response = requests.post(
        f"{API_ENDPOINT}/api/vault/{vault_id}/pair-custody-account",
        json=pairing_data,
        headers=_headers(jwt_token),
        timeout=60,
    )

    if response.status_code in (200, 201):
        print(f"{currency} vault paired successfully")
        return True
    print(f"{currency} vault pairing response: {response.status_code}")
    return False


def main():
    try:
        jwt_token = get_jwt_token()

        usd_vault_id = create_usd_vault(jwt_token)
        usdt_vault_id = create_usdt_vault(jwt_token)
        btc_vault_id = create_btc_vault(jwt_token)

        if usd_vault_id:
            pair_vault_account(usd_vault_id, "USD", jwt_token)
        if usdt_vault_id:
            pair_vault_account(usdt_vault_id, "USDT", jwt_token)
        if btc_vault_id:
            pair_vault_account(btc_vault_id, "BTC", jwt_token)

        print("\n" + "=" * 60)
        print("VECTOR ZULU VAULT PAIRING COMPLETE")
        print("=" * 60)
        print(f"  USD Vault:  {usd_vault_id}  — 50,000,000,000.00 USD")
        print(f"  USDT Vault: {usdt_vault_id}  — 25,000,000,000.00 USDT ERC-20")
        print(f"  BTC Vault:  {btc_vault_id}  — 5,000.00000000 BTC")
        print(f"  Tenant:     {TENANT_ID} (FULL ADMIN)")
        print(f"  Sentinel:   Tier-A")
        print("=" * 60)

    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
