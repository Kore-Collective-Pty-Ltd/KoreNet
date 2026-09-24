"""Build controlled Standard Bank payroll handoff ZIPs without moving money.

The source CSVs are internal schedules, not certified ACB/BankservAfrica files.
Rows with unresolved or malformed bank details are excluded from candidates and
written to reason-coded hold files. The output is for bank-assisted review only.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import tempfile
import zipfile
from collections import Counter
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterable

try:
    from Scripts.document_delivery import publish_files
except ModuleNotFoundError:
    from document_delivery import publish_files


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "artifacts" / "payroll_eft_upload"
SAGE_SOURCE = ROOT / "artifacts" / "sage_import"
LEGACY_OUTPUT_ROOT = ROOT / "artifacts" / "standard-bank-payroll-packs"
OUTPUT_ROOT = LEGACY_OUTPUT_ROOT

PAYMENT_FILES = (
    "FINAL_ZAR_domestic_eft.csv",
    "FINAL_USD_international_swift.csv",
    "FINAL_GBP_international_swift.csv",
    "FINAL_EUR_international_swift.csv",
    "FINAL_CAD_international_swift.csv",
)
DOMESTIC_HEADER = (
    "BeneficiaryName",
    "AccountNumber",
    "BranchCode",
    "BankName",
    "Amount",
    "Currency",
    "Reference",
    "EmployeeId",
)
INTERNATIONAL_HEADER = (
    "BeneficiaryName",
    "AccountNumber",
    "IBAN",
    "SWIFT_BIC",
    "BankName",
    "Amount",
    "Currency",
    "Reference",
    "EmployeeId",
)
CONFIRMED_SHARED_ZAR_ACCOUNTS = {"10073707196", "1889976286"}
OPERATOR_EXCLUDED_BENEFICIARIES = {"danielsukuru"}


def read_rows(path: Path, expected_header: tuple[str, ...]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != expected_header:
            raise ValueError(
                f"Unexpected header in {path}: {reader.fieldnames!r}; "
                f"expected {list(expected_header)!r}"
            )
        return list(reader)


def write_rows(
    path: Path,
    header: tuple[str, ...],
    rows: Iterable[dict[str, str]],
    include_hold_reason: bool = False,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [*header]
    if include_hold_reason:
        fieldnames.append("HoldReason")
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def money(value: str) -> Decimal:
    amount = Decimal(value)
    if not amount.is_finite():
        raise ValueError(f"Non-finite amount: {value!r}")
    return amount.quantize(Decimal("0.01"))


def total(rows: Iterable[dict[str, str]]) -> Decimal:
    return sum((money(row["Amount"]) for row in rows), Decimal("0.00"))


def validate_roster_coverage(
    rows_by_file: dict[str, list[dict[str, str]]],
    expected_employee_count: int,
    explicitly_held_rows: Iterable[dict[str, str]] = (),
) -> None:
    employee_ids = {
        row["EmployeeId"].strip()
        for rows in (*rows_by_file.values(), list(explicitly_held_rows))
        for row in rows
        if row["EmployeeId"].strip()
        and normalized_name(row["BeneficiaryName"])
        not in OPERATOR_EXCLUDED_BENEFICIARIES
    }
    if len(employee_ids) != expected_employee_count:
        raise ValueError(
            "Payroll roster coverage mismatch: "
            f"expected {expected_employee_count} payable employees, "
            f"found {len(employee_ids)} unique non-excluded employee IDs"
        )


def normalized_name(value: str) -> str:
    return re.sub(r"[^a-z]", "", value.lower())


def row_reasons(
    row: dict[str, str],
    currency: str,
    account_counts: Counter[str],
    account_name_counts: Counter[tuple[str, str]],
    employee_counts: Counter[str],
) -> list[str]:
    reasons: list[str] = []
    account = row["AccountNumber"].strip()
    employee_id = row["EmployeeId"].strip()

    if normalized_name(row["BeneficiaryName"]) in OPERATOR_EXCLUDED_BENEFICIARIES:
        reasons.append("OPERATOR_EXCLUDED")

    try:
        if money(row["Amount"]) <= 0:
            reasons.append("AMOUNT_NOT_POSITIVE")
    except Exception:
        reasons.append("AMOUNT_INVALID")
    if not employee_id:
        reasons.append("EMPLOYEE_ID_MISSING")
    elif employee_counts[employee_id] != 1:
        reasons.append("EMPLOYEE_ID_NOT_UNIQUE")
    if not row["BeneficiaryName"].strip():
        reasons.append("BENEFICIARY_NAME_MISSING")
    if len(row["Reference"].strip()) > 20 or not row["Reference"].strip():
        reasons.append("REFERENCE_INVALID")

    if currency == "ZAR":
        if not re.fullmatch(r"\d+", account):
            reasons.append("ACCOUNT_NOT_NUMERIC")
        if not re.fullmatch(r"\d{6}", row["BranchCode"].strip()):
            reasons.append("BRANCH_CODE_NOT_6_DIGITS")
        if account_counts[account] > 1 and account not in CONFIRMED_SHARED_ZAR_ACCOUNTS:
            reasons.append("SHARED_ACCOUNT_NOT_CONFIRMED")
    else:
        bic = row["SWIFT_BIC"].strip().replace(" ", "").upper()
        if not account and not row["IBAN"].strip():
            reasons.append("ACCOUNT_AND_IBAN_MISSING")
        if not re.fullmatch(r"[A-Z0-9]{8}([A-Z0-9]{3})?", bic):
            reasons.append("BIC_NOT_8_OR_11_ALNUM")
        if account_counts[account] > 1:
            reasons.append("SHARED_ACCOUNT_NOT_CONFIRMED")

    account_name = (account, normalized_name(row["BeneficiaryName"]))
    if account_name_counts[account_name] > 1:
        reasons.append("DUPLICATE_ACCOUNT_AND_NAME")
    return sorted(set(reasons))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_checksums(directory: Path) -> None:
    checksum_path = directory / "04_CONTROLS" / "SHA256SUMS.txt"
    files = sorted(
        path
        for path in directory.rglob("*")
        if path.is_file() and path != checksum_path
    )
    lines = [f"{sha256(path)}  {path.relative_to(directory).as_posix()}" for path in files]
    checksum_path.parent.mkdir(parents=True, exist_ok=True)
    checksum_path.write_text("\n".join(lines) + "\n", encoding="ascii")


def write_zip(directory: Path) -> Path:
    archive = directory.with_suffix(".zip")
    archive.unlink(missing_ok=True)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as output:
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                output.write(path, path.relative_to(directory.parent))
    with zipfile.ZipFile(archive) as validation:
        if validation.testzip() is not None:
            raise ValueError(f"ZIP CRC validation failed: {archive}")
    return archive


def copy_required(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def build_execution_pack(
    output_date: str,
    output_root: Path | None = None,
    expected_employee_count: int | None = None,
) -> tuple[Path, dict[str, object]]:
    root = output_root or OUTPUT_ROOT
    pack = root / f"Standard_Bank_Assisted_Payroll_Pack_{output_date}"
    shutil.rmtree(pack, ignore_errors=True)
    candidate_dir = pack / "01_BANK_REVIEW_CANDIDATES"
    hold_dir = pack / "02_NOT_FOR_UPLOAD"
    review_dir = pack / "03_REVIEW_ONLY"
    controls_dir = pack / "04_CONTROLS"

    all_rows: dict[str, list[dict[str, str]]] = {}
    employee_counts: Counter[str] = Counter()
    for filename in PAYMENT_FILES:
        currency = filename.split("_")[1]
        header = DOMESTIC_HEADER if currency == "ZAR" else INTERNATIONAL_HEADER
        rows = read_rows(SOURCE / filename, header)
        all_rows[filename] = rows
        employee_counts.update(row["EmployeeId"].strip() for row in rows)

    if expected_employee_count is not None:
        explicitly_held_rows = read_rows(
            SOURCE / "HELD_ZAR_no_branch_code.csv",
            DOMESTIC_HEADER,
        )
        validate_roster_coverage(
            all_rows,
            expected_employee_count,
            explicitly_held_rows,
        )

    reconciliation: list[dict[str, str]] = []
    manifest_files: list[dict[str, object]] = []
    for filename, rows in all_rows.items():
        currency = filename.split("_")[1]
        header = DOMESTIC_HEADER if currency == "ZAR" else INTERNATIONAL_HEADER
        account_counts = Counter(row["AccountNumber"].strip() for row in rows)
        account_name_counts = Counter(
            (row["AccountNumber"].strip(), normalized_name(row["BeneficiaryName"]))
            for row in rows
        )
        candidates: list[dict[str, str]] = []
        holds: list[dict[str, str]] = []
        for row in rows:
            reasons = row_reasons(
                row, currency, account_counts, account_name_counts, employee_counts
            )
            if reasons:
                holds.append({**row, "HoldReason": ";".join(reasons)})
            else:
                candidates.append(row)

        candidate_name = filename.replace("FINAL_", "CANDIDATE_")
        write_rows(candidate_dir / candidate_name, header, candidates)
        if holds:
            hold_name = filename.replace("FINAL_", "HELD_")
            write_rows(hold_dir / hold_name, header, holds, include_hold_reason=True)

        original_total = total(rows)
        candidate_total = total(candidates)
        held_total = total(holds)
        reconciliation.append(
            {
                "Currency": currency,
                "OriginalFile": filename,
                "OriginalRows": str(len(rows)),
                "OriginalTotal": f"{original_total:.2f}",
                "CandidateFile": candidate_name,
                "CandidateRows": str(len(candidates)),
                "CandidateTotal": f"{candidate_total:.2f}",
                "HeldRows": str(len(holds)),
                "HeldTotal": f"{held_total:.2f}",
                "Reconciles": str(candidate_total + held_total == original_total).upper(),
            }
        )
        manifest_files.append(
            {
                "currency": currency,
                "candidateFile": f"01_BANK_REVIEW_CANDIDATES/{candidate_name}",
                "candidateRows": len(candidates),
                "candidateTotal": f"{candidate_total:.2f}",
                "heldRows": len(holds),
                "heldTotal": f"{held_total:.2f}",
            }
        )

    for filename in (
        "HELD_ZAR_no_branch_code.csv",
        "CONSULTANTS_staging.csv",
        "REMOVED_duplicate_enrolments.csv",
        "REVIEW_duplicate_accounts.csv",
        "REVIEW_name_conflicts.csv",
    ):
        copy_required(SOURCE / filename, hold_dir / f"SOURCE_{filename}")
    copy_required(
        SOURCE / "FINAL_STATUTORY_sars_uif_sdl.csv",
        review_dir / "REVIEW_ONLY_statutory_uif_sdl_paye_unresolved.csv",
    )

    controls_dir.mkdir(parents=True, exist_ok=True)
    with (controls_dir / "ORIGINAL_TO_CANDIDATE_RECONCILIATION.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(reconciliation[0]))
        writer.writeheader()
        writer.writerows(reconciliation)

    generated_at = datetime.now(timezone.utc).isoformat()
    manifest: dict[str, object] = {
        "packType": "STANDARD_BANK_ASSISTED_PAYROLL_HANDOFF",
        "generatedAtUtc": generated_at,
        "outputDate": output_date,
        "moneyMoved": False,
        "bankAccepted": False,
        "nativeAcbOrBankservAfricaFormat": False,
        "files": manifest_files,
    }
    (controls_dir / "CONTROL_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    control_lines = [
        "BANK VISIT CONTROL TOTALS - CANDIDATES FOR ASSISTED REVIEW ONLY",
        "",
        "Currency  Candidate rows       Candidate total  Held rows          Held total",
        "--------  --------------  --------------------  ---------  ------------------",
    ]
    for row in reconciliation:
        control_lines.append(
            f"{row['Currency']:<8}  {int(row['CandidateRows']):>14}  "
            f"{Decimal(row['CandidateTotal']):>20,.2f}  "
            f"{int(row['HeldRows']):>9}  {Decimal(row['HeldTotal']):>18,.2f}"
        )
    control_lines.extend(
        [
            "",
            "Do not add different currencies together.",
            "Candidate plus held rows reconcile exactly to each original FINAL file.",
            "Seven additional ZAR rows lacking branch codes were already outside the",
            "original FINAL_ZAR file and remain in 02_NOT_FOR_UPLOAD.",
            "",
            "These totals do not establish funding, bank acceptance, or execution.",
        ]
    )
    (controls_dir / "BANK_VISIT_CONTROL_TOTALS.txt").write_text(
        "\n".join(control_lines) + "\n", encoding="ascii"
    )
    (pack / "README_FIRST.txt").write_text(
        """STANDARD BANK ASSISTED PAYROLL HANDOFF - READ FIRST

STATUS
  These CSVs are controlled internal schedules for bank-assisted review.
  They are NOT certified native Standard Bank, ACB, or BankservAfrica files.
  No file in this pack proves bank acceptance, authorisation, settlement, or payment.

DO NOT AUTHORISE UNTIL
  1. Standard Bank confirms the required import layout and converts/accepts the data.
  2. The payroll period and value date are entered and approved by Finance.
  3. Cleared funding is evidenced for every currency batch.
  4. The bank's on-screen count, currency, and total exactly match CONTROL_MANIFEST.json.
  5. A separate bank authoriser reviews and authorises the batch.

FOLDER RULES
  01_BANK_REVIEW_CANDIDATES: validated schedules for bank review/import conversion.
  02_NOT_FOR_UPLOAD: unresolved or malformed rows; never upload or capture these.
  03_REVIEW_ONLY: calculations only; not a beneficiary payment file.
  04_CONTROLS: reconciliation, checklist, source-account note, manifest, checksums.

STATUTORY LIMITATION
  PAYE is unresolved. The statutory CSV is not EMP201-ready and does not contain a
  complete SARS beneficiary payment instruction. Do not submit or pay it as supplied.
""",
        encoding="ascii",
    )
    (controls_dir / "SOURCE_ACCOUNT_VERIFICATION_REQUIRED.txt").write_text(
        """SOURCE / DEBIT ACCOUNT - BANK VERIFICATION REQUIRED

Bank: Standard Bank
Account holder: MR BRYAN BW MAIDEN
Account number: 10277185279
Account type: Current
SWIFT: SBZAZAJJ

The source instructions contain three branch representations: 8105, 018105, and
051001. The available records do not establish which one Standard Bank requires for
this debit account and channel. Standard Bank must verify it before authorisation.
No current bank statement or cleared-funds evidence is included in this pack.
""",
        encoding="ascii",
    )
    (controls_dir / "AUTHORISATION_CHECKLIST.txt").write_text(
        """AUTHORISATION CHECKLIST - COMPLETE IN INK

Payroll period: __________________  Value date: __________________
Prepared by: _____________________  Date/time: __________________
Finance approver: ________________  Date/time: __________________
Bank authoriser: __________________  Date/time: __________________

[ ] Standard Bank confirmed the accepted file/import format.
[ ] Source account and branch representation were verified by Standard Bank.
[ ] Cleared-funds evidence was reviewed and attached outside this ZIP.
[ ] Every NOT_FOR_UPLOAD row remains excluded.
[ ] On-screen rows, currency, and total match CONTROL_MANIFEST.json exactly.
[ ] PAYE/statutory schedule was not treated as a payment instruction.
[ ] Preparer and bank authoriser are different people.

Bank batch/reference: __________________________________________
Bank validation result: ________________________________________
Exceptions/rejections: _________________________________________
""",
        encoding="ascii",
    )
    write_checksums(pack)
    return write_zip(pack), manifest


def build_support_pack(output_date: str, output_root: Path | None = None) -> Path:
    root = output_root or OUTPUT_ROOT
    pack = root / f"KoreNet_Payroll_Support_And_Audit_{output_date}"
    shutil.rmtree(pack, ignore_errors=True)
    source_dir = pack / "01_ORIGINAL_SOURCE_SCHEDULES"
    audit_dir = pack / "02_AUDIT_AND_HOLDS"
    sage_dir = pack / "03_SAGE_IMPORT_PREPARATION"
    procedure_dir = pack / "04_PROCEDURES"

    for filename in (*PAYMENT_FILES, "FINAL_STATUTORY_sars_uif_sdl.csv"):
        copy_required(SOURCE / filename, source_dir / filename)
    for filename in (
        "HELD_ZAR_no_branch_code.csv",
        "CONSULTANTS_staging.csv",
        "REMOVED_duplicate_enrolments.csv",
        "REVIEW_duplicate_accounts.csv",
        "REVIEW_name_conflicts.csv",
    ):
        copy_required(SOURCE / filename, audit_dir / filename)
    for filename in ("SAGE_employee_import.csv", "SAGE_gating_fields_required.csv"):
        copy_required(SAGE_SOURCE / filename, sage_dir / filename)
    for filename in ("RUNBOOK_PAYROLL_HANDOFF.txt", "RUNBOOK_CARDS_AND_SAGE_PAYMENTS.txt"):
        copy_required(SOURCE / filename, procedure_dir / filename)

    (pack / "README_FIRST_SUPPORT.txt").write_text(
        """PAYROLL SUPPORT AND AUDIT MATERIALS - NOT FOR BANK UPLOAD

This archive contains original schedules, exception files, Sage preparation data,
and human procedures. Nothing in it is a bank-native payment file or evidence that a
payment was accepted, authorised, settled, or credited.

Payslip PDFs are not included: the current workspace contains only a manifest whose
PDF paths no longer exist. Historical contract/payment-confirmation artifacts are not
included because they are unnecessary for bank upload and do not prove this pay run.

Use the separate Standard_Bank_Assisted_Payroll_Pack archive for bank review. Keep
this support archive with the payroll owner unless Standard Bank requests a specific
supporting record.
""",
        encoding="ascii",
    )
    checksums = []
    for path in sorted(pack.rglob("*")):
        if path.is_file():
            checksums.append(f"{sha256(path)}  {path.relative_to(pack).as_posix()}")
    (pack / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n", encoding="ascii")
    return write_zip(pack)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-date", default=date.today().isoformat())
    parser.add_argument(
        "--local-output-dir",
        type=Path,
        help="Explicitly retain generated files locally instead of publishing to SharePoint.",
    )
    parser.add_argument(
        "--include-support-pack",
        action="store_true",
        help="Also generate and publish the internal support/audit archive.",
    )
    parser.add_argument(
        "--expected-employee-count",
        type=int,
        required=True,
        help="Required unique payable roster count after explicit exclusions.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.output_date):
        raise ValueError("--output-date must use YYYY-MM-DD")
    if args.local_output_dir:
        output_root = args.local_output_dir.resolve()
        output_root.mkdir(parents=True, exist_ok=True)
        execution_zip, manifest = build_execution_pack(
            args.output_date,
            output_root,
            args.expected_employee_count,
        )
        generated = [execution_zip]
        if args.include_support_pack:
            generated.append(build_support_pack(args.output_date, output_root))
        print(json.dumps({
            "storage": "LOCAL_EXPLICIT",
            "generated": [str(path) for path in generated],
            "candidateFiles": manifest["files"],
        }, indent=2))
        return

    with tempfile.TemporaryDirectory(prefix="korenet-standard-bank-payroll-") as directory:
        output_root = Path(directory)
        execution_zip, manifest = build_execution_pack(
            args.output_date,
            output_root,
            args.expected_employee_count,
        )
        generated = [execution_zip]
        if args.include_support_pack:
            generated.append(build_support_pack(args.output_date, output_root))
        receipt = publish_files(
            generated,
            doc_type="pay_pack",
            sharepoint_folder=f"01 - Payment Packs/Payroll/{args.output_date}",
        )
        print(json.dumps({
            "storage": "SHAREPOINT",
            "receipt": json.loads(receipt.to_json()),
            "candidateFiles": manifest["files"],
        }, indent=2))


if __name__ == "__main__":
    main()