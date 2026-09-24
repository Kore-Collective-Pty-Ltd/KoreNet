#!/usr/bin/env python3
"""Emergency payroll DRY-RUN simulator.

SIMULATION ONLY. This script does not move money. There is no live banking
rail wired into this module by design: rail "submission" is replaced by a
``SimulatedRail`` that returns synthetic acknowledgements, and document
generation runs the repository's synthetic doc path
(``PAYROLL_LIVE_BANK_DOCS=0``). It exists so an operator can review exactly
what a real emergency payroll run *would* do — rail routing, per-payment
funding validation, parallel isolated processing, audit trail, and the
Pay Pack + Payslip artifacts — without submitting anything to a bank.

Going live is intentionally NOT possible from here. A real run must go through
KoreNet's gated path (the runbook executor's confirmation phrase
``CONFIRM RUNBOOK EXECUTION: <runbookId>`` + the fail-closed PNR preflight gate
described in AGENTS.md, with KoreChain escrow and verified human approval),
operated by whoever owns treasury/payment authorization.

Hard rules modelled (routing):
  * USA employees        -> FEDWIRE
  * RSA employees        -> SA EFT (PASA permitted only for RSA)
  * all other employees  -> SWIFT MX (ISO 20022)
  * PASA crossing is rejected for any non-RSA beneficiary.

Usage:
    python -m scripts.emergency_payroll_dry_run \
        --schedule scripts/sample_emergency_payroll_schedule.json \
        --output-dir docs/emergency_payroll_dryrun \
        --confirmation-phrase "EXECUTE APPROVED EMERGENCY PAYROLL NOW"
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign.emergency_payroll_paypack import (
    PAYPACK_VERSION,
    _mask_account,
    write_payment_folder,
)
from korenet_infrastructure.sovereign.emergency_payroll_rails import is_south_african

# --- Locked simulation policy --------------------------------------------------

EXECUTION_MODE = "SIMULATION"  # no live rail exists in this module, by design
CONFIRMATION_PHRASE = "EXECUTE APPROVED EMERGENCY PAYROLL NOW"
PURPOSE_CODE = "Sovereign Payroll / Salary"
VALUE_DATE_POLICY = "T+0"
DEFAULT_TAX_RATE = Decimal("0.50")  # 50% of NETT, per the run parameters

RAIL_FEDWIRE = "FEDWIRE"
RAIL_SA_EFT = "SA_EFT"
RAIL_SWIFT_MX = "SWIFT_MX"

US_COUNTRY_CODES = frozenset({"US", "USA", "UNITED STATES", "UNITED STATES OF AMERICA"})
ZA_COUNTRY_CODES = frozenset({"ZA", "ZAF", "RSA", "SOUTH AFRICA"})

# rail -> the synthetic doc-generator rail hint understood by write_payment_folder
_DOC_RAIL_HINT = {
    RAIL_FEDWIRE: "SWIFTMX",  # USD RTGS modelled via the ISO 20022 synthetic pack
    RAIL_SWIFT_MX: "SWIFTMX",
    RAIL_SA_EFT: "SAMOS",
}


class RailPolicyError(ValueError):
    """Raised when a beneficiary violates a hard rail-enforcement rule."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _money(value: Any) -> Decimal:
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"invalid monetary value: {value!r}") from exc


# --- Simulated treasury + rail -------------------------------------------------


class SimulatedTreasury:
    """Thread-safe in-memory funding ledger. No fallback accounts."""

    def __init__(self, source_name: str, source_ref: str, opening_balance: Decimal):
        self.source_name = source_name
        self.source_ref = source_ref
        self._balance = opening_balance
        self._lock = threading.Lock()

    def reserve(self, amount: Decimal) -> bool:
        """Validate + debit funding for a single payment, atomically."""
        with self._lock:
            if amount <= self._balance:
                self._balance -= amount
                return True
            return False

    @property
    def balance(self) -> Decimal:
        with self._lock:
            return self._balance


class SimulatedRail:
    """Stand-in for a banking rail. Returns a synthetic ACK; sends nothing."""

    @staticmethod
    def submit(rail: str, idempotency_key: str) -> Dict[str, str]:
        return {
            "mode": EXECUTION_MODE,
            "rail": rail,
            "status": "ACK",
            "bank_reference": f"SIM-{rail}-{uuid.uuid4().hex[:12].upper()}",
            "uetr": uuid.uuid4().hex + uuid.uuid4().hex[:4],
            "idempotency_key": idempotency_key,
            "value_date": VALUE_DATE_POLICY,
            "posted_at_utc": _utc_now(),
        }


# --- Routing -------------------------------------------------------------------


def classify_rail(emp: Dict[str, Any]) -> str:
    """Resolve the execution rail from the hard rules, fail-closed on bad PASA."""
    country = str(emp.get("country", "")).strip().upper()
    hint = str(emp.get("rail", "")).strip().upper()
    pasa_requested = "PASA" in hint or bool(emp.get("pasa"))

    if country in US_COUNTRY_CODES:
        rail = RAIL_FEDWIRE
    elif country in ZA_COUNTRY_CODES or is_south_african(emp):
        rail = RAIL_SA_EFT
    else:
        rail = RAIL_SWIFT_MX

    if pasa_requested and rail != RAIL_SA_EFT:
        raise RailPolicyError(
            f"PASA crossing requested for non-RSA beneficiary "
            f"{emp.get('beneficiaryId')!r} (country={country or 'UNKNOWN'}); "
            "PASA is permitted only for RSA employees."
        )
    return rail


# --- Per-payment processing ----------------------------------------------------


@dataclass
class PaymentOutcome:
    beneficiary_id: str
    employee_name: str
    country: str
    currency: str
    rail: str
    nett: str
    tax: str
    funding_required: str
    status: str
    idempotency_key: str
    masked_account: str = ""
    bank_reference: str = ""
    uetr: str = ""
    pack_folder: str = ""
    error: str = ""
    audit_lines: List[Dict[str, str]] = field(default_factory=list)


@dataclass
class RunContext:
    treasury: SimulatedTreasury
    tax_rate: Decimal
    output_dir: Path
    period_label: str
    primary_entity: str
    primary_vault: str
    corridor_vault: str
    result: SimpleNamespace
    generate_docs: bool


def _idempotency_key(emp: Dict[str, Any], run_id: str) -> str:
    raw = f"{run_id}:{emp.get('beneficiaryId')}:{emp.get('nett')}:{emp.get('currency')}"
    return f"IDEM-{uuid.uuid5(uuid.NAMESPACE_OID, raw).hex.upper()}"


def process_payment(
    emp: Dict[str, Any], ctx: RunContext, run_id: str
) -> PaymentOutcome:
    """Process one payment in isolation. Never raises; failures are contained."""
    bid = str(emp.get("beneficiaryId", "")) or "UNKNOWN"
    name = str(emp.get("destinationAccountHolder", "")) or bid
    country = str(emp.get("country", "")).strip().upper()
    currency = str(emp.get("currency", "USD")).strip().upper()
    idem = _idempotency_key(emp, run_id)
    account = str(emp.get("bankAccountNumber") or emp.get("destinationIban") or "")

    outcome = PaymentOutcome(
        beneficiary_id=bid,
        employee_name=name,
        country=country,
        currency=currency,
        rail="",
        nett="0.00",
        tax="0.00",
        funding_required="0.00",
        status="NEW",
        idempotency_key=idem,
        masked_account=_mask_account(account) if account else "",
    )

    def audit(stage: str, detail: str) -> None:
        outcome.audit_lines.append(
            {"ts": _utc_now(), "beneficiaryId": bid, "stage": stage, "detail": detail}
        )

    try:
        nett = _money(emp.get("nett", emp.get("amount", 0)))
        tax = (nett * ctx.tax_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        funding_required = nett + tax
        outcome.nett = f"{nett:.2f}"
        outcome.tax = f"{tax:.2f}"
        outcome.funding_required = f"{funding_required:.2f}"

        rail = classify_rail(emp)
        outcome.rail = rail
        audit(
            "ROUTING",
            f"rail={rail} purpose='{PURPOSE_CODE}' value_date={VALUE_DATE_POLICY}",
        )

        funded = ctx.treasury.reserve(funding_required)
        if not funded:
            outcome.status = "FUNDING_DECLINED"
            audit(
                "FUNDING",
                f"declined: required {currency} {funding_required:.2f} (nett+tax) "
                f"exceeds available {ctx.treasury.source_name} balance; no fallback",
            )
            return outcome
        audit(
            "FUNDING",
            f"validated+reserved {currency} {funding_required:.2f} "
            f"(nett {nett:.2f} + tax {tax:.2f}) from {ctx.treasury.source_name}",
        )

        ack = SimulatedRail.submit(rail, idem)
        outcome.bank_reference = ack["bank_reference"]
        outcome.uetr = ack["uetr"]
        audit(
            "RAIL_SUBMIT",
            f"[SIMULATION] {rail} ACK ref={ack['bank_reference']} uetr={ack['uetr']}",
        )

        if ctx.generate_docs:
            outcome.pack_folder = _generate_documents(emp, rail, nett, tax, ctx)
            audit("DOCS", f"pay pack + payslip generated at {outcome.pack_folder}")

        outcome.status = "SIMULATED_SETTLED"
        audit(
            "SETTLE",
            f"[SIMULATION] posted independently; value_date={VALUE_DATE_POLICY}; no funds moved",
        )
    except RailPolicyError as exc:
        outcome.status = "POLICY_REJECTED"
        outcome.error = str(exc)
        audit("POLICY_REJECTED", str(exc))
    except Exception as exc:  # isolate: one payment failing must not affect others
        outcome.status = "ERROR"
        outcome.error = f"{type(exc).__name__}: {exc}"
        audit("ERROR", outcome.error)
    return outcome


def _generate_documents(
    emp: Dict[str, Any], rail: str, nett: Decimal, tax: Decimal, ctx: RunContext
) -> str:
    """Generate the synthetic Pay Pack + Payslip folder for one employee."""
    payments_root = ctx.output_dir / "payments"
    payments_root.mkdir(parents=True, exist_ok=True)

    doc_emp = dict(emp)
    doc_emp["amount"] = float(nett)  # payslip shows employee NETT receipt
    doc_emp["rail"] = _DOC_RAIL_HINT.get(rail, "SWIFTMX")
    doc_emp["taxLineAmount"] = float(tax)
    doc_emp["railClassification"] = rail
    doc_emp["purposeCode"] = PURPOSE_CODE

    safe_name = (
        "".join(
            c
            for c in str(emp.get("destinationAccountHolder", "Beneficiary"))
            if c.isalnum() or c in (" ", "_", "-")
        )
        .strip()
        .replace(" ", "_")[:56]
        or "Beneficiary"
    )
    folder_name = f"{safe_name}_{emp.get('beneficiaryId', 'UNKNOWN')}"

    folder = write_payment_folder(
        payments_root=payments_root,
        folder_name=folder_name,
        emp=doc_emp,
        pay={
            "status": "SIMULATED",
            "rail": doc_emp["rail"],
            "railClassification": rail,
            "eft_reference": f"SIM-{rail}",
            "bank_ack": "SIMULATED-ACK",
            "nett": f"{nett:.2f}",
            "tax_line": f"{tax:.2f}",
        },
        result=ctx.result,
        primary_entity=ctx.primary_entity,
        primary_account=ctx.treasury.source_ref,
        primary_vault=ctx.primary_vault,
        corridor_vault=ctx.corridor_vault,
        # PAYROLL_LIVE_BANK_DOCS=0 forces the synthetic (no-bank-call) doc path.
        env={"PAYROLL_LIVE_BANK_DOCS": "0", "PAYROLL_WELCOME_LETTERS": "0"},
    )
    return folder


# --- Orchestration -------------------------------------------------------------


def run_dry_run(schedule: Dict[str, Any], args: argparse.Namespace) -> int:
    employees: List[Dict[str, Any]] = [
        e for e in schedule.get("employees", []) if e.get("payable", True)
    ]
    if not employees:
        print("No payable employees in schedule. Nothing to simulate.", file=sys.stderr)
        return 1

    funding = schedule.get("funding", {})
    run_id = f"EPR-DRYRUN-{uuid.uuid4().hex[:10].upper()}"
    output_dir = Path(args.output_dir) / run_id
    output_dir.mkdir(parents=True, exist_ok=True)

    treasury = SimulatedTreasury(
        source_name=str(funding.get("source_name", "Morgan Stanley Treasury")),
        source_ref=str(funding.get("source_account_ref", "SIM-MS-TREASURY-0000")),
        opening_balance=_money(args.treasury_balance),
    )
    ctx = RunContext(
        treasury=treasury,
        tax_rate=Decimal(str(args.tax_rate)),
        output_dir=output_dir,
        period_label=str(schedule.get("period_label", _utc_now())),
        primary_entity=str(args.entity),
        primary_vault=str(funding.get("primary_vault", "SIM-VAULT-PAYROLL")),
        corridor_vault=str(funding.get("corridor_vault", "SIM-VAULT-CORRIDOR")),
        result=SimpleNamespace(
            runbook_id=run_id,
            audit_reference=f"AUD-{run_id}",
            korechain_anchor=f"SIM-ANCHOR-{run_id}",
            pasa_batch_reference=f"SIM-PASA-{run_id}",
            iban_amd_batch_reference=f"SIM-IBAN-{run_id}",
            swift_mx_batch_reference=f"SIM-SWIFT-{run_id}",
        ),
        generate_docs=not args.no_docs,
    )

    _print_banner(run_id, treasury, ctx, len(employees), args)

    outcomes: List[PaymentOutcome] = []
    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        futures = {
            pool.submit(process_payment, emp, ctx, run_id): emp for emp in employees
        }
        for fut in as_completed(futures):
            outcome = fut.result()
            outcomes.append(outcome)
            _print_payment_line(outcome)

    return _finalize(run_id, outcomes, treasury, output_dir)


def _print_banner(
    run_id: str,
    treasury: SimulatedTreasury,
    ctx: RunContext,
    count: int,
    args: argparse.Namespace,
) -> None:
    bar = "=" * 78
    print(bar)
    print("  EMERGENCY PAYROLL — DRY RUN (SIMULATION)  ***  NO FUNDS WILL MOVE  ***")
    print(bar)
    print(f"  Run ID            : {run_id}")
    print(f"  Mode              : {EXECUTION_MODE}")
    print(f"  Funding source    : {treasury.source_name} ({treasury.source_ref})")
    print(f"  Opening balance   : {treasury.balance:.2f}  (no fallback accounts)")
    print(f"  Employees         : {count}")
    print(
        f"  Tax line          : {ctx.tax_rate * 100:.0f}% of NETT (separate auditable line)"
    )
    print(f"  Purpose code      : {PURPOSE_CODE}")
    print(f"  Value date        : {VALUE_DATE_POLICY}")
    print(f"  Concurrency       : {args.concurrency} (parallel, isolated)")
    print(f"  Pay Pack version  : {PAYPACK_VERSION}")
    print(f"  Output dir        : {ctx.output_dir}")
    print(bar)


def _print_payment_line(o: PaymentOutcome) -> None:
    print(
        f"  [{o.status:<17}] {o.beneficiary_id:<16} {o.employee_name[:24]:<24} "
        f"{o.rail or '-':<8} {o.currency} nett={o.nett} tax={o.tax} "
        f"acct={o.masked_account or '-'} ref={o.bank_reference or '-'}"
        + (f"  ERROR: {o.error}" if o.error else "")
    )


def _finalize(
    run_id: str,
    outcomes: List[PaymentOutcome],
    treasury: SimulatedTreasury,
    output_dir: Path,
) -> int:
    settled = [o for o in outcomes if o.status == "SIMULATED_SETTLED"]
    declined = [o for o in outcomes if o.status == "FUNDING_DECLINED"]
    rejected = [o for o in outcomes if o.status == "POLICY_REJECTED"]
    errored = [o for o in outcomes if o.status == "ERROR"]

    audit_path = output_dir / "audit_log.jsonl"
    with audit_path.open("w", encoding="utf-8") as fh:
        header = {
            "ts": _utc_now(),
            "event": "RUN_HEADER",
            "runId": run_id,
            "mode": EXECUTION_MODE,
            "note": "SIMULATION — no banking rail contacted, no funds moved",
        }
        fh.write(json.dumps(header) + "\n")
        for o in outcomes:
            for line in o.audit_lines:
                fh.write(json.dumps(line) + "\n")

    summary = {
        "runId": run_id,
        "mode": EXECUTION_MODE,
        "generatedAtUtc": _utc_now(),
        "fundingSource": treasury.source_name,
        "residualBalance": f"{treasury.balance:.2f}",
        "counts": {
            "total": len(outcomes),
            "simulatedSettled": len(settled),
            "fundingDeclined": len(declined),
            "policyRejected": len(rejected),
            "errored": len(errored),
        },
        "payments": [
            {k: v for k, v in asdict(o).items() if k != "audit_lines"} for o in outcomes
        ],
    }
    summary_path = output_dir / "execution_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    bar = "=" * 78
    print(bar)
    print(
        f"  SIMULATION COMPLETE: {len(settled)} simulated-settled, "
        f"{len(declined)} funding-declined, {len(rejected)} policy-rejected, "
        f"{len(errored)} errored"
    )
    print(f"  Residual {treasury.source_name} balance: {treasury.balance:.2f}")
    print(f"  Audit log : {audit_path}")
    print(f"  Summary   : {summary_path}")
    print("  Reminder  : no funds moved. Live execution must go through KoreNet's")
    print("              gated runbook path (confirmation phrase + PNR preflight +")
    print("              KoreChain escrow + verified human approval).")
    print(bar)

    # Non-zero exit only on unexpected errors; declined/rejected are valid controls.
    return 1 if errored else 0


def _gate(args: argparse.Namespace) -> bool:
    """Confirmation gate. Even in simulation we model the exact-phrase control."""
    phrase = args.confirmation_phrase
    if phrase is None:
        try:
            phrase = input(
                f"Type the exact phrase to run the SIMULATION "
                f'("{CONFIRMATION_PHRASE}"): '
            )
        except EOFError:
            phrase = ""
    if phrase != CONFIRMATION_PHRASE:
        print(
            "Confirmation phrase mismatch — aborting (no simulation performed).",
            file=sys.stderr,
        )
        return False
    return True


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Emergency payroll DRY-RUN simulator (submits nothing).",
    )
    p.add_argument(
        "--schedule",
        default="scripts/sample_emergency_payroll_schedule.json",
        help="Path to the payroll schedule JSON (default: bundled synthetic sample).",
    )
    p.add_argument(
        "--output-dir",
        default="docs/emergency_payroll_dryrun",
        help="Directory for simulated artifacts (pay packs, payslips, audit log).",
    )
    p.add_argument(
        "--treasury-balance",
        default="100000000.00",
        help="Simulated opening balance for the funding treasury.",
    )
    p.add_argument(
        "--tax-rate",
        type=float,
        default=float(DEFAULT_TAX_RATE),
        help="Tax as a fraction of NETT, added as a separate auditable line "
        "(default 0.5 = 50%%).",
    )
    p.add_argument("--concurrency", type=int, default=8, help="Parallel worker count.")
    p.add_argument(
        "--entity",
        default="Kore Collective (Pty) Ltd",
        help="Paying entity name used on documents.",
    )
    p.add_argument(
        "--no-docs",
        action="store_true",
        help="Skip Pay Pack/Payslip generation (routing + audit only).",
    )
    p.add_argument(
        "--confirmation-phrase",
        default=None,
        help="Exact confirmation phrase. If omitted, you are prompted interactively.",
    )
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    schedule_path = Path(args.schedule)
    if not schedule_path.is_file():
        print(f"Schedule not found: {schedule_path}", file=sys.stderr)
        return 1
    try:
        schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"Invalid schedule JSON: {exc}", file=sys.stderr)
        return 1

    if not _gate(args):
        return 2
    return run_dry_run(schedule, args)


if __name__ == "__main__":
    raise SystemExit(main())
