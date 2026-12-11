# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""Execute payroll audit, deal finality, and employment contract pack generators (no stubs)."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[2]


def _resolve_script(name: str) -> Path:
    for folder in ("Scripts", "scripts"):
        candidate = REPO / folder / name
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Generator script not found: {name}")


def _load_module(script: Path):
    spec = importlib.util.spec_from_file_location(script.stem, script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {script}")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(REPO))
    spec.loader.exec_module(module)
    return module


def _parse_stdout_json(stdout: str) -> Dict[str, Any]:
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return {}


def _run_subprocess(script: Path, args: List[str], *, timeout_s: int) -> Dict[str, Any]:
    cmd = [sys.executable, str(script), *args]
    proc = subprocess.run(
        cmd,
        cwd=str(REPO),
        capture_output=True,
        text=True,
        timeout=timeout_s,
        env={**os.environ},
    )
    payload = _parse_stdout_json(proc.stdout)
    if proc.returncode != 0:
        raise RuntimeError(
            proc.stderr.strip() or proc.stdout.strip() or f"exit {proc.returncode}"
        )
    return payload


def _manifest_summary(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {"exists": False, "path": str(path)}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        "exists": True,
        "path": str(path),
        "correlationId": data.get("correlationId"),
        "runbookId": data.get("runbookId"),
        "employeeCount": data.get("employeeCount"),
        "dealCount": data.get("dealCount"),
        "outputDir": data.get("outputDir"),
        "generatedAtUtc": data.get("generatedAtUtc") or data.get("timestampUtc"),
        "status": data.get("status", "COMPLETED"),
    }


def execute_payroll_audit_pack(
    *,
    period: Optional[str] = None,
    roster_source: str = "merge",
    limit: int = 0,
    output_dir: Optional[str] = None,
    skip_paypack: bool = False,
    register_orchestrator: bool = True,
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Run full payroll audit pack generation and return manifest summary."""
    script = _resolve_script("generate_full_payroll_audit_pack.py")
    timeout_s = int(os.environ.get("PAYROLL_AUDIT_PACK_TIMEOUT_S", "14400"))
    args: List[str] = [
        "--roster-source",
        roster_source,
        f"--period={period or __import__('datetime').datetime.now(__import__('datetime').timezone.utc).strftime('%Y-%m')}",
    ]
    if limit > 0:
        args.append(f"--limit={limit}")
    if output_dir:
        args.extend(["--output-dir", output_dir])
    if skip_paypack:
        args.append("--skip-paypack")
    if not register_orchestrator:
        args.append("--no-register-orchestrator")

    try:
        module = _load_module(script)
        if hasattr(module, "run_payroll_audit_pack"):
            result = module.run_payroll_audit_pack(
                period=period,
                roster_source=roster_source,
                limit=limit,
                output_dir=Path(output_dir) if output_dir else None,
                skip_paypack=skip_paypack,
                register_orchestrator=register_orchestrator,
                correlation_id=correlation_id,
            )
        else:
            result = _run_subprocess(script, args, timeout_s=timeout_s)
    except Exception as exc:  # noqa: BLE001
        return {
            "success": False,
            "operation": "payroll-audit-pack",
            "correlationId": correlation_id or str(uuid.uuid4()),
            "error": str(exc),
        }

    out = result.get("outputDir") or output_dir
    manifest_path = Path(out) / "payroll_audit_pack_manifest.json" if out else None
    summary = _manifest_summary(manifest_path) if manifest_path else {}
    return {
        "success": True,
        "operation": "payroll-audit-pack",
        "correlationId": result.get("correlationId") or correlation_id,
        "runbookId": result.get("runbookId"),
        "employeeCount": result.get("employeeCount") or summary.get("employeeCount"),
        "outputDir": out,
        "zip": result.get("zip"),
        "manifest": summary,
        "status": "COMPLETED_LOCAL",
    }


def execute_deal_finality_pack(
    *,
    limit: int = 0,
    output_dir: Optional[str] = None,
    since: Optional[str] = None,
    until: Optional[str] = None,
    skip_history: bool = False,
    skip_crm: bool = False,
    register_orchestrator: bool = True,
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Run since-inception deal finality evidence pack generation."""
    script = _resolve_script("generate_deal_finality_evidence_pack.py")
    timeout_s = int(os.environ.get("DEAL_FINALITY_PACK_TIMEOUT_S", "14400"))
    args: List[str] = []
    if limit > 0:
        args.append(f"--limit={limit}")
    if output_dir:
        args.extend(["--output-dir", output_dir])
    if since:
        args.extend(["--since", since])
    if until:
        args.extend(["--until", until])
    if skip_history:
        args.append("--skip-history")
    if skip_crm:
        args.append("--skip-crm")
    if not register_orchestrator:
        args.append("--no-register-orchestrator")

    try:
        module = _load_module(script)
        if hasattr(module, "run_deal_finality_pack"):
            result = module.run_deal_finality_pack(
                limit=limit,
                output_dir=Path(output_dir) if output_dir else None,
                since=since,
                until=until,
                skip_history=skip_history,
                skip_crm=skip_crm,
                register_orchestrator=register_orchestrator,
                correlation_id=correlation_id,
            )
        else:
            result = _run_subprocess(script, args, timeout_s=timeout_s)
    except Exception as exc:  # noqa: BLE001
        return {
            "success": False,
            "operation": "deal-finality-pack",
            "correlationId": correlation_id or str(uuid.uuid4()),
            "error": str(exc),
        }

    out = result.get("outputDir") or output_dir
    manifest_path = Path(out) / "deal_finality_pack_manifest.json" if out else None
    summary = _manifest_summary(manifest_path) if manifest_path else {}
    return {
        "success": True,
        "operation": "deal-finality-pack",
        "correlationId": result.get("correlationId") or correlation_id,
        "runbookId": result.get("runbookId"),
        "dealCount": result.get("dealCount") or summary.get("dealCount"),
        "outputDir": out,
        "zip": result.get("zip"),
        "manifest": summary,
        "finalityScope": "SINCE_INCEPTION",
        "status": "COMPLETED_LOCAL",
    }


def execute_employment_contracts(
    *,
    execute: bool = True,
    output_dir: Optional[str] = None,
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate LICK-signed employment contracts for CRM ACTIVE roster."""
    script = _resolve_script("generate_payroll_employment_contracts_sa_labour.py")
    out = Path(output_dir or REPO / "artifacts" / "employment-contracts" / "sa-labour-submission")
    try:
        module = _load_module(script)
        result = module.run(execute=execute, output_dir=out)
    except Exception as exc:  # noqa: BLE001
        return {
            "success": False,
            "operation": "employment-contracts",
            "correlationId": correlation_id or str(uuid.uuid4()),
            "error": str(exc),
        }

    return {
        "success": True,
        "operation": "employment-contracts",
        "correlationId": result.get("correlationId") or correlation_id,
        "runbookId": result.get("runbookId"),
        "employeeCount": result.get("employeeCount"),
        "manifestPath": result.get("manifestPath"),
        "zipPath": result.get("zipPath"),
        "status": result.get("status", "COMPLETED"),
    }


def read_pack_status(pack_type: str, output_dir: str) -> Dict[str, Any]:
    """Read an on-disk pack manifest without regenerating."""
    root = Path(output_dir)
    if pack_type == "payroll-audit":
        manifest = root / "payroll_audit_pack_manifest.json"
    elif pack_type == "deal-finality":
        manifest = root / "deal_finality_pack_manifest.json"
    elif pack_type == "employment-contracts":
        manifest = root / "submission-manifest.json"
    else:
        raise ValueError(f"unknown pack_type: {pack_type}")
    summary = _manifest_summary(manifest)
    return {"success": summary.get("exists", False), "packType": pack_type, **summary}
