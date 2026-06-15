#!/usr/bin/env python3
"""
Extract all payment IDs and UETRs from KoreNet system
"""
import json
import glob
import re
from collections import defaultdict


def extract_payment_data():
    print("🔍 EXTRACTING ALL KORENET PAYMENT IDs AND UETRs")
    print("=" * 80)

    all_payments = []

    # Search JSON files for payment data
    json_files = glob.glob("*.json")
    for file in json_files:
        try:
            with open(file, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Extract payment info from various structures
            if "uetr" in data:
                all_payments.append(
                    {
                        "source_file": file,
                        "transaction_id": data.get(
                            "transactionId", data.get("transaction_id", "N/A")
                        ),
                        "uetr": data.get("uetr", "N/A"),
                        "message_id": data.get(
                            "messageId", data.get("message_id", "N/A")
                        ),
                        "amount": data.get("amount", "N/A"),
                        "currency": data.get("currency", "N/A"),
                    }
                )

            # Check for transfers array (vault transfers)
            if "transfers" in data:
                for transfer in data["transfers"]:
                    summary = transfer.get("transfer_summary", {})
                    all_payments.append(
                        {
                            "source_file": file,
                            "transaction_id": summary.get("transferId", "N/A"),
                            "uetr": "N/A",  # Vault transfers don't have UETRs
                            "message_id": summary.get("transferId", "N/A"),
                            "amount": summary.get("amount", "N/A"),
                            "currency": summary.get("currency", "N/A"),
                            "beneficiary": summary.get("beneficiary", "N/A"),
                        }
                    )

        except Exception as e:
            continue

    # Search Python files for SETTLEMENT_DATA structures
    py_files = glob.glob("execute_*.py")
    for file in py_files:
        try:
            with open(file, "r", encoding="utf-8") as f:
                content = f.read()

            # Find messageId patterns
            message_ids = re.findall(r'"messageId":\s*"([^"]+)"', content)
            instruction_ids = re.findall(r'"instructionId":\s*"([^"]+)"', content)
            transaction_ids = re.findall(r'"transactionId":\s*"([^"]+)"', content)
            end_to_end_ids = re.findall(r'"endToEndId":\s*"([^"]+)"', content)

            # Extract amounts
            amounts = re.findall(r'"amount":\s*([0-9.]+)', content)
            currencies = re.findall(r'"currency":\s*"([^"]+)"', content)

            if message_ids:
                for i, msg_id in enumerate(message_ids):
                    all_payments.append(
                        {
                            "source_file": file,
                            "transaction_id": (
                                transaction_ids[i]
                                if i < len(transaction_ids)
                                else "N/A"
                            ),
                            "uetr": "N/A",
                            "message_id": msg_id,
                            "instruction_id": (
                                instruction_ids[i]
                                if i < len(instruction_ids)
                                else "N/A"
                            ),
                            "end_to_end_id": (
                                end_to_end_ids[i] if i < len(end_to_end_ids) else "N/A"
                            ),
                            "amount": amounts[i] if i < len(amounts) else "N/A",
                            "currency": currencies[i] if i < len(currencies) else "N/A",
                        }
                    )

        except Exception as e:
            continue

    # Search HTML files for UETRs
    html_files = glob.glob("*.html")
    for file in html_files:
        try:
            with open(file, "r", encoding="utf-8") as f:
                content = f.read()

            # Find UETR patterns
            uetrs = re.findall(r"UETR[^:]*:\s*([a-f0-9-]{36})", content, re.IGNORECASE)
            trns = re.findall(r"TRN[^:]*:\s*([A-Z0-9-]+)", content, re.IGNORECASE)

            if uetrs:
                for i, uetr in enumerate(uetrs):
                    all_payments.append(
                        {
                            "source_file": file,
                            "transaction_id": trns[i] if i < len(trns) else "N/A",
                            "uetr": uetr,
                            "message_id": "N/A",
                        }
                    )

        except Exception as e:
            continue

    # Search TXT files for UETRs
    txt_files = glob.glob("*.txt")
    for file in txt_files:
        try:
            with open(file, "r", encoding="utf-8") as f:
                content = f.read()

            # Find UETR patterns
            uetrs = re.findall(r"UETR[:\s]*([a-f0-9-]{36})", content, re.IGNORECASE)
            transfer_ids = re.findall(
                r"Transfer ID[:\s]*([A-Z0-9-_]+)", content, re.IGNORECASE
            )

            if uetrs:
                for i, uetr in enumerate(uetrs):
                    all_payments.append(
                        {
                            "source_file": file,
                            "transaction_id": (
                                transfer_ids[i] if i < len(transfer_ids) else "N/A"
                            ),
                            "uetr": uetr,
                            "message_id": "N/A",
                        }
                    )

        except Exception as e:
            continue

    print(f"Found {len(all_payments)} payment records")
    print()

    # Remove duplicates
    unique_payments = {}
    for payment in all_payments:
        # Use multiple keys to identify unique payments
        key = payment.get(
            "transaction_id", payment.get("message_id", payment.get("uetr", "unknown"))
        )
        if key != "N/A" and key != "unknown" and key not in unique_payments:
            unique_payments[key] = payment

    print("📊 COMPLETE LIST OF KORENET PAYMENT IDs AND UETRs:")
    print("=" * 80)

    counter = 1
    total_amounts = defaultdict(float)

    for payment_id, payment in sorted(unique_payments.items()):
        print(f"{counter:2d}. Payment ID: {payment_id}")

        if payment.get("uetr") and payment["uetr"] != "N/A":
            print(f'    UETR: {payment["uetr"]}')

        if (
            payment.get("message_id")
            and payment["message_id"] != "N/A"
            and payment["message_id"] != payment_id
        ):
            print(f'    Message ID: {payment["message_id"]}')

        if payment.get("instruction_id") and payment["instruction_id"] != "N/A":
            print(f'    Instruction ID: {payment["instruction_id"]}')

        if payment.get("end_to_end_id") and payment["end_to_end_id"] != "N/A":
            print(f'    End-to-End ID: {payment["end_to_end_id"]}')

        if payment.get("amount") and payment["amount"] != "N/A":
            amount = (
                float(payment["amount"])
                if isinstance(payment["amount"], (int, float, str))
                and str(payment["amount"]).replace(".", "").isdigit()
                else 0
            )
            currency = payment.get("currency", "")
            if amount > 0:
                print(f"    Amount: {amount:,.2f} {currency}")
                total_amounts[currency] += amount

        if payment.get("beneficiary") and payment["beneficiary"] != "N/A":
            print(f'    Beneficiary: {payment["beneficiary"]}')

        print(f'    Source: {payment["source_file"]}')
        print()
        counter += 1

    print("💰 TOTAL AMOUNTS BY CURRENCY:")
    print("=" * 40)
    for currency, total in sorted(total_amounts.items()):
        print(f"{currency}: {total:,.2f}")

    print()
    print(
        f"📈 SUMMARY: {len(unique_payments)} unique payments found across {len(all_payments)} total records"
    )

    return unique_payments


if __name__ == "__main__":
    extract_payment_data()
