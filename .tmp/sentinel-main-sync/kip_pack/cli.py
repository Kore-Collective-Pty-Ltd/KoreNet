import argparse
import os
from datetime import datetime, timezone
from .pack_builder import PaymentContext, build_kip_pack


def _ctx_from_args(args) -> PaymentContext:
    return PaymentContext(
        pid=args.pid,
        uetr=args.uetr,
        trn=getattr(args, "trn", "TRN" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")),
        amount=float(args.amount),
        ccy=args.ccy,
        value_date=datetime.strptime(
            getattr(args, "value_date", datetime.now(timezone.utc).strftime("%Y-%m-%d")),
            "%Y-%m-%d",
        ),
        sender_bank_bic=args.sender_bic,
        receiver_bank_bic=args.receiver_bic,
        ordering_customer=args.ordering,
        beneficiary_name=args.beneficiary_name,
        beneficiary_account=args.beneficiary_account,
        kore_id=args.kore_id,
        mode=args.mode,
        beneficiary_country=args.beneficiary_country,
        bank_style=getattr(args, "bank_style", None),
    )


def main():
    root = argparse.ArgumentParser(prog="kip_pack")
    sub = root.add_subparsers(dest="cmd")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--pid", required=True)
    common.add_argument("--uetr", required=True)
    common.add_argument("--amount", required=True)
    common.add_argument("--ccy", required=True)
    common.add_argument("--sender-bic", required=True)
    common.add_argument("--receiver-bic", required=True)
    common.add_argument("--ordering", required=True)
    common.add_argument("--beneficiary-name", required=True)
    common.add_argument("--beneficiary-account", required=True)
    common.add_argument("--kore-id", required=True)
    common.add_argument("--mode", choices=["swift", "iso"], default="swift")
    common.add_argument("--beneficiary-country", required=True)
    common.add_argument("--bank-style", default=None)
    common.add_argument("--layout", choices=["full", "slip"], default="full")
    common.add_argument(
        "--append-pdf",
        action="append",
        default=[],
        help="Additional PDF paths to append into final PDF pack",
    )
    common.add_argument("--out-dir", default="kip_out")

    p_gen = sub.add_parser("generate", parents=[common])
    p_gen.add_argument(
        "--trn", default="TRN" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    )
    p_gen.add_argument("--value-date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))

    p_ppr = sub.add_parser("postpaymentreport", parents=[common])
    p_ppr.add_argument(
        "--trn", default="TRN" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    )
    p_ppr.add_argument("--value-date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))

    args = root.parse_args()
    if not args.cmd:
        args.cmd = "generate"
        args.trn = getattr(
            args, "trn", "TRN" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        )
        args.value_date = getattr(
            args, "value_date", datetime.now(timezone.utc).strftime("%Y-%m-%d")
        )

    ctx = _ctx_from_args(args)
    out_dir = args.out_dir

    if args.cmd == "postpaymentreport":
        os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

    res = build_kip_pack(ctx, out_dir, layout=args.layout, append_pdfs=args.append_pdf)
    print(res)


if __name__ == "__main__":
    main()
