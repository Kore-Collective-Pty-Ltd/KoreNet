import json
import sys


def build_fnb_from_vault_transfer(vault_id: str, amount: float, reference: str):
    return {
        "vaultId": vault_id,
        "amount": float(amount),
        "currency": "ZAR",
        "reference": reference,
        "beneficiaryName": "AWANPROP",
        "bankName": "FNB",
        "swiftCode": "FIRNZAJJ",
        "accountId": "63099748130",
        "branchCode": "200607",
        "beneficiaryAddress": "332 Livonia BLV Edenburg Sandton 2128",
        "signers": ["auto-approval"],
    }


def main():
    if len(sys.argv) < 4:
        print(
            "usage: python Tools/prepare_fnb_transfer.py <ZAR_vaultId> <amount_zar> <out.json>"
        )
        sys.exit(2)
    vault_id = sys.argv[1]
    amount = float(sys.argv[2])
    outp = sys.argv[3]
    payload = build_fnb_from_vault_transfer(vault_id, amount, "AWANPROP-SETTLEMENT")
    with open(outp, "w") as f:
        json.dump(payload, f, separators=(",", ":"))
    print(outp)


if __name__ == "__main__":
    main()
