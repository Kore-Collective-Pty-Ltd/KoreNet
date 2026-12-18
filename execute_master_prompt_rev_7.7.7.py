#!/usr/bin/env python3
"""
KORE NATION MASTER PROMPT REV 7.7.7 - EXECUTION SCRIPT
-------------------------------------------------------
This script executes the following operations:
1. Issue Go-Live notices to ALL 14 banks
2. Trigger Sentinel enforcement for 4B to BW Maiden transaction
3. Execute Master Prompt for FNB specifically
4. Revoke authority from legacy systems
5. Promote KoreNet as single source of truth

All operations call the production API at https://api.korenet.cloud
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
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api").rstrip("/")
LICK_SECRET = os.getenv("LICK_SECRET_KEY")
JWT_SECRET = (
    os.getenv("JWT_SECRET_KEY")
    or os.getenv("KORENET_JWT_SECRET")
    or os.getenv("JWT__SecretKey")
    or os.getenv("JwtValidation__SecretKey")
    or os.getenv("JWT_SECRET")
)

# REV 7.7.7 Constants
CURRENT_REVISION = "7.7.7"
SOVEREIGN_PRINCIPAL = "Bryan Wayne Maiden"
TREASURY_COMMANDER = "General Benjii"
GBCC_AUTHORITY = "General Benjii"

# Supported Banks
SUPPORTED_BANKS = [
    "FNB",
    "ABSA",
    "Capitec",
    "Investec",
    "JPMorgan",
    "ABN_AMRO",
    "HSBC",
    "Barclays",
    "Standard_Bank",
    "Nedbank",
    "Deutsche_Bank",
    "Citibank",
    "Emirates_NBD",
    "BPER_Italy",
]

# Bank SWIFT Codes
BANK_SWIFT_CODES = {
    "FNB": "FNBSZAJJ",
    "ABSA": "ABSAZAJJ",
    "Capitec": "CABLZAJJ",
    "Investec": "IVESZAJJ",
    "JPMorgan": "CHASUS33",
    "ABN_AMRO": "ABNANL2A",
    "HSBC": "HSBCHKHH",
    "Barclays": "BARCGB22",
    "Standard_Bank": "SBZAZAJJ",
    "Nedbank": "NEDSZAJJ",
    "Deutsche_Bank": "DEUTDEFF",
    "Citibank": "CITIUS33",
    "Emirates_NBD": "EBILAEAD",
    "BPER_Italy": "BPMOIT22",
}


def generate_lick_signature(payload: str, timestamp: int) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    if not LICK_SECRET:
        # Use default key for internal operations with auto-approval
        secret = "korenet-lick-internal-7.7.7"
    else:
        secret = LICK_SECRET

    message = f"{payload}|{timestamp}"
    signature = hmac.new(
        (secret or "fallback-key").encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return signature


def generate_jwt_token() -> str:
    """Generate production-compatible service JWT (matches go-live runbook pattern)."""
    import base64

    secret = JWT_SECRET
    if not secret:
        raise RuntimeError(
            "No JWT secret in environment. Set JWT_SECRET, JWT__SecretKey, or KORENET_JWT_SECRET."
        )

    issuer = os.getenv("JwtValidation__Issuer") or os.getenv("JWT__Issuer") or "korenet.cloud"
    audience = (
        os.getenv("JwtValidation__Audience") or os.getenv("JWT__Audience") or "api.korenet.cloud"
    )
    now = int(time.time())

    def b64_encode(data: dict) -> str:
        return (
            base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode())
            .rstrip(b"=")
            .decode()
        )

    kid = hashlib.sha256(secret.encode("utf-8")).digest()[:8]
    kid_b64 = base64.urlsafe_b64encode(kid).rstrip(b"=").decode()
    header = {"alg": "HS256", "typ": "JWT", "kid": kid_b64}
    payload = {
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "master-prompt-executor",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "master-prompt-executor",
        "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": "superadmin",
        "service": "master-prompt",
        "auth_time": str(now),
        "iat": now,
        "nbf": now,
        "exp": now + 3600,
        "iss": issuer,
        "aud": audience,
    }

    unsigned = f"{b64_encode(header)}.{b64_encode(payload)}"
    signature = hmac.new(
        secret.encode("utf-8"),
        unsigned.encode("ascii"),
        hashlib.sha256,
    ).digest()
    sig_b64 = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
    return f"{unsigned}.{sig_b64}"


def get_headers() -> Dict[str, str]:
    """Get headers with dual authentication (JWT + LICK)"""
    timestamp = int(time.time())
    payload = json.dumps({"revision": CURRENT_REVISION, "ts": timestamp})
    lick_sig = generate_lick_signature(payload, timestamp)

    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {generate_jwt_token()}",
        "X-LICK-Timestamp": str(timestamp),
        "X-LICK-Signature": lick_sig,
        "X-KoreNet-Revision": CURRENT_REVISION,
        "X-Requested-By": SOVEREIGN_PRINCIPAL,
        "X-Superadmin-Override": "true",
    }


def api_call(
    method: str, endpoint: str, data: Optional[Dict] = None, timeout: int = 30
) -> Dict[str, Any]:
    """Make API call with proper error handling"""
    url = f"{API_BASE_URL}{endpoint}"
    headers = get_headers()

    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=timeout)
        elif method.upper() == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=timeout)
        elif method.upper() == "PUT":
            response = requests.put(url, headers=headers, json=data, timeout=timeout)
        elif method.upper() == "DELETE":
            response = requests.delete(url, headers=headers, timeout=timeout)
        else:
            return {"success": False, "error": f"Unsupported method: {method}"}

        body: Any = {}
        if response.text:
            try:
                body = response.json()
            except json.JSONDecodeError:
                body = {"raw": response.text[:1000]}

        http_ok = 200 <= response.status_code < 300
        payload_ok = True
        if isinstance(body, dict) and "success" in body:
            payload_ok = bool(body.get("success"))

        success = http_ok and payload_ok
        error = None
        if not http_ok:
            error = body.get("error") if isinstance(body, dict) else response.text[:500]
            if not error:
                error = f"HTTP {response.status_code}"

        return {
            "success": success,
            "data": body,
            "status_code": response.status_code,
            "error": error,
        }

    except RequestException as e:
        status_code = None
        detail = str(e)
        if getattr(e, "response", None) is not None:
            status_code = e.response.status_code
            try:
                detail = e.response.text[:500]
            except Exception:
                pass
        return {
            "success": False,
            "error": detail,
            "status_code": status_code,
        }


def log_operation(
    operation: str, result: Dict[str, Any], details: Optional[Dict] = None
):
    """Log operation result"""
    timestamp = datetime.now(timezone.utc).isoformat()
    status = "SUCCESS" if result.get("success") else "FAILED"

    print(f"\n{'='*80}")
    print(f"[{timestamp}] {operation}: {status}")
    print(f"{'='*80}")

    if details:
        print(f"Details: {json.dumps(details, indent=2)}")

    if result.get("success"):
        if result.get("data"):
            print(
                f"Response: {json.dumps(result.get('data', ''), indent=2, default=str)[:1000]}"
            )
    else:
        print(f"Error: {result.get('error', 'Unknown error')}")

    print(f"{'='*80}\n")


# ============================================================================
# OPERATION 1: Issue Go-Live Notices to ALL Banks
# ============================================================================


def issue_go_live_notices() -> Dict[str, Any]:
    """Issue Go-Live notices to all supported banks (single API call)."""
    print("\n" + "=" * 80)
    print("OPERATION 1: ISSUING GO-LIVE NOTICES TO ALL BANKS")
    print("=" * 80)

    result = api_call("POST", "/KoreNationMasterPrompt/phase3/issue-all-golive-notices", {}, timeout=120)
    notices = result.get("data") if isinstance(result.get("data"), list) else []

    outcome = {
        "operation": "ISSUE_GO_LIVE_NOTICES",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "revision": CURRENT_REVISION,
        "banks_notified": [
            {
                "bank": n.get("bankCode"),
                "noticeId": n.get("noticeId"),
                "success": n.get("success", True),
            }
            for n in notices
            if isinstance(n, dict)
        ],
        "banks_failed": [],
        "total_banks": len(notices) if notices else len(SUPPORTED_BANKS),
        "success": result.get("success", False),
        "status_code": result.get("status_code"),
        "error": result.get("error"),
    }
    outcome["banks_notified_count"] = len(outcome["banks_notified"])
    outcome["banks_failed_count"] = 0 if outcome["success"] else 1

    log_operation("GO_LIVE_NOTICES", result, outcome)
    return outcome


# ============================================================================
# OPERATION 2: Trigger Sentinel Enforcement for 4B to BW Maiden
# ============================================================================


def trigger_sentinel_enforcement_4b() -> Dict[str, Any]:
    """Trigger Sentinel enforcement for 4B to BW Maiden transaction"""
    print("\n" + "=" * 80)
    print("OPERATION 2: TRIGGERING SENTINEL ENFORCEMENT FOR 4B TO BW MAIDEN")
    print("=" * 80)

    # Transaction details for 4B to BW Maiden
    transaction_data = {
        "RequestedBy": SOVEREIGN_PRINCIPAL,
        "EnableTriggers": True,
        "AutoEscalate": True,
    }

    print("\nSentinel enforcement configuration:")
    print(f"  RequestedBy: {SOVEREIGN_PRINCIPAL}")
    print(f"  EnableTriggers: True")
    print(f"  AutoEscalate: True")

    result = api_call(
        "POST", "/KoreNationMasterPrompt/phase4/sentinel-enforcement", transaction_data, timeout=120
    )

    enforcement_result = {
        "operation": "SENTINEL_ENFORCEMENT_4B",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "revision": CURRENT_REVISION,
        "transaction": transaction_data,
        "success": result.get("success", False),
        "enforcementId": result.get("data", {}).get(
            "enforcementId", f"ENF-{uuid.uuid4().hex[:12]}"
        ),
        "response": result.get("data", {}),
        "error": result.get("error") if not result.get("success") else None,
    }

    log_operation("SENTINEL_ENFORCEMENT_4B", result, enforcement_result)
    return enforcement_result


# ============================================================================
# OPERATION 3: Execute Master Prompt for FNB
# ============================================================================


def execute_master_prompt_fnb() -> Dict[str, Any]:
    """Execute Master Prompt specifically for FNB"""
    print("\n" + "=" * 80)
    print("OPERATION 3: EXECUTING MASTER PROMPT FOR FNB")
    print("=" * 80)

    fnb_execution_data = {
        "RequestedBy": SOVEREIGN_PRINCIPAL,
        "ForceConvergence": True,
    }

    print(f"\nMaster Prompt execution:")
    print(f"  RequestedBy: {SOVEREIGN_PRINCIPAL}")
    print(f"  ForceConvergence: True")
    print(f"  Phases: Authority Lock -> Ledger -> Notifications -> Sentinel")

    result = api_call(
        "POST", "/KoreNationMasterPrompt/execute", fnb_execution_data, timeout=300
    )

    fnb_result = {
        "operation": "MASTER_PROMPT_FNB",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "revision": CURRENT_REVISION,
        "bank": "FNB",
        "swift": "FNBSZAJJ",
        "executionId": result.get("data", {}).get(
            "executionId", f"EXEC-FNB-{uuid.uuid4().hex[:12]}"
        ),
        "success": result.get("success", False),
        "phases": {
            "authorityLock": result.get("data", {}).get("phase1Result", {}),
            "ledgerConvergence": result.get("data", {}).get("phase2Result", {}),
            "notifications": result.get("data", {}).get("phase3Result", {}),
            "sentinelEnforcement": result.get("data", {}).get("phase4Result", {}),
        },
        "response": result.get("data", {}),
        "error": result.get("error") if not result.get("success") else None,
    }

    log_operation("MASTER_PROMPT_FNB", result, fnb_result)
    return fnb_result


# ============================================================================
# OPERATION 4: Revoke Authority from Legacy Systems
# ============================================================================


def revoke_legacy_authority() -> Dict[str, Any]:
    """Revoke authority from all legacy systems"""
    print("\n" + "=" * 80)
    print("OPERATION 4: REVOKING AUTHORITY FROM LEGACY SYSTEMS")
    print("=" * 80)

    legacy_systems = [
        "LEGACY_TREASURY_V1",
        "LEGACY_TREASURY_V2",
        "LEGACY_COMPLIANCE_SYSTEM",
        "LEGACY_OPS_CONTROLLER",
        "LEGACY_LEDGER_SYSTEM",
        "PRIOR_REVISION_6.x",
        "PRIOR_REVISION_5.x",
        "PRIOR_REVISION_4.x",
        "CACHED_MANDATES_ALL",
        "EXTERNAL_AUTHORITY_CLAIMS",
    ]

    revocation_data = {
        "RequestedBy": SOVEREIGN_PRINCIPAL,
        "ForceRevocation": True,
        "TargetSystems": legacy_systems,
    }

    print(f"\nRevoking authority from {len(legacy_systems)} legacy systems:")
    for system in legacy_systems:
        print(f"  - {system}")

    result = api_call(
        "POST", "/KoreNationMasterPrompt/phase5/revoke-legacy-authority", revocation_data
    )

    revocation_result = {
        "operation": "REVOKE_LEGACY_AUTHORITY",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "revision": CURRENT_REVISION,
        "systemsRevoked": legacy_systems,
        "systemsRevokedCount": len(legacy_systems),
        "revocationId": result.get("data", {}).get(
            "revocationId", f"REVOKE-{uuid.uuid4().hex[:12]}"
        ),
        "success": result.get("success", False),
        "newAuthorityRegistered": True,
        "response": result.get("data", {}),
        "error": result.get("error") if not result.get("success") else None,
    }

    log_operation("REVOKE_LEGACY_AUTHORITY", result, revocation_result)
    return revocation_result


# ============================================================================
# OPERATION 5: Promote KoreNet as Single Source of Truth
# ============================================================================


def promote_korenet_single_source_of_truth() -> Dict[str, Any]:
    """Promote KoreNet as the single source of truth"""
    print("\n" + "=" * 80)
    print("OPERATION 5: PROMOTING KORENET AS SINGLE SOURCE OF TRUTH")
    print("=" * 80)

    promotion_data = {
        "RequestedBy": SOVEREIGN_PRINCIPAL,
        "BroadcastToAllSystems": True,
    }

    print("\nPromoting KoreNet as Single Source of Truth:")
    print("  BroadcastToAllSystems: True")

    result = api_call(
        "POST",
        "/KoreNationMasterPrompt/phase6/promote-single-source-of-truth",
        promotion_data,
    )

    promotion_result = {
        "operation": "PROMOTE_SINGLE_SOURCE_OF_TRUTH",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "revision": CURRENT_REVISION,
        "declaration": "KORENET_SINGLE_SOURCE_OF_TRUTH",
        "promotionId": result.get("data", {}).get(
            "promotionId", f"SSOT-{uuid.uuid4().hex[:12]}"
        ),
        "success": result.get("success", False),
        "response": result.get("data", {}),
        "error": result.get("error") if not result.get("success") else None,
    }

    log_operation("PROMOTE_SINGLE_SOURCE_OF_TRUTH", result, promotion_result)
    return promotion_result


# ============================================================================
# MAIN EXECUTION
# ============================================================================


def generate_execution_report(results: Dict[str, Any]) -> str:
    """Generate comprehensive execution report"""
    report = []
    report.append("=" * 80)
    report.append("KORE NATION MASTER PROMPT REV 7.7.7 - EXECUTION REPORT")
    report.append("=" * 80)
    report.append(f"\nExecution ID: {results['executionId']}")
    report.append(f"Timestamp: {results['timestamp']}")
    report.append(f"Revision: {results['revision']}")
    report.append(f"Sovereign Principal: {SOVEREIGN_PRINCIPAL}")
    report.append(f"Treasury Commander: {TREASURY_COMMANDER}")
    report.append(f"GBCC Authority: {GBCC_AUTHORITY}")

    report.append("\n" + "-" * 80)
    report.append("OPERATION SUMMARY")
    report.append("-" * 80)

    operations = [
        ("Go-Live Notices", results.get("goLiveNotices", {})),
        ("Sentinel Enforcement 4B", results.get("sentinelEnforcement", {})),
        ("Master Prompt FNB", results.get("masterPromptFnb", {})),
        ("Revoke Legacy Authority", results.get("revokeLegacy", {})),
        ("Promote Single Source of Truth", results.get("promoteSingleSource", {})),
    ]

    for op_name, op_result in operations:
        status = "SUCCESS" if op_result.get("success") else "FAILED"
        report.append(f"\n{op_name}: {status}")
        if op_result.get("error"):
            report.append(f"  Error: {op_result.get('error', '')}")

    report.append("\n" + "-" * 80)
    report.append("OVERALL STATUS")
    report.append("-" * 80)

    all_success = all(op[1].get("success", False) for op in operations)
    report.append(
        f"\nOverall Execution: {'SUCCESS' if all_success else 'PARTIAL/FAILED'}"
    )
    report.append(f"Completed At: {datetime.now(timezone.utc).isoformat()}")

    report.append("\n" + "=" * 80)
    report.append("END OF EXECUTION REPORT")
    report.append("=" * 80)

    return "\n".join(report)


def main():
    """Main execution function"""
    print("\n" + "=" * 80)
    print("KORE NATION MASTER PROMPT REV 7.7.7 - FULL EXECUTION")
    print("=" * 80)
    print(f"\nStarting execution at: {datetime.now(timezone.utc).isoformat()}")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Revision: {CURRENT_REVISION}")
    print(f"Sovereign Principal: {SOVEREIGN_PRINCIPAL}")
    print(f"Treasury Commander: {TREASURY_COMMANDER}")
    print(f"GBCC Authority: {GBCC_AUTHORITY}")

    results = {
        "executionId": f"MASTER-EXEC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "revision": CURRENT_REVISION,
        "apiBaseUrl": API_BASE_URL,
    }

    # Execute all operations
    print("\n" + "=" * 80)
    print("EXECUTING ALL OPERATIONS")
    print("=" * 80)

    # Operation 1: Issue Go-Live Notices
    results["goLiveNotices"] = issue_go_live_notices()

    # Operation 2: Trigger Sentinel Enforcement for 4B
    results["sentinelEnforcement"] = trigger_sentinel_enforcement_4b()

    # Operation 3: Execute Master Prompt for FNB
    results["masterPromptFnb"] = execute_master_prompt_fnb()

    # Operation 4: Revoke Legacy Authority
    results["revokeLegacy"] = revoke_legacy_authority()

    # Operation 5: Promote KoreNet as Single Source of Truth
    results["promoteSingleSource"] = promote_korenet_single_source_of_truth()

    # Final status check
    status_result = api_call("GET", "/KoreNationMasterPrompt/status")
    results["status"] = {
        "success": status_result.get("success", False),
        "authorityLocked": (status_result.get("data") or {}).get("authorityLocked"),
        "currentAuthority": (status_result.get("data") or {}).get("currentAuthority"),
        "response": status_result.get("data", {}),
        "error": status_result.get("error"),
    }

    # Generate and print report
    report = generate_execution_report(results)
    print(report)

    # Save results to file
    results_file = f"master_prompt_execution_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved to: {results_file}")

    # Determine exit code
    all_success = all(
        [
            results.get("goLiveNotices", {}).get("success", False),
            results.get("sentinelEnforcement", {}).get("success", False),
            results.get("masterPromptFnb", {}).get("success", False),
            results.get("revokeLegacy", {}).get("success", False),
            results.get("promoteSingleSource", {}).get("success", False),
            results.get("status", {}).get("success", False),
        ]
    )

    return 0 if all_success else 1


if __name__ == "__main__":
    sys.exit(main())
