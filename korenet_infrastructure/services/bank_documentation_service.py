"""Bank documentation orchestration service."""

from __future__ import annotations

import base64
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.services.bank_brand_profiles import resolve_bank_profile
from korenet_infrastructure.services.bank_documentation_generator import (
    BankDocumentContext,
    DOC_VERSION,
    generate_document,
    generate_eternal_package,
    generate_full_package_zip,
)
from korenet_infrastructure.services.omega777_sovereign_seal import (
    GFO_CODE,
    SOVEREIGN_MODE,
    gfo_execute_payload,
    lick_authenticate_payload,
    sovereign_envelope,
    uv_visibility_payload,
)


class BankDocumentationService:
    """Generate and persist bank-issued documentation artifacts."""

    def __init__(self, output_dir: Optional[Path] = None) -> None:
        default = os.getenv("BANK_DOCS_OUTPUT_DIR", "bank_docs_output")
        self._output_dir = output_dir or Path(default)

    def _ctx_from_params(self, params: Dict[str, Any]) -> BankDocumentContext:
        return BankDocumentContext(
            transaction_id=str(
                params.get("transactionId")
                or params.get("transaction_id")
                or params.get("instructionId")
                or ""
            ),
            amount=float(params.get("amount") or 0),
            currency=str(params.get("currency") or "ZAR"),
            bank_brand=params.get("bankBrand") or params.get("bank_brand"),
            uetr=str(params.get("uetr") or ""),
            kore_id=str(params.get("koreId") or params.get("kore_id") or ""),
            transaction_reference=str(
                params.get("transactionReference")
                or params.get("transaction_reference")
                or params.get("trn")
                or ""
            ),
            beneficiary_name=str(params.get("beneficiaryName") or params.get("beneficiary_name") or ""),
            beneficiary_account=str(params.get("beneficiaryAccount") or params.get("accountNumber") or ""),
            beneficiary_swift=str(
                params.get("beneficiarySwift") or params.get("beneficiaryInstitution") or ""
            ),
            beneficiary_country=str(params.get("beneficiaryCountry") or "ZA"),
            source_name=str(
                params.get("sourceName")
                or params.get("orderingCustomer")
                or params.get("originatorName")
                or ""
            ),
            source_account=str(params.get("sourceAccount") or ""),
            source_swift=str(params.get("sourceSwift") or params.get("orderingInstitution") or ""),
            purpose=str(params.get("purpose") or ""),
            settlement_type=str(params.get("settlementType") or "T+0 LOCAL BOOK TRANSFER"),
        )

    def execute(self, operation: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        ctx = self._ctx_from_params(parameters)
        txn_dir = self._output_dir / ctx.payment_id()
        return generate_document(operation, ctx, output_dir=txn_dir)

    def generate_package(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        ctx = self._ctx_from_params(parameters)
        zip_bytes = generate_full_package_zip(ctx)
        txn_dir = self._output_dir / ctx.payment_id()
        txn_dir.mkdir(parents=True, exist_ok=True)
        zip_name = f"{ctx.payment_id()}_bank_issued_documents.zip"
        zip_path = txn_dir / zip_name
        zip_path.write_bytes(zip_bytes)
        result = {
            "success": True,
            "documentType": "BANK_ISSUED_PACKAGE",
            "transactionId": ctx.payment_id(),
            "uetr": ctx.ensure_uetr(),
            "zipFileName": zip_name,
            "zipPath": str(zip_path),
            "zipBytes": len(zip_bytes),
            "zipBase64": base64.b64encode(zip_bytes).decode("ascii"),
            "generatedAt": datetime.now(timezone.utc).isoformat(),
        }
        return sovereign_envelope(
            result,
            payment_id=ctx.payment_id(),
            uetr=ctx.ensure_uetr(),
            document_type="BANK_ISSUED_PACKAGE",
            bank_brand=ctx.bank_brand,
        )

    def generate_eternal(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        ctx = self._ctx_from_params(parameters)
        return generate_eternal_package(ctx, output_dir=self._output_dir)

    def generate_pay_pack(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        ctx = self._ctx_from_params(parameters)
        pid = ctx.payment_id()
        sections = [
            "MT103_CONFIRMATION_WITH_BARCODE",
            "PACS008_MESSAGE",
            "PROOF_OF_PAYMENT",
            "DEPOSIT_SLIP",
            "COMPLIANCE_CERTIFICATE",
            "RELEASE_NOTES",
            "DEEP_ROOT_TRACE",
            "OMEGA777_ETERNAL_SEAL",
        ]
        result = {
            "success": True,
            "documentId": f"PACK-{datetime.now(timezone.utc):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6].upper()}",
            "documentType": "COMPREHENSIVE_PAY_PACK",
            "version": DOC_VERSION,
            "transactionId": pid,
            "sections": sections,
            "status": "GENERATED",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
        }
        return sovereign_envelope(
            result,
            payment_id=pid,
            uetr=ctx.ensure_uetr(),
            document_type="COMPREHENSIVE_PAY_PACK",
            bank_brand=ctx.bank_brand,
        )

    def generate_final_pack(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        ctx = self._ctx_from_params(parameters)
        pid = ctx.payment_id()
        result = {
            "success": True,
            "documentId": f"FPACK-{datetime.now(timezone.utc):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6].upper()}",
            "documentType": "FINAL_PACK",
            "version": DOC_VERSION,
            "transactionId": pid,
            "sections": [
                "EXECUTIVE_SUMMARY",
                "MT103_CONFIRMATION",
                "SETTLEMENT_CONFIRMATION",
                "LICK_SEAL_CERTIFICATE",
                "OMEGA777_ETERNAL_SEAL",
                "RELEASE_NOTES",
            ],
            "status": "GENERATED",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
        }
        return sovereign_envelope(
            result,
            payment_id=pid,
            uetr=ctx.ensure_uetr(),
            document_type="FINAL_PACK",
            bank_brand=ctx.bank_brand,
        )

    def gfo_execute(self) -> Dict[str, Any]:
        return gfo_execute_payload()

    def lick_authenticate(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        import json

        return lick_authenticate_payload(json.dumps(payload, separators=(",", ":"), sort_keys=True))

    def uv_visibility(self) -> Dict[str, Any]:
        return uv_visibility_payload()

    def get_health(self) -> Dict[str, Any]:
        return {
            "success": True,
            "service": "Bank Documentation",
            "version": DOC_VERSION,
            "status": "OPERATIONAL",
            "sovereignMode": SOVEREIGN_MODE,
            "gfoCode": GFO_CODE,
            "outputDir": str(self._output_dir),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def list_supported_banks(self) -> Dict[str, Any]:
        banks: List[Dict[str, str]] = [
            {"code": "FIRNZAJJ", "name": "First National Bank", "country": "ZA", "routing": "250655"},
            {"code": "IVESZAJJ", "name": "Investec Bank Limited", "country": "ZA", "routing": "580105"},
            {"code": "SBZAZAJJ", "name": "Standard Bank of South Africa", "country": "ZA", "routing": "051001"},
            {"code": "ABSAZAJJ", "name": "Absa Bank", "country": "ZA", "routing": "632005"},
            {"code": "NEDSZAJJ", "name": "Nedbank Limited", "country": "ZA", "routing": "198765"},
        ]
        return {"success": True, "banks": banks, "timestamp": datetime.now(timezone.utc).isoformat()}

    def validate_bank(self, bank_code: str, account_number: str) -> Dict[str, Any]:
        profile = resolve_bank_profile(bank_code)
        masked = f"{account_number[:4]}****" if len(account_number) > 4 else "****"
        return {
            "success": True,
            "accountNumber": masked,
            "bankCode": bank_code,
            "bank": profile.display_name,
            "swift": profile.bic,
            "routing": profile.branch,
            "country": profile.country,
            "accountValid": bool(account_number),
            "validatedAt": datetime.now(timezone.utc).isoformat(),
        }


_service: Optional[BankDocumentationService] = None


def get_bank_documentation_service() -> BankDocumentationService:
    global _service
    if _service is None:
        _service = BankDocumentationService()
    return _service
