"""Project a payroll run manifest into ONE signing-portal envelope covering all
legs — replaces per-employee sign-off envelopes with a single dual-sign gate.

Flow: payroll run stages -> run manifest JSON -> this script -> one envelope on
signing.korenet.cloud containing every leg plus the canonical manifest hash ->
each signer clicks once -> quorum (default 2 distinct signatures) completes ->
the manifest hash is what release validation anchors to downstream.

Signers are read from config/escrow/escrow-signers.roster.json so roster
designations (treasury/legal/dual) travel with the owner-set roster — a signer
with no role is excluded. The envelope quorum counts distinct signatures only;
Treasury_Signer + Legal_Signer coverage is still enforced at release by
EscrowSettlementService — this envelope is the approval record, not the release.

Usage:
    python Scripts/payroll_batch_envelope.py --run deployments/payroll-run-2026-12.json
    python Scripts/payroll_batch_envelope.py --run <file> \
        --publish-url https://signing.korenet.cloud
    python Scripts/payroll_batch_envelope.py --emit-store-snippet

Run manifest format (JSON):
    {
      "runId": "PAYROLL-2026-12",
      "items": [
        {"employeeId": "EMP-163941", "beneficiary": "Luke Maiden",
         "amount": 25120, "currency": "EUR", "reference": "XNG-MXLB6CM5"}
      ]
    }
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
ROSTER_PATH = REPO_ROOT / "config" / "escrow" / "escrow-signers.roster.json"

SIGNING_INSTRUCTIONS = """\
PAYROLL BATCH SIGN-OFF — {run_id}

This envelope covers ALL {leg_count} payment leg(s) in payroll run {run_id}.
One signature from you approves the whole batch — the per-leg detail and the
manifest SHA-256 are in the payload below. Sign only after checking the
manifest hash matches the staged run.

Quorum: {quorum_size} distinct signatures. Treasury and Legal release
validation is enforced downstream — this signature is the approval record.
"""


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


# Display names for known roster emails — falls back to the local-part.
NAME_DIRECTORY = {
    "bryan@korenet.cloud": "Bryan Maiden",
    "buddyf@korenet.cloud": "Buddy Ford",
    "guy@korenet.cloud": "Guy Vandal",
    "millicent@korenet.cloud": "Millicent Bozeman",
    "zaheer@korenet.cloud": "Zaheer Sheikh",
    "corne@korenet.cloud": "Corne Kotze",
}


def load_signers(roster_path: Path) -> list[dict]:
    roster = json.loads(roster_path.read_text(encoding="utf-8"))
    signers = []
    for i, entry in enumerate(roster.get("signers", [])):
        if not entry.get("role"):
            continue  # no designation — excluded, fail-closed downstream anyway
        email = (entry.get("signerId") or "").strip().lower()
        name = NAME_DIRECTORY.get(email, email.split("@")[0])
        signers.append({"email": email, "name": name, "order": i + 1})
    if not signers:
        raise ValueError("roster produced no designated signers — fail closed")
    return signers


def build_spec(run_path: Path, roster_path: Path = ROSTER_PATH) -> dict:
    doc = json.loads(run_path.read_text(encoding="utf-8"))
    run_id = doc.get("runId")
    items = doc.get("items")
    if not run_id or not isinstance(items, list) or not items:
        raise ValueError("run manifest needs a runId and a nonempty items array")

    manifest = {"runId": run_id, "items": items}
    manifest_sha = hashlib.sha256(canonical_json(manifest).encode()).hexdigest()

    payload = json.dumps(
        {
            "kind": "PAYROLL_BATCH_SIGNOFF",
            "runId": run_id,
            "legCount": len(items),
            "manifestSha256": manifest_sha,
            "items": items,
            "signingInstructions": SIGNING_INSTRUCTIONS.format(
                run_id=run_id, leg_count=len(items), quorum_size="{quorum_size}"
            ),
        },
        indent=2,
        sort_keys=True,
    )

    return {
        "subject": f"PAYROLL RUN SIGN-OFF — {run_id} ({len(items)} legs)",
        "message": (
            f"Payroll run {run_id}: {len(items)} leg(s), manifest "
            f"sha256 {manifest_sha[:16]}…. One signature approves the batch."
        ),
        "payload": payload,
        "signers": load_signers(roster_path),
    }


STORE_SNIPPET = """\
import json, sys
sys.path.insert(0, '/app')
from signing_store import EnvelopeStore
spec = json.load(sys.stdin)
store = EnvelopeStore()
existing = [e for e in store.list_envelopes() if e.get('subject') == spec['subject']]
if existing:
    print('already projected:', existing[0]['id'])
else:
    env = store.create_envelope(**spec)
    print('created:', env['id'])
"""


def publish(
    spec: dict, portal_url: str, token: str, run_id: str, quorum_size: int
) -> dict:
    url = urlsplit(portal_url)
    if (
        url.scheme != "https"
        or not url.netloc
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError(
            "publish URL must be an HTTPS portal URL without credentials, query or fragment"
        )
    if not token.strip():
        raise ValueError("portal bearer token is required")
    body = dict(spec)
    body["quorum_size"] = quorum_size
    body["payload"] = body["payload"].replace("{quorum_size}", str(quorum_size))
    response = requests.post(
        portal_url.rstrip("/") + "/api/envelopes",
        json=body,
        headers={
            "Authorization": "Bearer " + token,
            "Idempotency-Key": "payroll-batch:" + run_id,
        },
        timeout=30,
        allow_redirects=False,
    )
    if response.status_code != 200:
        raise ValueError(
            f"portal rejected batch submission: HTTP {response.status_code}"
        )
    result = response.json()
    if not isinstance(result, dict) or not result.get("id"):
        raise ValueError("portal returned an invalid submission receipt")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", type=Path, help="payroll run manifest JSON")
    ap.add_argument("--roster", type=Path, default=ROSTER_PATH)
    ap.add_argument("--quorum-size", type=int, default=2)
    ap.add_argument("--publish-url", help="HTTPS signing portal base URL")
    ap.add_argument("--token-env", default="SIGNING_PORTAL_TOKEN")
    ap.add_argument("--emit-store-snippet", action="store_true")
    args = ap.parse_args()

    if args.emit_store_snippet:
        print(STORE_SNIPPET)
        return 0
    if not args.run:
        ap.error("--run is required")
    try:
        spec = build_spec(args.run, args.roster)
        if args.publish_url:
            token = os.environ.get(args.token_env, "")
            run_id = json.loads(args.run.read_text(encoding="utf-8"))["runId"]
            print(
                json.dumps(
                    publish(spec, args.publish_url, token, run_id, args.quorum_size)
                )
            )
        else:
            spec["payload"] = spec["payload"].replace(
                "{quorum_size}", str(args.quorum_size)
            )
            print(json.dumps(spec, indent=2))
    except (
        ValueError,
        KeyError,
        OSError,
        json.JSONDecodeError,
        requests.RequestException,
    ) as exc:
        print(f"payroll batch envelope failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
