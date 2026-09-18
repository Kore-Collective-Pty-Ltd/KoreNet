import os
import sys
import json
from Scripts.release_manager import resync_kip_visibility_payload, force_post_to_core


from datetime import datetime, timezone


def main():
    # Hardcoded payment details for Ana ABSA
    tx = {
        "transaction": {
            "koreId": "K-ANA-ABSA-20250926-USD-10100000",
            "uetr": "UETR-ANA-ABSA-20250926-USD-10100000",
            "amount": "10100000",
            "currency": "USD",
            "destination": {"vaultId": "V-ABSA-ANA", "pid": "P-ANA"},
        },
        "signature": {"timestamp": "2025-09-26T00:00:00Z", "signedHash": "kip-release"},
    }
    payload = resync_kip_visibility_payload(tx)
    endpoint = os.environ.get("CORE_ENDPOINT")
    token = os.environ.get("CORE_TOKEN")
    if not endpoint or not token:
        print("Missing CORE_ENDPOINT or CORE_TOKEN env var.")
        sys.exit(1)

    # Post and build trace
    now = datetime.now(timezone.utc).isoformat() + "Z"
    uetr = payload.get("uetr")
    idempotency = payload.get("koreId") or uetr
    print("\n--- KIP RELEASE REPORT ---")
    print(f"Timestamp: {now}")
    print(f"Endpoint: {endpoint}")
    print(f"UETR: {uetr}")
    print(f"Idempotency-Key: {idempotency}")
    print("Payload:")
    print(json.dumps(payload, indent=2))
    result = force_post_to_core(payload, endpoint, token)
    print("\nPOST Response:")
    print(json.dumps(result, indent=2))
    print("--- END OF REPORT ---\n")


if __name__ == "__main__":
    main()
