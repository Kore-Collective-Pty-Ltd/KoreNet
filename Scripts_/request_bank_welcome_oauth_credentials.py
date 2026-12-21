#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Request welcome email + OAuth/API credential provisioning for Morgan Stanley and Barclays.

Triggers KoreNet treasury credential issue endpoints and optional Microsoft Graph
welcome emails to bank integration contacts. Never logs secret values.

Usage:
    python Scripts/request_bank_welcome_oauth_credentials.py --bank all
    python Scripts/request_bank_welcome_oauth_credentials.py --bank morgan_stanley --send-email
    python Scripts/request_bank_welcome_oauth_credentials.py --bank barclays --correlation-id SOV-BARC-CRED-20260618
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
VERIFY_SSL = os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in ("0", "false", "no")

SECRET_KEYS = frozenset(
    {
        "password", "apikey", "api_key", "apisecret", "api_secret",
        "clientsecret", "client_secret", "jwtsigningkey", "token",
        "accesstoken", "refreshtoken",
    }
)


@dataclass(frozen=True)
class BankProfile:
    key: str
    display: str
    swift: str
    application_id: str
    account_id: str
    account_number: str
    corridor: str
    portal_url: str
    admin_email: str
    bank_recipients: List[str]
    relationship_manager: Dict[str, str]
    bank_officer: Dict[str, str]
    kv_prefix: str
    oauth_env_vars: List[str]


BANKS: Dict[str, BankProfile] = {
    "morgan_stanley": BankProfile(
        key="morgan_stanley",
        display="Morgan Stanley Bank, N.A.",
        swift="MSNYUS33",
        application_id="BANK-ONBOARD-MSNYUS33",
        account_id="SOV-MSNYUS33-9401238847",
        account_number="9401238847",
        corridor="MSNYUS33_CORRIDOR",
        portal_url="https://morganstanley.bank.korenet.cloud",
        admin_email="api.access.msnyus33@korenet.cloud",
        bank_recipients=[
            "wealth.management@morganstanley.com",
            "abbas.baqueri@morganstanley.com",
            "alexandra.sterling@morganstanley.com",
        ],
        relationship_manager={
            "referenceId": "RM-MSNYUS33-001",
            "fullName": "Alexandra Sterling",
            "email": "alexandra.sterling@morganstanley.com",
            "role": "RELATIONSHIP_MANAGER",
        },
        bank_officer={
            "referenceId": "BANK-OFFICER-MS-001",
            "name": "Abbas Baqueri",
            "email": "abbas.baqueri@morganstanley.com",
            "role": "BANK_OFFICER",
        },
        kv_prefix="SOVEREIGN-SOV-MSNYUS33-9401238847",
        oauth_env_vars=[
            "MORGAN_STANLEY_CLIENT_ID",
            "MORGAN_STANLEY_CLIENT_SECRET",
            "MORGAN_STANLEY_API_KEY",
        ],
    ),
    "barclays": BankProfile(
        key="barclays",
        display="Barclays Bank PLC",
        swift="BARCGB22",
        application_id="BANK-ONBOARD-BARCGB22",
        account_id="SOV-BARCGB22-90212744887707",
        account_number="90212744887707",
        corridor="BARCGB22_CORRIDOR",
        portal_url="https://barclays.bank.korenet.cloud",
        admin_email="api.access.barcgb22@korenet.cloud",
        bank_recipients=[
            "integration@barclays.com",
            "operations@barclays.com",
            "onboarding@korenet.cloud",
        ],
        relationship_manager={
            "referenceId": "RM-BARCGB22-001",
            "fullName": "Amanda Clarke",
            "email": "integration@barclays.com",
            "role": "RELATIONSHIP_MANAGER",
        },
        bank_officer={
            "referenceId": "BANK-OFFICER-BARC-001",
            "name": "Amanda Clarke",
            "email": "operations@barclays.com",
            "role": "BANK_OFFICER",
        },
        kv_prefix="SOVEREIGN-SOV-BARCGB22-90212744887707",
        oauth_env_vars=[
            "BARCLAYS_CLIENT_ID",
            "BARCLAYS_CLIENT_SECRET",
            "BARCLAYS_API_KEY",
        ],
    ),
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _correlation_id(bank: BankProfile, explicit: Optional[str]) -> str:
    if explicit:
        return explicit
    tag = bank.swift.replace(" ", "")
    return f"SOV-{tag}-WELCOME-OAUTH-{uuid.uuid4().hex[:10].upper()}"


def _jwt_token() -> Optional[str]:
    try:
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token
        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}), file=sys.stderr)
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


def _req(method: str, path: str, headers: Dict[str, str], body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    signed = apply_lick_headers(headers, body or {})
    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=120, verify=VERIFY_SSL)
        else:
            resp = requests.post(url, headers=signed, json=body or {}, timeout=120, verify=VERIFY_SSL)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": (resp.text or "")[:1500]}
        return {"path": path, "method": method, "status_code": resp.status_code, "ok": resp.ok, "body": _sanitize(data)}
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _kv_refs(bank: BankProfile) -> Dict[str, str]:
    p = bank.kv_prefix
    acct = bank.account_id
    return {
        "oauthClientId": f"<KV:{p}-CLIENT-ID>",
        "oauthClientSecret": f"<KV:{p}-CLIENT-SECRET>",
        "apiKeyId": f"<KV:{p}-API-KEY-ID>",
        "apiSecret": f"<KV:{p}-API-SECRET>",
        "portalLoginSecret": f"<KV:{bank.swift}-PORTAL-LOGIN-{acct}>",
        "treasuryApiSecret": f"<KV:{bank.swift}-TREASURY-API-{acct}>",
        "barclaysVipKey": "<KV:api-key-barclays-korenet-vip>",
    }


def _welcome_body(bank: BankProfile, correlation_id: str, recipient: str, dry_run: bool) -> Dict[str, Any]:
    return {
        "correlationId": correlation_id,
        "entityCode": bank.swift[:4],
        "entityName": f"Kore Collective (Pty) Ltd - {bank.display}",
        "bankId": bank.swift,
        "applicationId": bank.application_id,
        "emailType": "WELCOME_OAUTH_CREDENTIALS",
        "recipientEmail": recipient,
        "dryRun": dry_run,
        "includeCredentialRetrievalInstructions": True,
        "includeOAuthProvisioning": True,
        "requestedCredentials": ["oauth_client_id", "oauth_client_secret", "api_key", "mtls_csr_instructions"],
        "portalUrl": bank.portal_url,
        "relationshipManager": bank.relationship_manager,
        "bankOfficer": bank.bank_officer,
        "credentialDelivery": {
            "method": "key_vault_and_secure_portal",
            "keyVaultSecretNames": _kv_refs(bank),
            "note": "OAuth client credentials issued by the bank; KoreNet stores references only.",
        },
        "sovereignStack": True,
    }


def _graph_configured() -> bool:
    return bool(os.getenv("AZURE_TENANT_ID") and os.getenv("AZURE_CLIENT_ID") and os.getenv("AZURE_CLIENT_SECRET"))


def _graph_send(*, subject: str, html_body: str, to_email: str, sender_upn: str, dry_run: bool) -> Dict[str, Any]:
    if dry_run:
        return {"status": "dry_run", "configured": _graph_configured(), "to": to_email, "subject": subject}
    if not _graph_configured():
        return {"status": "blocked", "blockedReason": "missing_graph_env"}
    try:
        import msal  # type: ignore
    except ImportError:
        return {"status": "blocked", "blockedReason": "msal package not installed"}
    tenant = os.environ["AZURE_TENANT_ID"]
    client_id = os.environ["AZURE_CLIENT_ID"]
    client_secret = os.environ["AZURE_CLIENT_SECRET"]
    app = msal.ConfidentialClientApplication(client_id, authority=f"https://login.microsoftonline.com/{tenant}", client_credential=client_secret)
    result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    if not result or "access_token" not in result:
        return {"status": "blocked", "blockedReason": "graph_token_acquisition_failed", "error": _sanitize(result)}
    mail = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": html_body},
            "toRecipients": [{"emailAddress": {"address": to_email}}],
        },
        "saveToSentItems": True,
    }
    url = f"https://graph.microsoft.com/v1.0/users/{sender_upn}/sendMail"
    resp = requests.post(url, headers={"Authorization": f"Bearer {result['access_token']}", "Content-Type": "application/json"}, json=mail, timeout=60)
    return {"status": "sent" if resp.status_code == 202 else "failed", "httpStatus": resp.status_code, "to": to_email}


def _welcome_html(bank: BankProfile, correlation_id: str) -> str:
    kv = _kv_refs(bank)
    return f"""<html><body style="font-family:Segoe UI,Arial,sans-serif">
<h2>Welcome + OAuth Credential Request - {bank.display}</h2>
<p><strong>Correlation:</strong> {correlation_id}</p>
<p><strong>Account:</strong> {bank.account_number} ({bank.account_id})</p>
<p><strong>SWIFT:</strong> {bank.swift}</p>
<p>Please issue <strong>new welcome pack credentials</strong> and <strong>OAuth2 client credentials</strong>
for treasury API integration (payment initiation, status, reporting).</p>
<h3>Requested OAuth / API material</h3>
<ul>
<li>OAuth2 client_id ? store as {kv['oauthClientId']}</li>
<li>OAuth2 client_secret ? {kv['oauthClientSecret']}</li>
<li>API gateway key ? {kv['apiKeyId']}</li>
<li>Portal login bundle ? {kv['portalLoginSecret']}</li>
<li>Treasury API bundle ? {kv['treasuryApiSecret']}</li>
</ul>
<p>Portal: <a href="{bank.portal_url}">{bank.portal_url}</a></p>
<p>RM: {bank.relationship_manager['fullName']} | Officer: {bank.bank_officer['name']}</p>
<p><em>Do not send secret values in email body - use your secure bank channel.</em></p>
</body></html>"""


def run_bank_flow(
    bank: BankProfile,
    correlation_id: str,
    *,
    recipient: str,
    dry_run_email: bool,
    send_to_bank_contacts: bool,
) -> Dict[str, Any]:
    token = _jwt_token()
    headers = _headers(correlation_id, token)
    report: Dict[str, Any] = {
        "bank": bank.key,
        "display": bank.display,
        "generatedAt": _utcnow(),
        "correlationId": correlation_id,
        "swift": bank.swift,
        "applicationId": bank.application_id,
        "accountId": bank.account_id,
        "portalUrl": bank.portal_url,
        "keyVaultCredentialRefs": _kv_refs(bank),
        "oauthEnvVars": bank.oauth_env_vars,
        "steps": {},
        "submitted": [],
        "blocked": [],
    }

    rm_body = {
        "correlationId": correlation_id,
        "accountId": bank.account_id,
        "accountNumber": bank.account_number,
        "swiftCode": bank.swift,
        "bankName": bank.display,
        "relationshipManager": bank.relationship_manager,
        "assignmentType": "INSTITUTIONAL_TREASURY",
        "productionMode": True,
        "sovereignStackOverride": True,
    }
    rm_attempts = [
        _req("POST", "/api/bank-integration/sync-relationship-manager", headers, rm_body),
        _req("POST", "/api/BankRegistration/assign-relationship-manager", headers, rm_body),
        _req("POST", f"/api/v1/admin/account/{bank.account_id}/relationship-manager", headers, rm_body),
    ]
    rm_ok = any(a.get("ok") for a in rm_attempts)
    report["steps"]["relationshipManager"] = {"attempts": rm_attempts, "status": "assigned" if rm_ok else "not_confirmed"}
    if rm_ok:
        report["submitted"].append("relationship_manager")
    else:
        report["blocked"].append({"step": "relationship_manager", "reason": "no endpoint returned ok"})

    bo_body = {
        "operation": "ASSIGN_BANK_OFFICER",
        "correlationId": correlation_id,
        "account_id": bank.account_id,
        "account_number": bank.account_number,
        "swiftCode": bank.swift,
        "bank_officer": bank.bank_officer,
        "authorization_type": "UNIVERSAL_LICK",
    }
    bo_attempts = [
        _req("POST", "/open-banking/assign-officer", headers, bo_body),
        _req("POST", "/api/onboard/enhanced/orchestration/execute-step", headers, {
            "applicationId": bank.application_id,
            "stepName": "credential_provisioning",
            "bankOfficer": bank.bank_officer,
            "relationshipManager": bank.relationship_manager,
        }),
        _req("POST", "/api/v1/sovereign/stack/orchestrate-all", headers, {
            "correlationId": correlation_id,
            "swiftCode": bank.swift,
            "applicationId": bank.application_id,
            "bankOfficer": bank.bank_officer,
            "sovereignStackOverride": True,
        }),
    ]
    bo_ok = any(a.get("ok") for a in bo_attempts)
    report["steps"]["bankOfficer"] = {"attempts": bo_attempts, "status": "appointed" if bo_ok else "not_confirmed"}
    if bo_ok:
        report["submitted"].append("bank_officer")

    cred_attempts = {
        "generateApiKey": _req("POST", "/api/Onboarding/generate-api-key", headers, {
            "email": bank.admin_email,
            "permissions": ["read", "write", "api_access", "treasury.execute", "vault.access", "sovereign.full"],
        }),
        "treasuryCredentialsIssue": _req("POST", "/api/v1/treasury/credentials/issue", headers, {
            "accountId": bank.account_id,
            "tier": "sovereign",
            "requestedBy": "request_bank_welcome_oauth_credentials",
            "includeOAuth": True,
            "scopes": ["payments.initiate", "payments.status", "accounts.read", "treasury.reporting"],
        }),
        "treasuryCredentialsIssueAllTiers": _req("POST", "/api/v1/treasury/credentials/issue-all-tiers", headers, {
            "accountId": bank.account_id,
            "swiftCode": bank.swift,
            "includeOAuth": True,
        }),
        "identityCredentials": _req("POST", "/api/identity/credentials", headers, {
            "tenantId": f"TENANT-{bank.swift}",
            "adminEmail": bank.admin_email,
            "adminName": f"{bank.display} API Integration",
            "tokenDuration": "1_year",
            "enableMfa": True,
        }),
        "orchestrationCredentialStep": _req("POST", "/api/onboard/enhanced/orchestration/execute-step", headers, {
            "applicationId": bank.application_id,
            "stepName": "credential_provisioning",
            "bankOfficer": bank.bank_officer,
            "requestOAuth": True,
        }),
    }
    cred_ok = any(isinstance(v, dict) and v.get("ok") for v in cred_attempts.values())
    report["steps"]["oauthCredentials"] = cred_attempts
    if cred_ok:
        report["submitted"].append("oauth_credentials")
    else:
        report["blocked"].append({"step": "oauth_credentials", "reason": "credential issue endpoints not ok"})

    welcome_paths = [
        "/api/v1/bank-onboarding/welcome-email",
        "/api/v1/openbanking/welcome-email",
        "/api/openbanking/welcome",
        f"/api/v1/openbanking/{bank.key.replace('_', '-')}/welcome",
        f"/api/v1/openbanking/{bank.swift.lower()}/welcome",
        f"/api/v1/coreledger/{bank.key.replace('_', '-')}/welcome-email",
        f"/api/v1/barclays/welcome-email",
    ]
    welcome_attempts = [_req("POST", p, headers, _welcome_body(bank, correlation_id, recipient, dry_run_email)) for p in welcome_paths]
    api_welcome_ok = any(a.get("ok") for a in welcome_attempts)

    sender = os.getenv("KORENET_GRAPH_SENDER_UPN", os.getenv("M365_MAIL_SENDER_UPN", "bryan@korenet.cloud"))
    graph_results: List[Dict[str, Any]] = []
    recipients = [recipient]
    if send_to_bank_contacts:
        recipients.extend(bank.bank_recipients)
    seen = set()
    html = _welcome_html(bank, correlation_id)
    subject = f"Welcome + OAuth Credentials Request - {bank.swift} ({correlation_id})"
    for to in recipients:
        if to.lower() in seen:
            continue
        seen.add(to.lower())
        graph_results.append(_graph_send(subject=subject, html_body=html, to_email=to, sender_upn=sender, dry_run=dry_run_email))

    graph_sent = any(g.get("status") == "sent" for g in graph_results)
    welcome_status = "triggered_via_api" if api_welcome_ok else ("sent_via_graph" if graph_sent else "dry_run_queued" if dry_run_email else "blocked")
    report["steps"]["welcomeEmail"] = {
        "apiAttempts": welcome_attempts,
        "graphAttempts": graph_results,
        "status": welcome_status,
        "primaryRecipient": recipient,
        "bankRecipients": bank.bank_recipients if send_to_bank_contacts else [],
    }
    if welcome_status in ("triggered_via_api", "sent_via_graph", "dry_run_queued"):
        report["submitted"].append("welcome_email")
    else:
        report["blocked"].append({"step": "welcome_email", "reason": welcome_status})

    report["steps"]["openBankingAccounts"] = _req("GET", f"/api/v1/open-banking/institution/{bank.swift}/accounts", headers)
    return report


def _write_evidence(report: Dict[str, Any]) -> Path:
    date_stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    bank_key = report.get("bank", "unknown")
    root = REPO_ROOT / "deployments" / "sovereign_evidence" / f"welcome_oauth_request_{bank_key}_{date_stamp}"
    root.mkdir(parents=True, exist_ok=True)
    (root / "manifest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (root / "coordinator_summary.json").write_text(
        json.dumps({
            "correlationId": report.get("correlationId"),
            "bank": report.get("bank"),
            "swift": report.get("swift"),
            "welcomeStatus": (report.get("steps") or {}).get("welcomeEmail", {}).get("status"),
            "oauthStepOk": "oauth_credentials" in (report.get("submitted") or []),
            "submitted": report.get("submitted"),
            "blocked": report.get("blocked"),
            "keyVaultRefs": report.get("keyVaultCredentialRefs"),
        }, indent=2),
        encoding="utf-8",
    )
    return root


def main() -> int:
    parser = argparse.ArgumentParser(description="Request welcome + OAuth credentials for MS and Barclays")
    parser.add_argument("--bank", choices=["morgan_stanley", "barclays", "all"], default="all")
    parser.add_argument("--correlation-id", default="")
    parser.add_argument("--recipient", default=os.getenv("KORENET_WELCOME_RECIPIENT", "onboarding@korenet.cloud"))
    parser.add_argument("--dry-run-email", action="store_true")
    parser.add_argument("--send-email", action="store_true", help="Send via Graph when AZURE_* env set")
    parser.add_argument("--send-to-bank-contacts", action="store_true", help="Also email bank RM/ops addresses")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    keys = list(BANKS.keys()) if args.bank == "all" else [args.bank]
    dry_run = args.dry_run_email or not args.send_email
    results: List[Dict[str, Any]] = []
    exit_code = 0

    for key in keys:
        bank = BANKS[key]
        cid = args.correlation_id if len(keys) == 1 and args.correlation_id else _correlation_id(bank, None)
        report = run_bank_flow(
            bank, cid,
            recipient=args.recipient,
            dry_run_email=dry_run,
            send_to_bank_contacts=args.send_to_bank_contacts or args.send_email,
        )
        evidence = _write_evidence(report)
        console = {
            "bank": bank.key,
            "evidenceDir": str(evidence),
            "correlationId": cid,
            "welcomeStatus": report["steps"]["welcomeEmail"]["status"],
            "oauthCredentialsSubmitted": "oauth_credentials" in report["submitted"],
            "submitted": report["submitted"],
            "blocked": report["blocked"],
            "keyVaultRefs": report["keyVaultCredentialRefs"],
        }
        print(json.dumps(console, indent=2))
        results.append(console)
        if report.get("blocked"):
            exit_code = 2

    summary_path = REPO_ROOT / "deployments" / "sovereign_evidence" / f"welcome_oauth_request_both_{datetime.now(timezone.utc).strftime('%Y%m%d')}.json"
    summary_path.write_text(json.dumps({"generatedAt": _utcnow(), "banks": results}, indent=2), encoding="utf-8")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
