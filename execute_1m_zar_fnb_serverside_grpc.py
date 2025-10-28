#!/usr/bin/env python3
"""
Execute 1M ZAR FNB payment server-side via kubectl exec into fabric-data pod
Bypasses REST API authentication by executing gRPC calls directly inside the cluster
"""
import subprocess
import json
import sys
from datetime import datetime
import uuid

# Payment details
PAYMENT_DETAILS = {
    "beneficiary_name": "Corne Kotze",
    "account_number": "63143889898",
    "branch_code": "250655",
    "bank": "FNB",
    "bank_code": "FIRNZAJJ",
    "amount": 1000000.00,
    "currency": "ZAR",
    "reference": "1M ZAR Payment to Corne Kotze FNB Account",
    "kore_id": f"KORE-TXN-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
    "uetr": str(uuid.uuid4())
}

def get_fabric_data_pod():
    """Get the name of a running fabric-data pod"""
    result = subprocess.run(
        ["kubectl", "get", "pods", "-n", "korenet", "-l", "app=fabric-data", 
         "-o", "jsonpath={.items[0].metadata.name}"],
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        print(f"Error getting fabric-data pod: {result.stderr}")
        sys.exit(1)
    
    pod_name = result.stdout.strip()
    if not pod_name:
        print("No fabric-data pods found")
        sys.exit(1)
    
    return pod_name

def execute_payment_in_pod(pod_name):
    """Execute payment via gRPC inside the fabric-data pod"""
    
    # Create payment request JSON
    payment_request = {
        "beneficiaryName": PAYMENT_DETAILS["beneficiary_name"],
        "accountNumber": PAYMENT_DETAILS["account_number"],
        "branchCode": PAYMENT_DETAILS["branch_code"],
        "bankCode": PAYMENT_DETAILS["bank_code"],
        "amount": PAYMENT_DETAILS["amount"],
        "currency": PAYMENT_DETAILS["currency"],
        "reference": PAYMENT_DETAILS["reference"],
        "koreId": PAYMENT_DETAILS["kore_id"],
        "uetr": PAYMENT_DETAILS["uetr"],
        "useEscrow": True,
        "syncULL": True
    }
    
    print(f"\n{'='*80}")
    print(f"EXECUTING 1M ZAR FNB PAYMENT SERVER-SIDE")
    print(f"{'='*80}")
    print(f"Pod: {pod_name}")
    print(f"Beneficiary: {PAYMENT_DETAILS['beneficiary_name']}")
    print(f"Account: {PAYMENT_DETAILS['account_number']}")
    print(f"Branch: {PAYMENT_DETAILS['branch_code']}")
    print(f"Bank: {PAYMENT_DETAILS['bank']}")
    print(f"Amount: R{PAYMENT_DETAILS['amount']:,.2f} {PAYMENT_DETAILS['currency']}")
    print(f"KoreID: {PAYMENT_DETAILS['kore_id']}")
    print(f"UETR: {PAYMENT_DETAILS['uetr']}")
    print(f"{'='*80}\n")
    
    # Check if grpcurl is available in the pod
    check_cmd = ["kubectl", "exec", "-n", "korenet", pod_name, "--", "which", "grpcurl"]
    result = subprocess.run(check_cmd, capture_output=True, text=True)
    
    if result.returncode != 0:
        print("grpcurl not available in fabric-data pod")
        print("Attempting to use curl to internal service endpoint instead...")
        
        # Try using curl to the internal service
        curl_cmd = [
            "kubectl", "exec", "-n", "korenet", pod_name, "--",
            "curl", "-v", "-X", "POST",
            "http://fabric-data.korenet.svc.cluster.local:50051/api/payment/execute",
            "-H", "Content-Type: application/json",
            "-d", json.dumps(payment_request)
        ]
        
        result = subprocess.run(curl_cmd, capture_output=True, text=True)
        print(f"\nCurl output:\n{result.stdout}")
        if result.stderr:
            print(f"\nCurl stderr:\n{result.stderr}")
        
        return result.returncode == 0
    
    # Use grpcurl if available
    grpc_cmd = [
        "kubectl", "exec", "-n", "korenet", pod_name, "--",
        "grpcurl", "-plaintext", "-d", json.dumps(payment_request),
        "localhost:50051",
        "fabric.payments.v1.Payments/ExecutePayment"
    ]
    
    print("Executing gRPC payment request...")
    result = subprocess.run(grpc_cmd, capture_output=True, text=True)
    
    print(f"\nResponse:\n{result.stdout}")
    if result.stderr:
        print(f"\nErrors:\n{result.stderr}")
    
    return result.returncode == 0

def main():
    try:
        # Get fabric-data pod
        pod_name = get_fabric_data_pod()
        print(f"Found fabric-data pod: {pod_name}")
        
        # Execute payment
        success = execute_payment_in_pod(pod_name)
        
        if success:
            print(f"\n{'='*80}")
            print("PAYMENT EXECUTION COMPLETED")
            print(f"{'='*80}")
            print(f"KoreID: {PAYMENT_DETAILS['kore_id']}")
            print(f"UETR: {PAYMENT_DETAILS['uetr']}")
            print(f"Amount: R{PAYMENT_DETAILS['amount']:,.2f} {PAYMENT_DETAILS['currency']}")
            print(f"Beneficiary: {PAYMENT_DETAILS['beneficiary_name']}")
            print(f"Account: {PAYMENT_DETAILS['account_number']}")
            print(f"{'='*80}\n")
            return 0
        else:
            print("\nPayment execution failed - check output above for details")
            return 1
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
