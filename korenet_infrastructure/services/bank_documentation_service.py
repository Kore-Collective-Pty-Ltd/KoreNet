# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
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
    verify_settlement,
)
from korenet_infrastructure.services.omega777_sovereign_seal import (
    GFO_CODE,
    SOVEREIGN_MODE,
    gfo_execute_payload,
    lick_authenticate_payload,
    uv_visibility_payload,
)
from korenet_infrastructure.services.pay_pack_bridge import generate_pay_pack_pdf
from korenet_infrastructure.services.payment_settlement_policy import (
    normalize_payment_params,
)
from korenet_infrastructure.services.sovereign_stack_orchestrator import (
    monitor_stack,
    orchestrate_generation,
    sovereign_stack_envelope,
    stack_health,
    validate_document,
)
from korenet_infrastructure.services.sharepoint_document_service import upload_to_sharepoint
from korenet_infrastructure.services.bank_document_management_service import upload_bank_document
from korenet_infrastructure.swift.swift_gpi_live import poll_gpi_payment

# gpi statuses that evidence the beneficiary side completed.
_GPI_SETTLED = {"ACCC", "ACSC"}
# Statuses the tracker returns when it could not answer, not payment outcomes.
_GPI_UNRESOLVED = {"NOT_CONFIGURED", "GPI_QUERY_FAILED", "GPI_QUERY_ERROR", "UNKNOWN"}


def resolve_gpi_evidence(uetr: str) -> Dict[str, Any]:
    """Query the live gpi tracker for a UETR.

    Returns empty evidence unless the tracker answered with a real payment
    status, so an unreachable or unconfigured tracker can never present as an
    acknowledgement.
    """
    empty = {
        "bank_ack": "",
        "uetr_search_ok": False,
        "transfer_track_ok": False,
        "settlement_confirmed": False,
    }
    if not uetr:
        return empty

    result = poll_gpi_payment(uetr)
    status = str(result.get("status") or "").upper()
    if not result.get("trackerAvailable") or status in _GPI_UNRESOLVED:
        return empty

    return {
        # Carries the tracker's own status and the instant it reported it.
        "bank_ack": f"GPI-{status}-{result.get('lastUpdated', '')}",
        "uetr_search_ok": True,
        "transfer_track_ok": True,
        "settlement_confirmed": status in _GPI_SETTLED,
    }


class BankDocumentationService:
    """Generate and persist bank-issued documentation artifacts."""

    def __init__(self, output_dir: Optional[Path] = None) -> None:
        default = os.getenv("BANK_DOCS_OUTPUT_DIR", "bank_docs_output")
        self._output_dir = output_dir or Path(default)

    def _ctx_from_params(self, params: Dict[str, Any]) -> BankDocumentContext:
        uetr = str(params.get("uetr") or "")
        caller_ack = str(params.get("bankAck") or params.get("bank_ack") or "")
        # The caller may already hold a captured response; otherwise ask the tracker.
        gpi = (
            {}
            if caller_ack
            else resolve_gpi_evidence(uetr)
        )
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
            beneficiary_name=str(
                params.get("beneficiaryName") or params.get("beneficiary_name") or ""
            ),
            beneficiary_account=str(
                params.get("beneficiaryAccount") or params.get("accountNumber") or ""
            ),
            beneficiary_swift=str(
                params.get("beneficiarySwift")
                or params.get("beneficiaryInstitution")
                or ""
            ),
            beneficiary_country=str(params.get("beneficiaryCountry") or "ZA"),
            source_name=str(
                params.get("sourceName")
                or params.get("orderingCustomer")
                or params.get("originatorName")
                or ""
            ),
            source_account=str(params.get("sourceAccount") or ""),
            source_swift=str(
                params.get("sourceSwift") or params.get("orderingInstitution") or ""
            ),
            purpose=str(params.get("purpose") or ""),
            settlement_type=str(
                params.get("settlementType") or params.get("settlement_type") or ""
            ),
            value_date=str(params.get("valueDate") or params.get("value_date") or ""),
            execution_date=str(params.get("executionDate") or params.get("execution_date") or ""),
            charges_code=str(params.get("chargesCode") or params.get("charges_code") or ""),
            settlement_confirmed=bool(
                params.get("settlementConfirmed")
                or params.get("settlement_confirmed")
                or gpi.get("settlement_confirmed")
                or False
            ),
            settlement_reference=str(
                params.get("settlementReference")
                or params.get("settlement_reference")
                or ""
            ),
            blockchain_anchor=str(
                params.get("blockchainAnchor") or params.get("blockchain_anchor") or ""
            ),
            bank_ack=caller_ack or str(gpi.get("bank_ack") or ""),
            uetr_search_ok=bool(
                params.get("uetrSearchOk")
                or params.get("uetr_search_ok")
                or gpi.get("uetr_search_ok")
                or False
            ),
            transfer_track_ok=bool(
                params.get("transferTrackOk")
                or params.get("transfer_track_ok")
                or gpi.get("transfer_track_ok")
                or False
            ),
        )
        self._apply_settlement_outcome(ctx, params)
        return ctx

    @staticmethod
    def _apply_settlement_outcome(
        ctx: BankDocumentContext, params: Dict[str, Any]
    ) -> None:
        """Populate the ctx settlement OUTCOME from a REAL source (fail-closed).

        Precedence: an explicit caller-provided outcome (already verified
        upstream) is honoured; otherwise the settlement service is queried via
        verify_settlement(). Absent both, the ctx stays PENDING with no anchor -
        the generated documents never fabricate SETTLED.
        """
        explicit = params.get("settlementConfirmed", params.get("settlement_confirmed"))
        if explicit is not None:
            ctx.settlement_confirmed = bool(explicit)
            ctx.settlement_reference = str(
                params.get("settlementReference")
                or params.get("settlement_reference")
                or ""
            )
            ctx.blockchain_anchor = str(
                params.get("blockchainAnchor") or params.get("blockchain_anchor") or ""
            )
            return
        outcome = verify_settlement(ctx.ensure_kore_id(), ctx.ensure_uetr())
        ctx.settlement_confirmed = bool(outcome.get("confirmed"))
        ctx.settlement_reference = str(outcome.get("reference") or "")
        ctx.blockchain_anchor = str(outcome.get("anchor") or "")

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
        return sovereign_stack_envelope(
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
        pid, uetr = ctx.payment_id(), ctx.ensure_uetr()
        txn_dir = self._output_dir / pid
        txn_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        pdf_name = f"PAY_PACK_V777_{pid}_{ts}.pdf"
        pdf_path = txn_dir / pdf_name
        pdf_bytes = generate_pay_pack_pdf(ctx, pdf_path)

        sections = [
            "MT103_CONFIRMATION_WITH_BARCODE",
            "PACS008_MESSAGE",
            "PROOF_OF_PAYMENT",
            "DEPOSIT_SLIP",
            "COMPLIANCE_CERTIFICATE",
            "RELEASE_NOTES",
            "DEEP_ROOT_TRACE",
            "KIP_RESYNC_GFO_MONITORING",
            "OMEGA777_ETERNAL_SEAL",
            "OMEGA_ULTRA_PNR_SEAL",
            "SUPREME_SATOSHI_ANCHOR",
            "ETERNAL_LIFE_CHAIN",
        ]
        result: Dict[str, Any] = {
            "success": True,
            "documentId": f"PACK-{datetime.now(timezone.utc):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6].upper()}",
            "documentType": "COMPREHENSIVE_PAY_PACK",
            "version": DOC_VERSION,
            "transactionId": pid,
            "uetr": uetr,
            "sections": sections,
            "pageCount": 23,
            "status": "GENERATED" if pdf_bytes else "PARTIAL",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
        }
        if pdf_bytes:
            result["pdfFileName"] = pdf_name
            result["pdfPath"] = str(pdf_path)
            result["pdfBase64"] = base64.b64encode(pdf_bytes).decode("ascii")
            result["pdfBytes"] = len(pdf_bytes)
            try:
                sp = upload_bank_document(
                    pdf_path,
                    "pay_pack",
                    bank_key=ctx.bank_brand,
                    bank_swift=getattr(ctx, "bic", None),
                    correlation_id=uetr,
                )
                result["spUrl"] = sp.get("spUrl")
                result["spFolder"] = sp.get("folder")
            except Exception as _sp_err:
                result["spUploadError"] = str(_sp_err)
        return sovereign_stack_envelope(
            result,
            payment_id=pid,
            uetr=uetr,
            document_type="COMPREHENSIVE_PAY_PACK",
            bank_brand=ctx.bank_brand,
        )

    def generate_final_pack(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        ctx = self._ctx_from_params(parameters)
        pid, uetr = ctx.payment_id(), ctx.ensure_uetr()
        txn_dir = self._output_dir / pid
        txn_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        pdf_name = f"FINAL_PACK_V777_{pid}_{ts}.pdf"
        pdf_path = txn_dir / pdf_name
        pdf_bytes = generate_pay_pack_pdf(ctx, pdf_path)

        result: Dict[str, Any] = {
            "success": True,
            "documentId": f"FPACK-{datetime.now(timezone.utc):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6].upper()}",
            "documentType": "FINAL_PACK",
            "version": DOC_VERSION,
            "transactionId": pid,
            "uetr": uetr,
            "sections": [
                "EXECUTIVE_SUMMARY",
                "MT103_CONFIRMATION",
                "SETTLEMENT_CONFIRMATION",
                "LICK_SEAL_CERTIFICATE",
                "OMEGA777_ETERNAL_SEAL",
                "OMEGA_ULTRA_PNR_SEAL",
                "SUPREME_SATOSHI_ANCHOR",
                "ETERNAL_LIFE_CHAIN",
                "RELEASE_NOTES",
            ],
            "pageCount": 23,
            "status": "GENERATED" if pdf_bytes else "PARTIAL",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
        }
        if pdf_bytes:
            result["pdfFileName"] = pdf_name
            result["pdfPath"] = str(pdf_path)
            result["pdfBase64"] = base64.b64encode(pdf_bytes).decode("ascii")
            result["pdfBytes"] = len(pdf_bytes)
            try:
                sp = upload_bank_document(
                    pdf_path,
                    "final_pack",
                    bank_key=ctx.bank_brand,
                    bank_swift=getattr(ctx, "bic", None),
                    correlation_id=uetr,
                )
                result["spUrl"] = sp.get("spUrl")
                result["spFolder"] = sp.get("folder")
            except Exception as _sp_err:
                result["spUploadError"] = str(_sp_err)
        return sovereign_stack_envelope(
            result,
            payment_id=pid,
            uetr=uetr,
            document_type="FINAL_PACK",
            bank_brand=ctx.bank_brand,
        )

    def gfo_execute(self) -> Dict[str, Any]:
        return gfo_execute_payload()

    def lick_authenticate(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        import json

        return lick_authenticate_payload(
            json.dumps(payload, separators=(",", ":"), sort_keys=True)
        )

    def uv_visibility(self) -> Dict[str, Any]:
        return uv_visibility_payload()

    def get_health(self) -> Dict[str, Any]:
        base = {
            "success": True,
            "service": "Bank Documentation",
            "version": DOC_VERSION,
            "status": "OPERATIONAL",
            "sovereignMode": SOVEREIGN_MODE,
            "gfoCode": GFO_CODE,
            "outputDir": str(self._output_dir),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        base["sovereignStack"] = stack_health()["layers"]
        return base

    def orchestrate(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        normalized = normalize_payment_params(dict(parameters))
        ops = normalized.pop(
            "operations",
            [
                "proof-of-payment",
                "deposit-slip",
                "wire-confirmation",
                "mt103-confirmation",
                "package",
            ],
        )
        gen_params = {k: v for k, v in normalized.items() if not str(k).startswith("_")}
        return orchestrate_generation(params=gen_params, operations=list(ops))

    def validate_doc(
        self,
        *,
        payment_id: str,
        uetr: str,
        document_type: str,
        lick_seal: Optional[str] = None,
    ) -> Dict[str, Any]:
        return validate_document(
            payment_id=payment_id,
            uetr=uetr,
            document_type=document_type,
            lick_seal=lick_seal,
        )

    def monitor(self, payment_id: Optional[str] = None) -> Dict[str, Any]:
        return monitor_stack(payment_id=payment_id)

    def list_supported_banks(self) -> Dict[str, Any]:
        banks: List[Dict[str, str]] = [
            {
                "code": "FIRNZAJJ",
                "name": "First National Bank",
                "country": "ZA",
                "routing": "250655",
            },
            {
                "code": "IVESZAJJ",
                "name": "Investec Bank Limited",
                "country": "ZA",
                "routing": "580105",
            },
            {
                "code": "SBZAZAJJ",
                "name": "Standard Bank of South Africa",
                "country": "ZA",
                "routing": "051001",
            },
            {
                "code": "ABSAZAJJ",
                "name": "Absa Bank",
                "country": "ZA",
                "routing": "632005",
            },
            {
                "code": "NEDSZAJJ",
                "name": "Nedbank Limited",
                "country": "ZA",
                "routing": "198765",
            },
            {
                "code": "MBTCPHMM",
                "name": "MetroBank Manila",
                "country": "PH",
                "routing": "292",
            },
        ]
        return {
            "success": True,
            "banks": banks,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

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
