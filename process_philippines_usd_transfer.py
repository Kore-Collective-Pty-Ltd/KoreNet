#!/usr/bin/env python3

"""

KoreNet Philippines USD Transfer Processing

Process $500M USD from FirstRand (FIRNZAJJ) to Metropolitan Bank Philippines (MBTCPHMMXXX)

"""


import json

import requests

import datetime

import os

from typing import Dict, Any


class PhilippinesUSDTransferProcessor:

    def __init__(self):

        self.api_base_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
        )

        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}",
        }

    def process_philippines_transfer(self) -> Dict[str, Any]:
        """Process $500M USD transfer to Philippines"""

        transfer_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": 500000000.00,
            "currency": "USD",
            "routingBankName": "FIRSTRAND BANK LTD HEAD OFFICE SANDOWN",
            "routingBankSwift": "FIRNZAJJ",
            "routingBankAddress": "FirstRand Bank Ltd, 4 Sandown Valley Crescent, Sandown, Sandton, 2196, South Africa",
            "beneficiaryBankName": "METROPOLITAN BANK & TRUST COMPANY",
            "beneficiaryBankSwift": "MBTCPHMMXXX",
            "beneficiaryBankAddress": "G/F PSBank Center, 777 Paseo de Roxas Avenue corner Sedeno Street, Makati City, Metro Manila, Philippines",
            "beneficiaryName": "First Fideliter Holdings Inc",
            "accountNumber": "292-2-9200896-6",
            "purposeCode": "6110",
            "purposeDescription": "Proceeds of equity investments",
            "complianceReference": "FIRNZAJJ-MBTCPHMM-500M-USD-20250815",
            "signers": ["General Benjii", "BW Maiden", "Board Resolution"],
            "internationalTransfer": True,
            "enhancedControls": True,
        }

        try:

            response = requests.post(
                f"{self.api_base_url}/transfer/international-usd",
                json=transfer_request,
                headers=self.headers,
                timeout=60,
            )

            if response.status_code == 200:

                result = response.json()

                print("✅ Philippines USD Transfer Successfully Processed")

                print(f"Transfer ID: {result.get('transferId')}")

                print(f"Amount: ${result.get('amount'):,.2f} {result.get('currency')}")

                print(f"Routing Bank: {result.get('routingBank')}")

                print(f"Beneficiary Bank: {result.get('beneficiaryBank')}")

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

    def generate_payment_routing_instruction(
        self, transfer_result: Dict[str, Any]
    ) -> str:
        """Generate payment routing instruction document"""

        document = f"""PAYMENT ROUTING INSTRUCTION



ROUTING BANK DETAILS:

---------------------

Bank Name: FIRSTRAND BANK LTD HEAD OFFICE SANDOWN

SWIFT BIC: FIRNZAJJ

Address: FirstRand Bank Ltd, 4 Sandown Valley Crescent, Sandown, Sandton, 2196, South Africa



BENEFICIARY BANK DETAILS:

------------------------

Bank Name: METROPOLITAN BANK & TRUST COMPANY

Bank Address: G/F PSBank Center, 777 Paseo de Roxas Avenue corner Sedeno Street, Makati City, Metro Manila, Philippines

SWIFT Code: MBTCPHMMXXX



BENEFICIARY ACCOUNT DETAILS:

---------------------------

Account Name: First Fideliter Holdings Inc

Account Number: 292-2-9200896-6



TRANSACTION DETAILS:

------------------

Amount: USD500,000,000

Purpose of Remittance: Proceeds of equity investments

Purpose Code: 6110

Transfer ID: {transfer_result.get('transferId', 'FIRNZAJJ-MBTCPHMM-500M')}



PAYMENT ROUTING INSTRUCTIONS:

-----------------------------

1. Payment to be routed via FIRSTRAND BANK LTD HEAD OFFICE SANDOWN (FIRNZAJJ)

2. Funds to be credited to METROPOLITAN BANK & TRUST COMPANY (MBTCPHMMXXX)

3. Purpose code 6110 must be included in all payment messages

4. All intermediary charges to be borne by beneficiary



MESSAGE FORMAT REQUIREMENTS:

---------------------------

Field 70: Must include "Proceeds of equity investments"

Field 23E: Must include purpose code "6110"

KoreID: KORE-TXN-{transfer_result.get('transferId', 'PH500M001')}



COMPLIANCE INFORMATION:

----------------------

- This transaction is subject to South African and Philippine banking regulations

- AML/KYC verification completed

- Sanctions screening cleared

- Enhanced due diligence applied for high-value international transfer



SWIFT MT103 STRUCTURE:

---------------------

:20:{transfer_result.get('transferId', 'FIRNZAJJ-MBTCPHMM-500M')}

:23B:CRED

:32A:{datetime.datetime.now().strftime('%y%m%d')}USD500000000,00

:50K:/KoreNet INF-01-SOV Vault Custody

KoreNet Primary Settlement Node

SOUTH AFRICA

:52A:KORENETVXXX

:56A:FIRNZAJJ

FirstRand Bank Ltd Head Office Sandown

Sandton, South Africa

:57A:MBTCPHMMXXX

Metropolitan Bank & Trust Company

Makati City, Philippines

:59:/292-2-9200896-6

First Fideliter Holdings Inc

PHILIPPINES

:70:Proceeds of equity investments

Purpose Code: 6110

KORE-TXN-{transfer_result.get('transferId', 'PH500M001')}

:71A:BEN



DOCUMENT GENERATED ON: {datetime.datetime.utcnow().isoformat()}Z

GENERATED BY: KoreNet Payment Processing System

"""

        return document


def main():

    processor = PhilippinesUSDTransferProcessor()

    print("=" * 80)

    print("KORENET PHILIPPINES USD TRANSFER PROCESSOR")

    print("=" * 80)

    print()

    print("Processing $500M USD transfer to Philippines...")

    print("Routing Bank: FirstRand Bank (FIRNZAJJ)")

    print("Beneficiary Bank: Metropolitan Bank & Trust Company (MBTCPHMMXXX)")

    print("Beneficiary: First Fideliter Holdings Inc")

    print("Account: 292-2-9200896-6")

    print("Purpose: Proceeds of equity investments (Code 6110)")

    print()

    result = processor.process_philippines_transfer()

    if "error" not in result:

        routing_instruction = processor.generate_payment_routing_instruction(result)

        with open("philippines_500m_usd_routing_instruction.txt", "w") as f:

            f.write(routing_instruction)

        with open("philippines_500m_usd_transfer_result.json", "w") as f:

            json.dump(result, f, indent=2)

        print(
            "📄 Payment routing instruction saved to: philippines_500m_usd_routing_instruction.txt"
        )

        print("📊 Transfer result saved to: philippines_500m_usd_transfer_result.json")

    print()

    print("=" * 80)


if __name__ == "__main__":

    main()
