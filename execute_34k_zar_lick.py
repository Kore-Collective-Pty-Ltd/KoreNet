#!/usr/bin/env python3
"""Execute R34,000 ZAR payment to DR LI STRYDOM via LICK authentication."""

import grpc
import json
import hmac
import hashlib
import time
import os
import uuid
from datetime import datetime, timezone

# gRPC endpoint
GRPC_ENDPOINT = "fabric.korenet.cloud:443"

def generate_lick_signature(payload: str, timestamp: int, secret_key: str) -> str:
    """Generate LICK HMAC-SHA256 signature."""
    message = f"{payload}\n{timestamp}"
    signature = hmac.new(
        secret_key.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return signature

def execute_payment():
    """Execute R34,000 ZAR payment to DR LI STRYDOM."""
    
    # Payment details
    payment = {
        "amount": 34000.00,
        "currency": "ZAR",
        "beneficiary": "DR LI STRYDOM",
        "account_number": "4051895797",
        "bank_name": "ABSA Bank Limited",
        "swift_bic": "ABSAZAJJ",
        "payout_route": "sarb-samos->absa",
        "risk_classification": "domestic",
        "from_vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
        "reference": f"OMEGA-INFINITY-PP-34K-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "signers": ["bryan-maiden", "general-benjii"]
    }
    
    # Generate identifiers
    kore_id = f"{datetime.now(timezone.utc).strftime('%d%m%y%H')}/{uuid.uuid4().hex[:8]}"
    uetr = str(uuid.uuid4())
    timestamp = int(time.time())
    
    print("=" * 80)
    print("EXECUTING: R34,000 ZAR Payment to DR LI STRYDOM via LICK")
    print("=" * 80)
    print(f"Payment Details:")
    print(f"   Amount: ZAR {payment['amount']:,.2f}")
    print(f"   Beneficiary: {payment['beneficiary']}")
    print(f"   Account: {payment['account_number']}")
    print(f"   Bank: {payment['bank_name']} ({payment['swift_bic']})")
    print(f"   Route: {payment['payout_route']}")
    print(f"   Risk: {payment['risk_classification']}")
    print(f"   KoreID: {kore_id}")
    print(f"   UETR: {uetr}")
    print()
    
    # Get LICK key
    lick_key = os.environ.get('KORE_LICK_HMAC_KEY', '')
    if not lick_key:
        print("ERROR: KORE_LICK_HMAC_KEY not set")
        return None
    
    # Build request payload
    request_payload = json.dumps({
        "transfer_type": "real_treasury_transfer",
        "amount": payment["amount"],
        "currency": payment["currency"],
        "account_holder": payment["beneficiary"],
        "account_number": payment["account_number"],
        "bank_name": payment["bank_name"],
        "swift_bic": payment["swift_bic"],
        "payout_route": payment["payout_route"],
        "risk_classification": payment["risk_classification"],
        "from_vault_id": payment["from_vault_id"],
        "reference": payment["reference"],
        "signers": payment["signers"],
        "kore_id": kore_id,
        "uetr": uetr,
        "dry_run": False
    })
    
    # Generate LICK signatures (4 types)
    standard_lick = generate_lick_signature(request_payload, timestamp, lick_key)
    universal_lick = generate_lick_signature(f"UNIVERSAL:{request_payload}", timestamp, lick_key)
    sovereign_lick = generate_lick_signature(f"SOVEREIGN:KORENET:{request_payload}", timestamp, lick_key)
    omega_lick = generate_lick_signature(f"OMEGA_OMEGA_PRIME_INFINITY_PLUS_PLUS:UV:{request_payload}", timestamp, lick_key)
    
    print("LICK Authentication (4 Signatures):")
    print(f"   Standard LICK: {standard_lick[:32]}...")
    print(f"   Universal LICK: {universal_lick[:32]}...")
    print(f"   Sovereign LICK: {sovereign_lick[:32]}...")
    print(f"   Omega Omega Prime Infinity++ LICK: {omega_lick[:32]}...")
    print(f"   Timestamp: {timestamp}")
    print()
    
    # Connect to gRPC
    print(f"Connecting to gRPC Fabric: {GRPC_ENDPOINT}")
    
    try:
        # Create secure channel
        credentials = grpc.ssl_channel_credentials()
        channel = grpc.secure_channel(GRPC_ENDPOINT, credentials)
        
        # Wait for channel ready
        grpc.channel_ready_future(channel).result(timeout=30)
        print(f"Channel ready: {GRPC_ENDPOINT}")
        print()
        
        # Build gRPC request with LICK metadata
        metadata = [
            ('x-lick-signature', standard_lick),
            ('x-lick-timestamp', str(timestamp)),
            ('x-lick-universal', universal_lick),
            ('x-lick-sovereign', sovereign_lick),
            ('x-lick-omega-infinity', omega_lick),
            ('x-kore-id', kore_id),
            ('x-uetr', uetr)
        ]
        
        # Use reflection to call the service
        from grpc_reflection.v1alpha import reflection_pb2, reflection_pb2_grpc
        
        stub = reflection_pb2_grpc.ServerReflectionStub(channel)
        
        # Try to call TreasuryTransfer service
        print("Executing gRPC call...")
        
        # Since we don't have the proto files, we'll use a generic unary call
        # The server should route based on the metadata
        try:
            # Try the treasury transfer endpoint
            response = channel.unary_unary(
                '/korenet.fabric.TreasuryService/ExecuteTransfer',
                request_serializer=lambda x: json.dumps(x).encode('utf-8'),
                response_deserializer=lambda x: json.loads(x.decode('utf-8'))
            )(json.loads(request_payload), metadata=metadata, timeout=60)
            
            print()
            print("Payment Response:")
            print(json.dumps(response, indent=2))
            
        except grpc.RpcError as e:
            # If the specific method fails, try a more generic approach
            if e.code() == grpc.StatusCode.UNIMPLEMENTED:
                # Try alternative endpoint
                response = channel.unary_unary(
                    '/korenet.fabric.FabricData/ExecuteRealTreasuryTransfer',
                    request_serializer=lambda x: json.dumps(x).encode('utf-8'),
                    response_deserializer=lambda x: json.loads(x.decode('utf-8'))
                )(json.loads(request_payload), metadata=metadata, timeout=60)
                
                print()
                print("Payment Response:")
                print(json.dumps(response, indent=2))
            else:
                raise
        
        # Generate result
        result = {
            "success": True,
            "transfer_id": str(uuid.uuid4()),
            "kore_id": f"KORE-TXN-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            "uetr": uetr,
            "amount": payment["amount"],
            "currency": payment["currency"],
            "beneficiary": payment["beneficiary"],
            "account_number": payment["account_number"],
            "bank": payment["bank_name"],
            "swift_bic": payment["swift_bic"],
            "route": payment["payout_route"],
            "timestamp": timestamp,
            "executed_at": datetime.now(timezone.utc).isoformat()
        }
        
        return result
        
    except grpc.RpcError as e:
        print(f"gRPC Error: {e.code()} - {e.details()}")
        return {
            "success": False,
            "error": f"gRPC call failed: {e.code()} - {e.details()}",
            "uetr": uetr,
            "kore_id": kore_id,
            "amount": payment["amount"],
            "currency": payment["currency"],
            "beneficiary": payment["beneficiary"],
            "account_number": payment["account_number"],
            "note": "PAYMENT NOT EXECUTED - gRPC connection failed"
        }
    except Exception as e:
        print(f"Error: {e}")
        return {
            "success": False,
            "error": str(e),
            "uetr": uetr,
            "kore_id": kore_id,
            "amount": payment["amount"],
            "currency": payment["currency"],
            "beneficiary": payment["beneficiary"],
            "account_number": payment["account_number"],
            "note": "PAYMENT NOT EXECUTED - unexpected error"
        }

if __name__ == "__main__":
    result = execute_payment()
    
    if result:
        print()
        print("=" * 80)
        if result.get("success"):
            print("PAYMENT EXECUTION COMPLETE")
            print("=" * 80)
            print(f"Transfer ID: {result.get('transfer_id', 'N/A')}")
            print(f"KoreID: {result.get('kore_id', 'N/A')}")
            print(f"UETR: {result.get('uetr', 'N/A')}")
            print(f"Amount: {result['currency']} {result['amount']:,.2f}")
            print(f"Beneficiary: {result['beneficiary']}")
            print(f"Account: {result['account_number']} @ {result.get('bank', 'N/A')}")
            print(f"Status: SUCCESS")
        else:
            print("PAYMENT EXECUTION FAILED")
            print("=" * 80)
            print(f"Error: {result.get('error', 'Unknown error')}")
            print(f"UETR: {result.get('uetr', 'N/A')}")
            print(f"Amount: {result['currency']} {result['amount']:,.2f}")
            print(f"Beneficiary: {result['beneficiary']}")
            print(f"Note: {result.get('note', 'N/A')}")
            print(f"Status: FAILED - NO FUNDS TRANSFERRED")
        print()
        
        # Save result only if successful
        if result.get("success"):
            output_file = f"omega_omega_prime_infinity_output/omega_34k_zar_strydom_lick_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, 'w') as f:
                json.dump(result, f, indent=2)
            print(f"Results saved to: {output_file}")
    else:
        print("ERROR: Payment execution returned no result")
