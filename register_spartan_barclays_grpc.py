#!/usr/bin/env python3
"""
Server-side bank account registration via Fabric.Data gRPC service.
Registers Spartan Global Inc Barclays Elite Corporate Account.
"""

import grpc
import sys
import json
import os
from datetime import datetime, timezone


def register_bank_account_grpc():
    """
    Register Spartan Global Barclays account via Fabric.Data gRPC service.
    """
    
    vault_id = os.getenv("VAULT_ID", "BARC-INSTITUTIONAL-7C2D4E6F")
    bank_name = os.getenv("BANK_NAME", "Barclays Plc London")
    swift_code = os.getenv("SWIFT_CODE", "BARCGB22")
    routing_number = os.getenv("ROUTING_NUMBER", "200000")
    iban = os.getenv("IBAN", "PENDING-ASSIGNMENT")
    account_number = os.getenv("ACCOUNT_NUMBER", "PENDING-ASSIGNMENT")
    authorized_signers_str = os.getenv("AUTHORIZED_SIGNERS", "Craig Ard,Spartan Global Inc")
    authorized_signers = [s.strip() for s in authorized_signers_str.split(",")]
    jurisdiction = os.getenv("JURISDICTION", "Barclays")
    
    if iban == "PENDING-ASSIGNMENT" or account_number == "PENDING-ASSIGNMENT":
        print("⚠️  WARNING: Account number and IBAN are pending assignment by Barclays")
        print("⚠️  Registration will proceed with placeholder values")
    
    print("=" * 70)
    print("Spartan Global Barclays Account Registration (gRPC)")
    print("=" * 70)
    print(f"Vault ID: {vault_id}")
    print(f"Bank: {bank_name}")
    print(f"SWIFT: {swift_code}")
    print(f"Account: {account_number}")
    print(f"IBAN: {iban}")
    print(f"Authorized Signers: {', '.join(authorized_signers)}")
    print(f"Jurisdiction: {jurisdiction}")
    print("=" * 70)
    
    endpoints = [
        "fabric-data.korenet.svc.cluster.local:50051",  # Internal cluster DNS
        "fabric-data.korenet:50051",  # Short cluster DNS
        "fabric-data:50051",  # Service name only
        "localhost:50051",  # Port-forwarded
        "api.korenet.cloud:50051",  # External (if exposed)
    ]
    
    for endpoint in endpoints:
        try:
            print(f"\nAttempting connection to: {endpoint}")
            
            channel = grpc.insecure_channel(endpoint)
            
            try:
                grpc.channel_ready_future(channel).result(timeout=5)
                print(f"✓ Connected to {endpoint}")
                
                print("\nNote: Python gRPC client requires compiled proto files.")
                print("Using alternative approach with grpcurl...")
                
                channel.close()
                return use_grpcurl_approach(endpoint, vault_id, bank_name, swift_code, 
                                           routing_number, iban, account_number, 
                                           authorized_signers, jurisdiction)
                
            except grpc.FutureTimeoutError:
                print(f"✗ Connection timeout to {endpoint}")
                channel.close()
                continue
                
        except Exception as e:
            print(f"✗ Failed to connect to {endpoint}: {e}")
            continue
    
    print("\n❌ Could not connect to Fabric.Data gRPC service on any endpoint")
    return False

def use_grpcurl_approach(endpoint, vault_id, bank_name, swift_code, routing_number, 
                         iban, account_number, authorized_signers, jurisdiction):
    """
    Use grpcurl to call the gRPC service directly.
    """
    import subprocess
    
    request_data = {
        "vault_id": vault_id,
        "bank_name": bank_name,
        "swift_code": swift_code,
        "routing_number": routing_number,
        "iban": iban,
        "account_number": account_number,
        "authorized_signers": authorized_signers,
        "jurisdiction": jurisdiction
    }
    
    request_json = json.dumps(request_data)
    
    print(f"\nCalling RegisterBankAccount via grpcurl...")
    print(f"Request: {request_json}")
    
    try:
        cmd = [
            "grpcurl",
            "-plaintext",
            "-d", request_json,
            endpoint,
            "fabricdata.FabricData/RegisterBankAccount"
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            print(f"\n✅ SUCCESS!")
            print(f"Response: {result.stdout}")
            
            try:
                response = json.loads(result.stdout)
                if response.get("success"):
                    pairing_id = response.get("pairing_id", "N/A")
                    print(f"\n✅ Bank account registered successfully!")
                    print(f"Pairing ID: {pairing_id}")
                    
                    save_registration_result(vault_id, bank_name, swift_code, account_number, 
                                            iban, authorized_signers, jurisdiction, pairing_id)
                    return True
                else:
                    error = response.get("error", "Unknown error")
                    print(f"\n❌ Registration failed: {error}")
                    return False
            except json.JSONDecodeError:
                print(f"Response (raw): {result.stdout}")
                return True  # Assume success if we got a response
        else:
            print(f"\n❌ grpcurl failed:")
            print(f"Error: {result.stderr}")
            return False
            
    except FileNotFoundError:
        print("\n❌ grpcurl not found. Please install grpcurl:")
        print("   go install github.com/fullstorydev/grpcurl/cmd/grpcurl@latest")
        return False
    except subprocess.TimeoutExpired:
        print("\n❌ grpcurl request timed out")
        return False
    except Exception as e:
        print(f"\n❌ Error calling grpcurl: {e}")
        return False

def save_registration_result(vault_id, bank_name, swift_code, account_number, 
                             iban, authorized_signers, jurisdiction, pairing_id):
    """Save registration result to JSON file."""
    result = {
        "registration_timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "registration_method": "gRPC Fabric.Data",
        "vault_id": vault_id,
        "bank_name": bank_name,
        "swift_code": swift_code,
        "account_number": account_number,
        "iban": iban,
        "authorized_signers": authorized_signers,
        "jurisdiction": jurisdiction,
        "pairing_id": pairing_id
    }
    
    output_file = "/home/ubuntu/repos/KoreNet/docs/kyc/spartan_global/bank_account_pairing_result.json"
    
    try:
        with open(output_file, 'w') as f:
            json.dump(result, f, indent=2)
        print(f"\n✅ Registration result saved to: {output_file}")
    except Exception as e:
        print(f"\n⚠️  Could not save result file: {e}")

if __name__ == "__main__":
    success = register_bank_account_grpc()
    sys.exit(0 if success else 1)
