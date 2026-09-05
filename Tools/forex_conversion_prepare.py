import json
import os
import sys
import time
from typing import Optional


def load_env_token() -> Optional[str]:
    return os.environ.get("KORENET_PROD_TOKEN")


def build_fiat_conversion_payload(
    vault_id: str, amount: float, from_ccy: str, to_ccy: str, signers=None
):
    if signers is None:
        signers = ["auto-approval"]
    return {
        "vaultId": vault_id,
        "amount": float(amount),
        "fromCurrency": from_ccy.upper(),
        "toCurrency": to_ccy.upper(),
        "signers": signers,
    }


def main():
    if len(sys.argv) < 5:
        print(
            "usage: python Tools/forex_conversion_prepare.py <USD_vaultId> <amount_usd> <to_currency> <out.json>"
        )
        sys.exit(2)
    usd_vault = sys.argv[1]
    amount = float(sys.argv[2])
    to_ccy = sys.argv[3]
    outp = sys.argv[4]
    payload = build_fiat_conversion_payload(
        usd_vault, amount, "USD", to_ccy, ["auto-approval"]
    )
    with open(outp, "w") as f:
        json.dump(payload, f, separators=(",", ":"))
    print(outp)


if __name__ == "__main__":
    main()
