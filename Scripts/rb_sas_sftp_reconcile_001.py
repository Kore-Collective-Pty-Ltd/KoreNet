#!/usr/bin/env python3
"""RB-SAS-SFTP-RECONCILE-001 - read-only reconciliation of SAS submissions.

Does:
  * read the local submission register written by RB-SAS-SFTP-SUBMIT-001
  * for each entry, read the remote RAW file and acknowledgement files over a
    host-key-pinned SFTP session and classify the entry as CONSISTENT,
    REMOTE_MISMATCH, NO_REMOTE_EVIDENCE or NEEDS_MANUAL_RECONCILIATION
  * write a reconciliation report under deployments/sovereign_evidence/

Never does:
  * write, rename or delete anything remotely or in the register
  * resubmit, or clear an UNKNOWN / REMOTE_EXISTS outcome - those always stay
    NEEDS_MANUAL_RECONCILIATION for a human

Exit codes: 0 reconciled clean, 2 refused (config / pin), 3 breaks found.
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
RUNBOOK_ID = sas.RUNBOOK_RECONCILE
DEFAULT_REGISTER = sas.EVIDENCE_ROOT / "sas_sftp_submit" / "submissions.jsonl"
EVIDENCE_DIR = sas.EVIDENCE_ROOT / "sas_sftp_reconcile"
CLEAN = {"CONSISTENT"}


def main(argv=None, *, sftp_opener=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--params-json")
    parser.add_argument("--params-file")
    parser.add_argument("--correlation-id")
    parser.add_argument("--layout")
    parser.add_argument("--register", default=str(DEFAULT_REGISTER))
    parser.add_argument("--evidence-dir", default=str(EVIDENCE_DIR))
    args = parser.parse_args(argv)

    correlation_id = "uncorrelated"
    try:
        params = sas.load_params(args.params_json, args.params_file)
        correlation_id = sas.resolve_correlation_id(args.correlation_id, params)
        layout = sas.load_layout(args.layout or params.get("layoutPath"))
        records = sas.read_register(Path(params.get("registerPath") or args.register))
        batch = params.get("batchReference")
        if batch:
            records = [r for r in records if r.get("batchReference") == batch]
        if not records:
            raise sas.SasRunbookError("no submission register entries to reconcile")
        config = sas.SasSftpConfig.from_env()
        sftp, transport = (sftp_opener or sas.open_pinned_sftp)(config, need_outbound=True)
    except Exception as exc:  # noqa: BLE001 - observe-only; report and refuse
        is_pin = isinstance(exc, sas.SasHostKeyMismatch)
        sas.emit_event(
            RUNBOOK_ID,
            correlation_id,
            "sas.reconcile.refused",
            severity="CRITICAL" if is_pin else "MEDIUM",
            topic=sas.ERROR_TOPICS["vault" if is_pin else "infrastructure"],
            error_code=type(exc).__name__,
            payload={"reason": str(exc)},
        )
        print(f"FAIL-GATE: {exc}", file=sys.stderr)
        return sas.EXIT_GATE_REFUSED

    try:
        report = sas.reconcile_submissions(sftp=sftp, config=config, records=records, layout=layout)
    finally:
        for handle in (sftp, transport):
            close = getattr(handle, "close", None)
            if callable(close):
                close()

    report["correlationId"] = correlation_id
    stamp = report["observedAtUtc"].replace(":", "").replace("-", "")
    path = sas.write_evidence(Path(args.evidence_dir), f"reconcile-{stamp}.json", report)
    breaks = [e for e in report["entries"] if e.get("verdict", e.get("status")) not in CLEAN]
    sas.emit_event(
        RUNBOOK_ID,
        correlation_id,
        "sas.reconcile.breaks" if breaks else "sas.reconcile.clean",
        severity="HIGH" if breaks else "INFO",
        topic=sas.ERROR_TOPICS["settlement"] if breaks else None,
        error_code="SAS_RECONCILIATION_BREAK" if breaks else None,
        payload={"summary": report["summary"], "report": str(path), "breakCount": len(breaks)},
    )
    return sas.EXIT_UNKNOWN if breaks else sas.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
