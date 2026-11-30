#!/usr/bin/env python3
"""RB-SAS-RAW-FILE-PRODUCE-001 - build a deterministic SAS transfer file (RAW or JSON).

Does:
  * select the format: --format raw|json (or params.format), or the layout's
    own "format" when --layout / params.layoutPath is given
  * RAW: fixed-width ASCII (config/sas/raw-file-layout.v1.json)
  * JSON: transaction.json style UTF-8 (config/sas/transaction-json-layout.v1.json)
    with per-transaction on-chain {network, contractAddress, txHash} evidence
  * refuse floats, excess precision, overflow, control characters and duplicate txids
  * write the RAW file, a manifest (SHA-256, control sum, instruction
    fingerprint, masked accounts, txid -> file correlation) and unsigned
    receipt candidates under deployments/sovereign_evidence/sas_raw_file/

Never does:
  * transmit anything, open a network connection or move funds
  * round, truncate or transliterate a value
  * produce LIVE output from a layout the provider has not confirmed

Exit codes: 0 produced, 2 refused (validation / layout gate).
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
RUNBOOK_ID = sas.RUNBOOK_PRODUCE
EVIDENCE_DIR = sas.EVIDENCE_ROOT / "sas_raw_file"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--params-json")
    parser.add_argument("--params-file")
    parser.add_argument("--correlation-id")
    parser.add_argument("--layout", help="layout JSON path (overrides --format default)")
    parser.add_argument("--format", choices=sas.LAYOUT_FORMATS, help="raw (default) or json")
    parser.add_argument(
        "--live",
        action="store_true",
        help="require a provider-confirmed layout; otherwise output is marked synthetic",
    )
    parser.add_argument("--evidence-dir", default=str(EVIDENCE_DIR))
    args = parser.parse_args(argv)

    correlation_id = "uncorrelated"
    try:
        params = sas.load_params(args.params_json, args.params_file)
        correlation_id = sas.resolve_correlation_id(args.correlation_id, params)
        layout_path = args.layout or params.get("layoutPath")
        if not layout_path:
            layout_path = sas.default_layout_path(args.format or params.get("format") or "raw")
        layout = sas.load_layout(layout_path)
        live = bool(args.live or params.get("live") is True)
        raw = sas.produce_transfer_file(
            header=params.get("header") or {},
            instructions=params.get("instructions") or [],
            layout=layout,
            correlation_id=correlation_id,
            live=live,
        )
    except (sas.SasRunbookError, ValueError, OSError) as exc:
        sas.emit_event(
            RUNBOOK_ID,
            correlation_id,
            "sas.raw_file.refused",
            severity="HIGH",
            topic=sas.ERROR_TOPICS["payment"],
            error_code=type(exc).__name__,
            payload={"reason": str(exc)},
        )
        print(f"FAIL-GATE: {exc}", file=sys.stderr)
        return sas.EXIT_GATE_REFUSED

    out_dir = Path(args.evidence_dir) / raw.manifest["batchReference"]
    raw_path = sas.write_evidence(out_dir, raw.file_name, raw.content)
    manifest = dict(raw.manifest, rawFilePath=str(raw_path))
    sas.write_evidence(out_dir, "manifest.json", manifest)
    evidence = {
        "fileName": raw.file_name,
        "sha256": raw.sha256,
        "instructionFingerprint": manifest["instructionFingerprint"],
        "layoutId": manifest["layoutId"],
        "layoutVersion": manifest["layoutVersion"],
    }
    receipts = [
        sas.receipt_candidate(
            receipt_type,
            passed=True,
            evidence=dict(evidence, receiptBasis=receipt_type),
            correlation_id=correlation_id,
            issuer=RUNBOOK_ID,
            synthetic=manifest["synthetic"],
        )
        for receipt_type in ("ARTIFACT", "SHA256", "TXID", "TXID_FILE_CORRELATION")
    ]
    sas.write_evidence(out_dir, "receipt-candidates.json", receipts)
    sas.emit_event(
        RUNBOOK_ID,
        correlation_id,
        "sas.raw_file.produced",
        payload={
            "format": manifest["format"],
            "fileName": raw.file_name,
            "sha256": raw.sha256,
            "size": raw.size,
            "recordCount": manifest["recordCount"],
            "controlSumMinor": manifest["controlSumMinor"],
            "synthetic": manifest["synthetic"],
            "evidenceDir": str(out_dir),
        },
    )
    return sas.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
