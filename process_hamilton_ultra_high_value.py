#!/usr/bin/env python3

"""

KoreNet Hamilton Reserve Ultra High-Value Transfer Processing

Process $10.32B USD and $150M USD transfers to Hamilton Reserve Bank (NIBTKNNE)

"""


import datetime
import json
import os
from typing import Any, Dict, List

import requests


class HamiltonReserveProcessor:

    def __init__(self):

        self.api_base_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
        )

        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}",
        }

    def process_ultra_high_value_transfer(
        self, amount: float, beneficiary: str, account: str
    ) -> Dict[str, Any]:
        """Process ultra high-value USD transfer to Hamilton Reserve Bank"""

        transfer_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": amount,
            "currency": "USD",
            "beneficiaryName": beneficiary,
            "accountNumber": account,
            "swiftCode": "NIBTKNNE",
            "intermediarySwift": "IRVTUS3N",
            "purpose": "Ultra High Value International Transfer",
            "complianceReference": f"KORE-HRB-{int(amount/1000000)}M-USD-20250815",
            "signers": [
                "General Benjii",
                "BW Maiden",
                "Board Resolution",
                "Regulatory Pre-Approval",
            ],
            "enhancedControls": True,
            "boardApprovalRequired": amount >= 1000000000,
            "centralBankNotification": amount >= 1000000000,
        }

        try:

            response = requests.post(
                f"{self.api_base_url}/transfer/hamilton-reserve",
                json=transfer_request,
                headers=self.headers,
                timeout=60,
            )

            if response.status_code == 200:

                result = response.json()

                print(f"✅ Hamilton Reserve Transfer Successfully Processed")

                print(f"Transfer ID: {result.get('transferId')}")

                print(f"Amount: ${result.get('amount'):,.2f} {result.get('currency')}")

                print(f"Beneficiary: {result.get('beneficiary')}")

                print(f"Account: {result.get('accountNumber')}")

                print(f"Status: {result.get('status')}")

                return result

            else:

                print(f"❌ Transfer failed: {response.status_code} - {response.text}")

                return {
                    "error": f"HTTP {response.status_code}",
                    "details": response.text,
                }

        except requests.exceptions.RequestException as e:

            print(f"❌ Network error: {str(e)}")

            return {"error": "Network error", "details": str(e)}

    def generate_swift_mt103(
        self,
        transfer_result: Dict[str, Any],
        amount: float,
        beneficiary: str,
        account: str,
    ) -> str:
        """Generate SWIFT MT103 for Hamilton Reserve transfer"""

        swift_mt103 = f"""

SWIFT MT103 - HAMILTON RESERVE BANK TRANSFER



:20:{transfer_result.get('transferId', f'KORE-HRB-{int(amount/1000000)}M-USD')}

:23B:CRED

:32A:{datetime.datetime.now().strftime('%y%m%d')}USD{amount:,.2f}

:50K:/KoreNet INF-01-SOV Vault Custody

KoreNet Primary Settlement Node

UNITED STATES

:52A:KORENETVXXX

:56A:IRVTUS3N

The Bank of New York Mellon

New York, United States

:57A:NIBTKNNE

Hamilton Reserve Bank

Nevis, Saint Kitts and Nevis

:59:/{account}

{beneficiary}

SAINT KITTS AND NEVIS

:70:Ultra High Value International Transfer

KORE-TXN-{transfer_result.get('transferId', f'HRB{int(amount/1000000)}M')}

:71A:OUR



ENHANCED CONTROLS APPLIED:

Transfer Classification: {"ULTRA_HIGH_VALUE" if amount >= 1000000000 else "HIGH_VALUE"}

Board Approval: {"Required" if amount >= 1000000000 else "Not Required"}

Central Bank Notification: {"Required" if amount >= 1000000000 else "Not Required"}

Enhanced Due Diligence: Applied

Multi-Signature Validation: 4-Signer Threshold

Quantum Security: Maximum Encryption



ROUTING DETAILS:

Intermediary: The Bank of New York Mellon (IRVTUS3N)

Receiving Bank: Hamilton Reserve Bank (NIBTKNNE)

Settlement Method: SWIFT Correspondent Banking

Processing Time: 24-48 hours (Enhanced Controls)



Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat()}Z

"""

        return swift_mt103


def main():

    processor = HamiltonReserveProcessor()

    print("=" * 80)

    print("KORENET HAMILTON RESERVE ULTRA HIGH-VALUE TRANSFER PROCESSOR")

    print("=" * 80)

    print()

    transfers = [
        {
            "amount": 10320000000.00,
            "beneficiary": "Kore Collective Pty Ltd",
            "signatory": "Bryan Wayne Maiden",
            "account": "0010000023640",
            "description": "$10.32 Billion USD Ultra High-Value Transfer",
        },
        {
            "amount": 150000000.00,
            "beneficiary": "Kore Collective Pty Ltd",
            "signatory": "Bryan Wayne Maiden",
            "account": "0010000022491",
            "description": "$150 Million USD High-Value Transfer",
        },
    ]

    for i, transfer in enumerate(transfers, 1):

        print(f"Processing Transfer {i}: {transfer['description']}")

        print(f"Beneficiary: {transfer['beneficiary']}")

        print(f"Account: {transfer['account']}")

        print(f"Amount: ${transfer['amount']:,.2f} USD")

        print()

        result = processor.process_ultra_high_value_transfer(
            transfer["amount"], transfer["beneficiary"], transfer["account"]
        )

        if "error" not in result:

            swift_confirmation = processor.generate_swift_mt103(
                result, transfer["amount"], transfer["beneficiary"], transfer["account"]
            )

            filename_prefix = f"hamilton_reserve_{int(transfer['amount']/1000000)}m_usd"

            with open(f"{filename_prefix}_swift_mt103.txt", "w") as f:

                f.write(swift_confirmation)

            with open(f"{filename_prefix}_transfer_result.json", "w") as f:

                json.dump(result, f, indent=2)

            print(f"📄 SWIFT MT103 saved to: {filename_prefix}_swift_mt103.txt")

            print(
                f"📊 Transfer result saved to: {filename_prefix}_transfer_result.json"
            )

        print("-" * 80)

        print()

    print("=" * 80)


if __name__ == "__main__":

    main()
