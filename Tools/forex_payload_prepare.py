import json
import sys


def build_payload(vault_id: str, amount_usd: float):
    return {
        "vaultId": vault_id,
        "amount": float(amount_usd),
        "fromCurrency": "USD",
        "toCurrency": "ZAR",
        "signers": ["auto-approval"],
    }


def main():
    if len(sys.argv) < 4:
        print(
            "usage: python Tools/forex_payload_prepare.py <USD_vaultId> <amount_usd> <out.json>"
        )
        sys.exit(2)
    vault_id = sys.argv[1]
    amount = float(sys.argv[2])
    outp = sys.argv[3]
    payload = build_payload(vault_id, amount)
    with open(outp, "w") as f:
        json.dump(payload, f, separators=(",", ":"))
    print(outp)


if __name__ == "__main__":
    main()
