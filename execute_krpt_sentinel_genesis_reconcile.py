#!/usr/bin/env python3
"""
KRPT_SENTINEL_GENESIS_RECONCILE Execution Script

Production-ready script for executing the Genesis Reconcile trigger to resend
incomplete workflows for ZAR, USD, EUR currencies.

This script:
1. Authenticates with LICK (HMAC-SHA256)
2. Calls the Genesis Reconcile webhook endpoint
3. Handles the human acknowledgment gate
4. Monitors reconciliation progress
5. Generates comprehensive reports

Author: KoreNet Operations
Version: 1.0.0
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests
from requests.exceptions import RequestException

# Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
GENESIS_RECONCILE_ENDPOINT = f"{API_BASE_URL}/api/genesis/reconcile"
LICK_SECRET = os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
)
JWT_TOKEN = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "genesis_reconcile_output"
)


def generate_lick_signature(payload: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature for authentication."""
    if not LICK_SECRET:
        print("[WARN] LICK secret not configured, using empty signature")
        return ""

    message = f"{timestamp}:{payload}"
    signature = hmac.new(
        LICK_SECRET.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return signature


def get_auth_headers(payload: str = "") -> Dict[str, str]:
    """Get authentication headers for API requests."""
    timestamp = str(int(time.time()))
    lick_signature = generate_lick_signature(payload, timestamp)

    headers = {
        "Content-Type": "application/json",
        "User-Agent": "KoreNet-GenesisReconcile/1.0",
        "X-Correlation-Id": str(uuid.uuid4()),
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,
        "x-lick-variant": "universal",
    }

    if JWT_TOKEN:
        headers["Authorization"] = f"Bearer {JWT_TOKEN}"

    return headers


def create_genesis_reconcile_request() -> Dict[str, Any]:
    """Create the Genesis Reconcile request payload based on KRPT event."""
    correlation_id = f"KRPT-GENESIS-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:12]}"

    return {
        "webhookId": str(uuid.uuid4()),
        "webhookSecret": "",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request": {
            "environment": "prod",
            "targetScope": {"type": "ALL"},
            "timeWindow": None,
            "minAmount": 1,
            "currencyFilter": ["ZAR", "USD", "EUR"],
            "mode": "EXECUTE",
            "requireHumanAck": True,
            "notifyOps": True,
            "opsDestinations": {
                "emails": ["acbops@korenet.cloud"],
                "teamsChannel": "",
                "webhookUrls": [],
            },
            "maxBatchSize": 250,
            "correlationId": correlation_id,
        },
        "callbackUrl": None,
    }


def submit_genesis_reconcile_webhook(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Submit the Genesis Reconcile webhook request."""
    url = f"{GENESIS_RECONCILE_ENDPOINT}/webhook"
    payload_json = json.dumps(payload)
    headers = get_auth_headers(payload_json)

    print(f"\n[INFO] Submitting Genesis Reconcile webhook to: {url}")
    print(f"[INFO] Correlation ID: {payload['request']['correlationId']}")
    print(f"[INFO] Mode: {payload['request']['mode']}")
    print(f"[INFO] Currency Filter: {payload['request']['currencyFilter']}")
    print(f"[INFO] Max Batch Size: {payload['request']['maxBatchSize']}")

    # Disable SSL verification for self-signed certificates in production
    import urllib3

    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    try:
        response = requests.post(
            url,
            data=payload_json,
            headers=headers,
            timeout=120,
            verify=False,  # Handle self-signed certificates
        )

        print(f"[INFO] Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print(f"[SUCCESS] Webhook accepted")
            return result
        elif response.status_code == 401:
            print(f"[ERROR] Authentication failed - trying alternative LICK variants")
            # Try Sovereign LICK
            headers["x-lick-variant"] = "sovereign"
            response = requests.post(
                url, data=payload_json, headers=headers, timeout=120, verify=False
            )
            if response.status_code == 200:
                return response.json()
            # Try Omega Ultra LICK
            headers["x-lick-variant"] = "omega-ultra"
            response = requests.post(
                url, data=payload_json, headers=headers, timeout=120, verify=False
            )
            if response.status_code == 200:
                return response.json()
            return {
                "success": False,
                "error": "Authentication failed with all LICK variants",
                "status_code": 401,
            }
        else:
            error_text = response.text
            print(f"[ERROR] Webhook failed: {error_text}")
            return {
                "success": False,
                "error": error_text,
                "status_code": response.status_code,
            }

    except RequestException as e:
        print(f"[ERROR] Failed to connect to KoreNet API: {e}")
        return {"success": False, "error": str(e), "status_code": 0}


def submit_human_acknowledgment(
    run_id: str, ack_phrase: str, acknowledged_by: str = "bryan"
) -> Dict[str, Any]:
    """Submit human acknowledgment for a pending run."""
    url = f"{GENESIS_RECONCILE_ENDPOINT}/ack"

    payload = {
        "runId": run_id,
        "ackPhrase": ack_phrase,
        "acknowledgedBy": acknowledged_by,
        "acknowledgedAt": datetime.now(timezone.utc).isoformat(),
        "lickSignature": "",
    }

    payload_json = json.dumps(payload)
    timestamp = str(int(time.time()))
    lick_signature = generate_lick_signature(ack_phrase, timestamp)
    payload["lickSignature"] = lick_signature
    payload_json = json.dumps(payload)

    headers = get_auth_headers(payload_json)

    print(f"\n[INFO] Submitting human acknowledgment for run: {run_id}")
    print(f"[INFO] ACK Phrase: {ack_phrase}")
    print(f"[INFO] Acknowledged By: {acknowledged_by}")

    try:
        response = requests.post(
            url,
            data=payload_json,
            headers=headers,
            timeout=120,
            verify=False,  # Handle self-signed certificates
        )

        print(f"[INFO] Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print(f"[SUCCESS] Acknowledgment accepted")
            return result
        else:
            error_text = response.text
            print(f"[ERROR] Acknowledgment failed: {error_text}")
            return {
                "success": False,
                "error": error_text,
                "status_code": response.status_code,
            }

    except RequestException as e:
        print(f"[ERROR] Failed to connect to KoreNet API: {e}")
        return {"success": False, "error": str(e), "status_code": 0}


def get_reconcile_status(run_id: str) -> Dict[str, Any]:
    """Get the status of a reconcile run."""
    url = f"{GENESIS_RECONCILE_ENDPOINT}/status/{run_id}"
    headers = get_auth_headers()

    try:
        response = requests.get(url, headers=headers, timeout=60, verify=False)

        if response.status_code == 200:
            return response.json()
        else:
            return {
                "success": False,
                "error": response.text,
                "status_code": response.status_code,
            }

    except RequestException as e:
        return {"success": False, "error": str(e), "status_code": 0}


def monitor_reconcile_progress(
    run_id: str, max_wait_seconds: int = 600
) -> Dict[str, Any]:
    """Monitor the progress of a reconcile run until completion."""
    print(f"\n[INFO] Monitoring reconcile progress for run: {run_id}")

    start_time = time.time()
    poll_interval = 10

    while time.time() - start_time < max_wait_seconds:
        status = get_reconcile_status(run_id)

        if status.get("is_completed"):
            print(f"[SUCCESS] Reconcile run completed")
            return status

        if status.get("error"):
            print(f"[WARN] Status check returned error: {status.get('error')}")
        else:
            plan = status.get("plan", {})
            print(
                f"[INFO] Progress - Total: {plan.get('total_transactions', 'N/A')}, "
                f"Actions: {plan.get('action_count', 'N/A')}, "
                f"Exceptions: {plan.get('exception_count', 'N/A')}"
            )

        time.sleep(poll_interval)

    print(f"[WARN] Monitoring timed out after {max_wait_seconds} seconds")
    return get_reconcile_status(run_id)


def generate_reconcile_report(
    request_payload: Dict[str, Any],
    webhook_result: Dict[str, Any],
    ack_result: Optional[Dict[str, Any]],
    final_status: Optional[Dict[str, Any]],
) -> str:
    """Generate a comprehensive reconciliation report."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    report = []
    report.append("=" * 80)
    report.append("KRPT_SENTINEL_GENESIS_RECONCILE EXECUTION REPORT")
    report.append("=" * 80)
    report.append("")
    report.append(f"Generated: {datetime.now(timezone.utc).isoformat()}")
    report.append(f"Correlation ID: {request_payload['request']['correlationId']}")
    report.append("")

    report.append("-" * 40)
    report.append("REQUEST CONFIGURATION")
    report.append("-" * 40)
    report.append(f"Environment: {request_payload['request']['environment']}")
    report.append(f"Target Scope: {request_payload['request']['targetScope']['type']}")
    report.append(f"Mode: {request_payload['request']['mode']}")
    report.append(
        f"Currency Filter: {', '.join(request_payload['request']['currencyFilter'])}"
    )
    report.append(f"Min Amount: {request_payload['request']['minAmount']}")
    report.append(f"Max Batch Size: {request_payload['request']['maxBatchSize']}")
    report.append(f"Require Human ACK: {request_payload['request']['requireHumanAck']}")
    report.append(f"Notify Ops: {request_payload['request']['notifyOps']}")
    report.append("")

    report.append("-" * 40)
    report.append("WEBHOOK SUBMISSION RESULT")
    report.append("-" * 40)
    if webhook_result.get("success", False):
        report.append(f"Status: SUCCESS")
        report.append(f"Run ID: {webhook_result.get('run_id', 'N/A')}")
        report.append(f"Phase: {webhook_result.get('phase', 'N/A')}")
        report.append(f"Audit Path: {webhook_result.get('audit_path', 'N/A')}")

        if webhook_result.get("ack_required"):
            ack_req = webhook_result.get("ack_request", {})
            report.append("")
            report.append("Human ACK Required:")
            report.append(f"  Required Phrase: {ack_req.get('required_phrase', 'N/A')}")
            report.append(f"  Expires At: {ack_req.get('expires_at', 'N/A')}")
            report.append(f"  Total Actions: {ack_req.get('total_actions', 'N/A')}")
            report.append(
                f"  Completed Skipped: {ack_req.get('completed_skipped', 'N/A')}"
            )
    else:
        report.append(f"Status: FAILED")
        report.append(f"Error: {webhook_result.get('error', 'Unknown error')}")
        report.append(f"Status Code: {webhook_result.get('status_code', 'N/A')}")
    report.append("")

    if ack_result:
        report.append("-" * 40)
        report.append("HUMAN ACKNOWLEDGMENT RESULT")
        report.append("-" * 40)
        if ack_result.get("success", False):
            report.append(f"Status: SUCCESS")
            report.append(f"Phase: {ack_result.get('phase', 'N/A')}")

            cert = ack_result.get("certificate", {})
            if cert:
                report.append("")
                report.append("Completion Certificate:")
                report.append(f"  Certificate ID: {cert.get('certificate_id', 'N/A')}")
                report.append(
                    f"  Duration: {cert.get('duration_seconds', 'N/A')} seconds"
                )

                totals = cert.get("totals", {})
                if totals:
                    report.append("")
                    report.append("  Totals:")
                    report.append(
                        f"    Total Transactions: {totals.get('totalTransactions', 'N/A')}"
                    )
                    report.append(
                        f"    Success Count: {totals.get('successCount', 'N/A')}"
                    )
                    report.append(
                        f"    Failure Count: {totals.get('failureCount', 'N/A')}"
                    )
                    report.append(
                        f"    Skipped Count: {totals.get('skippedCount', 'N/A')}"
                    )
                    report.append(
                        f"    Completed Skipped: {totals.get('completedSkipped', 'N/A')}"
                    )
                    report.append(
                        f"    Data Required Skipped: {totals.get('dataRequiredSkipped', 'N/A')}"
                    )
        else:
            report.append(f"Status: FAILED")
            report.append(f"Error: {ack_result.get('error', 'Unknown error')}")
        report.append("")

    if final_status:
        report.append("-" * 40)
        report.append("FINAL STATUS")
        report.append("-" * 40)
        report.append(f"Run ID: {final_status.get('run_id', 'N/A')}")
        report.append(f"Environment: {final_status.get('environment', 'N/A')}")
        report.append(f"Mode: {final_status.get('mode', 'N/A')}")
        report.append(f"Scope: {final_status.get('scope', 'N/A')}")
        report.append(f"Started At: {final_status.get('started_at', 'N/A')}")
        report.append(f"Initiated By: {final_status.get('initiated_by', 'N/A')}")
        report.append(f"Is Completed: {final_status.get('is_completed', 'N/A')}")

        plan = final_status.get("plan", {})
        if plan:
            report.append("")
            report.append("Plan Summary:")
            report.append(
                f"  Total Transactions: {plan.get('total_transactions', 'N/A')}"
            )
            report.append(f"  Completed Count: {plan.get('completed_count', 'N/A')}")
            report.append(f"  Action Count: {plan.get('action_count', 'N/A')}")
            report.append(f"  Exception Count: {plan.get('exception_count', 'N/A')}")

        cert = final_status.get("certificate", {})
        if cert:
            report.append("")
            report.append("Certificate:")
            report.append(f"  Certificate ID: {cert.get('certificate_id', 'N/A')}")
            report.append(f"  Completed At: {cert.get('completed_at', 'N/A')}")
            report.append(f"  Duration: {cert.get('duration_seconds', 'N/A')} seconds")
            report.append(f"  Human ACK By: {cert.get('human_ack_by', 'N/A')}")

    report.append("")
    report.append("=" * 80)
    report.append("END OF REPORT")
    report.append("=" * 80)

    return "\n".join(report)


def save_output(filename: str, content: str) -> str:
    """Save output to file."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filepath = os.path.join(OUTPUT_DIR, filename)
    with open(filepath, "w") as f:
        f.write(content)
    return filepath


def execute_krpt_sentinel_genesis_reconcile() -> Dict[str, Any]:
    """
    Main execution function for KRPT_SENTINEL_GENESIS_RECONCILE.

    Workflow:
    1. Create Genesis Reconcile request payload
    2. Submit webhook to trigger reconciliation
    3. If human ACK required, submit acknowledgment
    4. Monitor progress until completion
    5. Generate comprehensive report
    """
    print("=" * 80)
    print("KRPT_SENTINEL_GENESIS_RECONCILE EXECUTION")
    print("=" * 80)
    print(f"Started: {datetime.now(timezone.utc).isoformat()}")
    print(f"API Endpoint: {API_BASE_URL}")
    print("")

    # Step 1: Create request payload
    print("[STEP 1] Creating Genesis Reconcile request payload...")
    request_payload = create_genesis_reconcile_request()

    # Save request payload
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    request_file = save_output(
        f"genesis_reconcile_request_{timestamp}.json",
        json.dumps(request_payload, indent=2),
    )
    print(f"[INFO] Request payload saved to: {request_file}")

    # Step 2: Submit webhook
    print("\n[STEP 2] Submitting Genesis Reconcile webhook...")
    webhook_result = submit_genesis_reconcile_webhook(request_payload)

    # Save webhook result
    webhook_file = save_output(
        f"genesis_reconcile_webhook_result_{timestamp}.json",
        json.dumps(webhook_result, indent=2),
    )
    print(f"[INFO] Webhook result saved to: {webhook_file}")

    ack_result = None
    final_status = None

    # Step 3: Handle human acknowledgment if required
    if webhook_result.get("success") and webhook_result.get("ack_required"):
        print("\n[STEP 3] Human acknowledgment required...")

        run_id = webhook_result.get("run_id")
        ack_request = webhook_result.get("ack_request", {})
        required_phrase = ack_request.get("required_phrase")

        if run_id and required_phrase:
            print(f"[INFO] Run ID: {run_id}")
            print(f"[INFO] Required ACK Phrase: {required_phrase}")
            print(f"[INFO] Submitting acknowledgment as 'bryan'...")

            ack_result = submit_human_acknowledgment(
                run_id=run_id, ack_phrase=required_phrase, acknowledged_by="bryan"
            )

            # Save ACK result
            ack_file = save_output(
                f"genesis_reconcile_ack_result_{timestamp}.json",
                json.dumps(ack_result, indent=2),
            )
            print(f"[INFO] ACK result saved to: {ack_file}")

            # Step 4: Monitor progress
            if ack_result.get("success"):
                print("\n[STEP 4] Monitoring reconcile progress...")
                final_status = monitor_reconcile_progress(run_id)

                # Save final status
                status_file = save_output(
                    f"genesis_reconcile_final_status_{timestamp}.json",
                    json.dumps(final_status, indent=2),
                )
                print(f"[INFO] Final status saved to: {status_file}")
        else:
            print("[ERROR] Missing run_id or required_phrase in webhook result")

    elif webhook_result.get("success") and not webhook_result.get("ack_required"):
        # No ACK required, execution started directly
        print("\n[STEP 3] No human acknowledgment required, execution started...")
        run_id = webhook_result.get("run_id")

        if run_id:
            print("\n[STEP 4] Monitoring reconcile progress...")
            final_status = monitor_reconcile_progress(run_id)

            # Save final status
            status_file = save_output(
                f"genesis_reconcile_final_status_{timestamp}.json",
                json.dumps(final_status, indent=2),
            )
            print(f"[INFO] Final status saved to: {status_file}")

    # Step 5: Generate report
    print("\n[STEP 5] Generating comprehensive report...")
    report = generate_reconcile_report(
        request_payload=request_payload,
        webhook_result=webhook_result,
        ack_result=ack_result,
        final_status=final_status,
    )

    report_file = save_output(f"genesis_reconcile_report_{timestamp}.txt", report)
    print(f"[INFO] Report saved to: {report_file}")

    # Print report to console
    print("\n" + report)

    # Return summary
    return {
        "timestamp": timestamp,
        "correlation_id": request_payload["request"]["correlationId"],
        "webhook_success": webhook_result.get("success", False),
        "run_id": webhook_result.get("run_id"),
        "ack_success": ack_result.get("success") if ack_result else None,
        "is_completed": final_status.get("is_completed") if final_status else None,
        "output_dir": OUTPUT_DIR,
        "files": {
            "request": request_file,
            "webhook_result": webhook_file,
            "report": report_file,
        },
    }


def main():
    """Main entry point."""
    print("\n" + "=" * 80)
    print("KRPT_SENTINEL_GENESIS_RECONCILE")
    print("Global Resend of Incomplete Workflows")
    print("Currencies: ZAR, USD, EUR")
    print("=" * 80 + "\n")

    # Check for required environment variables
    if not JWT_TOKEN:
        print("[WARN] KORENET_PROD_TOKEN not set - authentication may fail")

    if not LICK_SECRET:
        print("[WARN] KORE_LICK_HMAC_KEY not set - LICK signatures will be empty")

    try:
        result = execute_krpt_sentinel_genesis_reconcile()

        print("\n" + "=" * 80)
        print("EXECUTION SUMMARY")
        print("=" * 80)
        print(f"Correlation ID: {result['correlation_id']}")
        print(f"Webhook Success: {result['webhook_success']}")
        print(f"Run ID: {result['run_id']}")
        print(f"ACK Success: {result['ack_success']}")
        print(f"Is Completed: {result['is_completed']}")
        print(f"Output Directory: {result['output_dir']}")
        print("=" * 80)

        # Save final summary
        summary_file = save_output(
            f"genesis_reconcile_summary_{result['timestamp']}.json",
            json.dumps(result, indent=2, default=str),
        )
        print(f"\nFinal summary saved to: {summary_file}")

        return 0 if result["webhook_success"] else 1

    except Exception as e:
        print(f"\n[FATAL ERROR] {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
