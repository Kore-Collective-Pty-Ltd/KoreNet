"""Project a QUORUM_REQUEST_*.json authority record into a signing-portal
envelope spec (JSON on stdout).

The signing portal (signing.korenet.cloud) hosts the sovereign quorum bridge:
a signer authenticates with their Entra identity and clicks "Cast quorum
signature". The portal fetches that signer's sovereign-signing-key-* secret
from Key Vault via its dedicated workload identity (secret-scoped), produces
the Ed25519-over-canonical-request signature, and records it in the portal
registry (/data/quorum-signatures/<requestId>.json). The authoritative vote
still lives in the registry + the committed QUORUM_REQUEST_*.json file —
portal envelope signatures remain advisory awareness records.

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

from quorum_request_validation import validate_request, validate_projection_spec

# signerId -> (email, display name). Extend as signers are onboarded; the
# authoritative signer list stays in the QUORUM_REQUEST file itself.
SIGNER_DIRECTORY = {
    "bryan-maiden": ("bryan@korenet.cloud", "Bryan Maiden"),
    "guy": ("guy@korenet.cloud", "Guy Vandal"),
    "zaheer": ("zaheer@korenet.cloud", "Zaheer Sheikh"),
    "buddy": ("buddyf@korenet.cloud", "Buddy Ford"),
    "millicent": ("millicent@korenet.cloud", "Millicent Bozeman"),
}

SIGNING_INSTRUCTIONS = """\
SOVEREIGN QUORUM SIGNATURE — {request_id} / {runbook_id}

This envelope carries the authoritative quorum vote for {request_id}.

IF YOU SEE A "CAST QUORUM SIGNATURE" BUTTON on this envelope's page:
it signs the canonical payload with your sovereign-signing-key held in
Azure Key Vault (secret-scoped workload identity). The private key never
leaves the vault; only the Ed25519 signature is recorded. This IS the
authoritative quorum vote. One click per signer.

ALTERNATIVE (CLI): each signer may instead run

  python Scripts/sovereign_sign_quorum.py sign --signer <signer-id> \\
    --request docs/runbooks/registration/{filename} --vault koreconfigsa

then commit + push the updated JSON to the runbook branch.

Quorum: {quorum_size} distinct sovereign signatures. Exclusions and scope are
recorded in the attached quorum request payload.
"""


def build_spec(request_path: Path) -> dict:
    doc = json.loads(request_path.read_text(encoding="utf-8"))
    validate_request(doc)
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

    spec = {
        "subject": f"QUORUM SIGNATURE REQUEST — {runbook_id}",
        "message": (
            f"Sovereign quorum request {request_id} for runbook {runbook_id}. "
            "See payload for scope, preconditions and signing instructions."
        ),
        "payload": payload,
        "created_by": {"name": "ACB Ops", "email": "acbops@korenet.cloud"},
        "signers": signers,
    }
    validate_projection_spec(spec)
    return spec


STORE_SNIPPET = """\
import json, sys
sys.path.insert(0, '/app')
from signing_store import EnvelopeStore
from quorum_request_validation import validate_projection_spec
spec = json.load(sys.stdin)
validate_projection_spec(spec)
store = EnvelopeStore()
existing = [e for e in store.list_envelopes() if e.get('subject') == spec['subject']]
if existing:
    from signing_store import payload_digest
    expected = payload_digest(spec['payload'])
    if any(e.get('payloadSha256') != expected for e in existing):
        raise SystemExit('Existing projection differs: reconcile against the reviewed source; no overwrite')
    if any(e.get('trustedQuorumPayloadSha256') != expected for e in existing):
        raise SystemExit('Legacy projection lacks trusted publisher provenance: reconcile separately; no automatic trust')
    print('already projected:', existing[0]['id'])
else:
    env = store.create_envelope(**spec, trusted_quorum_projection=True)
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
    ap.add_argument("--attest-existing-envelope", help="Exact existing envelope ID; emit the privileged, read-reviewed-source attestation snippet only")
    args = ap.parse_args()
    if args.attest_existing_envelope:
        if not args.emit_store_snippet:
            ap.error("--attest-existing-envelope requires --emit-store-snippet")
        # The privileged operator must separately supply the JSON spec generated
        # from the independently reviewed request. Exact ID + payload + roster
        # must match; no state, signature or approval is manufactured.
        print("import json, sys")
        print("sys.path.insert(0, '/app')")
        print("from signing_store import EnvelopeStore")
        print("from quorum_request_validation import validate_projection_spec")
        print("spec = json.load(sys.stdin)")
        print("validate_projection_spec(spec)")
        print(f"EnvelopeStore().attest_trusted_quorum_projection(envelope_id={args.attest_existing_envelope!r}, reviewed_spec=spec)")
        return 0
    if args.emit_store_snippet:
        print(STORE_SNIPPET)
        return 0
    print(json.dumps(build_spec(args.request), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
