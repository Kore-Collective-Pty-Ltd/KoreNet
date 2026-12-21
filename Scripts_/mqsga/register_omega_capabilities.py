#!/usr/bin/env python3
"""Register OMEGA capabilities from OmegaCapabilityCatalogue.cs into
certification.omega_capabilities via MqsgaAuditService-adjacent
OmegaCertificationService.RegisterOmegaCapability.

Usage:
  python register_omega_capabilities.py <catalogue.json> [--dry-run]

catalogue.json: array of {id,name,scope,implemented_by,discovered,deps}
(extracted from KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs).

Existing capabilities are updated in place (descriptive fields only,
status untouched) — the RPC is idempotent.
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mqsga_certification_run import load_stubs, log, wait_for_port  # noqa: E402

GRPC_ENDPOINT = os.environ.get("MQSGA_GRPC_ENDPOINT", "localhost:8444")
CORRELATION_ID = os.environ.get(
    "MQSGA_CORRELATION_ID",
    "mqsga-catalogue-seed-" + time.strftime("%Y%m%d%H%M%S", time.gmtime()),
)
# Signed-caller credential for the certification boundary (F01). The caller
# identity must belong to the Assessors role set configured on the host via
# KORENET_CERT_ROLE_MAP; the proof is HMAC-SHA256 over caller+timestamp+nonce
# keyed by KORENET_CERT_CALLER_HMAC_KEY_B64.
CERT_CALLER = os.environ.get("MQSGA_CERT_CALLER", "")
CERT_HMAC_KEY_B64 = os.environ.get("MQSGA_CERT_HMAC_KEY_B64", "")


def signed_metadata():
    if not CERT_CALLER or not CERT_HMAC_KEY_B64:
        return None
    key = base64.b64decode(CERT_HMAC_KEY_B64)
    timestamp = datetime.now(timezone.utc).isoformat()
    nonce = uuid.uuid4().hex
    proof = hmac.new(
        key, (CERT_CALLER + timestamp + nonce).encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return (
        ("x-kore-caller", CERT_CALLER),
        ("x-kore-caller-timestamp", timestamp),
        ("x-kore-caller-nonce", nonce),
        ("x-kore-caller-proof", proof),
    )


def main():
    catalogue_path = sys.argv[1]
    dry_run = "--dry-run" in sys.argv
    entries = json.loads(Path(catalogue_path).read_text(encoding="utf-8"))

    host, _, port_s = GRPC_ENDPOINT.rpartition(":")
    if not wait_for_port(host or "localhost", int(port_s or "8444")):
        raise RuntimeError(f"gRPC endpoint {GRPC_ENDPOINT} not reachable")

    import grpc

    pb, pbg = load_stubs()
    channel = (
        grpc.secure_channel(GRPC_ENDPOINT, grpc.ssl_channel_credentials())
        if os.environ.get("MQSGA_GRPC_TLS", "").lower() in ("1", "true", "yes")
        else grpc.insecure_channel(GRPC_ENDPOINT)
    )
    stub = pbg.OmegaCertificationServiceStub(channel)
    metadata = signed_metadata()

    ok = failed = 0
    for e in entries:
        req = pb.RegisterOmegaCapabilityRequest(
            capability_id=e["id"],
            name=e["name"],
            scope="OMEGA",
            certification_scope=e["scope"],
            version="0.0.0-unverified",
            implementation_owner="kore-engineering",
            implemented_by=e.get("implemented_by") or "kore-engineering",
            source_repositories=json.dumps(e.get("discovered") or []),
            service_dependencies=json.dumps(e.get("deps") or []),
            infrastructure_dependencies="[]",
            api_contracts="[]",
            event_contracts="[]",
            database_dependencies="[]",
            security_requirements="[]",
            operational_requirements="[]",
            required_test_suites="[]",
            required_audit_controls="[]",
            correlation_id=CORRELATION_ID,
        )
        if dry_run:
            log(f"DRY {e['id']} {e['name']}")
            ok += 1
            continue
        try:
            resp = stub.RegisterOmegaCapability(req, timeout=60, metadata=metadata)
            log(f"{e['id']}: {resp.message}")
            ok += 1
        except Exception as exc:
            log(f"{e['id']}: ERROR {str(exc)[:200]}")
            failed += 1
    log(f"DONE registered={ok} failed={failed} correlation={CORRELATION_ID}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
