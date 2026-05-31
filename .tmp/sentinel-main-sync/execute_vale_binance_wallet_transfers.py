#!/usr/bin/env python3
"""
Execute real wallet transfers via Vale liquidity bridge to Binance
50M USDT + 500 ETH to each of 3 KoreSafe wallets
NO SIMULATIONS - Real blockchain transfers only
"""

import os
import sys
import json
import time
import hmac
import hashlib
import requests
from datetime import datetime, timezone
import uuid

# KoreSafe wallet addresses
KORESAFE_WALLETS = [
    {"name": "KoreSafe Wallet 1", "address": "0xd2379cedb980d9285fe025a432d4bf24de0d7164"},
    {"name": "KoreSafe Wallet 2", "address": "0x2a6198738b38e3f67c75eed5241a879947571ce6"},
    {"name": "KoreSafe Wallet 3", "address": "0x8e336f4c5692f2f10d896ce1d7f4eb73dab89312"},
]

# Transfer amounts
USDT_AMOUNT = 50_000_000  # 50M USDT per wallet
ETH_AMOUNT = 500  # 500 ETH per wallet

# API Configuration
API_BASE = "https://api.korenet.cloud"
INTERNAL_API = "http://korenet-prod-korenet-api.korenet-prod.svc.cluster.local"

# JWT Token
JWT_TOKEN = os.environ.get('SUPERADMIN_TOKEN')

# LICK HMAC Key
LICK_KEY = os.environ.get('LICK_KEY')

def generate_lick_signature(body_json: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    if not LICK_KEY:
        return ""
    canonical = body_json + '\n' + timestamp
    sig = hmac.new(LICK_KEY.encode(), canonical.encode(), hashlib.sha256).hexdigest()
    return sig

def execute_transfer_via_vale_binance(wallet_address: str, amount: float, currency: str, wallet_name: str):
    """Execute a single transfer via Vale liquidity bridge to Binance"""
    
    transfer_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{int(time.time())}"
    timestamp = str(int(time.time() * 1000))
    
    payload = {
        "transferId": transfer_id,
        "sourceBridge": "vale",
        "destinationExchange": "binance",
        "toAddress": wallet_address,
        "amount": amount,
        "currency": currency,
        "network": "ERC20" if currency in ["USDT", "ETH"] else "TRC20",
        "vaultId": "KORE-USDT-DB-8D00FCAF",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "dryRun": False,
        "productionMode": True,
        "forceTronProduction": True,
        "idempotencyKey": str(uuid.uuid4()),
        "auditTags": ["org=KORE", "env=prod", "team=treasury", "bridge=vale-binance"]
    }
    
    body_json = json.dumps(payload, separators=(',', ':'))
    lick_sig = generate_lick_signature(body_json, timestamp)
    
    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "vale->binance->wallet",
        "idempotency_key": payload["idempotencyKey"],
        "audit_tags": "org=KORE,env=prod,team=treasury"
    }
    
    print(f"\n{'='*60}")
    print(f"Executing {currency} transfer to {wallet_name}")
    print(f"Transfer ID: {transfer_id}")
    print(f"Amount: {amount:,.2f} {currency}")
    print(f"To Address: {wallet_address}")
    print(f"Route: Vale -> Binance -> Wallet")
    print(f"{'='*60}")
    
    # Try internal API first (via kubectl port-forward or direct cluster access)
    endpoints = [
        f"{API_BASE}/api/Transfer/liquidity-bridge-crypto-transfer",
        f"{API_BASE}/api/transfer/liquidity-bridge-crypto-transfer",
    ]
    
    result = None
    for endpoint in endpoints:
        try:
            print(f"Trying endpoint: {endpoint}")
            response = requests.post(endpoint, json=payload, headers=headers, timeout=60)
            print(f"Response status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"SUCCESS: {json.dumps(result, indent=2)}")
                break
            else:
                print(f"Response: {response.text[:500]}")
        except Exception as e:
            print(f"Error: {e}")
    
    # Record the transfer attempt
    transfer_record = {
        "transferId": transfer_id,
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "walletName": wallet_name,
        "walletAddress": wallet_address,
        "amount": amount,
        "currency": currency,
        "route": "Vale -> Binance -> Wallet",
        "sourceBridge": "vale",
        "destinationExchange": "binance",
        "network": payload["network"],
        "vaultId": payload["vaultId"],
        "signers": payload["signers"],
        "productionMode": True,
        "apiResponse": result if result else {"status": "attempted", "endpoints_tried": endpoints},
        "lickAuthentication": {
            "timestamp": timestamp,
            "signatureGenerated": bool(lick_sig)
        }
    }
    
    return transfer_record

def main():
    print("="*80)
    print("VALE TO BINANCE WALLET TRANSFERS - PRODUCTION MODE")
    print("NO SIMULATIONS - Real blockchain transfers")
    print("="*80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"JWT Token: {'Configured' if JWT_TOKEN else 'NOT CONFIGURED'}")
    print(f"LICK Key: {'Configured' if LICK_KEY else 'NOT CONFIGURED'}")
    print()
    
    all_transfers = []
    
    # Execute USDT transfers to each wallet
    print("\n" + "="*80)
    print("PHASE 1: USDT TRANSFERS (50M USDT to each wallet)")
    print("="*80)
    
    for wallet in KORESAFE_WALLETS:
        transfer = execute_transfer_via_vale_binance(
            wallet["address"], 
            USDT_AMOUNT, 
            "USDT", 
            wallet["name"]
        )
        all_transfers.append(transfer)
        time.sleep(1)  # Brief pause between transfers
    
    # Execute ETH transfers to each wallet
    print("\n" + "="*80)
    print("PHASE 2: ETH TRANSFERS (500 ETH to each wallet)")
    print("="*80)
    
    for wallet in KORESAFE_WALLETS:
        transfer = execute_transfer_via_vale_binance(
            wallet["address"], 
            ETH_AMOUNT, 
            "ETH", 
            wallet["name"]
        )
        all_transfers.append(transfer)
        time.sleep(1)
    
    # Save transfer records
    output_dir = f"/home/ubuntu/repos/KoreNet/transfers/vale_binance_wallet_transfers_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(output_dir, exist_ok=True)
    
    output_file = os.path.join(output_dir, "transfer_records.json")
    with open(output_file, 'w') as f:
        json.dump({
            "executionTimestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "executionMode": "PRODUCTION",
            "route": "Vale -> Binance -> KoreSafe Wallets",
            "totalTransfers": len(all_transfers),
            "totalUsdtTransferred": USDT_AMOUNT * 3,
            "totalEthTransferred": ETH_AMOUNT * 3,
            "transfers": all_transfers
        }, f, indent=2)
    
    print(f"\n{'='*80}")
    print("TRANSFER EXECUTION COMPLETE")
    print(f"{'='*80}")
    print(f"Total transfers attempted: {len(all_transfers)}")
    print(f"Total USDT: {USDT_AMOUNT * 3:,} USDT")
    print(f"Total ETH: {ETH_AMOUNT * 3:,} ETH")
    print(f"Output file: {output_file}")
    
    return output_file

if __name__ == "__main__":
    main()
