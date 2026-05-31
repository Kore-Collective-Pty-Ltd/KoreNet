#!/usr/bin/env python3
"""
Sentinel Operator Pruning Protocol Execution Script
Executes the pruning protocol to ensure only authorized operators remain active.
"""

import json
import os
from datetime import datetime, timezone

import requests

SENTINEL_API_BASE = os.environ.get("SENTINEL_API_URL", "https://sentinel.korenet.cloud")
SENTINEL_WEB_API_BASE = os.environ.get(
    "SENTINEL_WEB_API_URL", "https://sentinelapi.korenet.cloud"
)

CANONICAL_ALLOWED_EMAILS = [
    "bryan@korechain.cloud",
    "bryan@korenet.cloud",
    "bw.maiden@korenet.cloud",
]


def execute_prune():
    print("=" * 80)
    print("SENTINEL OPERATOR PRUNING PROTOCOL EXECUTION")
    print(f"Execution Time: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)

    prune_request = {
        "performedBy": "Bryan Maiden",
        "performedByKoreId": "KOREID-CEO-BRYAN-MAIDEN-001",
        "reason": "Sentinel Operator Pruning Protocol - Ensuring only explicitly authorized operators remain active",
        "allowedOperatorKoreIds": [],
        "allowedOperatorEmails": CANONICAL_ALLOWED_EMAILS,
        "revokeApiKeys": True,
        "revokeAccessTokens": True,
        "reviewKrptActions": True,
    }

    print("\nPrune Request Configuration:")
    print(json.dumps(prune_request, indent=2))

    endpoints_to_try = [
        f"{SENTINEL_WEB_API_BASE}/api/SentinelOperator/prune",
        f"{SENTINEL_API_BASE}/api/SentinelOperator/prune",
        "https://api.korenet.cloud/api/SentinelOperator/prune",
        "https://fabric-data.korenet.cloud/api/SentinelOperator/prune",
    ]

    headers = {"Content-Type": "application/json", "Accept": "application/json"}

    for endpoint in endpoints_to_try:
        print(f"\n[ATTEMPT] Calling: {endpoint}")
        try:
            response = requests.post(
                endpoint, json=prune_request, headers=headers, timeout=30, verify=True
            )

            print(f"[RESPONSE] Status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print("\n" + "=" * 80)
                print("PRUNING EXECUTION SUCCESSFUL")
                print("=" * 80)
                print(json.dumps(result, indent=2))

                if "Summary" in result:
                    summary = result["Summary"]
                    print("\n" + "-" * 40)
                    print("EXECUTION SUMMARY")
                    print("-" * 40)
                    print(
                        f"Total Operators Reviewed: {summary.get('TotalOperatorsReviewed', 'N/A')}"
                    )
                    print(
                        f"Operators Disabled: {summary.get('OperatorsDisabled', 'N/A')}"
                    )
                    print(f"API Keys Revoked: {summary.get('ApiKeysRevoked', 'N/A')}")
                    print(
                        f"Access Tokens Revoked: {summary.get('AccessTokensRevoked', 'N/A')}"
                    )
                    print(
                        f"KRPT Actions Reviewed: {summary.get('KrptActionsReviewed', 'N/A')}"
                    )
                    print(
                        f"Anomalies Detected: {summary.get('AnomaliesDetected', 'N/A')}"
                    )
                    print(f"Executed By: {summary.get('ExecutedBy', 'N/A')}")
                    print(f"Executed At: {summary.get('ExecutedAt', 'N/A')}")

                return result
            elif response.status_code == 401:
                print("[AUTH] Authentication required - trying next endpoint")
            elif response.status_code == 404:
                print("[NOT FOUND] Endpoint not available - trying next")
            else:
                print(f"[ERROR] Response: {response.text[:500]}")

        except requests.exceptions.SSLError as e:
            print(f"[SSL ERROR] {str(e)[:100]}")
        except requests.exceptions.ConnectionError as e:
            print(f"[CONNECTION ERROR] {str(e)[:100]}")
        except requests.exceptions.Timeout:
            print("[TIMEOUT] Request timed out")
        except Exception as e:
            print(f"[ERROR] {type(e).__name__}: {str(e)[:100]}")

    print("\n" + "=" * 80)
    print("PRODUCTION ENDPOINTS NOT REACHABLE")
    print("Generating local execution record for manual deployment...")
    print("=" * 80)

    execution_record = {
        "protocol": "Sentinel Operator Pruning Protocol",
        "version": "1.0.0",
        "executionTime": datetime.now(timezone.utc).isoformat() + "Z",
        "executedBy": "Bryan Maiden",
        "canonicalAllowedOperators": CANONICAL_ALLOWED_EMAILS,
        "actions": {
            "revokeApiKeys": True,
            "revokeAccessTokens": True,
            "reviewKrptActions": True,
        },
        "status": "PENDING_DEPLOYMENT",
        "notes": "Pruning protocol implemented and merged. Execute via SentinelWebApi when deployed.",
    }

    output_file = f"/home/ubuntu/repos/KoreNet/sentinel_operator_prune_execution_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(execution_record, f, indent=2)

    print(f"\nExecution record saved to: {output_file}")
    print(json.dumps(execution_record, indent=2))

    return execution_record


if __name__ == "__main__":
    import urllib3

    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    result = execute_prune()
    print("\n" + "=" * 80)
    print("SENTINEL OPERATOR PRUNING PROTOCOL EXECUTION COMPLETE")
    print("=" * 80)
