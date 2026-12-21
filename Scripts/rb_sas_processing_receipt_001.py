#!/usr/bin/env python3
"""RB-SAS-PROCESSING-RECEIPT-001 - read-only SAS processing evidence.

Does:
  * open a host-key-pinned SFTP session and read (never write) the submitted
    RAW file and any acknowledgement files that match the layout patterns
  * report remote presence, size and SHA-256 integrity against the approved
    hash, plus SHA-256 of each acknowledgement file
  * map acknowledgements to SAS_RECEIVED / SAS_VALIDATED / SAS_PROCESSED only
    when the layout's acknowledgement convention is provider-CONFIRMED

Never does:
  * write, rename or delete anything remotely; transmit or move funds
  * guess an acknowledgement meaning - unconfirmed conventions stay UNINTERPRETED

Exit codes: 0 observed, 2 refused (config / pin / input).
"""

from __future__ import annotations

import argparse
import importlib.util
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
RUNBOOK_ID = sas.RUNBOOK_RECEIPT
EVIDENCE_DIR = sas.EVIDENCE_ROOT / "sas_processing_receipt"


def main(argv=None, *, sftp_opener=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--params-json")
    parser.add_argument("--params-file")
    parser.add_argument("--correlation-id")
    parser.add_argument("--layout")
    parser.add_argument("--evidence-dir", default=str(EVIDENCE_DIR))
    args = parser.parse_args(argv)

    correlation_id = "uncorrelated"
    try:
        params = sas.load_params(args.params_json, args.params_file)
        correlation_id = sas.resolve_correlation_id(args.correlation_id, params)
        layout_path = args.layout or params.get("layoutPath")
        if not layout_path:
            layout_path = sas.default_layout_path(params.get("format") or "raw")
        layout = sas.load_layout(layout_path)
        file_name = str(params.get("fileName") or "")
        expected = str(params.get("rawFileSha256") or "")
        if not file_name or not sas.is_sha256(expected):
            raise sas.SasRunbookError("fileName and rawFileSha256 are required")
        config = sas.SasSftpConfig.from_env()
        sftp, transport = (sftp_opener or sas.open_pinned_sftp)(config, need_outbound=True)
    except Exception as exc:  # noqa: BLE001 - observe-only; report and refuse
        is_pin = isinstance(exc, sas.SasHostKeyMismatch)
        sas.emit_event(
            RUNBOOK_ID,
            correlation_id,
            "sas.receipt.refused",
            severity="CRITICAL" if is_pin else "MEDIUM",
            topic=sas.ERROR_TOPICS["vault" if is_pin else "infrastructure"],
            error_code=type(exc).__name__,
            payload={"reason": str(exc)},
        )
        print(f"FAIL-GATE: {exc}", file=sys.stderr)
        return sas.EXIT_GATE_REFUSED

    try:
        result = sas.verify_processing(
            sftp=sftp, config=config, file_name=file_name, expected_sha256=expected, layout=layout
        )
    finally:
        for handle in (sftp, transport):
            close = getattr(handle, "close", None)
            if callable(close):
                close()

    result["correlationId"] = correlation_id
    synthetic = not sas.layout_is_confirmed(layout)
    receipts = [
        sas.receipt_candidate(
            "REMOTE_EXISTS",
            passed=result["outbound"].get("status") == "PRESENT",
            evidence={"fileName": file_name, "outbound": result["outbound"]},
            correlation_id=correlation_id,
            issuer=RUNBOOK_ID,
            synthetic=synthetic,
        ),
        sas.receipt_candidate(
            "REMOTE_SIZE_INTEGRITY",
            passed=result["outbound"].get("integrity") == "MATCH",
            evidence={"fileName": file_name, "outbound": result["outbound"]},
            correlation_id=correlation_id,
            issuer=RUNBOOK_ID,
            synthetic=synthetic,
        ),
    ]
    for stage, value in result["stages"].items():
        receipts.append(
            sas.receipt_candidate(
                stage,
                passed=value is True,
                evidence={
                    "fileName": file_name,
                    "acknowledgements": result["acknowledgements"],
                    "interpretation": result["acknowledgementInterpretation"],
                },
                correlation_id=correlation_id,
                issuer=RUNBOOK_ID,
                synthetic=synthetic,
            )
        )
    out_dir = Path(args.evidence_dir) / file_name.rsplit(".", 1)[0]
    sas.write_evidence(out_dir, "processing-evidence.json", result)
    sas.write_evidence(out_dir, "receipt-candidates.json", receipts)

    mismatch = result["outbound"].get("integrity") == "MISMATCH"
    sas.emit_event(
        RUNBOOK_ID,
        correlation_id,
        "sas.receipt.remote_mismatch" if mismatch else "sas.receipt.observed",
        severity="HIGH" if mismatch else "INFO",
        topic=sas.ERROR_TOPICS["settlement"] if mismatch else None,
        error_code="REMOTE_SHA256_MISMATCH" if mismatch else None,
        payload={
            "fileName": file_name,
            "outbound": result["outbound"],
            "acknowledgementCount": len(result["acknowledgements"]),
            "stages": result["stages"],
            "evidenceDir": str(out_dir),
        },
    )
    return sas.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
