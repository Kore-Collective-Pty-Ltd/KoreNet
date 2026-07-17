#!/usr/bin/env python3
"""
KoreNet Payment Integration Script
Integrate automated PDF generation into existing KoreNet payment processing
"""

import datetime
import json
import os
from typing import Any, Dict

import requests

from automated_payment_pdf_service import AutomatedPaymentPDFService


class KoreNetPaymentIntegration:
    def __init__(self):
        self.api_base_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
        )
        self.pdf_service = AutomatedPaymentPDFService()
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}",
        }

    def process_payment_with_auto_pdf(
        self, payment_request: Dict[str, Any], endpoint: str
    ) -> Dict[str, Any]:
        """Process payment and automatically generate PDF"""

        try:
            response = requests.post(
                f"{self.api_base_url}/{endpoint}",
                json=payment_request,
                headers=self.headers,
                timeout=30,
            )

            if response.status_code == 200:
                payment_result = response.json()

                pdf_result = self.pdf_service.process_payment_webhook(payment_result)

                combined_result = {
                    "payment_status": "success",
                    "payment_data": payment_result,
                    "pdf_generation": pdf_result,
                    "auto_pdf_enabled": True,
                    "timestamp": datetime.datetime.now(
                        datetime.timezone.utc
                    ).isoformat()
                    + "Z",
                }

                print(f"✅ Payment processed with automatic PDF generation")
                print(f"Transfer ID: {payment_result.get('transferId')}")
                print(f"PDF Generated: {pdf_result.get('pdf_generated', 'N/A')}")
                print(f"KoreID: {pdf_result.get('kore_id', 'N/A')}")

                return combined_result

            else:
                return {
                    "payment_status": "failed",
                    "error": f"HTTP {response.status_code}",
                    "details": response.text,
                    "auto_pdf_enabled": True,
                }

        except requests.exceptions.RequestException as e:
            raise RuntimeError(
                "KoreNet production enforcement (fail-closed): "
                + str(f"⚠️ API unavailable, generating PDF from request data...")
            )

            mock_result = {
                "transferId": f"OFFLINE-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}",
                "status": "pending_api_connection",
                **payment_request,
            }

            pdf_result = self.pdf_service.process_payment_webhook(mock_result)

            return {
                "payment_status": "api_unavailable",
                "error": str(e),
                "pdf_generation": pdf_result,
                "auto_pdf_enabled": True,
                "offline_mode": True,
            }

    def capitec_payment_with_pdf(
        self, amount: float, beneficiary: str, account: str
    ) -> Dict[str, Any]:
        """Process Capitec payment with automatic PDF"""

        payment_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": amount,
            "currency": "ZAR",
            "beneficiaryName": beneficiary,
            "accountNumber": account,
            "bankName": "Capitec Bank",
            "swiftCode": "CABLZAJJ",
            "branchCode": "250655",
            "purpose": f"ZAR Transfer to {beneficiary}",
            "complianceReference": f"KORE-CAP-{datetime.datetime.now().strftime('%Y%m%d')}",
            "signers": ["General Benjii", "BW Maiden"],
        }

        return self.process_payment_with_auto_pdf(
            payment_request, "transfer/capitec-transfer"
        )

    def nedbank_payment_with_pdf(
        self, amount: float, beneficiary: str, account: str
    ) -> Dict[str, Any]:
        """Process Nedbank payment with automatic PDF"""

        payment_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": amount,
            "currency": "ZAR",
            "beneficiaryName": beneficiary,
            "accountNumber": account,
            "bankName": "Nedbank",
            "swiftCode": "NEDSZAJJ",
            "branchCode": "198742",
            "purpose": f"ZAR Transfer to {beneficiary}",
            "complianceReference": f"KORE-NED-{datetime.datetime.now().strftime('%Y%m%d')}",
            "signers": ["General Benjii", "BW Maiden"],
            "transferType": "NEDBANK_VAULT_TRANSFER",
            "enhancedControls": True,
        }

        return self.process_payment_with_auto_pdf(
            payment_request, "transfer/nedbank-from-vault"
        )

    def tymebank_payment_with_pdf(
        self, amount: float, beneficiary: str, account: str
    ) -> Dict[str, Any]:
        """Process TymeBank payment with automatic PDF"""

        payment_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": amount,
            "currency": "ZAR",
            "beneficiaryName": beneficiary,
            "accountNumber": account,
            "bankName": "TymeBank",
            "swiftCode": "TYMNZAJJ",
            "branchCode": "678910",
            "purpose": f"ZAR Transfer to {beneficiary}",
            "complianceReference": f"KORE-TYME-{datetime.datetime.now().strftime('%Y%m%d')}",
            "signers": ["General Benjii", "BW Maiden"],
        }

        return self.process_payment_with_auto_pdf(
            payment_request, "transfer/tymebank-from-vault"
        )


def main():
    integration = KoreNetPaymentIntegration()

    print("=" * 80)
    print("KORENET PAYMENT INTEGRATION WITH AUTOMATED PDF GENERATION")
    print("=" * 80)
    print()
    print("This integration ensures every payment automatically generates:")
    print("• Comprehensive PDF confirmation with SWIFT MT103")
    print("• KoreID compliance and regulatory tracking")
    print("• Multi-signature validation documentation")
    print("• Quantum security and audit trail information")
    print("• Automatic delivery to bryan@korenet.cloud")
    print()

    print("Processing demo payment with automatic PDF generation...")
    result = integration.capitec_payment_with_pdf(
        amount=1000.00, beneficiary="Demo User", account="1234567890"
    )

    print()
    print("Demo Result:")
    print(json.dumps(result, indent=2))
    print()
    print("=" * 80)


if __name__ == "__main__":
    main()
