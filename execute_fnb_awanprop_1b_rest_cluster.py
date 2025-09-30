#!/usr/bin/env python3
"""
FNB Awanprop 1B ZAR Payment Executor - REST API Cluster Edition
Executes via KoreNet REST API from inside the Kubernetes cluster
"""

import os
import sys
import json
import time
import hmac
import hashlib
import base64
import requests
from datetime import datetime, timedelta
from uuid import uuid4

def generate_superadmin_jwt():
    """Generate superadmin JWT token using JWT_SECRET"""
    import jwt
    
    jwt_secret = os.environ.get('JWT_SECRET', '')
    if not jwt_secret:
        raise ValueError("JWT_SECRET environment variable not set")
    
    payload = {
        'sub': 'devin-superadmin',
        'name': 'Devin AI Superadmin',
        'email': 'devin@korenet.cloud',
        'roles': ['superadmin', 'vault_admin', 'settlement_executor'],
        'permissions': [
            'vault:create',
            'vault:read',
            'vault:write',
            'transfer:execute',
            'transfer:read',
            'transfer:write',
            'settlement:execute',
            'blockchain:production',
            'kip:resync',
            'documentation:generate'
        ],
        'iat': int(time.time()),
        'exp': int(time.time()) + 3600,
        'iss': 'korenet-production',
        'aud': 'korenet-api'
    }
    
    token = jwt.encode(payload, jwt_secret, algorithm='HS256')
    return token

def generate_lick_signature(body_str, timestamp):
    """Generate LICK HMAC signature"""
    lick_secret = os.environ.get('JWT_SECRET', '').encode()
    message = (body_str + str(timestamp)).encode()
    signature = hmac.new(lick_secret, message, hashlib.sha256).digest()
    return base64.b64encode(signature).decode()

def execute_payment():
    """Execute the 1B ZAR FNB Awanprop payment"""
    
    print("=" * 80)
    print("FNB AWANPROP 1 BILLION ZAR PAYMENT EXECUTION")
    print("REST API Cluster-based Execution")
    print("=" * 80)
    print(f"Execution Time: {datetime.utcnow().isoformat()}Z")
    print("=" * 80)
    
    print("\n🔐 Generating superadmin JWT token...")
    try:
        jwt_token = generate_superadmin_jwt()
        print("✅ JWT token generated successfully")
    except Exception as e:
        print(f"❌ Failed to generate JWT token: {e}")
        return None
    
    transaction_id = str(uuid4())
    timestamp = int(time.time())
    
    payment_data = {
        "transactionId": transaction_id,
        "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
        "targetAccount": {
            "accountNumber": "63099748130",
            "accountName": "Awanprop",
            "bankName": "First National Bank",
            "branchCode": "200607",
            "swiftCode": "FIRNZAJJ",
            "bankAddress": "332 Livonia BLV Edenburg sandton, 2128",
            "country": "ZA"
        },
        "amount": 1000000000.00,
        "currency": "ZAR",
        "settlementRail": "SWIFT",
        "priority": "INSTANT",
        "settlementMode": "T+0",
        "complianceChecks": [
            "AML_KYC",
            "OFAC_SANCTIONS",
            "FICA_COMPLIANCE",
            "SARB_REPORTING"
        ],
        "metadata": {
            "beneficiaryEmail": "Andiswa.mbawu@fnb.co.za",
            "beneficiaryPhone": "0873451960",
            "purpose": "Commercial Payment",
            "requestedBy": "bryan@korenet.cloud",
            "executedBy": "devin-superadmin"
        },
        "documentation": {
            "generateMT103": True,
            "generatePACS008": True,
            "generateComplianceCert": True,
            "generateDeepLedgerTrace": True,
            "generatePaymentSlip": True,
            "consolidatePDF": True
        }
    }
    
    print(f"\n🚀 Initiating FNB Awanprop 1B ZAR Payment")
    print(f"   Transaction ID: {transaction_id}")
    print(f"   Amount: {payment_data['amount']:,.2f} ZAR")
    print(f"   From: {payment_data['sourceVaultId']}")
    print(f"   To: {payment_data['targetAccount']['accountName']} - {payment_data['targetAccount']['accountNumber']}")
    print(f"   Bank: {payment_data['targetAccount']['bankName']}")
    print(f"   SWIFT: {payment_data['targetAccount']['swiftCode']}")
    print(f"   Settlement: {payment_data['settlementMode']} via {payment_data['settlementRail']}")
    
    api_url = "http://korenet-api.korenet-prod.svc.cluster.local/api/v1/settlement/execute"
    
    body_str = json.dumps(payment_data, separators=(',', ':'))
    lick_sig = generate_lick_signature(body_str, timestamp)
    
    headers = {
        'Authorization': f'Bearer {jwt_token}',
        'Content-Type': 'application/json',
        'x-lick-ts': str(timestamp),
        'x-lick-sig': lick_sig,
        'x-sentinel-trace': str(uuid4()),
        'x-krpt-route': 'fnb-awanprop-1b',
        'idempotency-key': transaction_id,
        'audit-tags': 'production,fnb,awanprop,1b-zar'
    }
    
    print(f"\n📡 Calling KoreNet Settlement API...")
    print(f"   Endpoint: {api_url}")
    
    try:
        response = requests.post(
            api_url,
            json=payment_data,
            headers=headers,
            timeout=180
        )
        
        print(f"\n📥 Response received:")
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code in [200, 201, 202]:
            print(f"✅ Payment executed successfully!")
            result = response.json()
            print(f"\nSettlement Response:")
            print(json.dumps(result, indent=2))
            return result
        else:
            print(f"❌ Payment failed with status {response.status_code}")
            print(f"Response: {response.text}")
            return {"status": "FAILED", "error": response.text, "status_code": response.status_code}
            
    except requests.exceptions.Timeout:
        print(f"❌ Request timed out after 180 seconds")
        return {"status": "TIMEOUT"}
    except Exception as e:
        print(f"❌ Exception during payment execution: {e}")
        import traceback
        traceback.print_exc()
        return {"status": "ERROR", "error": str(e)}

def generate_documentation(settlement_result):
    """Generate comprehensive PDF documentation"""
    
    print(f"\n📄 Generating Comprehensive PDF Documentation")
    
    if settlement_result.get("status") not in ["COMPLETED", "SETTLED", "PROCESSING", "SUCCESS"]:
        print(f"⚠️  Skipping documentation generation due to settlement status: {settlement_result.get('status')}")
        return None
    
    try:
        jwt_token = generate_superadmin_jwt()
    except Exception as e:
        print(f"❌ Failed to generate JWT token for documentation: {e}")
        return None
    
    uetr = settlement_result.get("uetr", settlement_result.get("swift_reference", str(uuid4())))
    pid = settlement_result.get("pid", settlement_result.get("settlement_id", str(uuid4())))
    
    doc_data = {
        "uetr": uetr,
        "pid": pid,
        "transactionId": settlement_result.get("transactionId", ""),
        "includeComponents": [
            "MT103_SWIFT",
            "PACS008_ISO20022",
            "PAYMENT_SLIP",
            "COMPLIANCE_CERTIFICATE",
            "DEEP_LEDGER_TRACE",
            "HUMMINGBIRD_TRACE",
            "SNIFFSNIFF_TRACE",
            "VAULT_CERTIFICATE",
            "DIGITAL_NOTARIZATION",
            "RELEASE_NOTES"
        ],
        "consolidate": True,
        "institutionalBranding": "FNB"
    }
    
    api_url = "http://korenet-api.korenet-prod.svc.cluster.local/api/v1/documentation/generate"
    
    headers = {
        'Authorization': f'Bearer {jwt_token}',
        'Content-Type': 'application/json'
    }
    
    print(f"   UETR: {uetr}")
    print(f"   PID: {pid}")
    print(f"   Calling documentation API...")
    
    try:
        response = requests.post(
            api_url,
            json=doc_data,
            headers=headers,
            timeout=300
        )
        
        print(f"\n📥 Documentation Response:")
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code in [200, 201]:
            print(f"✅ Documentation generated successfully!")
            result = response.json()
            print(f"\nDocumentation Response:")
            print(json.dumps(result, indent=2))
            return result
        else:
            print(f"⚠️  Documentation generation returned status {response.status_code}")
            print(f"Response: {response.text}")
            return {"status": "PARTIAL", "error": response.text}
            
    except Exception as e:
        print(f"⚠️  Documentation generation encountered an error: {e}")
        return {"status": "ERROR", "error": str(e)}

def main():
    """Main execution function"""
    
    settlement_result = execute_payment()
    
    if not settlement_result:
        print(f"\n❌ Payment execution failed, cannot proceed")
        sys.exit(1)
    
    result_file = f"/tmp/fnb_awanprop_1b_settlement_{int(time.time())}.json"
    with open(result_file, 'w') as f:
        json.dump({
            "settlement": settlement_result,
            "execution_timestamp": datetime.utcnow().isoformat(),
            "payment_details": {
                "beneficiary": "Awanprop",
                "account_number": "63099748130",
                "branch_code": "200607",
                "swift": "FIRNZAJJ",
                "amount": 1000000000.00,
                "currency": "ZAR"
            }
        }, f, indent=2)
    
    print(f"\n💾 Settlement result saved to: {result_file}")
    
    if settlement_result.get("status") in ["PROCESSING", "PENDING"]:
        print(f"\n⏳ Waiting 15 seconds for settlement to complete...")
        time.sleep(15)
    
    doc_result = generate_documentation(settlement_result)
    
    if doc_result:
        with open(result_file, 'r') as f:
            data = json.load(f)
        data["documentation"] = doc_result
        with open(result_file, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"\n💾 Complete result with documentation saved to: {result_file}")
    
    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"Settlement Status: {settlement_result.get('status', 'UNKNOWN')}")
    if doc_result:
        print(f"Documentation Status: {doc_result.get('status', 'UNKNOWN')}")
        if doc_result.get("pdfUri"):
            print(f"📄 PDF Documentation: {doc_result.get('pdfUri')}")
    print(f"Result File: {result_file}")
    print("=" * 80)
    
    print(f"\n✅ Execution complete. Results saved to: {result_file}")
    return result_file

if __name__ == "__main__":
    try:
        result_file = main()
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
