#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Email FNB 29.9M Inspector Gadget forensic PDF to ops recipient via Microsoft Graph."""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import requests
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(REPO_ROOT / ".env")

GRAPH_TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
GRAPH_SEND_URL = "https://graph.microsoft.com/v1.0/users/{mailbox}/sendMail"
DEFAULT_MAILBOX = "acbops@korenet.cloud"
PAYMENT_ID = "LBT-20260601-29900000"
UETR = "0787cb5b-bd68-5964-a0cd-22959beeb41c"
CORRELATION_ID = "21e4bea6-f391-454e-9568-45d71166e397"


def _azure_sp() -> tuple[str, str, str]:
    raw = os.environ.get("Azure_Service_Principal", "{}")
    try:
        sp = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        sp = {}
    tenant = (
        sp.get("tenantId")
        or os.getenv("AZURE_TENANT_ID")
        or os.getenv("AZURE_TEAMS_TENANT_ID")
        or ""
    )
    client_id = (
        sp.get("clientId")
        or os.getenv("AZURE_CLIENT_ID")
        or os.getenv("AZURE_TEAMS_CLIENT_ID")
        or ""
    )
    secret = (
        sp.get("clientSecret")
        or os.getenv("AZURE_CLIENT_SECRET")
        or os.getenv("AZURE_TEAMS_CLIENT_SECRET")
        or ""
    )
    if not all([tenant, client_id, secret]):
        raise RuntimeError(
            "Azure SP creds missing - set Azure_Service_Principal or AZURE_* env vars."
        )
    return tenant, client_id, secret


def get_graph_token() -> str:
    tenant, client_id, secret = _azure_sp()
    resp = requests.post(
        GRAPH_TOKEN_URL.format(tenant=tenant),
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        },
        timeout=30,
    )
    resp.raise_for_status()
    token = resp.json().get("access_token")
    if not token:
        raise RuntimeError("No access_token from AAD")
    return token


def latest_forensic_pdf(forensic_dir: Path) -> Path:
    candidates = sorted(
        forensic_dir.glob(f"INSPECTOR_GADGET_FORENSIC_AUDIT_{PAYMENT_ID}_*.pdf"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        raise FileNotFoundError(f"No forensic PDF under {forensic_dir}")
    return candidates[0]


def file_attachment(path: Path, content_type: str) -> Dict[str, Any]:
    return {
        "@odata.type": "#microsoft.graph.fileAttachment",
        "name": path.name,
        "contentType": content_type,
        "contentBytes": base64.b64encode(path.read_bytes()).decode("ascii"),
    }


def send_report(
    *,
    pdf_path: Path,
    to_email: str,
    mailbox: str = DEFAULT_MAILBOX,
    dry_run: bool = False,
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    subject = (
        f"Inspector Gadget Forensic Report - FNB ZAR 29.9M Enloprox ({PAYMENT_ID})"
    )
    body_html = f"""<!DOCTYPE html><html><body style="font-family:Segoe UI,Arial,sans-serif;">
<h2>FNB ZAR 29,900,000 Enloprox Local Book Transfer - Forensic Deep Dive</h2>
<p><strong>Payment ID:</strong> {PAYMENT_ID}<br/>
<strong>UETR:</strong> {UETR}<br/>
<strong>Correlation ID:</strong> {CORRELATION_ID}<br/>
<strong>Generated:</strong> {ts}</p>
<p>Attached: Inspector Gadget court-exhibit forensic audit PDF.</p>
<p>Classification: INSTITUTIONAL / COURT-EXHIBIT READY</p>
<hr/>
<p style="color:#666;font-size:12px;">KoreNet Fleet Intel / Inspector Gadget Forensic Division</p>
</body></html>"""

    attachments: List[Dict[str, Any]] = [
        file_attachment(pdf_path, "application/pdf"),
    ]
    manifest_dir = REPO_ROOT / "fnb_299m_forensic_deep_dive"
    manifest_matches = sorted(
        manifest_dir.glob("FNB_299M_Forensic_Manifest_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if manifest_matches:
        attachments.append(file_attachment(manifest_matches[0], "application/json"))

    message = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": body_html},
            "toRecipients": [{"emailAddress": {"address": to_email}}],
            "from": {"emailAddress": {"address": mailbox}},
            "attachments": attachments,
            "importance": "high",
            "internetMessageHeaders": [
                {"name": "X-KoreNet-Payment-Id", "value": PAYMENT_ID},
                {"name": "X-KoreNet-UETR", "value": UETR},
                {"name": "X-KoreNet-Correlation-Id", "value": CORRELATION_ID},
                {"name": "X-KoreNet-Channel", "value": "forensic.fnb-299m"},
            ],
        },
        "saveToSentItems": True,
    }

    if dry_run:
        return {
            "success": True,
            "dry_run": True,
            "to": to_email,
            "pdf": str(pdf_path),
            "attachments": [a["name"] for a in attachments],
        }

    token = get_graph_token()
    url = GRAPH_SEND_URL.format(mailbox=mailbox)
    resp = requests.post(
        url,
        json=message,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        timeout=120,
    )
    if resp.status_code == 202:
        return {"success": True, "status": 202, "to": to_email, "pdf": str(pdf_path)}
    return {
        "success": False,
        "status": resp.status_code,
        "message": resp.text[:500],
        "to": to_email,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Dispatch FNB 29.9M forensic PDF via Graph")
    parser.add_argument("--to", default="bryan@korenet.cloud")
    parser.add_argument("--mailbox", default=DEFAULT_MAILBOX)
    parser.add_argument("--pdf", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    pdf_path = args.pdf or latest_forensic_pdf(
        REPO_ROOT / "fnb_299m_forensic_deep_dive" / "forensic"
    )
    if not pdf_path.exists():
        print(f"PDF not found: {pdf_path}", file=sys.stderr)
        return 1

    print(f"Sending forensic PDF: {pdf_path.name} -> {args.to}")
    result = send_report(
        pdf_path=pdf_path,
        to_email=args.to,
        mailbox=args.mailbox,
        dry_run=args.dry_run,
    )
    print(json.dumps(result, indent=2))
    return 0 if result.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
