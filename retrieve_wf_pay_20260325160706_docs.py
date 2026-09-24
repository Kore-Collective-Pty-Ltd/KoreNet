#!/usr/bin/env python3
"""
Retrieve all Wells Fargo bank-issued documents for Payment ID: WF-PAY-20260325160706
Via Wells Fargo Bank API with full authentication stack
"""

import os
import requests
import json
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# =============================================================================
# CONFIGURATION
# =============================================================================

PAYMENT_ID = "WF-PAY-20260325160706"
TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = f"wf_docs_{PAYMENT_ID}_{TIMESTAMP}"

# Wells Fargo API Configuration
WF_API_BASE = "https://api.wellsfargo.com"
WF_ACH_API_KEY = os.environ.get("WELLSFARGO_ACH_API_KEY")

# mTLS Certificate Paths
MTLS_CERT = os.environ.get(
    "KORENET_SUPERADMIN_MTLS_CERT",
    os.path.expanduser("~/.korenet/certs/superadmin.pem")
)
MTLS_KEY = os.environ.get(
    "KORENET_SUPERADMIN_MTLS_KEY",
    os.path.expanduser("~/.korenet/certs/superadmin.key")
)

# Document types to retrieve
DOCUMENT_TYPES = [
    {
        "name": "payment_confirmation",
        "endpoint": f"/ach/v2/payments/direct-debits/{PAYMENT_ID}/confirmation",
        "filename": "01_ACH_Payment_Confirmation.txt"
    },
    {
        "name": "proof_of_payment",
        "endpoint": f"/ach/v2/payments/direct-debits/{PAYMENT_ID}/proof-of-payment",
        "filename": "02_Proof_of_Payment.txt"
    },
    {
        "name": "transfer_slip",
        "endpoint": f"/ach/v2/payments/direct-debits/{PAYMENT_ID}/transfer-slip",
        "filename": "03_Transfer_Slip.txt"
    },
    {
        "name": "settlement_advice",
        "endpoint": f"/ach/v2/payments/direct-debits/{PAYMENT_ID}/settlement-advice",
        "filename": "04_Settlement_Advice.txt"
    },
    {
        "name": "debit_notification",
        "endpoint": f"/ach/v2/payments/direct-debits/{PAYMENT_ID}/debit-notification",
        "filename": "05_Debit_Notification.txt"
    },
    {
        "name": "ach_file",
        "endpoint": f"/ach/v2/payments/direct-debits/{PAYMENT_ID}/ach-file",
        "filename": "06_ACH_File_Export.txt"
    },
    {
        "name": "payment_status",
        "endpoint": f"/ach/v2/payments/direct-debits/{PAYMENT_ID}",
        "filename": "07_Payment_Status.json"
    },
    {
        "name": "transaction_trace",
        "endpoint": f"/banking/v1/payments/{PAYMENT_ID}/trace",
        "filename": "08_Transaction_Trace.json"
    },
    {
        "name": "audit_log",
        "endpoint": f"/banking/v1/payments/{PAYMENT_ID}/audit-log",
        "filename": "09_Audit_Log.json"
    }
]

# =============================================================================
# AUTHENTICATION HELPERS
# =============================================================================

def build_auth_headers(request_id: str = None) -> Dict[str, str]:
    """Build Wells Fargo API authentication headers with all auth mechanisms"""
    if request_id is None:
        request_id = str(uuid.uuid4())
    
    timestamp = datetime.now(timezone.utc).isoformat() + "Z"
    
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "X-Request-ID": request_id,
        "X-WF-Request-Id": request_id,
        "X-WF-Payment-Id": PAYMENT_ID,
        "X-Timestamp": timestamp,
        "X-KoreNet-Client": "wf-document-retrieval/v1.0",
        "User-Agent": "KoreNet-Wells-Fargo-API-Client/1.0"
    }
    
    # Add API Key if available
    if WF_ACH_API_KEY:
        headers["Authorization"] = f"Bearer {WF_ACH_API_KEY}"
        headers["Gateway-API-Key"] = WF_ACH_API_KEY
        headers["X-API-Key"] = WF_ACH_API_KEY
    
    return headers


def create_mtls_session() -> requests.Session:
    """Create requests session with mTLS certificate authentication"""
    session = requests.Session()
    
    # Configure mTLS if certificates exist
    if os.path.exists(MTLS_CERT) and os.path.exists(MTLS_KEY):
        session.cert = (MTLS_CERT, MTLS_KEY)
        print(f"✓ mTLS configured with cert: {MTLS_CERT}")
    else:
        print(f"⚠ mTLS certificates not found - proceeding without mTLS")
        print(f"  Expected cert: {MTLS_CERT}")
        print(f"  Expected key: {MTLS_KEY}")
    
    # Disable SSL verification for development (remove in production)
    session.verify = False
    
    return session


# =============================================================================
# DOCUMENT RETRIEVAL FUNCTIONS
# =============================================================================

def retrieve_document(session: requests.Session, doc_type: Dict[str, str]) -> Dict[str, Any]:
    """Retrieve a single document from Wells Fargo API"""
    url = f"{WF_API_BASE}{doc_type['endpoint']}"
    request_id = str(uuid.uuid4())
    headers = build_auth_headers(request_id)
    
    result = {
        "document_type": doc_type["name"],
        "endpoint": url,
        "request_id": request_id,
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "success": False,
        "status_code": None,
        "content": None,
        "error": None,
        "filename": doc_type["filename"]
    }
    
    try:
        print(f"\nRetrieving: {doc_type['name']}")
        print(f"  Endpoint: {url}")
        
        response = session.get(url, headers=headers, timeout=30)
        result["status_code"] = response.status_code
        
        if response.status_code == 200:
            # Try to parse as JSON first
            try:
                result["content"] = response.json()
                result["success"] = True
                print(f"  ✓ Retrieved successfully (JSON)")
            except json.JSONDecodeError:
                # If not JSON, store as text
                result["content"] = response.text
                result["success"] = True
                print(f"  ✓ Retrieved successfully (TEXT)")
        elif response.status_code == 404:
            result["error"] = "Document not found"
            print(f"  ✗ Document not found (404)")
        elif response.status_code == 401:
            result["error"] = "Authentication failed"
            print(f"  ✗ Authentication failed (401)")
        elif response.status_code == 403:
            result["error"] = "Access forbidden"
            print(f"  ✗ Access forbidden (403)")
        else:
            try:
                error_body = response.json()
                result["error"] = error_body
            except:
                result["error"] = response.text[:500]
            print(f"  ✗ HTTP {response.status_code}: {result['error']}")
    
    except requests.exceptions.Timeout:
        result["error"] = "Request timeout"
        print(f"  ✗ Request timeout")
    except requests.exceptions.ConnectionError as e:
        result["error"] = f"Connection error: {str(e)}"
        print(f"  ✗ Connection error: {str(e)}")
    except Exception as e:
        result["error"] = f"Unexpected error: {str(e)}"
        print(f"  ✗ Unexpected error: {str(e)}")
    
    return result


def save_document_to_file(doc_result: Dict[str, Any], output_dir: str) -> bool:
    """Save retrieved document to file"""
    if not doc_result["success"] or doc_result["content"] is None:
        return False
    
    filepath = os.path.join(output_dir, doc_result["filename"])
    
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            if isinstance(doc_result["content"], dict) or isinstance(doc_result["content"], list):
                # Write JSON formatted
                json.dump(doc_result["content"], f, indent=2, ensure_ascii=False)
            else:
                # Write as text
                f.write(str(doc_result["content"]))
        
        print(f"  → Saved to: {filepath}")
        return True
    
    except Exception as e:
        print(f"  ✗ Error saving file: {str(e)}")
        return False


def generate_summary_report(results: List[Dict[str, Any]], output_dir: str):
    """Generate summary report of all document retrieval attempts"""
    summary_path = os.path.join(output_dir, "00_RETRIEVAL_SUMMARY.txt")
    
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    
    report = f"""WELLS FARGO DOCUMENT RETRIEVAL SUMMARY
{'=' * 80}

Payment ID: {PAYMENT_ID}
Retrieval Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
API Base URL: {WF_API_BASE}
Total Documents Attempted: {len(results)}
Successfully Retrieved: {len(successful)}
Failed: {len(failed)}

{'=' * 80}
AUTHENTICATION CONFIGURATION
{'=' * 80}

mTLS Certificate: {MTLS_CERT}
mTLS Key: {MTLS_KEY}
API Key Configured: {'Yes' if WF_ACH_API_KEY else 'No'}

{'=' * 80}
SUCCESSFUL RETRIEVALS ({len(successful)})
{'=' * 80}

"""
    
    for r in successful:
        report += f"\n✓ {r['document_type']}\n"
        report += f"  Endpoint: {r['endpoint']}\n"
        report += f"  Status: HTTP {r['status_code']}\n"
        report += f"  File: {r['filename']}\n"
        report += f"  Request ID: {r['request_id']}\n"
    
    if failed:
        report += f"\n{'=' * 80}\n"
        report += f"FAILED RETRIEVALS ({len(failed)})\n"
        report += f"{'=' * 80}\n\n"
        
        for r in failed:
            report += f"\n✗ {r['document_type']}\n"
            report += f"  Endpoint: {r['endpoint']}\n"
            report += f"  Status: HTTP {r['status_code']}\n"
            report += f"  Error: {r['error']}\n"
            report += f"  Request ID: {r['request_id']}\n"
    
    report += f"\n{'=' * 80}\n"
    report += "END OF REPORT\n"
    report += f"{'=' * 80}\n"
    
    with open(summary_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"\n✓ Summary report saved: {summary_path}")
    return summary_path


# =============================================================================
# MAIN EXECUTION
# =============================================================================

def main():
    """Main execution function"""
    print("=" * 80)
    print("WELLS FARGO DOCUMENT RETRIEVAL")
    print("=" * 80)
    print(f"Payment ID: {PAYMENT_ID}")
    print(f"Timestamp: {TIMESTAMP}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print("=" * 80)
    
    # Create output directory
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"\n✓ Created output directory: {OUTPUT_DIR}")
    
    # Create authenticated session
    session = create_mtls_session()
    
    # Retrieve all documents
    print(f"\n{'=' * 80}")
    print(f"RETRIEVING {len(DOCUMENT_TYPES)} DOCUMENT TYPES")
    print(f"{'=' * 80}")
    
    results = []
    for doc_type in DOCUMENT_TYPES:
        result = retrieve_document(session, doc_type)
        results.append(result)
        
        # Save to file if successful
        if result["success"]:
            save_document_to_file(result, OUTPUT_DIR)
    
    # Generate summary report
    print(f"\n{'=' * 80}")
    print("GENERATING SUMMARY REPORT")
    print(f"{'=' * 80}")
    
    summary_path = generate_summary_report(results, OUTPUT_DIR)
    
    # Save detailed JSON results
    json_path = os.path.join(OUTPUT_DIR, "retrieval_results.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump({
            "payment_id": PAYMENT_ID,
            "timestamp": TIMESTAMP,
            "api_base": WF_API_BASE,
            "results": results
        }, f, indent=2, ensure_ascii=False)
    
    print(f"✓ Detailed results saved: {json_path}")
    
    # Print final summary
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    
    print(f"\n{'=' * 80}")
    print("RETRIEVAL COMPLETE")
    print(f"{'=' * 80}")
    print(f"Total Documents: {len(results)}")
    print(f"✓ Successfully Retrieved: {len(successful)}")
    print(f"✗ Failed: {len(failed)}")
    print(f"\nAll documents saved to: {OUTPUT_DIR}")
    print(f"{'=' * 80}\n")
    
    return results


if __name__ == "__main__":
    try:
        results = main()
        
        # Exit with appropriate code
        failed_count = len([r for r in results if not r["success"]])
        exit(0 if failed_count == 0 else 1)
    
    except KeyboardInterrupt:
        print("\n\n⚠ Interrupted by user")
        exit(130)
    except Exception as e:
        print(f"\n\n✗ Fatal error: {str(e)}")
        import traceback
        traceback.print_exc()
        exit(1)
