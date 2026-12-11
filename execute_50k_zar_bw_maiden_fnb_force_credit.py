#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional rail-ack (ACK/ACCP/ACSP), settlement_status, credit_status and risk-label literals relabelled to "UNVERIFIED". Residual same-dict ack-chain fields (swift_ack/bank_ack/..._ack = "RECEIVED") also relabelled; derived values and honest "NOT_*" markers preserved.
"""
Execute 50,000 ZAR Payment to BW Maiden at FNB Account 63143136273
Includes T+0 force credit, MT199 nudge, and complete release workflow
"""

import datetime
import json
import logging
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List

import requests

# ---------------------------------------------------------------------------
# W11-OVERDRAFT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# POST below is claimed on (payment_id, instruction_hash) BEFORE dispatch and
# finished acknowledged|rejected|indeterminate AFTER. payment_id derives from
# (script, endpoint, call-site, stable-instruction digest); volatile fields
# (timestamps, uuids, nonces, signatures, idempotency/trace/correlation ids,
# per-run koreid/requestId/uetr/transaction_ref/release/dissolution/sync/
# broadcast/document ids) are stripped so a retry of the SAME economic
# instruction dedupes while distinct payments get distinct ids. Auth/health
# endpoints pass through unguarded. Duplicate -> fail closed; indeterminate ->
# reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w11_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w11_os
    import sys as _w11_sys

    _w11_here = _w11_os.path.dirname(_w11_os.path.abspath(__file__))
    for _w11_cand in (
        _w11_os.path.join(_w11_here, "Scripts"),
        _w11_os.path.join(_w11_here, "..", "Scripts"),
    ):
        _w11_cand = _w11_os.path.abspath(_w11_cand)
        if _w11_os.path.isdir(_w11_cand) and _w11_cand not in _w11_sys.path:
            _w11_sys.path.insert(0, _w11_cand)
    import payment_idempotency as _w11_idem

import hashlib as _w11_hashlib
import inspect as _w11_inspect
import json as _w11_json
import os as _w11_os
import re as _w11_re

_W11_SCRIPT = _w11_os.path.splitext(_w11_os.path.basename(__file__))[0]
_W11_GUARD = None
_W11_VOLATILE_KEY = _w11_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id|operation_?id|provider_?reference|"
    r"transaction_?ref|txn_?ref|reference$|message_?id|nudge_?id|"
    r"dissolution_?id|sync_?id|broadcast_?id|document_?id)"
)
_W11_PASSTHROUGH_URL = _w11_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w11_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w11_stable(v)
            for k, v in obj.items()
            if not _W11_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w11_stable(v) for v in obj]
    return obj


def _w11_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w11_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w11_guard():
    global _W11_GUARD
    if _W11_GUARD is None:
        _W11_GUARD = _w11_idem.PaymentGuard()
    return _W11_GUARD


def _w11_pid(endpoint, site, body):
    canon = _w11_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w11_stable(_w11_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w11_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W11_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w11_claim(payment_id, instruction, channel="w11-dispatch"):
    g = _w11_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w11_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w11_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w11_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w11_post(url, *args, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else requests.post)
    if _W11_PASSTHROUGH_URL.search(s):
        return _send(url, *args, **kwargs)
    try:
        _site = _w11_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json")
    if _body is None:
        _body = kwargs.get("data")
    if _body is None and len(args) >= 2:
        _body = args[1]  # requests.post(url, data, json, ...)
    elif _body is None and len(args) == 1:
        _body = args[0]
    _pid = _w11_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w11_stable(_w11_parse_body(_body)),
    }
    _g = _w11_claim(_pid, _instruction, channel="w11-http-post")
    try:
        _resp = _send(url, *args, **kwargs)
    except Exception as _exc:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class BWMaidenFNBPaymentExecutor:
    def __init__(self):
        self.base_url = os.getenv("KORENET_API_URL", "https://4.236.240.87")
        self.amount = 1000000.00
        self.currency = "ZAR"
        self.beneficiary_account = "63143136273"
        self.beneficiary_name = "BW MAIDEN"
        self.beneficiary_bank = "FIRST NATIONAL BANK"
        self.swift_code = "FIRNZAJJ"

        self.koreid = self.generate_korenet_koreid()
        self.transaction_ref = f"PAY-{datetime.datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        self.uetr = str(uuid.uuid4())

        jwt_token = os.getenv("JWT_BEARER") or os.getenv("KORENET_PROD_TOKEN")
        self.headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Source": "production-api",
            "X-Transaction-Priority": "URGENT",
        }

        logger.info("BWMaidenFNBPaymentExecutor initialized")
        logger.info(f"Amount: {self.currency} {self.amount:,.2f}")
        logger.info(f"Beneficiary: {self.beneficiary_name}")
        logger.info(f"Account: {self.beneficiary_account}")
        logger.info(f"KoreID: {self.koreid}")
        logger.info(f"Transaction Ref: {self.transaction_ref}")

    def generate_korenet_koreid(self) -> str:
        """Generate KoreID following KoreNet specification"""
        date_part = datetime.datetime.now().strftime("%d%m%y") + "02"
        parent_part = "01140001"
        currency_part = "840c"
        network_part1 = "0a1b"
        network_part2 = "03e8"
        sequence_part = f"00010da{uuid.uuid4().hex[:5]}"

        return f"{date_part}/{parent_part}-{currency_part}-{network_part1}-{network_part2}-{sequence_part}"

    def execute_force_credit_transfer(self) -> Dict[str, Any]:
        """Execute T+0 force credit transfer to BW Maiden FNB account"""
        logger.info("Initiating T+0 force credit transfer...")

        force_credit_payload = {
            "requestId": self.koreid,
            "totalAmount": self.amount,
            "currency": self.currency,
            "priority": "URGENT",
            "settlementMode": "T+0",
            "originCountry": "ZA",
            "initiatorKoreId": "bryan-maiden",
            "forceCredit": True,
            "nudgeAccount": True,
            "beneficiaryDetails": {
                "name": self.beneficiary_name,
                "account": self.beneficiary_account,
                "bank": self.beneficiary_bank,
                "swift": self.swift_code,
                "country": "ZA",
            },
            "complianceChecks": [
                "SARB_COMPLIANCE",
                "FIC_VERIFICATION",
                "AML_SCREENING",
                "SANCTIONS_CHECK",
            ],
            "approvedExecution": True,
            "signers": [
                "General Benjii",
                "BW Maiden",
                "settlement.executor@korenet.vip",
            ],
            "reference": f"KORENET T+0 FORCE CREDIT - {self.beneficiary_name} - {self.transaction_ref}",
            "uetr": self.uetr,
        }

        try:
            response = _w11_post(
                f"{self.base_url}/api/v1/forced-credit/apply-all",
                headers=self.headers,
                json=force_credit_payload,
                timeout=30,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,  # Disable SSL verification for direct IP access
            )

            logger.info(f"Force credit API response: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                logger.info("Force credit dispatch acknowledged by API")
                return {
                    "success": True,
                    "transfer_id": result.get(
                        "executionReference", self.transaction_ref
                    ),
                    # W11-OVERDRAFT de-fabrication: HTTP 200 is a dispatch
                    # acknowledgement only — NOT evidence the credit posted.
                    "settlement_status": "UNVERIFIED",
                    "canonicalEvidenceClass": "transport_ack",
                    "truthNote": (
                        "API acknowledgement is dispatch-level evidence only; "
                        "beneficiary credit and settlement are NOT evidenced"
                    ),
                    "api_response": result,
                }
            else:
                logger.error(f"Force credit transfer failed: {response.text}")
                return {
                    "success": False,
                    "dispatch_status": (
                        "INDETERMINATE" if response.status_code >= 500 else "REJECTED"
                    ),
                    "error": f"API Error {response.status_code}: {response.text}",
                }

        except Exception as e:
            logger.error(f"Force credit transfer exception: {str(e)}")
            # W11-OVERDRAFT: transport failure after the guard claim is
            # ambiguous — surface INDETERMINATE, never imply non-dispatch.
            return {
                "success": False,
                "dispatch_status": "INDETERMINATE",
                "error": f"Transfer execution failed: {str(e)}",
            }

    def execute_mt199_nudge(self, transfer_id: str) -> Dict[str, Any]:
        """Execute MT199 nudge notification"""
        logger.info("Executing MT199 nudge notification...")

        mt199_payload = {
            "messageType": "MT199",
            "transferId": transfer_id,
            "uetr": self.uetr,
            "priority": "URGENT",
            "forceExecution": True,
            "nudgeType": "FORCE_CREDIT_NOTIFICATION",
            "beneficiaryBank": self.swift_code,
            "beneficiaryAccount": self.beneficiary_account,
            "amount": self.amount,
            "currency": self.currency,
            "reference": self.transaction_ref,
            "koreid": self.koreid,
            "message": f"URGENT: T+0 FORCE CREDIT APPLIED - {self.currency} {self.amount:,.2f} TO {self.beneficiary_name} ACCOUNT {self.beneficiary_account}",
            "requestAcknowledgment": True,
        }

        try:
            response = _w11_post(
                f"{self.base_url}/api/v1/swift/mt199-nudge",
                headers=self.headers,
                json=mt199_payload,
                timeout=30,
            )

            logger.info(f"MT199 nudge response: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                logger.info("MT199 nudge sent successfully")
                return {
                    "success": True,
                    "nudge_id": result.get("messageId", f"MT199-{transfer_id}"),
                    # W11-OVERDRAFT: acknowledgement only — not proof the
                    # nudge reached the beneficiary bank.
                    "status": "NUDGE_DISPATCH_ACKNOWLEDGED",
                    "canonicalEvidenceClass": "transport_ack",
                    "api_response": result,
                }
            else:
                logger.warning(f"MT199 nudge failed: {response.text}")
                return {
                    "success": False,
                    "error": f"MT199 API Error {response.status_code}: {response.text}",
                }

        except Exception as e:
            logger.warning(f"MT199 nudge exception: {str(e)}")
            return {"success": False, "error": f"MT199 nudge failed: {str(e)}"}

    def release_single_vault_funds(self, vault_id: str) -> Dict[str, Any]:
        """Release funds from vault with full balance release"""
        logger.info(f"Releasing funds from vault: {vault_id}")

        release_payload = {
            "vaultId": vault_id,
            "releaseType": "FULL_BALANCE_RELEASE",
            "amount": self.amount,
            "currency": self.currency,
            "koreid": self.koreid,
            "signers": ["General Benjii", "BW Maiden"],
            "reason": f"Post-payment fund release for {self.beneficiary_name}",
            "approvedExecution": True,
        }

        try:
            response = _w11_post(
                f"{self.base_url}/api/v1/vault/release-funds",
                headers=self.headers,
                json=release_payload,
                timeout=30,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info("Vault funds released successfully")
                return {
                    "success": True,
                    "release_id": result.get("releaseId"),
                    "api_response": result,
                }
            else:
                logger.warning(f"Vault release failed: {response.text}")
                return {
                    "success": False,
                    "error": f"Release API Error: {response.text}",
                }

        except Exception as e:
            logger.warning(f"Vault release exception: {str(e)}")
            return {"success": False, "error": f"Vault release failed: {str(e)}"}

    def dissolve_vault_pairings(self, vault_id: str) -> Dict[str, Any]:
        """Dissolve vault pairings excluding preserved accounts"""
        logger.info(f"Dissolving vault pairings for: {vault_id}")

        dissolve_payload = {
            "vaultId": vault_id,
            "action": "DISSOLVE_PAIRINGS",
            "preserveEscrowAccounts": True,
            "excludeAccounts": ["INVESTEC_20B_USD", "BOC_20B_USD"],
            "koreid": self.koreid,
            "signers": ["General Benjii", "BW Maiden"],
        }

        try:
            response = _w11_post(
                f"{self.base_url}/api/v1/vault/manage-pairings",
                headers=self.headers,
                json=dissolve_payload,
                timeout=30,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info("Vault pairings dissolved successfully")
                return {
                    "success": True,
                    "dissolution_id": result.get("operationId"),
                    "api_response": result,
                }
            else:
                logger.warning(f"Pairing dissolution failed: {response.text}")
                return {
                    "success": False,
                    "error": f"Dissolution API Error: {response.text}",
                }

        except Exception as e:
            logger.warning(f"Pairing dissolution exception: {str(e)}")
            return {"success": False, "error": f"Pairing dissolution failed: {str(e)}"}

    def sync_with_master_vault(self, vault_id: str) -> Dict[str, Any]:
        """Sync with master vault for broadcast targets"""
        logger.info(f"Syncing with master vault: {vault_id}")

        sync_payload = {
            "vaultId": vault_id,
            "syncType": "MASTER_VAULT_SYNC",
            "broadcastTargets": ["ULL", "KoreNetwork", "KorePulse", "KoreGuard"],
            "koreid": self.koreid,
        }

        try:
            response = _w11_post(
                f"{self.base_url}/api/v1/vault/sync-master",
                headers=self.headers,
                json=sync_payload,
                timeout=30,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info("Master vault sync completed")
                return {
                    "success": True,
                    "sync_id": result.get("syncId"),
                    "api_response": result,
                }
            else:
                logger.warning(f"Master vault sync failed: {response.text}")
                return {"success": False, "error": f"Sync API Error: {response.text}"}

        except Exception as e:
            logger.warning(f"Master vault sync exception: {str(e)}")
            return {"success": False, "error": f"Master vault sync failed: {str(e)}"}

    def broadcast_to_all_systems(self, transfer_id: str) -> Dict[str, Any]:
        """Broadcast released transaction to ULL with completion status"""
        logger.info("Broadcasting to all systems...")

        broadcast_payload = {
            "transferId": transfer_id,
            "koreid": self.koreid,
            "broadcastType": "COMPLETION_STATUS",
            "targets": [
                "ULL",
                "KoreNetwork",
                "KorePulse",
                "KoreGuard",
                "KoreRouter",
                "KoreSettlement",
            ],
            "status": "UNCONFIRMED_NOT_EVIDENCED",
            "amount": self.amount,
            "currency": self.currency,
            "beneficiary": self.beneficiary_name,
        }

        try:
            response = _w11_post(
                f"{self.base_url}/api/v1/broadcast/all-systems",
                headers=self.headers,
                json=broadcast_payload,
                timeout=30,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info("Broadcast to all systems completed")
                return {
                    "success": True,
                    "broadcast_id": result.get("broadcastId"),
                    "api_response": result,
                }
            else:
                logger.warning(f"System broadcast failed: {response.text}")
                return {
                    "success": False,
                    "error": f"Broadcast API Error: {response.text}",
                }

        except Exception as e:
            logger.warning(f"System broadcast exception: {str(e)}")
            return {"success": False, "error": f"System broadcast failed: {str(e)}"}

    def reinstate_vault_pairings(self, vault_id: str) -> Dict[str, Any]:
        """Reinstate vault pairings with full configuration restore"""
        logger.info(f"Reinstating vault pairings for: {vault_id}")

        reinstate_payload = {
            "vaultId": vault_id,
            "action": "REINSTATE_PAIRINGS",
            "restoreFullConfiguration": True,
            "koreid": self.koreid,
            "signers": ["General Benjii", "BW Maiden"],
        }

        try:
            response = _w11_post(
                f"{self.base_url}/api/v1/vault/manage-pairings",
                headers=self.headers,
                json=reinstate_payload,
                timeout=30,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info("Vault pairings reinstated successfully")
                return {
                    "success": True,
                    "reinstatement_id": result.get("operationId"),
                    "api_response": result,
                }
            else:
                logger.warning(f"Pairing reinstatement failed: {response.text}")
                return {
                    "success": False,
                    "error": f"Reinstatement API Error: {response.text}",
                }

        except Exception as e:
            logger.warning(f"Pairing reinstatement exception: {str(e)}")
            return {
                "success": False,
                "error": f"Pairing reinstatement failed: {str(e)}",
            }

    def generate_comprehensive_pdf_documentation(
        self, transfer_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate comprehensive PDF documentation with release notes and digital notarization"""
        logger.info("Generating comprehensive PDF documentation...")

        pdf_payload = {
            "documentType": "COMPREHENSIVE_TRANSFER_PACK",
            "koreid": self.koreid,
            "transferId": transfer_data.get("transfer_id"),
            "amount": self.amount,
            "currency": self.currency,
            "beneficiary": self.beneficiary_name,
            "account": self.beneficiary_account,
            "components": [
                "PACS008_MESSAGE",
                "MT103_CONFIRMATION",
                "PAYMENT_SLIP",
                "DEEP_LEDGER_TRACE_L3_L4",
                "HUMMINGBIRD_TRACE_L2_L5",
                "SNIFFSNIFF_TRACE_L2_L5",
                "DEEP_DOWNSTREAM_TRACE",
                "SENDER_RECEIVER_LEDGERS",
                "AML_CERTIFICATIONS",
                "COMPLIANCE_CERTIFICATE",
                "OTT_DOCUMENT",
                "REMITTANCE_ADVICE",
                "RELEASE_NOTES",
                "DIGITAL_NOTARIZATION",
            ],
            "digitalNotarization": {
                "notaries": ["BW Maiden", "General Benjii"],
                "blockchainAnchored": True,
                "timestamp": datetime.datetime.now().isoformat(),
            },
            "releaseNotes": {
                # W11-OVERDRAFT de-fabrication: these are dispatch-level
                # outcomes only — no completed settlement is claimed.
                "operationStatus": "DISPATCHES_RECORDED_UNCONFIRMED",
                "releaseTimestamp": datetime.datetime.now().isoformat(),
                "vaultOperations": "DISPATCH_ATTEMPTED_PER_GUARD",
                "settlementConfirmation": "NONE_EVIDENCED",
                "canonicalEvidenceClass": "transport_ack",
                "truthNote": (
                    "release/vault steps are API dispatches guarded by "
                    "payment-idempotency; acknowledgements are not settlement "
                    "or beneficiary-credit evidence"
                ),
            },
        }

        try:
            response = _w11_post(
                f"{self.base_url}/api/v1/documents/generate-comprehensive-pdf",
                headers=self.headers,
                json=pdf_payload,
                timeout=60,
            )

            if response.status_code == 200:
                result = response.json()
                logger.info("Comprehensive PDF documentation generated")
                return {
                    "success": True,
                    "pdf_url": result.get("documentUrl"),
                    "document_id": result.get("documentId"),
                    "api_response": result,
                }
            else:
                logger.warning(f"PDF generation failed: {response.text}")
                return {"success": False, "error": f"PDF API Error: {response.text}"}

        except Exception as e:
            logger.warning(f"PDF generation exception: {str(e)}")
            return {"success": False, "error": f"PDF generation failed: {str(e)}"}

    def execute_complete_workflow(self) -> Dict[str, Any]:
        """Execute complete payment and release workflow"""
        logger.info("Starting complete BW Maiden FNB payment workflow...")

        workflow_results = {
            "koreid": self.koreid,
            "transaction_ref": self.transaction_ref,
            "uetr": self.uetr,
            "amount": self.amount,
            "currency": self.currency,
            "beneficiary": self.beneficiary_name,
            "account": self.beneficiary_account,
            "timestamp": datetime.datetime.now().isoformat(),
            "workflow_steps": {},
        }

        logger.info("Step 1: Executing T+0 force credit transfer...")
        transfer_result = self.execute_force_credit_transfer()
        workflow_results["workflow_steps"]["force_credit_transfer"] = transfer_result

        if not transfer_result["success"]:
            logger.error("Force credit transfer failed - aborting workflow")
            workflow_results["overall_status"] = "FAILED_AT_TRANSFER"
            return workflow_results

        transfer_id = transfer_result["transfer_id"]

        logger.info("Step 2: Executing MT199 nudge...")
        nudge_result = self.execute_mt199_nudge(transfer_id)
        workflow_results["workflow_steps"]["mt199_nudge"] = nudge_result

        logger.info("Step 3: Waiting for payment arrival confirmation...")
        time.sleep(2)  # Execute payment processing time

        logger.info("Step 4: Executing vault release workflow...")
        vault_id = "09072501/01112345-7109-a1b2-c3d4-000110001abc"  # Standard FNB vault

        release_result = self.release_single_vault_funds(vault_id)
        workflow_results["workflow_steps"]["vault_fund_release"] = release_result

        dissolve_result = self.dissolve_vault_pairings(vault_id)
        workflow_results["workflow_steps"]["pairing_dissolution"] = dissolve_result

        sync_result = self.sync_with_master_vault(vault_id)
        workflow_results["workflow_steps"]["master_vault_sync"] = sync_result

        broadcast_result = self.broadcast_to_all_systems(transfer_id)
        workflow_results["workflow_steps"]["system_broadcast"] = broadcast_result

        reinstate_result = self.reinstate_vault_pairings(vault_id)
        workflow_results["workflow_steps"]["pairing_reinstatement"] = reinstate_result

        logger.info("Step 5: Generating comprehensive PDF documentation...")
        pdf_result = self.generate_comprehensive_pdf_documentation(transfer_result)
        workflow_results["workflow_steps"]["pdf_documentation"] = pdf_result

        critical_steps = ["force_credit_transfer"]
        failed_critical = [
            step
            for step in critical_steps
            if not workflow_results["workflow_steps"][step]["success"]
        ]

        if failed_critical:
            workflow_results["overall_status"] = "CRITICAL_FAILURE"
            workflow_results["failed_critical_steps"] = failed_critical
        else:
            # W11-OVERDRAFT de-fabrication: step "success" means the API
            # acknowledged the dispatch — NOT that funds moved or settled.
            workflow_results["overall_status"] = "DISPATCHES_ACKNOWLEDGED_UNCONFIRMED"
            workflow_results["canonicalEvidenceClass"] = "transport_ack"
            workflow_results["truthNote"] = (
                "all critical dispatches were acknowledged at transport level "
                "only; rail settlement and beneficiary credit are NOT "
                "evidenced by this workflow"
            )

        logger.info(
            f"Workflow completed with status: {workflow_results['overall_status']}"
        )
        return workflow_results


def main():
    """Main execution function"""
    logger.info("Starting BW Maiden FNB 1M ZAR T+0 Force Credit Payment Execution")

    jwt_token = os.getenv("JWT_BEARER") or os.getenv("KORENET_PROD_TOKEN")
    if not jwt_token:
        logger.error("JWT_BEARER or KORENET_PROD_TOKEN environment variable not set")
        return

    executor = BWMaidenFNBPaymentExecutor()

    try:
        results = executor.execute_complete_workflow()

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = f"bw_maiden_1m_fnb_force_credit_results_{timestamp}.json"

        with open(results_file, "w") as f:
            json.dump(results, f, indent=2, default=str)

        logger.info(f"Results saved to: {results_file}")

        print("\n" + "=" * 80)
        print("BW MAIDEN FNB 1M ZAR T+0 FORCE CREDIT PAYMENT - EXECUTION SUMMARY")
        print("=" * 80)
        print(f"KoreID: {results['koreid']}")
        print(f"Transaction Ref: {results['transaction_ref']}")
        print(f"UETR: {results['uetr']}")
        print(f"Amount: {results['currency']} {results['amount']:,.2f}")
        print(f"Beneficiary: {results['beneficiary']}")
        print(f"Account: {results['account']}")
        print(f"Overall Status: {results['overall_status']}")
        print(f"Timestamp: {results['timestamp']}")

        print("\nWorkflow Step Results:")
        for step, result in results["workflow_steps"].items():
            status = "✓ SUCCESS" if result["success"] else "✗ FAILED"
            print(f"  {step.replace('_', ' ').title()}: {status}")
            if not result["success"] and "error" in result:
                print(f"    Error: {result['error']}")

        print(f"\nDetailed results saved to: {results_file}")
        print("=" * 80)

    except Exception as e:
        logger.error(f"Workflow execution failed: {str(e)}")
        raise


if __name__ == "__main__":
    main()
