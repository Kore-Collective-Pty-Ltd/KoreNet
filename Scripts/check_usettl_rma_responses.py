#!/usr/bin/env python3
"""USETTL RMA response watcher — runs every second day via Windows Task Scheduler.

Scans the acbops@korenet.cloud inbox for bank responses to the USETTL RMA /
channel-credential wave (dispatched 2026-11-27). Filters out NDRs, self-copies
and auto-replies. Posts a Teams card to bank-escalations:
  - one card per NEW genuine bank response found since the last run
  - a brief status card if nothing new (keeps the ops record honest)

State: deployments/sovereign_evidence/usettl_rma_watcher_state.json (last-scan
timestamp + already-reported message ids).

Owner directive 2026-11-28 (Bryan Maiden): check for responses every second day.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from dispatch_usettl_rma_requests import graph_token
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from dispatch_usettl_rma_requests import graph_token

from post_usettl_rma_teams import GENERAL, bot_token, post_card, sec

REPO = Path(__file__).resolve().parent.parent
STATE = REPO / "deployments" / "sovereign_evidence" / "usettl_rma_watcher_state.json"
INBOX = (
    "https://graph.microsoft.com/v1.0/users/acbops@korenet.cloud"
    "/mailFolders/inbox/messages"
)

SKIP_SENDERS = (
    "microsoftexchange",
    "postmaster@",
    "acbops@korenet.cloud",
)
SKIP_SUBJECT_PREFIXES = ("undeliverable:", "automatic reply:", "out of office")


def graph_token_cert():
    """Acquire a Graph token via certificate client-assertion (no client secret).

    Uses secrets/graph-watcher-cert.pfx (thumbprint must be registered as a
    keyCredential on the MicrosoftGraph app registration). Returns None when
    the cert or plumbing is unavailable so callers can fall back to the
    client-secret path.
    """
    try:
        import base64 as _b64
        import hashlib as _hash
        import urllib.parse as _up
        import uuid as _uuid

        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        from cryptography.hazmat.primitives.serialization import pkcs12
    except ImportError:
        return None

    pfx_path = REPO / "secrets" / "graph-watcher-cert.pfx"
    pw_path = REPO / "secrets" / "graph-watcher-cert.pw"
    if not pfx_path.exists() or not pw_path.exists():
        return None
    try:
        from dispatch_usettl_rma_requests import _secret as _ksec

        tid = _ksec("MicrosoftGraph__TenantId")
        cid = _ksec("MicrosoftGraph__ClientId")
        key, cert, _ = pkcs12.load_key_and_certificates(
            pfx_path.read_bytes(), pw_path.read_text(encoding="utf-8").strip().encode()
        )
        der = cert.public_bytes(serialization.Encoding.DER)
        x5t = _b64.urlsafe_b64encode(_hash.sha1(der).digest()).rstrip(b"=").decode()

        now = int(time.time())
        hdr = {"alg": "RS256", "typ": "JWT", "x5t": x5t}
        claims = {
            "aud": f"https://login.microsoftonline.com/{tid}/oauth2/v2.0/token",
            "iss": cid,
            "sub": cid,
            "jti": str(_uuid.uuid4()),
            "nbf": now - 60,
            "exp": now + 600,
        }

        def b64u(obj):
            return (
                _b64.urlsafe_b64encode(json.dumps(obj, separators=(",", ":")).encode())
                .rstrip(b"=")
                .decode()
            )

        signing_input = f"{b64u(hdr)}.{b64u(claims)}".encode()
        sig = key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
        assertion = (
            signing_input.decode()
            + "."
            + _b64.urlsafe_b64encode(sig).rstrip(b"=").decode()
        )

        body = _up.urlencode(
            {
                "client_id": cid,
                "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                "client_assertion": assertion,
                "scope": "https://graph.microsoft.com/.default",
                "grant_type": "client_credentials",
            }
        ).encode()
        resp = urllib.request.urlopen(
            urllib.request.Request(
                f"https://login.microsoftonline.com/{tid}/oauth2/v2.0/token", data=body
            ),
            timeout=30,
        )
        return json.loads(resp.read())["access_token"]
    except Exception:
        return None


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"reported_ids": [], "runs": 0}


def save_state(state: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def scan(tok: str) -> list[dict]:
    url = (
        INBOX + "?$top=50&$select=subject,from,receivedDateTime,hasAttachments,id"
        "&$orderby=receivedDateTime%20desc"
    )
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}"})
    rows = json.loads(urllib.request.urlopen(req, timeout=40).read()).get("value", [])
    out = []
    for m in rows:
        subj = (m.get("subject") or "").lower()
        frm = (
            ((m.get("from") or {}).get("emailAddress") or {}).get("address", "").lower()
        )
        if any(s in frm for s in SKIP_SENDERS):
            continue
        if any(subj.startswith(p) for p in SKIP_SUBJECT_PREFIXES):
            continue
        # only messages about the USETTL/RMA wave or from bank-ish domains
        if "usettl" not in subj and "rma" not in subj and "pairing" not in subj:
            continue
        out.append(m)
    return out


def response_card(m: dict) -> dict:
    frm = (m.get("from") or {}).get("emailAddress") or {}
    att = "yes — likely countersigned docs" if m.get("hasAttachments") else "no"
    return {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "type": "AdaptiveCard",
                    "version": "1.4",
                    "body": [
                        {
                            "type": "TextBlock",
                            "text": "USETTL RMA — BANK RESPONSE RECEIVED",
                            "weight": "Bolder",
                            "size": "Medium",
                            "color": "Good",
                        },
                        {
                            "type": "FactSet",
                            "facts": [
                                {
                                    "title": "From",
                                    "value": f"{frm.get('name','')} <{frm.get('address','')}>",
                                },
                                {
                                    "title": "Received",
                                    "value": m.get("receivedDateTime", "?")[:16],
                                },
                                {
                                    "title": "Subject",
                                    "value": m.get("subject", "")[:120],
                                },
                                {"title": "Attachments", "value": att},
                                {
                                    "title": "Action",
                                    "value": "Review in acbops@korenet.cloud inbox — credentials/countersignature may need processing",
                                },
                            ],
                        },
                    ],
                },
            }
        ],
    }


def status_card(n_new: int, total_msgs: int) -> dict:
    return {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "type": "AdaptiveCard",
                    "version": "1.4",
                    "body": [
                        {
                            "type": "TextBlock",
                            "text": f"USETTL RMA watcher — {datetime.now(timezone.utc):%Y-%m-%d} scan",
                            "weight": "Bolder",
                            "size": "Medium",
                            "color": "Accent" if n_new else "Default",
                        },
                        {
                            "type": "FactSet",
                            "facts": [
                                {"title": "New bank responses", "value": str(n_new)},
                                {
                                    "title": "RMA wave status",
                                    "value": "109 SWIFT RMA grants submitted 2026-11-28 — counterparty acceptance pending",
                                },
                            ],
                        },
                    ],
                },
            }
        ],
    }


def main() -> int:
    state = load_state()
    # The AAD token endpoint throttles this app registration under burst load
    # (HTTP 429). Unattended runs must ride out the cooldown: exponential-ish
    # backoff up to ~10 minutes total.
    tok = None
    for attempt in range(8):
        try:
            tok = graph_token_cert() or graph_token()
            break
        except Exception as e:
            wait = min(30 * (attempt + 1), 120)
            print(
                f"token attempt {attempt + 1} failed ({type(e).__name__}), retry in {wait}s"
            )
            time.sleep(wait)
    if not tok:
        print("no graph token after retries")
        return 1

    msgs = scan(tok)
    reported = set(state.get("reported_ids", []))
    new = [m for m in msgs if m.get("id") not in reported]

    btok = bot_token(
        "2a711324-b907-4c32-a794-05716a312528",
        sec("teams-bot-agents", "korehq-secret"),
        "c44685be-fd01-4433-a3b6-c46d3e11b82c",
    )

    for m in new:
        code = post_card(
            btok, "https://smba.trafficmanager.net/amer/", GENERAL, response_card(m)
        )
        frm = ((m.get("from") or {}).get("emailAddress") or {}).get("address", "?")
        print(f"RESPONSE {frm} -> card HTTP {code}")
        if code in (200, 201):
            reported.add(m["id"])

    if not new:
        code = post_card(
            btok,
            "https://smba.trafficmanager.net/amer/",
            GENERAL,
            status_card(0, len(msgs)),
        )
        print(
            f"no new responses ({len(msgs)} wave-related msgs total) -> status card HTTP {code}"
        )

    state["reported_ids"] = sorted(reported)
    state["runs"] = state.get("runs", 0) + 1
    state["last_run"] = datetime.now(timezone.utc).isoformat()
    save_state(state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
