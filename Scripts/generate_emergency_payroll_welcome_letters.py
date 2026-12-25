#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Backfill welcome letters + KoreOne card details into an existing emergency payroll evidence pack."""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.sovereign.emergency_payroll_crm import (  # noqa: E402
    EmergencyPayrollCrmClient,
    warmup_crm_payroll_auth,
)
from korenet_infrastructure.sovereign.emergency_payroll_welcome import (  # noqa: E402
    enrich_profile_with_cards,
    profile_from_roster_emp,
    write_welcome_letter_artifacts,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("generate_emergency_payroll_welcome_letters")


def _employee_id_from_folder(name: str) -> str:
    match = re.search(r"(EMP-\d+)$", name)
    return match.group(1) if match else ""


def _folder_name_for_employee(emp: dict) -> str:
    bid = str(emp.get("beneficiaryId") or emp.get("employee_id") or "UNKNOWN")
    holder = str(emp.get("destinationAccountHolder") or emp.get("full_name") or bid)
    safe = re.sub(r"[^\w\s\-().]", "", holder).strip().replace(" ", "_")
    safe = re.sub(r"_+", "_", safe)[:80] or bid
    return f"{safe}_{bid}"


def _write_welcome_for_employee(
    folder: Path,
    eid: str,
    profile: dict,
    *,
    update_manifest: bool = False,
) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    profile = enrich_profile_with_cards(profile, eid)
    docs = write_welcome_letter_artifacts(folder, profile, employee_id=eid)
    if update_manifest:
        manifest_path = folder / "manifest.json"
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["welcomeLetter"] = docs
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return docs


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate welcome letters for emergency payroll pack"
    )
    parser.add_argument(
        "--runbook-id",
        default="",
        help="Emergency payroll runbook / evidence folder name (optional with --all-crm)",
    )
    parser.add_argument(
        "--all-crm",
        action="store_true",
        help="Generate welcome letters for every ACTIVE CRM payroll employee",
    )
    parser.add_argument(
        "--only-not-in-payments",
        action="store_true",
        help="With --runbook-id: skip employees already under payments/",
    )
    parser.add_argument(
        "--output-subdir",
        default="welcome_letters",
        help="Subfolder under runbook or evidence root for --all-crm output (default: welcome_letters)",
    )
    parser.add_argument(
        "--evidence-root",
        default=os.environ.get(
            "KORENET_SOVEREIGN_EVIDENCE_DIR", "deployments/sovereign_evidence"
        ),
        help="Sovereign evidence root directory",
    )
    args = parser.parse_args()

    evidence_root = Path(args.evidence_root)
    warmup_crm_payroll_auth()
    crm = EmergencyPayrollCrmClient()

    if args.all_crm:
        roster = crm.fetch_payroll_roster_from_crm(payable_only=False)
        employees = roster.get("all_employees") or roster.get("employees") or []
        employee_ids = [
            str(e.get("beneficiaryId") or "")
            for e in employees
            if e.get("beneficiaryId")
        ]

        if crm.is_configured() and employee_ids:
            logger.info(
                "Provisioning KoreOne physical + virtual cards for %d CRM employees",
                len(employee_ids),
            )
            result = crm.provision_koreone_cards(employee_ids)
            logger.info(
                "CRM provision success=%s detail=%s",
                result.get("success"),
                result.get("detail", "OK"),
            )

        profiles: dict[str, dict] = {}
        for eid in employee_ids:
            prof = crm.fetch_employee_full_profile(eid) if crm.is_configured() else None
            if prof:
                profiles[eid] = prof

        emp_by_id = {
            str(e.get("beneficiaryId")): e for e in employees if e.get("beneficiaryId")
        }

        skip_in_payments: set[str] = set()
        pack_dir = None
        if args.runbook_id:
            pack_dir = evidence_root / "emergency_payroll" / args.runbook_id
            payments_dir = pack_dir / "payments"
            if args.only_not_in_payments and payments_dir.is_dir():
                for folder in payments_dir.iterdir():
                    eid = _employee_id_from_folder(folder.name)
                    if eid:
                        skip_in_payments.add(eid)
                logger.info(
                    "Skipping %d employees already in payments/", len(skip_in_payments)
                )
            out_root = pack_dir / args.output_subdir
        else:
            out_root = evidence_root / args.output_subdir

        written = 0
        index_rows: list[dict] = []
        for eid in employee_ids:
            if eid in skip_in_payments:
                continue
            emp = emp_by_id.get(eid, {"beneficiaryId": eid})
            folder = out_root / _folder_name_for_employee(emp)
            profile = profiles.get(eid) or profile_from_roster_emp(emp)
            docs = _write_welcome_for_employee(folder, eid, profile)
            written += 1
            index_rows.append(
                {
                    "employeeId": eid,
                    "name": emp.get("destinationAccountHolder") or emp.get("full_name"),
                    "folder": str(folder.relative_to(out_root)),
                    "welcomeLetter": docs,
                }
            )
            if written <= 5 or written == len(employee_ids) - len(skip_in_payments):
                logger.info("Wrote welcome pack for %s -> %s", eid, folder.name)
            elif written == 6:
                logger.info("... generating remaining welcome letters ...")

        index = {
            "mode": "all-crm",
            "runbookId": args.runbook_id or None,
            "outputRoot": str(out_root),
            "welcomeLettersWritten": written,
            "employees": index_rows,
        }
        out_root.mkdir(parents=True, exist_ok=True)
        (out_root / "WELCOME_LETTERS_INDEX.json").write_text(
            json.dumps(index, indent=2), encoding="utf-8"
        )
        if pack_dir:
            (pack_dir / "welcome_letters_summary.json").write_text(
                json.dumps(index, indent=2), encoding="utf-8"
            )
        logger.info("Done - %d welcome letter packs in %s", written, out_root)
        return 0

    if not args.runbook_id:
        parser.error("--runbook-id is required unless --all-crm is set")

    pack_dir = evidence_root / "emergency_payroll" / args.runbook_id
    payments_dir = pack_dir / "payments"
    if not payments_dir.is_dir():
        logger.error("Payments directory not found: %s", payments_dir)
        return 1

    warmup_crm_payroll_auth()
    crm = EmergencyPayrollCrmClient()

    folders = sorted(p for p in payments_dir.iterdir() if p.is_dir())
    employee_ids = [_employee_id_from_folder(p.name) for p in folders]
    employee_ids = [eid for eid in employee_ids if eid]

    if crm.is_configured() and employee_ids:
        logger.info(
            "Provisioning KoreOne physical + virtual cards for %d employees",
            len(employee_ids),
        )
        result = crm.provision_koreone_cards(employee_ids)
        logger.info("CRM provision: %s", result.get("detail", "OK"))

    profiles: dict[str, dict] = {}
    for eid in employee_ids:
        prof = crm.fetch_employee_full_profile(eid) if crm.is_configured() else None
        if prof:
            profiles[eid] = prof

    written = 0
    for folder in folders:
        eid = _employee_id_from_folder(folder.name)
        if not eid:
            logger.warning("Skip folder without EMP id: %s", folder.name)
            continue
        profile = profiles.get(eid) or profile_from_roster_emp({"beneficiaryId": eid})
        _write_welcome_for_employee(folder, eid, profile, update_manifest=True)
        written += 1
        profile = enrich_profile_with_cards(profile, eid)
        cards = profile.get("koreone_cards") or {}
        phys = cards.get("physical") or {}
        virt = cards.get("virtual") or {}
        logger.info(
            "%s | physical %s CVV %s exp %s | virtual %s CVV %s exp %s",
            eid,
            phys.get("card_number", "")[-4:],
            phys.get("card_cvv"),
            phys.get("card_expiry_display"),
            virt.get("card_number", "")[-4:],
            virt.get("card_cvv"),
            virt.get("card_expiry_display"),
        )

    summary = {
        "runbookId": args.runbook_id,
        "paymentsRoot": str(payments_dir),
        "welcomeLettersWritten": written,
    }
    (pack_dir / "welcome_letters_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    logger.info("Done - %d welcome letter packs written to %s", written, payments_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
