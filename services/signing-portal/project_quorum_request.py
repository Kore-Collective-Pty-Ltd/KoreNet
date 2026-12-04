"""Project a QUORUM_REQUEST_*.json authority record into a signing-portal
envelope spec (JSON on stdout).

The signing portal (signing.korenet.cloud) is an ADVISORY awareness surface:
portal signatures do NOT satisfy the quorum gate. The authoritative signature
is still the Ed25519 signatureB64 produced by Scripts/sovereign_sign_quorum.py
over the request's canonical payload, committed back to the registration file.

Usage:
    python services/signing-portal/project_quorum_request.py \
        --request docs/runbooks/registration/QUORUM_REQUEST_RB-FLEET-AUTONOMOUS-ARMING-001.json

Pipe the emitted spec into EnvelopeStore.create_envelope inside the
signing-portal pod (see --emit-store-snippet), or POST it to a future API.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# signerId -> (email, display name). Extend as signers are onboarded; the
# authoritative signer list stays in the QUORUM_REQUEST file itself.
SIGNER_DIRECTORY = {
    "bryan-maiden": ("bryan@korenet.cloud", "Bryan Maiden"),
    "guy": ("guy@korenet.cloud", "Guy Vandal"),
    "zaheer": ("zaheer@korenet.cloud", "Zaheer Sheikh"),
    "buddy": ("buddy@korenet.cloud", "Buddy Ford"),
    "millicent": ("millicent@korenet.cloud", "Millicent Bozeman"),
}

SIGNING_INSTRUCTIONS = """\
GOVERNANCE SIGN-OFF (advisory envelope — NOT the quorum signature)

This envelope records governance awareness for {request_id} / {runbook_id}.
Signing here does NOT produce the Ed25519 signature the quorum gate requires.

To cast the AUTHORITATIVE vote, each signer must run:

  python Scripts/sovereign_sign_quorum.py sign --signer <signer-id> \\
    --request docs/runbooks/registration/{filename} --vault koreconfigsa

then commit + push the updated JSON to the runbook branch.

Quorum: {quorum_size} distinct sovereign signatures. Exclusions and scope are
recorded in the attached quorum request payload.
"""


def build_spec(request_path: Path) -> dict:
    doc = json.loads(request_path.read_text(encoding="utf-8"))
    request_id = doc["requestId"]
    runbook_id = doc["runbookId"]

    payload_obj = {
        "kind": "QUORUM_REQUEST_PROJECTION",
        "authority": "ADVISORY_ONLY_NOT_A_QUORUM_SIGNATURE",
        "request": doc,
        "canonicalPayload": {
            k: doc.get(k) for k in doc.get("canonicalPayloadFields", [])
        },
        "signingInstructions": SIGNING_INSTRUCTIONS.format(
            request_id=request_id,
            runbook_id=runbook_id,
            filename=request_path.name,
            quorum_size=doc.get("quorumPolicy", {}).get("quorumSize", "?"),
        ),
    }
    payload = json.dumps(payload_obj, indent=2, sort_keys=True)

    signers = []
    for i, s in enumerate(doc.get("authorizedSigners", [])):
        sid = s.get("signerId")
        email, name = SIGNER_DIRECTORY.get(sid, (None, sid))
        if email is None:
            raise SystemExit(
                f"no email mapping for signer '{sid}' — add to SIGNER_DIRECTORY"
            )
        signers.append({"email": email, "name": name, "order": i + 1})

    return {
        "subject": f"QUORUM SIGNATURE REQUEST — {runbook_id}",
        "message": (
            f"Sovereign quorum request {request_id} for runbook {runbook_id}. "
            "See payload for scope, preconditions and signing instructions."
        ),
        "payload": payload,
        "created_by": {"name": "ACB Ops", "email": "acbops@korenet.cloud"},
        "signers": signers,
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--request", required=True, type=Path)
    ap.add_argument(
        "--emit-store-snippet",
        action="store_true",
        help="print the in-pod python snippet instead of the spec",
    )
    args = ap.parse_args()
    if args.emit_store_snippet:
        print(STORE_SNIPPET)
        return 0
    print(json.dumps(build_spec(args.request), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
