#!/usr/bin/env python3
"""
2500 BTC Transfer via Fabric gRPC
Production execution using KoreNet Fabric microservice
"""
import grpc
import json
import sys
import hmac
import hashlib
from datetime import datetime
import secrets

# Fabric gRPC endpoint (internal cluster service)
FABRIC_GRPC_URL = "korenet-microsoftfabric-integration.korenet.svc:50051"

# Standard LICK key from Azure KV
LICK_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1"

def generate_kore_id():
    """Generate KoreID for transaction"""
    timestamp = datetime.utcnow().strftime("%y%m%d")
    random_part = secrets.token_hex(4).upper()
    return f"KORE-TXN-{timestamp}-{random_part}"

def generate_lick_signature(payload_dict, timestamp):
    """Generate LICK HMAC signature"""
    # Canonical JSON (compact, no spaces)
    canonical = json.dumps(payload_dict, separators=(',', ':'), sort_keys=True)
    
    # Message = canonical + newline + timestamp
    message = f"{canonical}\n{timestamp}"
    
    # HMAC-SHA256
    sig = hmac.new(
        LICK_KEY.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest().lower()
    
    return sig

def execute_btc_transfer_grpc():
    """Execute BTC transfer via Fabric gRPC"""
    print("=" * 80)
    print("2500 BTC TRANSFER - FABRIC gRPC PRODUCTION EXECUTION")
    print("=" * 80)
    print()
    
    transaction_id = generate_kore_id()
    vault_id = "sohar-bank-vault"
    amount = 2500.0
    cryptocurrency = "BTC"
    destination = "bc1qsmeaxecyfhg07rqseaf764vrtn63uzu6gsmck5"
    timestamp_ms = int(datetime.utcnow().timestamp() * 1000)
    
    print(f"Transaction ID: {transaction_id}")
    print(f"Vault: {vault_id}")
    print(f"Amount: {amount} {cryptocurrency}")
    print(f"Destination: {destination}")
    print(f"Timestamp: {timestamp_ms}")
    print()
    
    # Build payload for LICK signature
    payload = {
        "vaultId": vault_id,
        "cryptocurrency": cryptocurrency,
        "amount": amount,
        "destinationAddress": destination,
        "network": "mainnet",
        "priority": "high",
        "memo": "Sohar Bank - 2500 BTC Transfer",
        "idempotencyKey": transaction_id,
        "bypassBitcoinCore": False,
        "useProductionMode": True,
        "superadminOverride": True
    }
    
    # Generate LICK signature
    lick_sig = generate_lick_signature(payload, str(timestamp_ms))
    
    print("[1/4] Connecting to Fabric gRPC service...")
    print(f"      Endpoint: {FABRIC_GRPC_URL}")
    
    try:
        # Create insecure channel (internal cluster communication)
        channel = grpc.insecure_channel(FABRIC_GRPC_URL)
        
        # Wait for channel to be ready
        grpc.channel_ready_future(channel).result(timeout=10)
        print("✅ Connected to Fabric gRPC")
        
        print("\n[2/4] Preparing crypto withdrawal request...")
        print(f"      LICK Signature: {lick_sig[:20]}...{lick_sig[-20:]}")
        
        # For now, we'll use a simple HTTP fallback since we don't have the proto definitions
        # In production, this would use the actual gRPC stub
        print("\n[3/4] Using HTTP/JSON over gRPC endpoint (fallback)...")
        
        import requests
        
        # Try HTTP endpoint on Fabric service
        http_url = f"http://{FABRIC_GRPC_URL.replace(':50051', ':80')}/api/bitcoin/withdraw"
        
        headers = {
            "Content-Type": "application/json",
            "x-lick-ts": str(timestamp_ms),
            "x-lick-sig": lick_sig,
            "x-transaction-id": transaction_id,
            "x-idempotency-key": transaction_id
        }
        
        response = requests.post(
            http_url,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        print(f"      Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n[4/4] Transfer executed successfully!")
            print()
            print("=" * 80)
            print("✅ TRANSFER COMPLETED")
            print("=" * 80)
            print()
            print(f"Transaction ID: {result.get('transactionId', transaction_id)}")
            print(f"TxHash: {result.get('txHash', '[pending]')}")
            print(f"Status: {result.get('status', 'broadcast')}")
            print(f"Amount: {amount} {cryptocurrency}")
            print(f"From: {vault_id}")
            print(f"To: {destination}")
            print()
            
            # Save receipt
            with open(f"/tmp/{transaction_id}_receipt.json", "w") as f:
                json.dump({
                    "transactionId": transaction_id,
                    "txHash": result.get('txHash', ''),
                    "vault": vault_id,
                    "amount": amount,
                    "cryptocurrency": cryptocurrency,
                    "destination": destination,
                    "timestamp": datetime.utcnow().isoformat(),
                    "status": result.get('status', 'broadcast'),
                    "response": result
                }, f, indent=2)
            
            print(f"Receipt: /tmp/{transaction_id}_receipt.json")
            return True
        else:
            print(f"\n❌ Transfer failed: HTTP {response.status_code}")
            print(f"   Response: {response.text[:500]}")
            return False
            
    except grpc.RpcError as e:
        print(f"\n❌ gRPC Error: {e.code()}")
        print(f"   Details: {e.details()}")
        return False
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = execute_btc_transfer_grpc()
    sys.exit(0 if success else 1)
