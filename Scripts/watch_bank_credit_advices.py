#!/usr/bin/env python3
"""Watch acbops + bryan mailboxes for bank-side settlement indicators.

Polls Graph every 3 min for messages matching credit-advice keywords
(IMAD, Fedwire, SAMOS, MT940/MT950/MT910, credit advice, Wise) and prints
hits. Read-only. Runs for ~6 hours.
"""
import base64
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

KEYWORDS = re.compile(
    r"imad|fedwire|samos|mt940|mt950|mt910|credit advice|credit confirm|"
    r"funds credited|incoming wire|wire received|wise|payment credited|"
    r"settled|confirmation of credit|advice of credit",
    re.I,
)

MAILBOXES = ("acbops@korenet.cloud", "bryan@korenet.cloud")
POLL_SECONDS = 180
RUN_MINUTES = 360


def secret(key: str) -> str:
    r = subprocess.run(
        ["kubectl", "--context", "akskoreneet", "-n", "korenet", "get",
         "secret", "korenet-secrets", "-o", f"jsonpath={{.data.{key}}}"],
        capture_output=True, text=True)
    return base64.b64decode(r.stdout).decode() if r.stdout else ""


def graph_token() -> str:
    tid, cid, cs = (secret("MicrosoftGraph__TenantId"),
                    secret("MicrosoftGraph__ClientId"),
                    secret("MicrosoftGraph__ClientSecret"))
    body = (f"client_id={cid}&client_secret={urllib.parse.quote(cs)}"
            "&scope=https://graph.microsoft.com/.default"
            "&grant_type=client_credentials")
    return json.loads(urllib.request.urlopen(urllib.request.Request(
        f"https://login.microsoftonline.com/{tid}/oauth2/v2.0/token",
        data=body.encode())).read())["access_token"]


def recent_messages(token: str, mailbox: str, since_iso: str) -> list:
    q = urllib.parse.urlencode({
        "$top": "25", "$orderby": "receivedDateTime desc",
        "$select": "id,subject,receivedDateTime,from",
        "$filter": f"receivedDateTime ge {since_iso}",
    })
    url = f"https://graph.microsoft.com/v1.0/users/{mailbox}/messages?{q}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read()).get("value", [])


def wise_status(token: str) -> str:
    req = urllib.request.Request(
        "https://api.wise.com/v1/transfers/2398890377",
        headers={"Authorization": f"Bearer {token}"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read()).get("status", "?")


def wise_token() -> str:
    r = subprocess.run(
        ["kubectl", "--context", "akskoreneet", "-n", "default", "get",
         "secret", "wise-business-secrets", "-o", "jsonpath={.data.wise-api-token}"],
        capture_output=True, text=True)
    return base64.b64decode(r.stdout).decode() if r.stdout else ""


def main() -> int:
    print("watch armed:", datetime.now(timezone.utc).isoformat(), flush=True)
    seen: set = set()
    wise_last = ""
    wtok = wise_token()
    deadline = time.time() + RUN_MINUTES * 60
    since = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    while time.time() < deadline:
        try:
            token = graph_token()
            for mb in MAILBOXES:
                for m in recent_messages(token, mb, since):
                    mid = m["id"]
                    if mid in seen:
                        continue
                    seen.add(mid)
                    subj = m.get("subject", "") or ""
                    if KEYWORDS.search(subj):
                        frm = m["from"]["emailAddress"]["address"]
                        print(f"[HIT] {mb} | {m['receivedDateTime']} | {frm} | {subj}", flush=True)
            if wtok:
                st = wise_status(wtok)
                if st != wise_last:
                    print(f"[WISE] status -> {st}", flush=True)
                    wise_last = st
        except Exception as e:
            print("[poll-error]", str(e)[:150], flush=True)
        time.sleep(POLL_SECONDS)
    print("watch ended", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
