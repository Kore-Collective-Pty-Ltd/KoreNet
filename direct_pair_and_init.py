#!/usr/bin/env python3
"""
Direct server-side pairing and initialization using the comprehensive endpoint
"""
import os
import sys
import json
import subprocess

# Configuration
VAULT_ID = "BARC-INSTITUTIONAL-7C2D4E6F"
BANK_NAME = "Barclays Plc London"
SWIFT_CODE = "BARCGB22"
SORT_CODE = "200000"
ENTITY_NAME = "Spartan Global Inc"
ACCOUNT_TYPE = "Elite Corporate"
AUTHORIZED_SIGNERS = ["Craig Ard", "Spartan Global Inc"]
JURISDICTION = "Barclays"

def find_api_pod():
    """Find a running KoreNet API pod"""
    try:
        result = subprocess.run(
            ["kubectl", "get", "pods", "-n", "korenet", 
             "-l", "app=korenet-api",
             "--field-selector=status.phase=Running",
             "-o", "jsonpath={.items[0].metadata.name}"],
            capture_output=True,
            text=True,
            check=True
        )
        pod_name = result.stdout.strip()
        if not pod_name:
            print("❌ No running KoreNet API pod found")
            return None
        return pod_name
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to find API pod: {e.stderr}")
        return None

def pair_and_initialize():
    """Execute comprehensive pairing and initialization"""
    print("\n" + "="*80)
    print("Spartan Global Inc - Comprehensive Vault Pairing & Service Initialization")
    print("="*80 + "\n")
    
    # Find API pod
    print("🔍 Finding KoreNet API pod...")
    pod_name = find_api_pod()
    if not pod_name:
        return False
    
    print(f"✅ Found API pod: {pod_name}\n")
    
    # Prepare payload
    payload = {
        "vaultId": VAULT_ID,
        "bankName": BANK_NAME,
        "swiftCode": SWIFT_CODE,
        "routingNumber": SORT_CODE,
        "iban": None,
        "accountNumber": None,
        "authorizedSigners": AUTHORIZED_SIGNERS,
        "jurisdiction": JURISDICTION,
        "entityName": ENTITY_NAME,
        "accountType": ACCOUNT_TYPE,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True
    }
    
    print("📋 Initialization Details:")
    print(f"   Vault ID: {VAULT_ID}")
    print(f"   Bank: {BANK_NAME}")
    print(f"   SWIFT: {SWIFT_CODE}")
    print(f"   Entity: {ENTITY_NAME}")
    print(f"   Account Type: {ACCOUNT_TYPE}")
    print(f"   Services: STP, Ledger Sync, Escrow, Universal Orchestration")
    print("")
    
    # Save payload to temp file
    payload_json = json.dumps(payload)
    with open('/tmp/pair_init_payload.json', 'w') as f:
        f.write(payload_json)
    
    # Execute via kubectl exec
    print("📡 Executing comprehensive initialization via server-side API...")
    print("")
    
    try:
        # Call the pair-and-initialize endpoint
        result = subprocess.run(
            ["kubectl", "exec", "-n", "korenet", pod_name, "--",
             "curl", "-s", "-X", "POST",
             "http://api.korenet.cloud/api/BankRegistration/pair-and-initialize",
             "-H", "Content-Type: application/json",
             "-H", "X-KoreNet-Client: spartan-global-init/v1.0",
             "-d", payload_json],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode != 0:
            print(f"❌ kubectl exec failed: {result.stderr}")
            return False
        
        response = result.stdout.strip()
        
        if not response:
            print("❌ Empty response from API")
            return False
        
        # Parse and display result
        try:
            result_data = json.loads(response)
            print("✅ Initialization Response Received\n")
            print("📄 Result:")
            print(json.dumps(result_data, indent=2))
            
            # Save result
            output_file = "docs/kyc/spartan_global/comprehensive_initialization_result.json"
            os.makedirs(os.path.dirname(output_file), exist_ok=True)
            with open(output_file, 'w') as f:
                json.dump(result_data, f, indent=2)
            print(f"\n💾 Result saved to: {output_file}")
            
            # Check if successful
            if result_data.get("success"):
                print("\n✅ Comprehensive initialization completed successfully!")
                return True
            else:
                print(f"\n⚠️  Initialization completed with issues: {result_data.get('errorMessage', 'Unknown error')}")
                return False
                
        except json.JSONDecodeError:
            print(f"❌ Invalid JSON response: {response[:200]}")
            return False
            
    except subprocess.TimeoutExpired:
        print("❌ Request timed out after 60 seconds")
        return False
    except Exception as e:
        print(f"❌ Error executing initialization: {e}")
        return False

if __name__ == "__main__":
    success = pair_and_initialize()
    sys.exit(0 if success else 1)
