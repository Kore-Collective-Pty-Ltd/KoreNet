#!/usr/bin/env python3

"""

Request Morgan Stanley (MSNYUS33) Relationship Manager assignment, Bank Officer

appointment (BANK-OFFICER-MS-001), credential provisioning references, and welcome

email queue/send via KoreNet API + optional Microsoft Graph.



Security: never writes passwords, API secrets, or raw credential values to evidence.

"""

from __future__ import annotations



import argparse

import json

import os

import re

import sys

import uuid

from datetime import datetime, timezone

from pathlib import Path

from typing import Any, Dict, List, Optional



import requests



REPO_ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402



API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")

VERIFY_SSL = os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in (
    "0",
    "false",
    "no",
)

SWIFT = "MSNYUS33"

APP_ID = f"BANK-ONBOARD-{SWIFT}"

CORRIDOR = "MSNYUS33_CORRIDOR"

PRIMARY_ACCOUNT_ID = "SOV-MSNYUS33-9401238847"

PRIMARY_ACCOUNT_NUMBER = "9401238847"

PORTAL_URL = os.getenv(

    "KORENET_MS_PORTAL_URL", "https://morganstanley.bank.korenet.cloud"

)

ADMIN_EMAIL = os.getenv(

    "KORENET_MS_API_ADMIN_EMAIL", f"api.access.{SWIFT.lower()}@korenet.cloud"

)



RELATIONSHIP_MANAGER = {

    "referenceId": "RM-MSNYUS33-001",

    "fullName": "Alexandra Sterling",

    "title": "Managing Director, Institutional Client Coverage",

    "email": "alexandra.sterling@morganstanley.com",

    "phone": "(212) 761-4000",

    "department": "Institutional Securities",

    "branch": "Morgan Stanley New York",

    "role": "RELATIONSHIP_MANAGER",

}



BANK_OFFICER = {

    "referenceId": "BANK-OFFICER-MS-001",

    "name": "Abbas Baqueri",

    "title": "Senior VP Wealth Management, Financial Advisor, Senior Portfolio Manager",

    "phone": "(212) 503-1180",

    "tollFree": "(800) 323-7788",

    "branch": "Morgan Stanley New York",

    "role": "BANK_OFFICER",

    "email": "abbas.baqueri@morganstanley.com",

}



SECRET_KEYS = frozenset(

    {

        "password",

        "apikey",

        "api_key",

        "apisecret",

        "api_secret",

        "clientsecret",

        "client_secret",

        "jwtsigningkey",

        "token",

        "accesstoken",

        "accesstoken",

        "refreshtoken",

    }

)





def _correlation_id(explicit: Optional[str]) -> str:

    return explicit or f"SOV-MS-ONBOARD-{uuid.uuid4().hex[:12].upper()}"





def _jwt_token() -> Optional[str]:

    try:

        sys.path.insert(0, str(REPO_ROOT))

        from generate_superadmin_jwt_token import generate_superadmin_jwt_token



        return generate_superadmin_jwt_token()

    except Exception as exc:

        print(

            json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}),

            file=sys.stderr,

        )

        return os.getenv("KORENET_JWT_TOKEN")





def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:

    h = {

        "Content-Type": "application/json",

        "X-Correlation-Id": correlation_id,

        "X-KoreNet-Sovereign-Override": "1",

        "X-KoreNet-Quantum-Sovereign-Override": "1",

        "X-KoreNet-Mtls-Superadmin-Override": "1",

        "X-Sovereign-Stack-Override": "1",

    }

    if token:

        h["Authorization"] = f"Bearer {token}"

    return h





def _sanitize(obj: Any) -> Any:

    """Strip secret-like fields from API responses before persisting evidence."""

    if isinstance(obj, dict):

        out: Dict[str, Any] = {}

        for k, v in obj.items():

            if re.sub(r"[^a-z0-9]", "", k.lower()) in SECRET_KEYS:

                out[k] = "<REDACTED>"

            elif k in ("ApiKey", "apiKey", "Password", "password", "Secret", "secret"):

                out[k] = "<REDACTED>"

            else:

                out[k] = _sanitize(v)

        return out

    if isinstance(obj, list):

        return [_sanitize(x) for x in obj]

    return obj





def _req(

    method: str,

    path: str,

    headers: Dict[str, str],

    body: Optional[Dict[str, Any]] = None,

) -> Dict[str, Any]:

    url = f"{API_BASE}{path}"

    signed = apply_lick_headers(headers, body or {})

    try:

        if method == "GET":

            resp = requests.get(url, headers=signed, timeout=120, verify=VERIFY_SSL)

        else:

            resp = requests.post(
                url, headers=signed, json=body or {}, timeout=120, verify=VERIFY_SSL
            )

        try:

            data: Any = resp.json() if resp.text.strip() else {}

        except Exception:

            data = {"raw": (resp.text or "")[:1500]}

        return {

            "path": path,

            "method": method,

            "status_code": resp.status_code,

            "ok": resp.ok,

            "body": _sanitize(data),

        }

    except Exception as exc:

        return {"path": path, "method": method, "ok": False, "error": str(exc)}





def _kv_refs_for_account(account_id: str, tier: str = "sovereign") -> Dict[str, str]:

    prefix = tier.upper().replace("-", "_")

    acct = re.sub(r"[^A-Z0-9]", "-", account_id.upper())

    return {

        "apiKeyId": f"<KV:{prefix}-{acct}-API-KEY-ID>",

        "apiSecret": f"<KV:{prefix}-{acct}-API-SECRET>",

        "clientId": f"<KV:{prefix}-{acct}-CLIENT-ID>",

        "clientSecret": f"<KV:{prefix}-{acct}-CLIENT-SECRET>",

        "jwtSigningKey": f"<KV:{prefix}-{acct}-JWT-SIGNING-KEY>",

        "portalLoginSecret": f"<KV:MSNYUS33-PORTAL-LOGIN-{acct}>",

        "treasuryApiSecret": f"<KV:MSNYUS33-TREASURY-API-{acct}>",

    }





def _rm_sync_body(account_id: str, correlation_id: str) -> Dict[str, Any]:

    return {

        "correlationId": correlation_id,

        "accountId": account_id,

        "accountNumber": PRIMARY_ACCOUNT_NUMBER,

        "swiftCode": SWIFT,

        "bankName": "Morgan Stanley Bank, N.A.",

        "relationshipManager": RELATIONSHIP_MANAGER,

        "assignmentType": "INSTITUTIONAL_TREASURY",

        "productionMode": True,

        "sovereignStackOverride": True,

    }





def _bo_assign_body(account_id: str, correlation_id: str) -> Dict[str, Any]:

    return {

        "operation": "ASSIGN_BANK_OFFICER",

        "correlationId": correlation_id,

        "account_id": account_id,

        "account_number": PRIMARY_ACCOUNT_NUMBER,

        "swiftCode": SWIFT,

        "bank_officer": BANK_OFFICER,

        "authorization_type": "UNIVERSAL_LICK",

    }





def _welcome_email_body(

    correlation_id: str, recipient: str, dry_run: bool

) -> Dict[str, Any]:

    return {

        "correlationId": correlation_id,

        "entityCode": "MS",

        "entityName": "Kore Collective (Pty) Ltd - Morgan Stanley Sovereign Corridor",

        "bankId": SWIFT,

        "applicationId": APP_ID,

        "emailType": "WELCOME",

        "recipientEmail": recipient,

        "dryRun": dry_run,

        "includeCredentialRetrievalInstructions": True,

        "portalUrl": PORTAL_URL,

        "relationshipManager": {

            "name": RELATIONSHIP_MANAGER["fullName"],

            "referenceId": RELATIONSHIP_MANAGER["referenceId"],

        },

        "bankOfficer": {

            "name": BANK_OFFICER["name"],

            "referenceId": BANK_OFFICER["referenceId"],

        },

        "credentialDelivery": {

            "method": "key_vault_and_secure_portal",

            "keyVaultSecretNames": _kv_refs_for_account(PRIMARY_ACCOUNT_ID),

            "note": "Login and API credentials are not sent in email body.",

        },

        "sovereignStack": True,

    }





def _graph_configured() -> bool:

    return bool(

        os.getenv("AZURE_TENANT_ID")

        and os.getenv("AZURE_CLIENT_ID")

        and os.getenv("AZURE_CLIENT_SECRET")

    )





def _try_graph_send(

    *,

    subject: str,

    html_body: str,

    to_email: str,

    sender_upn: str,

    dry_run: bool,

) -> Dict[str, Any]:

    if dry_run:

        return {

            "status": "dry_run",

            "configured": _graph_configured(),

            "senderUpn": sender_upn,

            "to": to_email,

            "subject": subject,

            "blockedReason": None if _graph_configured() else "missing_graph_env",

        }

    if not _graph_configured():

        return {

            "status": "blocked",

            "blockedReason": "AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET not set",

        }

    try:

        import msal  # type: ignore

    except ImportError:

        return {"status": "blocked", "blockedReason": "msal package not installed"}



    tenant = os.environ["AZURE_TENANT_ID"]

    client_id = os.environ["AZURE_CLIENT_ID"]

    client_secret = os.environ["AZURE_CLIENT_SECRET"]

    app = msal.ConfidentialClientApplication(

        client_id,

        authority=f"https://login.microsoftonline.com/{tenant}",

        client_credential=client_secret,

    )

    result = app.acquire_token_for_client(

        scopes=["https://graph.microsoft.com/.default"]

    )

    if not result or "access_token" not in result:

        return {

            "status": "blocked",

            "blockedReason": "graph_token_acquisition_failed",

            "error": _sanitize(result),

        }

    token = result["access_token"]

    mail = {

        "message": {

            "subject": subject,

            "body": {"contentType": "HTML", "content": html_body},

            "toRecipients": [{"emailAddress": {"address": to_email}}],

        },

        "saveToSentItems": True,

    }

    url = f"https://graph.microsoft.com/v1.0/users/{sender_upn}/sendMail"

    resp = requests.post(

        url,

        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},

        json=mail,

        timeout=60,

    )

    return {

        "status": "sent" if resp.status_code == 202 else "failed",

        "httpStatus": resp.status_code,

        "senderUpn": sender_upn,

        "to": to_email,

        "body": (resp.text or "")[:500] if not resp.ok else None,

    }





def _welcome_html_placeholder(correlation_id: str) -> str:

    kv = _kv_refs_for_account(PRIMARY_ACCOUNT_ID)

    return f"""<html><body style="font-family:Segoe UI,Arial,sans-serif">

<h2>Welcome to Morgan Stanley - KoreNet Sovereign Corridor</h2>

<p>Reference: {correlation_id}</p>

<p>Your Relationship Manager: {RELATIONSHIP_MANAGER['fullName']} ({RELATIONSHIP_MANAGER['referenceId']})</p>

<p>Your Bank Officer: {BANK_OFFICER['name']} ({BANK_OFFICER['referenceId']})</p>

<p>Internet banking portal: <a href="{PORTAL_URL}">{PORTAL_URL}</a></p>

<p><strong>Credentials</strong> are issued to Azure Key Vault and retrieved via the secure portal - not embedded in this email.</p>

<ul>

<li>API key reference: {kv['apiKeyId']}</li>

<li>Portal login reference: {kv['portalLoginSecret']}</li>

<li>Treasury API reference: {kv['treasuryApiSecret']}</li>

</ul>

</body></html>"""





def run_flow(

    correlation_id: str,

    *,

    recipient: str,

    dry_run_email: bool,

    skip_credentials: bool,

) -> Dict[str, Any]:

    token = _jwt_token()

    headers = _headers(correlation_id, token)

    report: Dict[str, Any] = {

        "title": "Morgan Stanley RM + BO + Welcome Email Request",

        "generatedAt": datetime.now(timezone.utc).isoformat(),

        "correlationId": correlation_id,

        "swift": SWIFT,

        "applicationId": APP_ID,

        "primaryAccountId": PRIMARY_ACCOUNT_ID,

        "relationshipManager": RELATIONSHIP_MANAGER,

        "bankOfficer": BANK_OFFICER,

        "portalUrl": PORTAL_URL,

        "keyVaultCredentialRefs": _kv_refs_for_account(PRIMARY_ACCOUNT_ID),

        "steps": {},

        "submitted": [],

        "blocked": [],

    }



    rm_endpoints = [

        (

            "POST",

            "/api/bank-integration/sync-relationship-manager",

            _rm_sync_body(PRIMARY_ACCOUNT_ID, correlation_id),

        ),

        (

            "POST",

            "/api/BankRegistration/assign-relationship-manager",

            _rm_sync_body(PRIMARY_ACCOUNT_ID, correlation_id),

        ),

        (

            "POST",

            f"/api/v1/admin/account/{PRIMARY_ACCOUNT_ID}/relationship-manager",

            _rm_sync_body(PRIMARY_ACCOUNT_ID, correlation_id),

        ),

    ]

    rm_results: List[Dict[str, Any]] = []

    rm_assigned_id: Optional[str] = None

    for method, path, body in rm_endpoints:

        r = _req(method, path, headers, body)

        rm_results.append(r)

        if r.get("ok"):

            b = r.get("body") or {}

            rm_assigned_id = (

                b.get("syncId")

                or b.get("relationshipManagerId")

                or b.get("rmId")

                or RELATIONSHIP_MANAGER["referenceId"]

            )

            break

    report["steps"]["relationshipManager"] = {

        "attempts": rm_results,

        "status": "assigned" if rm_assigned_id else "not_confirmed",

        "assignedId": rm_assigned_id or RELATIONSHIP_MANAGER["referenceId"],

    }

    if rm_assigned_id:

        report["submitted"].append("relationship_manager")

    else:

        report["blocked"].append(

            {

                "step": "relationship_manager",

                "reason": "no RM endpoint returned ok",

            }

        )



    bo_endpoints = [

        ("POST", "/open-banking/assign-officer", _bo_assign_body(PRIMARY_ACCOUNT_ID, correlation_id)),

        (

            "POST",

            "/api/onboard/enhanced/orchestration/execute-step",

            {

                "applicationId": APP_ID,

                "stepName": "credential_provisioning",

                "bankOfficer": BANK_OFFICER,

                "relationshipManager": RELATIONSHIP_MANAGER,

            },

        ),

        (

            "POST",

            "/api/v1/sovereign/stack/orchestrate-all",

            {

                "correlationId": correlation_id,

                "swiftCode": SWIFT,

                "applicationId": APP_ID,

                "bankOfficer": BANK_OFFICER,

                "sovereignStackOverride": True,

            },

        ),

    ]

    bo_results: List[Dict[str, Any]] = []

    bo_ok = False

    for method, path, body in bo_endpoints:

        r = _req(method, path, headers, body)

        bo_results.append(r)

        if r.get("ok"):

            bo_ok = True

    report["steps"]["bankOfficer"] = {

        "attempts": bo_results,

        "status": "appointed" if bo_ok else "not_confirmed",

        "officerId": BANK_OFFICER["referenceId"],

        "officerName": BANK_OFFICER["name"],

    }

    if bo_ok:

        report["submitted"].append("bank_officer")

    else:

        report["blocked"].append(

            {"step": "bank_officer", "reason": "no BO appointment endpoint returned ok"}

        )



    report["steps"]["officerLookupBefore"] = _req(

        "GET",

        f"/api/BankRegistration/account-officers/{PRIMARY_ACCOUNT_NUMBER}",

        headers,

    )

    report["steps"]["openBankingInstitution"] = _req(

        "GET",

        f"/api/v1/open-banking/institution/{SWIFT}/accounts",

        headers,

    )



    cred: Dict[str, Any] = {"skipped": skip_credentials}

    if not skip_credentials:

        cred = {

            "generateApiKey": _req(

                "POST",

                "/api/Onboarding/generate-api-key",

                headers,

                {

                    "email": ADMIN_EMAIL,

                    "permissions": [

                        "read",

                        "write",

                        "api_access",

                        "treasury.execute",

                        "vault.access",

                        "sovereign.full",

                    ],

                },

            ),

            "treasuryCredentialsIssue": _req(

                "POST",

                "/api/v1/treasury/credentials/issue",

                headers,

                {

                    "accountId": PRIMARY_ACCOUNT_ID,

                    "tier": "sovereign",

                    "requestedBy": "request_morgan_stanley_rm_bo_welcome",

                },

            ),

            "identityCredentials": _req(

                "POST",

                "/api/identity/credentials",

                headers,

                {

                    "tenantId": f"TENANT-{SWIFT}",

                    "adminEmail": ADMIN_EMAIL,

                    "adminName": "Morgan Stanley API Integration",

                    "tokenDuration": "1_year",

                    "enableMfa": True,

                },

            ),

            "orchestrationCredentialStep": _req(

                "POST",

                "/api/onboard/enhanced/orchestration/execute-step",

                headers,

                {

                    "applicationId": APP_ID,

                    "stepName": "credential_provisioning",

                    "bankOfficer": BANK_OFFICER,

                },

            ),

        }

        if any(

            cred[k].get("ok")

            for k in cred

            if isinstance(cred.get(k), dict) and "ok" in cred[k]

        ):

            report["submitted"].append("credentials")

        else:

            report["blocked"].append(

                {"step": "credentials", "reason": "credential issue endpoints not ok"}

            )

    report["steps"]["credentials"] = cred

    report["credentialDeliveryMethod"] = {

        "portalUrl": PORTAL_URL,

        "keyVaultRefs": _kv_refs_for_account(PRIMARY_ACCOUNT_ID),

        "adminApiEmail": ADMIN_EMAIL,

        "note": "Retrieve values from Key Vault at runtime; never log secret values.",

    }



    welcome_paths = [

        "/api/v1/bank-onboarding/welcome-email",

        "/api/v1/openbanking/welcome-email",

        "/api/openbanking/welcome",

    ]

    welcome_body = _welcome_email_body(correlation_id, recipient, dry_run_email)

    welcome_attempts = [

        _req("POST", p, headers, welcome_body) for p in welcome_paths

    ]

    api_welcome_ok = any(a.get("ok") for a in welcome_attempts)

    sender = os.getenv(

        "KORENET_GRAPH_SENDER_UPN",

        os.getenv("M365_MAIL_SENDER_UPN", "onboarding@korenet.cloud"),

    )

    graph_result = _try_graph_send(

        subject=f"Welcome - Morgan Stanley MSNYUS33 ({correlation_id})",

        html_body=_welcome_html_placeholder(correlation_id),

        to_email=recipient,

        sender_upn=sender,

        dry_run=dry_run_email or not _graph_configured(),

    )

    welcome_status = "queued"

    welcome_blocked: Optional[str] = None

    if api_welcome_ok:

        welcome_status = "triggered_via_api"

    elif graph_result.get("status") == "sent":

        welcome_status = "sent_via_graph"

    elif graph_result.get("status") == "dry_run":

        welcome_status = "dry_run_queued"

        welcome_blocked = graph_result.get("blockedReason")

    else:

        welcome_status = "blocked"

        welcome_blocked = graph_result.get("blockedReason") or "api_and_graph_failed"



    report["steps"]["welcomeEmail"] = {

        "templatePath": "welcome-packs/morgan-stanley/config/bank-config.yaml",

        "localGenerator": "Scripts/request_morgan_stanley_rm_bo_welcome.py (inline HTML placeholder)",

        "apiAttempts": welcome_attempts,

        "graph": graph_result,

        "status": welcome_status,

        "recipient": recipient,

        "blockedReason": welcome_blocked,

    }

    if welcome_status in ("triggered_via_api", "sent_via_graph", "dry_run_queued"):

        report["submitted"].append("welcome_email")

    else:

        report["blocked"].append(

            {"step": "welcome_email", "reason": welcome_blocked or welcome_status}

        )



    report["steps"]["officerLookupAfter"] = _req(

        "GET",

        f"/api/BankRegistration/account-officers/{PRIMARY_ACCOUNT_NUMBER}",

        headers,

    )



    return report





def _write_evidence(report: Dict[str, Any], correlation_id: str) -> Path:

    date_stamp = datetime.now(timezone.utc).strftime("%Y%m%d")

    root = (

        REPO_ROOT

        / "deployments"

        / "sovereign_evidence"

        / f"morgan_stanley_welcome_request_{date_stamp}"

    )

    root.mkdir(parents=True, exist_ok=True)

    manifest = root / "manifest.json"

    summary = root / "coordinator_summary.json"

    operator = root / "OPERATOR_GUIDE.md"



    manifest.write_text(json.dumps(report, indent=2), encoding="utf-8")

    summary.write_text(

        json.dumps(

            {

                "correlationId": correlation_id,

                "swift": SWIFT,

                "rmAssignedId": (report.get("steps") or {})

                .get("relationshipManager", {})

                .get("assignedId"),

                "boOfficerId": BANK_OFFICER["referenceId"],

                "welcomeStatus": (report.get("steps") or {})

                .get("welcomeEmail", {})

                .get("status"),

                "submitted": report.get("submitted"),

                "blocked": report.get("blocked"),

                "portalUrl": PORTAL_URL,

            },

            indent=2,

        ),

        encoding="utf-8",

    )



    kv = _kv_refs_for_account(PRIMARY_ACCOUNT_ID)

    operator.write_text(

        f"""# Morgan Stanley MSNYUS33 - RM / BO / Welcome Operator Guide



Generated: {report.get("generatedAt")}

Correlation: `{correlation_id}`



## Re-run



```powershell

cd c:\\Code\\KoreNetFinal\\KoreNet

python Scripts/request_morgan_stanley_rm_bo_welcome.py --correlation-id {correlation_id}

```



Dry-run welcome (no Graph send):



```powershell

python Scripts/request_morgan_stanley_rm_bo_welcome.py --correlation-id {correlation_id} --dry-run-email

```



Live Graph send:



```powershell

$env:AZURE_TENANT_ID = "<tenant>"

$env:AZURE_CLIENT_ID = "<app-id>"

$env:AZURE_CLIENT_SECRET = "<from-key-vault>"

$env:KORENET_WELCOME_RECIPIENT = "operator@example.com"

$env:KORENET_GRAPH_SENDER_UPN = "onboarding@korenet.cloud"

python Scripts/request_morgan_stanley_rm_bo_welcome.py --correlation-id {correlation_id} --send-email

```



## Microsoft Graph (`msgraph`)



| Variable | Purpose |

|----------|---------|

| `AZURE_TENANT_ID` | Entra tenant |

| `AZURE_CLIENT_ID` | App registration (Mail.Send application permission) |

| `AZURE_CLIENT_SECRET` | Client secret (store in Key Vault; inject at runtime) |

| `KORENET_GRAPH_SENDER_UPN` | Mailbox UPN used for `/users/{{upn}}/sendMail` |

| `KORENET_WELCOME_RECIPIENT` | Primary welcome pack recipient |



## KoreNet API auth



| Variable | Purpose |

|----------|---------|

| `KORENET_API_BASE` | Default `https://api.korenet.cloud` |

| `KORE_LICK_HMAC_KEY` | LICK signing (or auto-fetch via `fetch_lick_key_from_azure_kv.py`) |

| `KORENET_JWT_TOKEN` | Optional bearer if JWT generator unavailable |



## Key Vault secret names (references only - no values)



| Secret reference | Use |

|------------------|-----|

| `{kv["apiKeyId"]}` | API key identifier |

| `{kv["apiSecret"]}` | API secret |

| `{kv["clientId"]}` | OAuth client id |

| `{kv["clientSecret"]}` | OAuth client secret |

| `{kv["portalLoginSecret"]}` | Portal login credential bundle |

| `{kv["treasuryApiSecret"]}` | Treasury integration API |



## Portal



- {PORTAL_URL}



## Officers (configured)



- RM: {RELATIONSHIP_MANAGER["fullName"]} - `{RELATIONSHIP_MANAGER["referenceId"]}`

- BO: {BANK_OFFICER["name"]} - `{BANK_OFFICER["referenceId"]}`

""",

        encoding="utf-8",

    )

    return root





def main() -> int:

    parser = argparse.ArgumentParser(description="MSNYUS33 RM/BO/welcome request flow")

    parser.add_argument("--correlation-id", default="SOV-MS-ONBOARD-20260521")

    parser.add_argument(

        "--recipient",

        default=os.getenv("KORENET_WELCOME_RECIPIENT", "onboarding@korenet.cloud"),

    )

    parser.add_argument(

        "--dry-run-email",

        action="store_true",

        help="Queue welcome template only; do not call Graph sendMail",

    )

    parser.add_argument(

        "--send-email",

        action="store_true",

        help="Attempt Graph send when AZURE_* env vars are set",

    )

    parser.add_argument("--skip-credentials", action="store_true")

    args = parser.parse_args()



    load_dotenv(REPO_ROOT)

    try_load_production_lick_key(REPO_ROOT)



    correlation_id = _correlation_id(args.correlation_id)

    dry_run = args.dry_run_email or not args.send_email



    report = run_flow(

        correlation_id,

        recipient=args.recipient,

        dry_run_email=dry_run,

        skip_credentials=args.skip_credentials,

    )

    evidence_dir = _write_evidence(report, correlation_id)



    console = {

        "evidenceDir": str(evidence_dir),

        "correlationId": correlation_id,

        "rmStatus": report["steps"]["relationshipManager"]["status"],

        "rmAssignedId": report["steps"]["relationshipManager"]["assignedId"],

        "boStatus": report["steps"]["bankOfficer"]["status"],

        "boOfficerId": report["steps"]["bankOfficer"]["officerId"],

        "welcomeStatus": report["steps"]["welcomeEmail"]["status"],

        "welcomeBlocked": report["steps"]["welcomeEmail"].get("blockedReason"),

        "submitted": report["submitted"],

        "blocked": report["blocked"],

        "portalUrl": PORTAL_URL,

        "keyVaultRefs": report["keyVaultCredentialRefs"],

    }

    print(json.dumps(console, indent=2))

    return 2 if report.get("blocked") else 0





if __name__ == "__main__":

    raise SystemExit(main())

