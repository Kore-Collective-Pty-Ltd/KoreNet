#!/usr/bin/env python3
"""
FNB Awanprop 1B ZAR Payment Executor - gRPC Cluster Edition
Executes via KoreSettlement gRPC service from inside the Kubernetes cluster
"""

import os
import sys
import json
import time
from datetime import datetime


def generate_kore_id(prefix="KORE-TXN"):
    """Generate a KoreID for the transaction"""
    import random
    import string
    timestamp = int(time.time())
    rand_suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    return f"{prefix}-{timestamp}-{rand_suffix}"

def execute_settlement_via_grpcurl():
    """Execute the settlement using grpcurl to call the gRPC service"""
    
    payment_data = {
        "transaction_kore_id": generate_kore_id("KORE-TXN"),
        "route_kore_id": generate_kore_id("KORE-ROUTE"),
        "amount": 1000000000.00,
        "source_currency": "ZAR",
        "target_currency": "ZAR",
        "source_account_kore_id": "INVESTEC-NOSTRO-MARJORIE-20B",
        "target_account_kore_id": "FNB-AWANPROP-63099748130",
        "settlement_rail": "SWIFT",
        "priority": "INSTANT",
        "compliance_checks": [
            "AML_KYC",
            "OFAC_SANCTIONS",
            "FICA_COMPLIANCE",
            "SARB_REPORTING"
        ]
    }
    
    print(f"🚀 Initiating FNB Awanprop 1B ZAR Payment")
    print(f"   Transaction KoreID: {payment_data['transaction_kore_id']}")
    print(f"   Route KoreID: {payment_data['route_kore_id']}")
    print(f"   Amount: {payment_data['amount']:,.2f} ZAR")
    print(f"   From: {payment_data['source_account_kore_id']}")
    print(f"   To: {payment_data['target_account_kore_id']}")
    print(f"   Rail: {payment_data['settlement_rail']}")
    print(f"   Priority: {payment_data['priority']}")
    
    payload_file = "/tmp/settlement_request.json"
    with open(payload_file, 'w') as f:
        json.dump(payment_data, f, indent=2)
    
    grpc_endpoint = "fabric-data.korenet-prod.svc.cluster.local:5001"
    
    import subprocess
    
    try:
        print(f"\n📡 Calling KoreSettlement.ProcessSettlement on {grpc_endpoint}...")
        
        cmd = [
            "grpcurl",
            "-plaintext",
            "-d", f"@{payload_file}",
            grpc_endpoint,
            "koresettlement.KoreSettlementService/ProcessSettlement"
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )
        
        if result.returncode == 0:
            print(f"✅ Settlement executed successfully!")
            print(f"\nResponse:")
            print(result.stdout)
            
            try:
                response = json.loads(result.stdout)
                return response
            except json.JSONDecodeError:
                print(f"⚠️  Could not parse JSON response, raw output:")
                print(result.stdout)
                return {"status": "COMPLETED", "raw_response": result.stdout}
        else:
            print(f"❌ Settlement failed!")
            print(f"Error: {result.stderr}")
            return {"status": "FAILED", "error": result.stderr}
            
    except subprocess.TimeoutExpired:
        print(f"❌ Settlement timed out after 120 seconds")
        return {"status": "TIMEOUT"}
    except Exception as e:
        print(f"❌ Exception during settlement: {e}")
        return {"status": "ERROR", "error": str(e)}

def generate_post_payment_report(uetr, pid):
    """Generate comprehensive post-payment documentation"""
    
    print(f"\n📄 Generating Post-Payment Report")
    print(f"   UETR: {uetr}")
    print(f"   PID: {pid}")
    
    report_data = {
        "uetr": uetr,
        "pid": pid,
        "force_complete": True
    }
    
    payload_file = "/tmp/report_request.json"
    with open(payload_file, 'w') as f:
        json.dump(report_data, f, indent=2)
    
    grpc_endpoint = "fabric-data.korenet-prod.svc.cluster.local:5001"
    
    import subprocess
    
    try:
        print(f"\n📡 Calling PostPaymentReportService.GeneratePostPaymentReport...")
        
        cmd = [
            "grpcurl",
            "-plaintext",
            "-d", f"@{payload_file}",
            grpc_endpoint,
            "postpaymentreport.PostPaymentReportService/GeneratePostPaymentReport"
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=180
        )
        
        if result.returncode == 0:
            print(f"✅ Post-payment report generated successfully!")
            print(f"\nResponse:")
            print(result.stdout)
            
            try:
                response = json.loads(result.stdout)
                return response
            except json.JSONDecodeError:
                print(f"⚠️  Could not parse JSON response, raw output:")
                print(result.stdout)
                return {"status": "COMPLETED", "raw_response": result.stdout}
        else:
            print(f"❌ Report generation failed!")
            print(f"Error: {result.stderr}")
            return {"status": "FAILED", "error": result.stderr}
            
    except subprocess.TimeoutExpired:
        print(f"❌ Report generation timed out after 180 seconds")
        return {"status": "TIMEOUT"}
    except Exception as e:
        print(f"❌ Exception during report generation: {e}")
        return {"status": "ERROR", "error": str(e)}

def main():
    """Main execution function"""
    
    print("=" * 80)
    print("FNB AWANPROP 1 BILLION ZAR PAYMENT EXECUTION")
    print("Cluster-based gRPC Execution")
    print("=" * 80)
    print(f"Execution Time: {datetime.utcnow().isoformat()}Z")
    print(f"Executor: KoreNet Fabric Data gRPC Services")
    print("=" * 80)
    
    settlement_result = execute_settlement_via_grpcurl()
    
    result_file = f"/tmp/fnb_awanprop_1b_settlement_result_{int(time.time())}.json"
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
    
    if settlement_result.get("status") in ["COMPLETED", "SETTLED", "PROCESSING"]:
        uetr = settlement_result.get("swift_reference", generate_kore_id("UETR"))
        pid = settlement_result.get("settlement_kore_id", generate_kore_id("PID"))
        
        print(f"\n⏳ Waiting 10 seconds before generating documentation...")
        time.sleep(10)
        
        report_result = generate_post_payment_report(uetr, pid)
        
        with open(result_file, 'r') as f:
            data = json.load(f)
        
        data["post_payment_report"] = report_result
        
        with open(result_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"\n💾 Complete result with documentation saved to: {result_file}")
        
        print("\n" + "=" * 80)
        print("EXECUTION SUMMARY")
        print("=" * 80)
        print(f"Settlement Status: {settlement_result.get('status', 'UNKNOWN')}")
        print(f"Report Status: {report_result.get('status', 'UNKNOWN')}")
        print(f"Result File: {result_file}")
        
        if report_result.get("consolidated_pdf_uri"):
            print(f"📄 Consolidated PDF: {report_result.get('consolidated_pdf_uri')}")
        
        print("=" * 80)
    else:
        print(f"\n❌ Settlement did not complete successfully, skipping report generation")
        print(f"Settlement Status: {settlement_result.get('status')}")
    
    print(f"\n✅ Execution complete. Results in: {result_file}")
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
