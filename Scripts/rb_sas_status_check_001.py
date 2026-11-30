#!/usr/bin/env python3
"""RB-SAS-STATUS-CHECK-001 - read-only SAS payment status lookup over verified TLS.

Replaces the provider's `curl -sk https://<ip>/payment/<id>`, which disables
certificate checks. Does:
  * GET {SAS_STATUS_BASE_URL}/payment/{transactionId}
  * verify TLS either by a pinned leaf-certificate SHA-256
    (SAS_STATUS_TLS_CERT_SHA256, for the bare-IP self-signed endpoint) or by a
    CA chain with hostname checks (system store or SAS_STATUS_CA_BUNDLE)
  * write the response, its SHA-256 and the observed certificate digest under
    deployments/sovereign_evidence/sas_status_check/

Never does:
  * write anything to SAS, retry, or treat the provider's own status as
    settlement evidence (attestation=PROVIDER_SELF_REPORTED)

Exit codes: 0 response recorded, 2 refused (config / TLS / pin), 3 transport or non-2xx.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_sas():
    path = REPO_ROOT / "korenet_infrastructure" / "services" / "sas_runbooks.py"
    spec = importlib.util.spec_from_file_location("sas_runbooks", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["sas_runbooks"] = module
    spec.loader.exec_module(module)
    return module


sas = _load_sas()
RUNBOOK_ID = sas.RUNBOOK_STATUS
EVIDENCE_DIR = sas.EVIDENCE_ROOT / "sas_status_check"


def main(argv=None, *, connection_factory=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--params-json")
    parser.add_argument("--params-file")
    parser.add_argument("--correlation-id")
    parser.add_argument("--transaction-id")
    parser.add_argument("--evidence-dir", default=str(EVIDENCE_DIR))
    args = parser.parse_args(argv)

    correlation_id = "uncorrelated"
    try:
        params = sas.load_params(args.params_json, args.params_file)
        correlation_id = sas.resolve_correlation_id(args.correlation_id, params)
        transaction_id = str(args.transaction_id or params.get("transactionId") or "").strip()
        base_url = os.environ.get("SAS_STATUS_BASE_URL", "").strip()
        if not base_url:
            raise sas.SasConfigurationError("SAS_STATUS_BASE_URL is required")
        result = sas.fetch_sas_status(
            transaction_id,
            base_url=base_url,
            ca_bundle=os.environ.get("SAS_STATUS_CA_BUNDLE") or None,
            cert_sha256=os.environ.get("SAS_STATUS_TLS_CERT_SHA256") or None,
            connection_factory=connection_factory,
        )
    except (sas.SasConfigurationError, sas.SasHostKeyMismatch, ValueError) as exc:
        topic = sas.ERROR_TOPICS["vault" if isinstance(exc, sas.SasHostKeyMismatch) else "infrastructure"]
        sas.emit_event(
            RUNBOOK_ID,
            correlation_id,
            "sas.status.refused",
            severity="HIGH",
            topic=topic,
            error_code=type(exc).__name__,
            payload={"reason": str(exc)},
        )
        print(f"FAIL-GATE: {exc}", file=sys.stderr)
        return sas.EXIT_GATE_REFUSED
    except (sas.SasRunbookError, OSError) as exc:
        sas.emit_event(
            RUNBOOK_ID,
            correlation_id,
            "sas.status.unavailable",
            severity="MEDIUM",
            topic=sas.ERROR_TOPICS["infrastructure"],
            error_code=type(exc).__name__,
            payload={"reason": str(exc)},
        )
        print(f"UNAVAILABLE: {type(exc).__name__}: {exc}", file=sys.stderr)
        return sas.EXIT_UNKNOWN

    out_dir = Path(args.evidence_dir) / transaction_id
    stamp = result["observedAtUtc"].replace(":", "").replace("-", "")
    sas.write_evidence(out_dir, f"status-{stamp}.json", dict(result, correlationId=correlation_id))
    ok = 200 <= result["httpStatus"] < 300
    sas.emit_event(
        RUNBOOK_ID,
        correlation_id,
        "sas.status.observed" if ok else "sas.status.http_error",
        severity="INFO" if ok else "MEDIUM",
        topic=None if ok else sas.ERROR_TOPICS["infrastructure"],
        error_code=None if ok else f"HTTP_{result['httpStatus']}",
        payload={
            "transactionId": transaction_id,
            "httpStatus": result["httpStatus"],
            "tlsMode": result["tlsMode"],
            "bodySha256": result["bodySha256"],
            "attestation": result["attestation"],
            "evidenceDir": str(out_dir),
        },
    )
    return sas.EXIT_OK if ok else sas.EXIT_UNKNOWN


if __name__ == "__main__":
    sys.exit(main())
