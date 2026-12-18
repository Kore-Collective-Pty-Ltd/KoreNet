#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Consolidate payroll employee documents into one folder per fleet employee (250).

Merges best-available artifacts from payroll audit packs, emergency PayPacks,
employment-contract submissions, and new-employee packs. Does not invent files;
only links or copies what already exists in the repository.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]

DEFAULT_AUDIT_MANIFEST = (
    REPO / "artifacts" / "payroll-audit-pack" / "20260618_payrun_202606_full" / "payroll_audit_pack_manifest.json"
)
DEFAULT_ROSTER_NEW = REPO / "artifacts" / "emergency_payroll" / "roster-new-employees.json"
DEFAULT_CONTRACTS = REPO / "artifacts" / "employment-contracts" / "sa-labour-submission" / "contracts"
DEFAULT_OUTPUT = REPO / "artifacts" / "emergency_payroll" / "consolidated-payroll-documents-250"

EMP_ID_RE = re.compile(r"(EMP-\d+)$")
PAYSLIP_RE = re.compile(r"_Payslip\.(pdf|txt)$", re.I)
CONTRACT_RE = re.compile(r"_Employment_Contract\.pdf$|_employment_contract\.pdf$", re.I)
DOC_PATTERNS: Dict[str, Tuple[str, ...]] = {
    "proof_of_payment": ("Proof_of_Payment",),
    "transfer_slip": ("Transfer_Slip",),
    "mt910": ("MT910_Payroll_Credit_Confirmation", "MT910"),
    "mt950": ("MT950_Payroll_Statement", "MT950"),
    "eft_confirmation": ("EFT_Confirmation",),
    "full_pay_pack": ("Full_Pay_Pack",),
    "welcome_letter": ("Welcome_Letter",),
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _safe_folder_name(full_name: str, employee_id: str) -> str:
    base = re.sub(r"[^\w]+", "_", (full_name or "").strip())
    base = re.sub(r"_+", "_", base).strip("_") or employee_id
    return f"{base}_{employee_id}"


@dataclass
class EmployeeRosterEntry:
    employee_id: str
    full_name: str
    folder: str


@dataclass
class SourceFolder:
    path: Path
    priority: int
    label: str


@dataclass
class FileCandidate:
    path: Path
    category: str
    canonical_name: str
    ext_rank: int
    source_priority: int
    settled_rank: int


def load_roster_250(
    audit_manifest_path: Path,
    roster_new_path: Path,
) -> Dict[str, EmployeeRosterEntry]:
    roster: Dict[str, EmployeeRosterEntry] = {}
    if audit_manifest_path.is_file():
        manifest = _load_json(audit_manifest_path)
        for row in manifest.get("employees") or []:
            eid = str(row.get("employeeId") or "").strip()
            if not eid:
                continue
            roster[eid] = EmployeeRosterEntry(
                employee_id=eid,
                full_name=str(row.get("fullName") or eid),
                folder=str(row.get("folder") or _safe_folder_name(str(row.get("fullName") or eid), eid)),
            )
    if roster_new_path.is_file():
        data = _load_json(roster_new_path)
        for row in data.get("employees") or data.get("all_employees") or []:
            eid = str(row.get("beneficiaryId") or row.get("employeeId") or "").strip()
            if not eid or eid in roster:
                continue
            name = str(row.get("destinationAccountHolder") or row.get("name") or eid)
            roster[eid] = EmployeeRosterEntry(
                employee_id=eid,
                full_name=name,
                folder=_safe_folder_name(name, eid),
            )
    return dict(sorted(roster.items(), key=lambda kv: kv[0]))


def discover_source_roots(repo: Path) -> List[SourceFolder]:
    roots: List[SourceFolder] = []

    audit_full = repo / "artifacts" / "payroll-audit-pack" / "20260618_payrun_202606_full" / "payments"
    if audit_full.is_dir():
        roots.append(SourceFolder(audit_full, 1000, "payroll-audit-pack-full"))

    audit_partial = repo / "artifacts" / "payroll-audit-pack" / "20260618_payrun_202606" / "payments"
    if audit_partial.is_dir():
        roots.append(SourceFolder(audit_partial, 900, "payroll-audit-pack-partial"))

    ev_base = repo / "evidence" / "customer-visible-go-live" / "emergency_payroll"
    if ev_base.is_dir():
        for rb_dir in sorted(ev_base.iterdir()):
            if not rb_dir.is_dir() or not rb_dir.name.startswith("EPR-RB-"):
                continue
            pay_dir = rb_dir / "payments"
            if pay_dir.is_dir():
                stamp = rb_dir.name[8:22]  # YYYYMMDDHHMMSS
                try:
                    score = 500 + int(stamp[:8]) * 100 + int(stamp[8:14])
                except ValueError:
                    score = 500
                roots.append(SourceFolder(pay_dir, score, rb_dir.name))

    dep_base = repo / "deployments" / "sovereign_evidence" / "emergency_payroll"
    if dep_base.is_dir():
        for rb_dir in sorted(dep_base.iterdir()):
            if not rb_dir.is_dir() or not rb_dir.name.startswith("EPR-RB-"):
                continue
            pay_dir = rb_dir / "payments"
            if pay_dir.is_dir():
                stamp = rb_dir.name[8:22]
                try:
                    score = 450 + int(stamp[:8]) * 100 + int(stamp[8:14])
                except ValueError:
                    score = 450
                roots.append(SourceFolder(pay_dir, score, f"deployments/{rb_dir.name}"))

    nep_base = repo / "artifacts" / "emergency_payroll" / "new_employee_packs"
    if nep_base.is_dir():
        for pack in sorted(nep_base.iterdir()):
            if pack.is_dir() and pack.name.startswith("NEP-"):
                roots.append(SourceFolder(pack, 400, pack.name))

    return roots


def _employee_dirs_for_id(source: SourceFolder, entry: EmployeeRosterEntry) -> List[Path]:
    found: List[Path] = []
    root = source.path
    if not root.is_dir():
        return found

    direct = root / entry.folder
    if direct.is_dir():
        found.append(direct)

    for candidate in root.glob(f"*_{entry.employee_id}"):
        if candidate.is_dir() and candidate not in found:
            found.append(candidate)

    for candidate in root.glob(f"{entry.employee_id}_*"):
        if candidate.is_dir() and candidate not in found:
            found.append(candidate)

    return found


def _ext_rank(path: Path) -> int:
    ext = path.suffix.lower()
    return {".pdf": 3, ".json": 2, ".xml": 2, ".html": 1, ".txt": 1}.get(ext, 0)


def _settled_rank(folder: Path) -> int:
    pr = folder / "payment_record.json"
    if not pr.is_file():
        return 0
    try:
        data = _load_json(pr)
    except (json.JSONDecodeError, OSError):
        return 0
    status = str(data.get("status") or data.get("paymentStatus") or "").upper()
    if status == "SETTLED":
        return 10
    if status:
        return 5
    return 1


def _manifest_payslip_name(folder: Path) -> Optional[str]:
    manifest = folder / "manifest.json"
    if not manifest.is_file():
        return None
    try:
        data = _load_json(manifest)
    except (json.JSONDecodeError, OSError):
        return None
    payslip = data.get("payslip")
    if isinstance(payslip, str) and payslip.strip():
        return payslip.strip()
    return None


def _is_payslip_file(name: str, folder: Path) -> bool:
    if PAYSLIP_RE.search(name):
        return True
    manifest_name = _manifest_payslip_name(folder)
    if manifest_name and name == manifest_name:
        return True
    lower = name.lower()
    if not lower.endswith(".pdf"):
        return False
    if any(token in name for token in (
        "Employment_Contract",
        "employment_contract",
        "Transfer_Slip",
        "Proof_of_Payment",
        "MT910",
        "MT950",
        "EFT_Confirmation",
        "Full_Pay_Pack",
        "Welcome_Letter",
        "Settlement",
        "Reconciliation",
        "GPI_",
        "MT103",
        "EMP201",
        "Labour",
        "Finality",
        "Credit_Line",
        "Token",
        "Nostro",
        "Ledger",
        "Beneficiary_Statement",
        "Sender_Statement",
        "Proof_of_Submission",
        "PACS008",
    )):
        return False
    return True


def _collect_candidates(folder: Path, source: SourceFolder) -> List[FileCandidate]:
    candidates: List[FileCandidate] = []
    settled = _settled_rank(folder)

    for path in sorted(folder.iterdir()):
        if not path.is_file():
            continue
        name = path.name

        if name == "payment_record.json":
            candidates.append(
                FileCandidate(path, "payment_record", "payment_record.json", 3, source.priority, settled)
            )
            continue
        if name == "manifest.json":
            candidates.append(
                FileCandidate(path, "manifest", "manifest.json", 2, source.priority, settled)
            )
            continue
        if CONTRACT_RE.search(name):
            candidates.append(
                FileCandidate(path, "employment_contract", "employment_contract.pdf", 3, source.priority, settled)
            )
            continue
        if _is_payslip_file(name, folder):
            ext = path.suffix.lower()
            canonical = f"payslip{ext}" if ext else "payslip.bin"
            candidates.append(
                FileCandidate(path, "payslip", canonical, _ext_rank(path), source.priority, settled)
            )
            continue

        for category, prefixes in DOC_PATTERNS.items():
            if any(name.startswith(prefix) for prefix in prefixes):
                canonical = f"{category}{path.suffix.lower()}" if path.suffix else category
                candidates.append(
                    FileCandidate(
                        path,
                        category,
                        canonical,
                        _ext_rank(path),
                        source.priority,
                        settled,
                    )
                )
                break

    return candidates


def _batch_payslip_candidates(entry: EmployeeRosterEntry, repo: Path) -> List[FileCandidate]:
    """Runbook-level payslips live outside per-employee PayPack folders."""
    out: List[FileCandidate] = []
    ev_base = repo / "evidence" / "customer-visible-go-live" / "emergency_payroll"
    if not ev_base.is_dir():
        return out

    patterns = (
        f"payslip_{entry.employee_id}.txt",
        f"payslip_{entry.employee_id}.pdf",
        f"Payslip_{entry.employee_id}.pdf",
    )
    for rb_dir in sorted(ev_base.iterdir()):
        if not rb_dir.is_dir() or not rb_dir.name.startswith("EPR-RB-"):
            continue
        payslips_dir = rb_dir / "payslips"
        if not payslips_dir.is_dir():
            continue
        stamp = rb_dir.name[8:22]
        try:
            score = 480 + int(stamp[:8]) * 100 + int(stamp[8:14])
        except ValueError:
            score = 480
        for pattern in patterns:
            path = payslips_dir / pattern
            if not path.is_file():
                continue
            ext = path.suffix.lower()
            out.append(
                FileCandidate(
                    path,
                    "payslip",
                    f"payslip{ext}" if ext else "payslip.bin",
                    _ext_rank(path),
                    score,
                    8,
                )
            )
    return out


def _contract_candidates(contracts_dir: Path, entry: EmployeeRosterEntry) -> List[FileCandidate]:
    if not contracts_dir.is_dir():
        return []
    out: List[FileCandidate] = []
    patterns = (
        f"*_{entry.employee_id}_Employment_Contract.pdf",
        f"*_{entry.employee_id}_employment_contract.pdf",
        f"*{entry.employee_id}*contract*.pdf",
    )
    seen: set[str] = set()
    for pattern in patterns:
        for path in contracts_dir.glob(pattern):
            if not path.is_file() or path.name in seen:
                continue
            seen.add(path.name)
            out.append(
                FileCandidate(
                    path,
                    "employment_contract",
                    "employment_contract.pdf",
                    3,
                    950,
                    0,
                )
            )
    return out


def _pick_best(candidates: Iterable[FileCandidate]) -> Optional[FileCandidate]:
    ranked = sorted(
        candidates,
        key=lambda c: (c.settled_rank, c.ext_rank, c.source_priority, c.path.stat().st_mtime),
        reverse=True,
    )
    return ranked[0] if ranked else None


def _link_or_copy(src: Path, dest: Path, *, prefer_symlink: bool) -> str:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() or dest.is_symlink():
        dest.unlink()

    if prefer_symlink:
        try:
            os.symlink(src, dest)
            return "symlink"
        except OSError:
            pass

    shutil.copy2(src, dest)
    return "copy"


def _contract_exists_anywhere(entry: EmployeeRosterEntry, contracts_dir: Path, source_roots: List[SourceFolder]) -> bool:
    if _contract_candidates(contracts_dir, entry):
        return True
    for source in source_roots:
        for folder in _employee_dirs_for_id(source, entry):
            if any(CONTRACT_RE.search(p.name) for p in folder.iterdir() if p.is_file()):
                return True
    return False


def consolidate_employee(
    entry: EmployeeRosterEntry,
    source_roots: List[SourceFolder],
    contracts_dir: Path,
    output_dir: Path,
    *,
    prefer_symlink: bool,
    dry_run: bool,
) -> Dict[str, Any]:
    dest_folder = output_dir / entry.folder
    by_category: Dict[str, List[FileCandidate]] = {}
    source_folders: List[str] = []

    for source in source_roots:
        for folder in _employee_dirs_for_id(source, entry):
            source_folders.append(f"{source.label}:{folder.name}")
            for cand in _collect_candidates(folder, source):
                by_category.setdefault(cand.category, []).append(cand)

    for cand in _contract_candidates(contracts_dir, entry):
        by_category.setdefault("employment_contract", []).append(cand)

    for cand in _batch_payslip_candidates(entry, REPO):
        by_category.setdefault("payslip", []).append(cand)

    selected: Dict[str, Dict[str, Any]] = {}
    for category, cands in by_category.items():
        best = _pick_best(cands)
        if not best:
            continue
        rel_dest = dest_folder / best.canonical_name
        mode = "dry-run"
        if not dry_run:
            mode = _link_or_copy(best.path, rel_dest, prefer_symlink=prefer_symlink)
        selected[category] = {
            "canonicalName": best.canonical_name,
            "sourcePath": str(best.path.relative_to(REPO)).replace("\\", "/"),
            "sourceLabel": next((s.label for s in source_roots if best.path.is_relative_to(s.path) or str(best.path).startswith(str(s.path))), "contracts"),
            "linkMode": mode,
        }

    has_payslip = "payslip" in selected
    has_payment_record = "payment_record" in selected
    has_manifest = "manifest" in selected
    has_proof = any(k in selected for k in ("proof_of_payment", "transfer_slip", "mt910", "mt950", "eft_confirmation"))
    contract_expected = _contract_exists_anywhere(entry, contracts_dir, source_roots)
    has_contract = "employment_contract" in selected

    if not source_folders and not selected:
        population = "missing"
    elif has_payslip and (has_payment_record or has_manifest) and has_proof and (has_contract or not contract_expected):
        population = "full"
    else:
        population = "partial"

    missing: List[str] = []
    if not has_payslip:
        missing.append("payslip")
    if not has_payment_record and not has_manifest:
        missing.append("payment_record_or_manifest")
    if contract_expected and not has_contract:
        missing.append("employment_contract")
    if not has_proof:
        missing.append("payment_proof")

    employee_manifest = {
        "employeeId": entry.employee_id,
        "fullName": entry.full_name,
        "folder": entry.folder,
        "populationStatus": population,
        "missingCategories": missing,
        "sourceFolders": sorted(set(source_folders)),
        "documents": selected,
        "generatedAtUtc": _utc_now(),
    }

    if not dry_run:
        dest_folder.mkdir(parents=True, exist_ok=True)
        (dest_folder / "employee_manifest.json").write_text(
            json.dumps(employee_manifest, indent=2),
            encoding="utf-8",
        )

    return employee_manifest


def run_consolidation(
    *,
    output_dir: Path,
    audit_manifest_path: Path,
    roster_new_path: Path,
    contracts_dir: Path,
    prefer_symlink: bool,
    dry_run: bool,
) -> Dict[str, Any]:
    roster = load_roster_250(audit_manifest_path, roster_new_path)
    source_roots = discover_source_roots(REPO)

    if not dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)

    employees: List[Dict[str, Any]] = []
    stats = {"full": 0, "partial": 0, "missing": 0}

    for entry in roster.values():
        manifest = consolidate_employee(
            entry,
            source_roots,
            contracts_dir,
            output_dir,
            prefer_symlink=prefer_symlink,
            dry_run=dry_run,
        )
        employees.append(manifest)
        stats[manifest["populationStatus"]] += 1

    gaps = [
        {
            "employeeId": e["employeeId"],
            "fullName": e["fullName"],
            "folder": e["folder"],
            "populationStatus": e["populationStatus"],
            "missingCategories": e["missingCategories"],
        }
        for e in employees
        if e["populationStatus"] != "full"
    ]

    root_manifest = {
        "generatedAtUtc": _utc_now(),
        "expectedEmployeeCount": 250,
        "actualEmployeeCount": len(roster),
        "outputDir": str(output_dir.relative_to(REPO)).replace("\\", "/"),
        "rosterSources": {
            "auditManifest": str(audit_manifest_path.relative_to(REPO)).replace("\\", "/"),
            "rosterNewEmployees": str(roster_new_path.relative_to(REPO)).replace("\\", "/"),
            "folderNamingConvention": "{SanitizedFullName}_{EMP-ID}",
        },
        "documentSourcesScanned": [
            {"label": s.label, "path": str(s.path.relative_to(REPO)).replace("\\", "/"), "priority": s.priority}
            for s in source_roots
        ],
        "populationStats": stats,
        "missingOrPartialEmployees": gaps,
        "employees": employees,
    }

    if not dry_run:
        (output_dir / "CONSOLIDATION_MANIFEST.json").write_text(
            json.dumps(root_manifest, indent=2),
            encoding="utf-8",
        )

    return root_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output directory (default: {DEFAULT_OUTPUT.relative_to(REPO)})",
    )
    parser.add_argument("--audit-manifest", type=Path, default=DEFAULT_AUDIT_MANIFEST)
    parser.add_argument("--roster-new", type=Path, default=DEFAULT_ROSTER_NEW)
    parser.add_argument("--contracts-dir", type=Path, default=DEFAULT_CONTRACTS)
    parser.add_argument(
        "--copy",
        action="store_true",
        help="Always copy files instead of trying symlinks first",
    )
    parser.add_argument("--dry-run", action="store_true", help="Report only; do not write files")
    args = parser.parse_args()

    manifest = run_consolidation(
        output_dir=args.output.resolve(),
        audit_manifest_path=args.audit_manifest.resolve(),
        roster_new_path=args.roster_new.resolve(),
        contracts_dir=args.contracts_dir.resolve(),
        prefer_symlink=not args.copy,
        dry_run=args.dry_run,
    )

    summary = {
        "outputDir": manifest["outputDir"],
        "actualEmployeeCount": manifest["actualEmployeeCount"],
        "populationStats": manifest["populationStats"],
        "missingOrPartialCount": len(manifest["missingOrPartialEmployees"]),
        "missingEmployeeIds": [
            g["employeeId"]
            for g in manifest["missingOrPartialEmployees"]
            if g["populationStatus"] == "missing"
        ],
        "partialEmployeeIds": [
            g["employeeId"]
            for g in manifest["missingOrPartialEmployees"]
            if g["populationStatus"] == "partial"
        ],
    }
    print(json.dumps(summary, indent=2))

    if manifest["actualEmployeeCount"] != 250:
        print(
            f"WARNING: roster count is {manifest['actualEmployeeCount']}, expected 250",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
