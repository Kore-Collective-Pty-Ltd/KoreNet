import os
import sys
import argparse
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from kip_pack.pack_builder import PaymentContext, build_kip_pack


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pid", required=True)
    p.add_argument("--uetr", required=True)
    p.add_argument("--trn", required=True)
    p.add_argument("--amount", type=float, required=True)
    p.add_argument("--ccy", required=True)
    p.add_argument("--sender-bic", required=True)
    p.add_argument("--receiver-bic", required=True)
    p.add_argument("--ordering", required=True)
    p.add_argument("--beneficiary-name", required=True)
    p.add_argument("--beneficiary-account", required=True)
    p.add_argument("--kore-id", required=True)
    p.add_argument("--mode", choices=["swift", "iso"], required=True)
    p.add_argument("--beneficiary-country", required=True)
    p.add_argument("--bank-style", default=None)
    p.add_argument("--out-dir", default="kip_out")
    args = p.parse_args()
    ctx = PaymentContext(
        pid=args.pid,
        uetr=args.uetr,
        trn=args.trn,
        amount=args.amount,
        ccy=args.ccy,
        value_date=datetime.now(timezone.utc),
        sender_bank_bic=args.sender_bic,
        receiver_bank_bic=args.receiver_bic,
        ordering_customer=args.ordering,
        beneficiary_name=args.beneficiary_name,
        beneficiary_account=args.beneficiary_account,
        kore_id=args.kore_id,
        mode=args.mode,
        beneficiary_country=args.beneficiary_country,
        bank_style=args.bank_style,
    )
    res = build_kip_pack(ctx, args.out_dir)
    print(res)


if __name__ == "__main__":
    main()
