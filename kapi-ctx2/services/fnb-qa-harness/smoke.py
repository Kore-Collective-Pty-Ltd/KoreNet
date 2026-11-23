"""FNB QA connectivity harness.

    python smoke.py dates                 resolve today's QA business date
    python smoke.py token                 client-credentials auth (no secret printed)
    python smoke.py statement             retrieve a statement for the QA account
    python smoke.py payment --amount 1.00 --creditor-account N --creditor-branch N \
                            --creditor-name "..." [--send]

Credentials come from the environment only:
    FNB_QA_CLIENT_ID, FNB_QA_CLIENT_SECRET, FNB_QA_ACCOUNT_ID
    FNB_QA_SCOPE and FNB_QA_AUTH_CODE if FNB requires them.

``payment`` builds and prints the request by default. It sends only with
``--send``, and even then only against the pinned QA host.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import FnbQaConfigError, load_config  # noqa: E402
from fnb_qa_client import FnbQaClient, FnbQaError, build_credit_transfer  # noqa: E402
from qa_calendar import QaCalendarError, coverage, qa_date_for, qa_holiday  # noqa: E402


def _emit(obj) -> None:
    print(json.dumps(obj, indent=2, default=str))


def _resolve_qa_date(value: str) -> str:
    if value:
        return value
    return qa_date_for(date.today())


def cmd_dates(args: argparse.Namespace) -> int:
    first, last = coverage()
    today = date.today()
    out = {"actualDate": today.isoformat(), "planCoverage": {"from": first, "to": last}}
    try:
        qa = qa_date_for(today)
        out["qaDate"] = qa
        out["offsetDays"] = (date.fromisoformat(qa) - today).days
        holiday = qa_holiday(qa)
        if holiday:
            out["qaHoliday"] = holiday
    except QaCalendarError as exc:
        out["qaDate"] = None
        out["refusal"] = str(exc)
    _emit(out)
    return 0


def cmd_token(args: argparse.Namespace) -> int:
    client = FnbQaClient(load_config())
    _emit({"status": "authenticated", "tokenResponse": client.fetch_token()})
    return 0


def cmd_statement(args: argparse.Namespace) -> int:
    config = load_config()
    to_date = args.to_date or _resolve_qa_date("")
    from_date = args.from_date or (date.fromisoformat(to_date) - timedelta(days=args.days)).isoformat()
    client = FnbQaClient(config)
    result = client.retrieve_statement(from_date, to_date)
    _emit({"accountId": config.account_id, "fromDate": from_date, "toDate": to_date, "response": result})
    return 0


def cmd_payment(args: argparse.Namespace) -> int:
    config = load_config()
    execution_date = _resolve_qa_date(args.execution_date)
    holiday = qa_holiday(execution_date)
    payload = build_credit_transfer(
        requested_execution_date=execution_date,
        debtor_name=args.debtor_name,
        debtor_account=args.debtor_account or config.account_id,
        creditor_name=args.creditor_name,
        creditor_account=args.creditor_account,
        creditor_branch_id=args.creditor_branch,
        amount=args.amount,
        currency=args.currency,
        remittance=args.remittance,
        initiating_party_bic=args.initiating_bic,
    )
    envelope = {"requestedExecutionDate": execution_date, "request": payload}
    if holiday:
        envelope["warning"] = f"QA execution date {execution_date} is a {holiday} public holiday"
    if not args.send:
        envelope["status"] = "built-not-sent (pass --send to submit to FNB QA)"
        _emit(envelope)
        return 0
    envelope["response"] = FnbQaClient(config).initiate_payment(payload)
    envelope["status"] = "submitted"
    _emit(envelope)
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    _emit(FnbQaClient(load_config()).retrieve_report(args.instruction_id))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FNB QA connectivity harness")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("dates", help="resolve today's QA business date").set_defaults(func=cmd_dates)
    sub.add_parser("token", help="authenticate against FNB QA").set_defaults(func=cmd_token)

    p_stmt = sub.add_parser("statement", help="retrieve a statement")
    p_stmt.add_argument("--from-date", default="")
    p_stmt.add_argument("--to-date", default="", help="defaults to today's QA date")
    p_stmt.add_argument("--days", type=int, default=7, help="window size when --from-date is omitted")
    p_stmt.set_defaults(func=cmd_statement)

    p_pay = sub.add_parser("payment", help="build (and optionally send) a credit transfer")
    p_pay.add_argument("--amount", type=float, required=True)
    p_pay.add_argument("--creditor-account", required=True)
    p_pay.add_argument("--creditor-branch", required=True)
    p_pay.add_argument("--creditor-name", required=True)
    p_pay.add_argument("--debtor-name", default="Kore Collective (Pty) Ltd")
    p_pay.add_argument("--debtor-account", default="")
    p_pay.add_argument("--currency", default="ZAR")
    p_pay.add_argument("--remittance", default="")
    p_pay.add_argument("--initiating-bic", default="")
    p_pay.add_argument("--execution-date", default="", help="defaults to today's QA date")
    p_pay.add_argument("--send", action="store_true", help="actually submit to FNB QA")
    p_pay.set_defaults(func=cmd_payment)

    p_rep = sub.add_parser("report", help="retrieve a payment report")
    p_rep.add_argument("instruction_id")
    p_rep.set_defaults(func=cmd_report)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (FnbQaConfigError, FnbQaError, QaCalendarError) as exc:
        _emit({"status": "refused", "error": str(exc), "detail": getattr(exc, "body", "")})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
