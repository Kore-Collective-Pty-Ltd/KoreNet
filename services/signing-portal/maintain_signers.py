"""Owner-directed signer maintenance for OPEN (pending) signing envelopes.

Dry-run by default: prints every pending envelope's signers and the planned
changes. ``--apply`` performs them through EnvelopeStore's audited mutations
(each change is appended to the envelope's hash-chained audit trail) under the
same inter-process lock the portal uses. Payloads are never printed.

    python maintain_signers.py --remove luke.maiden@korenet.cloud \
        --rename "buddyf@korenet.cloud=Buddy Ford" --actor bryan@korenet.cloud
    python maintain_signers.py ... --apply
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone

from signing_store import EnvelopeStore, StoreError


def _log(severity: str, event: str, correlation_id: str, **detail) -> None:
    print(json.dumps({
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "severity": severity,
        "source": "signing-portal.maintain-signers",
        "correlationId": correlation_id,
        "event": event,
        **detail,
    }, sort_keys=True), flush=True)


def _parse_renames(values: list[str]) -> dict[str, str]:
    renames = {}
    for raw in values:
        email, sep, name = raw.partition("=")
        if not sep or "@" not in email or not name.strip():
            raise ValueError(f"--rename must be EMAIL=Display Name, got {raw!r}")
        renames[email.strip().lower()] = name.strip()
    return renames


def plan(store: EnvelopeStore, remove: set[str], renames: dict[str, str]) -> list[dict]:
    actions = []
    for env in store.list_envelopes():
        if env.get("status") != "sent":
            continue
        for s in env.get("signers", []):
            email = (s.get("email") or "").lower()
            if email in remove:
                actions.append({"op": "remove", "envelopeId": env["id"], "signer": email,
                                "signerStatus": s.get("status")})
            elif email in renames and s.get("name") != renames[email]:
                actions.append({"op": "rename", "envelopeId": env["id"], "signer": email,
                                "from": s.get("name"), "to": renames[email]})
    return actions


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--remove", action="append", default=[], help="signer email to withdraw")
    ap.add_argument("--rename", action="append", default=[], help="EMAIL=Display Name")
    ap.add_argument("--actor", required=True, help="owner email recorded in the audit trail")
    ap.add_argument("--reason", default="Owner instruction")
    ap.add_argument("--store", default=None, help="store path (default SIGNING_STORE_PATH)")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    cid = str(uuid.uuid4())
    try:
        store = EnvelopeStore(args.store)
        remove = {e.strip().lower() for e in args.remove if e.strip()}
        renames = _parse_renames(args.rename)

        for env in store.list_envelopes():
            if env.get("status") == "sent":
                _log("INFO", "pending_envelope", cid, envelopeId=env["id"],
                     subject=env.get("subject"), createdAt=env.get("createdAt"),
                     signers=[{"email": s.get("email"), "name": s.get("name"),
                               "status": s.get("status")} for s in env.get("signers", [])])

        actions = plan(store, remove, renames)
        _log("INFO", "plan", cid, apply=args.apply, actionCount=len(actions), actions=actions)
        if not args.apply:
            return 0

        failures = 0
        for a in actions:
            try:
                if a["op"] == "remove":
                    env = store.remove_signer(envelope_id=a["envelopeId"], signer_email=a["signer"],
                                              actor_email=args.actor, reason=args.reason)
                else:
                    env = store.rename_signer(envelope_id=a["envelopeId"], signer_email=a["signer"],
                                              name=a["to"], actor_email=args.actor)
                chain = store.verify_audit_chain(a["envelopeId"])
                _log("INFO", "applied", cid, action=a, envelopeStatus=env["status"],
                     auditChainOk=chain["ok"])
                if not chain["ok"]:
                    failures += 1
            except StoreError as exc:
                failures += 1
                _log("HIGH", "action_failed", cid, action=a, error=str(exc))
        return 1 if failures else 0
    except (StoreError, ValueError, OSError) as exc:
        _log("HIGH", "maintenance_failed", cid, error=str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
