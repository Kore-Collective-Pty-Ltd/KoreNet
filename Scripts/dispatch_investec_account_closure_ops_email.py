#!/usr/bin/env python3
"""
Dispatch Investec account-closure ops packet via Microsoft Graph.

Sends the account-closure ops email (body from
``00_INVESTEC_OPS_ACCOUNT_CLOSURE_EMAIL_BODY.txt``) to the three Investec ops
contacts (David Sobel / Michelle Fourie / Jonathan Gillespie), CCing
``bryan@korenet.cloud`` + ``acbops@korenet.cloud``, with both MT199 closure
instructions and both Investec-letterhead closure letters attached.

Matches the existing ``send_investec_ops_email_and_run_triggers.py`` pattern:
Azure SP → AAD client-credentials token → Microsoft Graph ``/users/{mailbox}/
sendMail``. Uses the M365 mailbox (``acbops@korenet.cloud``) per the KoreNet ops
messaging note — NOT SMTP / SendGrid.
"""

from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger("investec-closure-email")
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)


GRAPH_TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
GRAPH_SEND_URL = "https://graph.microsoft.com/v1.0/users/{mailbox}/sendMail"

# Resolve Azure SP creds exactly like send_investec_ops_email_and_run_triggers.py
_AZURE_SP_RAW = os.environ.get("Azure_Service_Principal", "{}")
try:
    _AZURE_SP = json.loads(_AZURE_SP_RAW)
except (json.JSONDecodeError, TypeError):
    _AZURE_SP = {}
TENANT_ID = _AZURE_SP.get("tenantId") or os.getenv("AZURE_TENANT_ID")
CLIENT_ID = _AZURE_SP.get("clientId") or os.getenv("AZURE_CLIENT_ID")
CLIENT_SECRET = _AZURE_SP.get("clientSecret") or os.getenv("AZURE_CLIENT_SECRET")


def get_graph_access_token() -> str:
    if not (TENANT_ID and CLIENT_ID and CLIENT_SECRET):
        raise RuntimeError(
            "Azure SP creds not resolvable — need Azure_Service_Principal JSON "
            "or AZURE_TENANT_ID / AZURE_CLIENT_ID / AZURE_CLIENT_SECRET env vars."
        )
    resp = requests.post(
        GRAPH_TOKEN_URL.format(tenant=TENANT_ID),
        data={
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        },
        timeout=30,
    )
    resp.raise_for_status()
    token = resp.json().get("access_token")
    if not token:
        raise RuntimeError(
            f"AAD token endpoint returned no access_token: {resp.text[:500]}"
        )
    return token


def parse_email_headers(email_body_path: Path) -> Dict[str, Any]:
    """Parse the To/Cc/From/Subject lines from the rendered email body file."""

    headers: Dict[str, Any] = {
        "to": [],
        "cc": [],
        "from": None,
        "subject": None,
        "body_start": None,
    }
    with email_body_path.open() as fh:
        lines = fh.readlines()
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            headers["body_start"] = idx + 1
            break
        lower = stripped.lower()
        if lower.startswith("to:"):
            headers["to"] = [
                addr.strip() for addr in stripped[3:].split(",") if addr.strip()
            ]
        elif lower.startswith("cc:"):
            headers["cc"] = [
                addr.strip() for addr in stripped[3:].split(",") if addr.strip()
            ]
        elif lower.startswith("from:"):
            headers["from"] = stripped[5:].strip()
        elif lower.startswith("subject:"):
            headers["subject"] = stripped[8:].strip()
    # A missing blank line between headers and body means the rendered file
    # is malformed — bail loudly rather than let the whole header block be
    # sent to Investec ops as the visible body (which would leak the raw
    # From/To/Cc/Subject metadata into the message content).
    if headers["body_start"] is None:
        raise ValueError(
            f"{email_body_path} has no blank line separating headers from body; "
            "refusing to dispatch — the entire file would otherwise be sent "
            "as the email body, including the raw header block."
        )
    headers["_lines"] = lines
    return headers


def _html_escape(value: str) -> str:
    """Minimal HTML escape for interpolating untrusted strings into our email
    body template. Every attribute / text node we build must pass through this
    helper so a master ref or parsed email header value containing ``<``, ``>``,
    ``&`` or ``"`` can't break or inject HTML."""
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def build_body_html(raw_body: str, master_ref: str) -> str:
    esc_body = _html_escape(raw_body)
    esc_ref = _html_escape(master_ref)
    return (
        '<!DOCTYPE html><html><head><meta charset="UTF-8"></head><body '
        "style=\"font-family: 'Segoe UI', Arial, sans-serif; line-height: 1.55; "
        'color: #1a202c; max-width: 900px; margin: 0 auto; padding: 20px;">'
        '<div style="background:#1a365d;color:#fff;padding:18px 22px;'
        'border-radius:6px 6px 0 0;">'
        '<div style="font-size:12px;letter-spacing:0.12em;opacity:0.85;">KORE COLLECTIVE PTY LTD · OPS</div>'
        f'<div style="font-size:22px;font-weight:600;margin-top:4px;">Investec Account Closure Instruction</div>'
        f'<div style="font-size:12px;margin-top:6px;opacity:0.9;">Master reference: {esc_ref}</div>'
        "</div>"
        '<pre style="white-space:pre-wrap;word-wrap:break-word;background:#f7fafc;'
        "border:1px solid #e2e8f0;border-top:none;padding:22px;margin:0;"
        "border-radius:0 0 6px 6px;font-family:'Segoe UI',Arial,sans-serif;"
        f'font-size:14px;">{esc_body}</pre>'
        "</body></html>"
    )


def file_attachment(path: Path, content_type: str = "text/plain") -> Dict[str, Any]:
    data = path.read_bytes()
    return {
        "@odata.type": "#microsoft.graph.fileAttachment",
        "name": path.name,
        "contentType": content_type,
        "contentBytes": base64.b64encode(data).decode("ascii"),
    }


def send_closure_email(
    pack_dir: Path,
    mailbox: str,
    master_ref: str,
    dry_run: bool = False,
    override_to: Optional[List[str]] = None,
    override_cc: Optional[List[str]] = None,
) -> Dict[str, Any]:
    email_body_path = pack_dir / "00_INVESTEC_OPS_ACCOUNT_CLOSURE_EMAIL_BODY.txt"
    if not email_body_path.exists():
        raise FileNotFoundError(f"email body not found: {email_body_path}")
    parsed = parse_email_headers(email_body_path)
    body_lines = parsed["_lines"][parsed["body_start"] :]
    raw_body = "".join(body_lines).lstrip("\n")
    # Use ``is not None`` on both override lists so that an explicit empty list
    # (e.g. ``--override-to`` with no trailing args, under ``nargs="*"``) is
    # honoured as "send to nobody" rather than silently falling back to the
    # production Investec ops contacts parsed from the email body.
    to_emails = override_to if override_to is not None else parsed["to"]
    cc_emails = override_cc if override_cc is not None else parsed["cc"]
    subject = parsed["subject"] or f"Investec Account Closure — {master_ref}"

    attachments: List[Dict[str, Any]] = []
    for pattern in (
        "01_MT199_CLOSURE_INSTRUCTION_*.txt",
        "02_MT199_CLOSURE_INSTRUCTION_*.txt",
        "01_INVESTEC_CLOSURE_INSTRUCTION_*.txt",
        "02_INVESTEC_CLOSURE_INSTRUCTION_*.txt",
        "account_closure_summary.txt",
        "event_bus_publish.json",
    ):
        for f in sorted(pack_dir.glob(pattern)):
            ct = "application/json" if f.suffix == ".json" else "text/plain"
            attachments.append(file_attachment(f, ct))

    message: Dict[str, Any] = {
        "message": {
            "subject": subject,
            "body": {
                "contentType": "HTML",
                "content": build_body_html(raw_body, master_ref),
            },
            "toRecipients": [{"emailAddress": {"address": a}} for a in to_emails],
            "ccRecipients": [{"emailAddress": {"address": a}} for a in cc_emails],
            "from": {"emailAddress": {"address": mailbox}},
            "attachments": attachments,
            "importance": "high",
            "internetMessageHeaders": [
                {"name": "X-KoreNet-Master-Ref", "value": master_ref},
                {"name": "X-KoreNet-Channel", "value": "account-closure.investec"},
            ],
        },
        "saveToSentItems": True,
    }

    if dry_run:
        logger.info(
            "DRY RUN — would send from %s to %s cc %s, subject %r, %d attachments",
            mailbox,
            to_emails,
            cc_emails,
            subject,
            len(attachments),
        )
        return {
            "ok": True,
            "dry_run": True,
            "to": to_emails,
            "cc": cc_emails,
            "subject": subject,
            "attachment_count": len(attachments),
        }

    token = get_graph_access_token()
    resp = requests.post(
        GRAPH_SEND_URL.format(mailbox=mailbox),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json=message,
        timeout=60,
    )
    body_preview = resp.text[:500] if resp.text else ""
    result = {
        "mailbox": mailbox,
        "to": to_emails,
        "cc": cc_emails,
        "subject": subject,
        "attachment_count": len(attachments),
        "status_code": resp.status_code,
        "ok": resp.status_code in (200, 202),
        "response": body_preview,
    }
    if result["ok"]:
        logger.info(
            "Graph sendMail via %s -> %d (to=%s cc=%s attachments=%d)",
            mailbox,
            resp.status_code,
            to_emails,
            cc_emails,
            len(attachments),
        )
    else:
        logger.error(
            "Graph sendMail via %s FAILED: %d %s",
            mailbox,
            resp.status_code,
            body_preview,
        )
    return result


_PACK_DIR_GLOB = "investec_account_closure_marjorie_attorneys_*"


def _latest_pack_dir() -> Optional[Path]:
    """Return the most-recent evidence pack directory under the repo root that
    matches the closure pack naming convention, or ``None`` if none exists.

    Used as the default for ``--pack-dir`` so re-running
    ``execute_investec_account_closures_*.py`` (which creates a fresh
    ``*_YYYYMMDD_HHMMSS`` directory) doesn't require the dispatch operator to
    update a hardcoded path every time.
    """
    repo_root = Path(__file__).resolve().parent.parent
    candidates = sorted(
        (p for p in repo_root.glob(_PACK_DIR_GLOB) if p.is_dir()),
        key=lambda p: p.name,
    )
    return candidates[-1] if candidates else None


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pack-dir",
        default=None,
        help=(
            "Evidence pack directory (relative to repo root or absolute). "
            "Defaults to the most recent "
            f"{_PACK_DIR_GLOB!r} directory under the repo root."
        ),
    )
    parser.add_argument(
        "--master-ref",
        default="ACCT-CLOSE-INVESTEC-MARJORIE-ATTORNEYS-20260418",
    )
    parser.add_argument(
        "--mailboxes",
        nargs="+",
        default=["acbops@korenet.cloud", "bryan@korenet.cloud"],
        help="M365 mailbox(es) to dispatch the email from (one send per mailbox).",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--override-to",
        nargs="*",
        default=None,
        help="Override To: recipients (default: parse from email body file).",
    )
    parser.add_argument(
        "--override-cc",
        nargs="*",
        default=None,
        help="Override Cc: recipients.",
    )
    args = parser.parse_args(argv)

    if args.pack_dir is None:
        latest = _latest_pack_dir()
        if latest is None:
            logger.error(
                "no evidence pack directory matching %r found under the repo "
                "root; pass --pack-dir explicitly",
                _PACK_DIR_GLOB,
            )
            return 2
        pack_dir = latest
        logger.info("auto-selected latest evidence pack: %s", pack_dir)
    else:
        pack_dir = Path(args.pack_dir)
        if not pack_dir.is_absolute():
            pack_dir = Path(__file__).resolve().parent.parent / pack_dir
    if not pack_dir.is_dir():
        logger.error("pack dir not found: %s", pack_dir)
        return 2

    results: List[Dict[str, Any]] = []
    all_ok = True
    for mailbox in args.mailboxes:
        try:
            result = send_closure_email(
                pack_dir=pack_dir,
                mailbox=mailbox,
                master_ref=args.master_ref,
                dry_run=args.dry_run,
                override_to=args.override_to,
                override_cc=args.override_cc,
            )
        except Exception as exc:  # surface and continue
            logger.exception("dispatch from %s failed: %s", mailbox, exc)
            result = {"mailbox": mailbox, "ok": False, "error": str(exc)}
        results.append(result)
        if not result.get("ok") and not args.dry_run:
            all_ok = False

    out_path = pack_dir / "graph_dispatch_result.json"
    out_path.write_text(json.dumps(results, indent=2))
    logger.info("dispatch receipt -> %s", out_path)

    print(json.dumps(results, indent=2))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
