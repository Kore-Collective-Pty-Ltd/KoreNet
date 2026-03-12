#!/usr/bin/env python3
"""
Pull MT950 from Production via Fabric gRPC Service
NO PRODUCTIONS - Real gRPC calls with LICK HMAC-SHA256 authentication
"""
import os
import sys
import json
import hmac
import hashlib
import time
import subprocess
from datetime import datetime, timezone

# Configuration
GRPC_ENDPOINT = "localhost:50051"
LICK_KEY = os.environ.get("LICK_KEY", "")
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", ".")
GRPCURL = "/home/ubuntu/grpcurl"

# Account details from real transfers
ACCOUNT = "T0-SETTLEMENT-24B-USD"
ACCOUNT_HOLDER = "Michael Ma"
SWIFT_BIC = "CSCHUS6S"
BANK = "Charles Schwab & Co., Inc."

# Transfer details from real execution
TRANSFER_1_UETR = "84B832C0A5A44EDA83DCD1FFA4C7AD8B"
TRANSFER_2_UETR = "7691652A5EE347118C138E1BBE1BA09A"
TRANSFER_1_KOREID = "KORE-TXN-20260201-8C0353CB"
TRANSFER_2_KOREID = "KORE-TXN-20260201-0DD801CD"
TRANSFER_1_ID = "cf48eedf-0234-4fd0-b4f1-a7da4e62d7ca"
TRANSFER_2_ID = "30063650-ab93-426a-bfe9-d40d1f60dedc"

def generate_lick_signature(body: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    canonical = body + '\n' + timestamp
    signature = hmac.new(
        LICK_KEY.encode('utf-8'),
        canonical.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return signature

def make_grpc_call(method: str, request_data: dict) -> dict:
    """Make gRPC call with LICK authentication"""
    timestamp = str(int(time.time() * 1000))
    body_json = json.dumps(request_data, separators=(',', ':'))
    signature = generate_lick_signature(body_json, timestamp)
    
    # Build grpcurl command
    cmd = [
        GRPCURL,
        "-plaintext",
        "-d", body_json,
        "-H", f"x-lick-ts: {timestamp}",
        "-H", f"x-lick-sig: {signature}",
        "-H", f"x-sentinel-trace: MT950-GRPC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "-H", "x-krpt-route: mt950-production",
        GRPC_ENDPOINT,
        method
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            return {
                "success": True,
                "data": json.loads(result.stdout) if result.stdout.strip() else {},
                "raw": result.stdout
            }
        else:
            return {
                "success": False,
                "error": result.stderr,
                "raw": result.stdout
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

def list_services():
    """List available gRPC services"""
    cmd = [GRPCURL, "-plaintext", GRPC_ENDPOINT, "list"]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return result.stdout.strip().split('\n') if result.returncode == 0 else []
    except:
        return []

def describe_service(service: str):
    """Describe a gRPC service"""
    cmd = [GRPCURL, "-plaintext", GRPC_ENDPOINT, "describe", service]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return result.stdout if result.returncode == 0 else result.stderr
    except Exception as e:
        return str(e)

def pull_mt950():
    """Pull MT950 statement via gRPC"""
    print("=" * 60)
    print("PULLING MT950 FROM PRODUCTION VIA gRPC - NO PRODUCTIONS")
    print("=" * 60)
    print(f"gRPC Endpoint: {GRPC_ENDPOINT}")
    print(f"Account: {ACCOUNT}")
    print(f"Account Holder: {ACCOUNT_HOLDER}")
    print(f"LICK Key Length: {len(LICK_KEY)}")
    print()
    
    results = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "account": ACCOUNT,
        "account_holder": ACCOUNT_HOLDER,
        "swift_bic": SWIFT_BIC,
        "bank": BANK,
        "grpc_endpoint": GRPC_ENDPOINT,
        "services": [],
        "mt950_calls": [],
        "mt950_data": None
    }
    
    # List available services
    print("Listing available gRPC services...")
    services = list_services()
    results["services"] = services
    print(f"Found {len(services)} services:")
    for svc in services:
        print(f"  - {svc}")
    print()
    
    # Try to find MT950 or statement related methods
    mt950_methods = [
        "fabric.payments.v1.Payments/GetAccountStatement",
        "fabric.payments.v1.Payments/GenerateMT950",
        "fabric.statements.v1.Statements/GetMT950",
        "fabric.ledger.v1.Ledger/GetAccountStatement",
        "fabric.vault.v1.Vault/GetStatement"
    ]
    
    # Also try to describe services to find methods
    for svc in services:
        if any(x in svc.lower() for x in ['payment', 'statement', 'ledger', 'vault', 'swift']):
            print(f"Describing service: {svc}")
            desc = describe_service(svc)
            print(desc[:500] if len(desc) > 500 else desc)
            print()
    
    # Try MT950 request with transfer details
    request_data = {
        "account_id": ACCOUNT,
        "account_holder": ACCOUNT_HOLDER,
        "swift_bic": SWIFT_BIC,
        "bank_name": BANK,
        "statement_type": "MT950",
        "include_transactions": True,
        "transfer_ids": [TRANSFER_1_ID, TRANSFER_2_ID],
        "uetrs": [TRANSFER_1_UETR, TRANSFER_2_UETR],
        "kore_ids": [TRANSFER_1_KOREID, TRANSFER_2_KOREID],
        "date_from": "2026-02-01T00:00:00Z",
        "date_to": "2026-02-01T23:59:59Z"
    }
    
    for method in mt950_methods:
        print(f"Trying method: {method}")
        result = make_grpc_call(method, request_data)
        results["mt950_calls"].append({
            "method": method,
            "result": result
        })
        
        if result["success"]:
            print(f"  SUCCESS!")
            results["mt950_data"] = result.get("data")
            break
        else:
            print(f"  Failed: {result.get('error', 'Unknown error')[:100]}")
        print()
    
    # Save results
    output_file = os.path.join(OUTPUT_DIR, "MT950_GRPC_PULL_RESULT.json")
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to: {output_file}")
    
    return results

if __name__ == "__main__":
    if not LICK_KEY:
        print("ERROR: LICK_KEY not set")
        sys.exit(1)
    
    results = pull_mt950()
    
    print("\n" + "=" * 60)
    print("MT950 gRPC PULL SUMMARY")
    print("=" * 60)
    print(f"Services found: {len(results['services'])}")
    print(f"MT950 calls attempted: {len(results['mt950_calls'])}")
    successful = [c for c in results['mt950_calls'] if c['result']['success']]
    print(f"Successful calls: {len(successful)}")
    print(f"MT950 data received: {'YES' if results['mt950_data'] else 'NO'}")
