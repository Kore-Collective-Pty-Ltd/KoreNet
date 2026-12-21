#!/usr/bin/env python3
"""RB-SAS-SFTP-SUBMIT-001 - deliver an approved SAS RAW file to the SAS SFTP.

Does:
  * evaluate every gate before touching the network: kill switch, exact
    confirmation phrase, PNR preflight (armed, kill switch clear, not disabled),
    SAS_TRANSMISSION_ENABLED, provider-confirmed layout, non-synthetic manifest,
    RAW SHA-256 == manifest == approval, instruction fingerprint bound to the
    executionIntentObject, statement / beneficiary / mandate evidence files and
    a fully pinned SAS endpoint
  * claim durable idempotency, refuse duplicates and indeterminate priors
  * open a host-key-pinned, authenticated SFTP session and write the file once
    with exclusive-create (no overwrite), then read back size + SHA-256

Never does:
  * retry, replay, or resend after an ambiguous outcome (exit 3 = UNKNOWN)
  * run unpinned, anonymous, or with a degraded in-memory idempotency store
  * interpret SAS acknowledgements (see RB-SAS-PROCESSING-RECEIPT-001)

Exit codes: 0 delivered, 2 refused / duplicate, 3 UNKNOWN - reconcile manually.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


sas = _load("sas_runbooks", "korenet_infrastructure/services/sas_runbooks.py")
RUNBOOK_ID = sas.RUNBOOK_SUBMIT
EVIDENCE_DIR = sas.EVIDENCE_ROOT / "sas_sftp_submit"
REGISTER = EVIDENCE_DIR / "submissions.jsonl"


def _refuse(correlation_id: str, code: str, reason: str, payload=None) -> int:
    sas.emit_event(
        RUNBOOK_ID,
        correlation_id,
        "sas.submit.refused",
        severity="HIGH",
        topic=sas.ERROR_TOPICS["payment"],
        error_code=code,
        payload=dict(payload or {}, reason=reason),
    )
    print(f"FAIL-GATE: {reason}", file=sys.stderr)
    return sas.EXIT_GATE_REFUSED


def _artifacts(params: dict):
    raw_path = Path(str(params.get("rawFilePath") or ""))
    manifest_path = Path(str(params.get("manifestPath") or ""))
    if not raw_path.is_file() or not manifest_path.is_file():
        raise sas.SasRunbookError("rawFilePath and manifestPath must reference produced files")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if raw_path.name != manifest.get("fileName"):
        raise sas.SasRunbookError("rawFilePath name differs from manifest fileName")
    return raw_path.read_bytes(), manifest


def main(argv=None, *, pnr=None, guard_factory=None, sftp_opener=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--params-json")
    parser.add_argument("--params-file")
    parser.add_argument("--correlation-id")
    parser.add_argument("--confirmation-phrase", default="")
    parser.add_argument("--layout")
    parser.add_argument("--evidence-dir", default=str(EVIDENCE_DIR))
    args = parser.parse_args(argv)

    correlation_id = "uncorrelated"
    try:
        params = sas.load_params(args.params_json, args.params_file)
        correlation_id = sas.resolve_correlation_id(args.correlation_id, params)
        content, manifest = _artifacts(params)
        layout_path = args.layout or params.get("layoutPath")
        if not layout_path:
            layout_path = sas.default_layout_path(manifest.get("format", "raw"))
        layout = sas.load_layout(layout_path)
    except (sas.SasRunbookError, ValueError, OSError) as exc:
        return _refuse(correlation_id, type(exc).__name__, str(exc))

    phrase = args.confirmation_phrase or os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    try:
        pnr_result = (pnr or sas.default_pnr_preflight)()
    except Exception as exc:  # noqa: BLE001 - PNR failure is fail-closed
        pnr_result = {"ok": False, "reason": f"pnr-preflight-error: {type(exc).__name__}"}
    gates = sas.evaluate_submit_gates(
        params=params,
        raw_content=content,
        manifest=manifest,
        layout=layout,
        confirmation_phrase=phrase,
        pnr_result=pnr_result,
    )
    out_dir = Path(args.evidence_dir) / str(manifest.get("batchReference"))
    sas.write_evidence(out_dir, "gate-report.json", gates.to_dict())
    if not gates.passed:
        return _refuse(
            correlation_id,
            "SUBMIT_GATES_FAILED",
            "; ".join(f"{f['gate']}: {f['reason']}" for f in gates.failures),
            {"failedGates": [f["gate"] for f in gates.failures]},
        )

    payment_id = f"SAS:{manifest['batchReference']}:{manifest['instructionFingerprint']}"
    instruction = {
        "fileName": manifest["fileName"],
        "rawFileSha256": manifest["sha256"],
        "instructionFingerprint": manifest["instructionFingerprint"],
        "controlSumMinor": manifest["controlSumMinor"],
        "currency": manifest["currency"],
    }
    try:
        if guard_factory is not None:
            guard = guard_factory()
        else:
            idem = _load("payment_idempotency", "services/shared/payment_idempotency.py")
            guard = idem.PaymentGuard()
        config = sas.SasSftpConfig.from_env()
        sftp, transport = (sftp_opener or sas.open_pinned_sftp)(config, need_outbound=True)
    except sas.SasHostKeyMismatch as exc:
        sas.emit_event(
            RUNBOOK_ID,
            correlation_id,
            "sas.submit.host_key_mismatch",
            severity="CRITICAL",
            topic=sas.ERROR_TOPICS["vault"],
            error_code="HOST_KEY_MISMATCH",
            payload={"reason": str(exc), "suspectedInterception": True},
        )
        print(f"FAIL-GATE: {exc}", file=sys.stderr)
        return sas.EXIT_GATE_REFUSED
    except Exception as exc:  # noqa: BLE001 - nothing written yet; refuse
        return _refuse(correlation_id, type(exc).__name__, f"pre-transmission failure: {exc}")

    try:
        result = sas.submit_raw_file(
            sftp=sftp,
            config=config,
            file_name=manifest["fileName"],
            content=content,
            expected_sha256=manifest["sha256"],
            guard=guard,
            payment_id=payment_id,
            instruction=instruction,
        )
    except sas.SasRunbookError as exc:
        return _refuse(correlation_id, type(exc).__name__, str(exc))
    finally:
        for handle in (sftp, transport):
            close = getattr(handle, "close", None)
            if callable(close):
                close()

    record = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "recordedAtUtc": sas.utc_now(),
        "batchReference": manifest["batchReference"],
        "fileName": manifest["fileName"],
        "rawFileSha256": manifest["sha256"],
        "instructionFingerprint": manifest["instructionFingerprint"],
        "controlSumMinor": manifest["controlSumMinor"],
        "approvedBy": params["executionIntentObject"].get("approvedBy"),
        **result.to_dict(),
    }
    sas.append_register(Path(args.evidence_dir) / REGISTER.name, record)
    sas.write_evidence(out_dir, "submit-result.json", record)

    if result.status in ("DELIVERED", "DELIVERED_UNVERIFIED"):
        sas.emit_event(RUNBOOK_ID, correlation_id, "sas.submit.delivered", payload=record)
        return sas.EXIT_OK
    if result.status == "DUPLICATE":
        return _refuse(correlation_id, "DUPLICATE_SUBMISSION", result.detail, record)
    sas.emit_event(
        RUNBOOK_ID,
        correlation_id,
        "sas.submit.outcome_unknown",
        severity="CRITICAL",
        topic=sas.ERROR_TOPICS["payment"],
        error_code=result.status,
        payload=record,
    )
    print(f"UNKNOWN: {result.detail} - do not resend; run RB-SAS-SFTP-RECONCILE-001", file=sys.stderr)
    return sas.EXIT_UNKNOWN


if __name__ == "__main__":
    sys.exit(main())
