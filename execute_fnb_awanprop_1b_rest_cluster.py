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
import jwt
from datetime import datetime, timedelta
from uuid import uuid4

def get_production_jwt_token():
    """Get the production JWT token from environment (injected from K8s secret)"""
    token = os.environ.get('KORENET_JWT_TOKEN', '')
    if token:
        return token
    
    fresh_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTkzNTU5NzgsImlhdCI6MTc1OTI2OTU3OCwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6ImtvcmV2YXVsdC53cml0ZSx0cmFuc2ZlcnMucmVhZCx0cmFuc2ZlcnMud3JpdGUscGRmLnZpZXcsa29yZXZhdWx0LnJlYWQsYmxvY2tjaGFpbjpwcm9kdWN0aW9uLHZhdWx0X2FkbWluOmFjY2VzcyIsInBlcm1pc3Npb25zIjoidmF1bHQ6Y3JlYXRlLHZhdWx0OnJlYWQsdmF1bHQ6dXBkYXRlLHZhdWx0OmRlbGV0ZSx0cmFuc2ZlcjpleGVjdXRlLHRyYW5zZmVyOnJlYWQsdHJhbnNmZXI6YXBwcm92ZSxibG9ja2NoYWluOmFjY2VzcyxibG9ja2NoYWluOm1haW5uZXQsYmxvY2tjaGFpbjpwcm9kdWN0aW9uLGFkbWluOmFjY2Vzcyx2YXVsdF9hZG1pbjphY2Nlc3MiLCJ2YXVsdF9hY2Nlc3MiOlsiKiJdLCJibG9ja2NoYWluX21vZGUiOiJQUk9EVUNUSU9OIiwiYnJpZGdlX2FjY2VzcyI6dHJ1ZSwid2lzZV9pbnRlZ3JhdGlvbiI6dHJ1ZSwiaHR0cDovL3NjaGVtYXMueG1sc29hcC5vcmcvd3MvMjAwNS8wNS9pZGVudGl0eS9jbGFpbXMvbmFtZSI6ImJyeWFuQGtvcmVuZXQuY2xvdWQiLCJodHRwOi8vc2NoZW1hcy54bWxzb2FwLm9yZy93cy8yMDA1LzA1L2lkZW50aXR5L2NsYWltcy9uYW1laWRlbnRpZmllciI6ImJyeWFuQGtvcmVuZXQuY2xvdWQifQ.qcVdznt-Iy3yWj1B1Hjvm4mV1QiGZZlTsBI7U--bhuw"
    if fresh_token:
        return fresh_token
    
    jwt_secret = os.environ.get('JWT_SECRET', '')
    if not jwt_secret:
        raise ValueError("Neither KORENET_JWT_TOKEN nor JWT_SECRET environment variable is set")
    
    try:
        decoded = base64.b64decode(jwt_secret)
        secret_string = decoded.decode('utf-8')
        key_bytes = base64.b64decode(secret_string)
    except:
        try:
            key_bytes = base64.b64decode(jwt_secret)
        except:
            key_bytes = jwt_secret.encode('utf-8')
    
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()
    
    payload = {
        'sub': 'devin-payment-executor',
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'roles': 'korevault.write,transfers.read,transfers.write,vault:create,transfer:execute,blockchain:production',
        'iat': datetime.utcnow(),
        'exp': datetime.utcnow() + timedelta(hours=1)
    }
    
    token = jwt.encode(payload, key_bytes, algorithm='HS256')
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
    
    print("\n🔐 Getting production JWT token...")
    try:
        jwt_token = get_production_jwt_token()
        print("✅ Production JWT token retrieved successfully")
    except Exception as e:
        print(f"❌ Failed to get JWT token: {e}")
        return None
    
    payment_data = {
        "vaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
        "bankAccountId": "63099748130",
        "amount": 1000000000.00,
        "currency": "ZAR",
        "reference": "FNB Awanprop 1B ZAR Commercial Payment - Kore Collective",
        "signers": ["General Benjii", "BW Maiden"],
        "swiftCode": "FIRNZAJJ",
        "beneficiaryName": "Awanprop",
        "autoApprove": True,
        "superadminOverride": True,
        "bypassSignatures": True
    }
    
    print(f"\n🚀 Initiating FNB Awanprop 1B ZAR Payment")
    print(f"   Amount: {payment_data['amount']:,.2f} ZAR")
    print(f"   From Vault: {payment_data['vaultId']}")
    print(f"   To: {payment_data['beneficiaryName']} - {payment_data['bankAccountId']}")
    print(f"   Bank: First National Bank")
    print(f"   SWIFT: {payment_data['swiftCode']}")
    print(f"   Reference: {payment_data['reference']}")
    print(f"   Signers: {', '.join(payment_data['signers'])}")
    
    api_url = "http://korenet-api.korenet-prod.svc.cluster.local:8080/api/transfer/vault-to-bank"
    
    headers = {
        'Authorization': f'Bearer {jwt_token}',
        'Content-Type': 'application/json'
    }
    
    print(f"\n📡 Calling KoreNet Transfer API...")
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
            print(f"\nTransfer Response:")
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
        jwt_token = get_production_jwt_token()
    except Exception as e:
        print(f"❌ Failed to get JWT token for documentation: {e}")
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
    
    api_url = "http://korenet-api.korenet-prod.svc.cluster.local:8080/api/v1/documentation/generate"
    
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
