"""korenet-killswitch - owner-only direct halt for all KoreNet execution.

Fail-closed by construction: every halt path is attempted; the overall
result is HALTED even if individual paths error. Nothing here can resume
execution - resumption is a separate governed act.

Halt paths:
  1. Kill marker written to the evidence volume (runbooks check first).
  2. EventBus (Service Bus) RUNBOOK_KILL_SWITCH_ENGAGED event - best effort.
  3. Apex-elite control plane kill-switch toggle - engaging it cascades:
     every armed system disarms and autonomous mode deactivates.
  4. Signed halt envelope via the owner's Key Vault key - best effort.

Usage:
    python -m korenet_signing.killswitch --reason "<why>" [--key-name KVKEY]
        [--evidence-dir DIR]

Env:
    KORENET_OWNER_UPN_ALLOWLIST - comma-separated UPNs permitted to halt
    KORENET_EVENTBUS_CONNECTION - Service Bus connection string (optional)
    KORENET_EVENTBUS_TOPIC      - topic name (default korenet-runbook-control)
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from .auth import authenticate
from .envelope import canonical_sha256, sign_payload

KILL_MARKER = "KILLSWITCH_ENGAGED.json"


def _halt_control_plane() -> str:
    url = os.environ.get("KORENET_CONTROL_PLANE_URL", "").strip().rstrip("/")
    if not url:
        return "skipped (KORENET_CONTROL_PLANE_URL not set)"
    try:
        import urllib.request

        for path, body in (
            ("/api/apex-elite/autonomy/kill-switch", {"armed": True}),
        ):
            req = urllib.request.Request(
                f"{url}{path}", data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST",
            )
            resp = json.loads(urllib.request.urlopen(req, timeout=10).read().decode("utf-8"))
        systems = resp.get("systems_disarmed", {})
        return f"kill-switch engaged; disarmed {len(systems)} systems; autonomous_mode={resp.get('autonomous_mode')}"
    except Exception as exc:  # fail-closed: report but never abort the halt
        return f"error: {exc}"


def _emit_eventbus(halt: dict) -> str:
    conn = os.environ.get("KORENET_EVENTBUS_CONNECTION", "").strip()
    if not conn:
        return "skipped (KORENET_EVENTBUS_CONNECTION not set)"
    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        topic = os.environ.get("KORENET_EVENTBUS_TOPIC", "korenet-runbook-control")
        with ServiceBusClient.from_connection_string(conn) as client:
            with client.get_topic_sender(topic) as sender:
                sender.send_messages(ServiceBusMessage(json.dumps(halt)))
        return f"published to {topic}"
    except Exception as exc:  # fail-closed: report but never abort the halt
        return f"error: {exc}"


def main() -> None:
    parser = argparse.ArgumentParser(prog="korenet-killswitch")
    parser.add_argument("--reason", required=True)
    parser.add_argument("--key-name", default=None, help="Owner Key Vault key (optional; signs the halt)")
    parser.add_argument("--evidence-dir", default="deployments/sovereign_evidence")
    args = parser.parse_args()

    identity = authenticate()
    allowlist = {
        u.strip().lower()
        for u in os.environ.get("KORENET_OWNER_UPN_ALLOWLIST", "").split(",")
        if u.strip()
    }
    if not allowlist:
        print(json.dumps({"status": "FAILED", "error": "KORENET_OWNER_UPN_ALLOWLIST is empty - refusing"}))
        raise SystemExit(2)
    if identity["upn"] not in allowlist:
        print(json.dumps({"status": "FAILED", "error": f"{identity['upn']} is not a kill-switch authority"}))
        raise SystemExit(2)

    halt = {
        "event": "RUNBOOK_KILL_SWITCH_ENGAGED",
        "reason": args.reason,
        "engagedBy": identity["upn"],
        "entraOid": identity.get("oid", ""),
        "engagedAt": datetime.now(timezone.utc).isoformat(),
    }
    halt["haltSha256"] = canonical_sha256(halt)

    results = {"killMarker": None, "eventBus": None, "controlPlane": None, "signature": None}

    out_dir = Path(args.evidence_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        marker = out_dir / KILL_MARKER
        marker.write_text(json.dumps(halt, indent=2), encoding="utf-8")
        results["killMarker"] = str(marker)
    except Exception as exc:
        results["killMarker"] = f"error: {exc}"

    results["eventBus"] = _emit_eventbus(halt)

    results["controlPlane"] = _halt_control_plane()

    if args.key_name:
        try:
            envelope = sign_payload(halt, identity, args.key_name)
            sig_path = out_dir / f"killswitch-{halt['haltSha256'][:16]}.json"
            sig_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
            results["signature"] = str(sig_path)
        except Exception as exc:
            results["signature"] = f"error: {exc}"

    print(json.dumps({"status": "HALTED", "halt": halt, "paths": results}, indent=2))


if __name__ == "__main__":
    main()
