"""
KoreNet Fabric Data — CardOperations gRPC Servicer Implementation

Concrete implementation of the CardOperationsServicer abstract base.
Routes gRPC calls to the KoreNet API (/api/v1/cards/*) which delegates to
EnhancedCardOperationsOrchestrator.cs for all business logic.

Registered via:
    add_CardOperationsServicer_to_server(CardOperationsServicerImpl(), server)
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from typing import Any, Dict

import grpc
import requests

import card_operations_pb2 as pb2
from card_operations_pb2_grpc import CardOperationsServicer

logger = logging.getLogger("KoreNet.Fabric.CardOperations.Servicer")

_API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
_LICK_KEY = os.getenv("KORE_LICK_HMAC_KEY", os.getenv("LICK_HMAC_SECRET", ""))
_TIMEOUT = int(os.getenv("GRPC_HTTP_TIMEOUT", "30"))


def _lick_headers(payload: Dict[str, Any]) -> Dict[str, str]:
    ts = str(int(time.time()))
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    sig_raw = hmac.new(_LICK_KEY.encode(), (body + "\n" + ts).encode(), hashlib.sha256).hexdigest()
    return {
        "Content-Type": "application/json",
        "X-GRPC-Bridge": "fabric-card-ops",
        "x-lick-ts": ts,
        "x-lick-sig": f"LICK-CARD-OPS-{sig_raw[:40]}",
        "x-lick-variant": "lick-card-ops",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }


def _post(endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    url = f"{_API_BASE}/{endpoint}"
    hdrs = _lick_headers(payload)
    try:
        r = requests.post(url, json=payload, headers=hdrs, timeout=_TIMEOUT)
        return r.json() if r.ok else {"success": False, "error": r.text[:400]}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def _get(endpoint: str) -> Dict[str, Any]:
    url = f"{_API_BASE}/{endpoint}"
    hdrs = _lick_headers({})
    try:
        r = requests.get(url, headers=hdrs, timeout=_TIMEOUT)
        return r.json() if r.ok else {"success": False, "error": r.text[:400]}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


class CardOperationsServicerImpl(CardOperationsServicer):
    """
    Production implementation of fabricdata.CardOperations gRPC service.

    All methods delegate to the KoreNet REST API which is backed by
    EnhancedCardOperationsOrchestrator.cs and FabricDbContext.
    """

    # -------------------------------------------------------------------------
    # PairCardWithVault
    # -------------------------------------------------------------------------
    def PairCardWithVault(self, request, context):
        logger.info("PairCardWithVault: card=...%s vault=%s", request.card_number[-4:], request.vault_id)
        payload = {
            "cardNumber": request.card_number,
            "cardNetwork": request.card_network,
            "vaultId": request.vault_id,
            "primaryFundingSource": request.primary_funding_source,
            "autoTopupEnabled": request.auto_topup_enabled,
            "autoTopupThreshold": request.auto_topup_threshold,
            "autoTopupAmount": request.auto_topup_amount,
            "cardLimits": {
                "dailyLimit": request.card_limits.daily_limit,
                "weeklyLimit": request.card_limits.weekly_limit,
                "monthlyLimit": request.card_limits.monthly_limit,
                "perTransactionLimit": request.card_limits.per_transaction_limit,
                "atmDailyLimit": request.card_limits.atm_daily_limit,
            } if request.HasField("card_limits") else {},
            "threeDSecureEnabled": request.three_d_secure_enabled,
            "ledgerSyncEnabled": request.ledger_sync_enabled,
            "balanceSyncEnabled": request.balance_sync_enabled,
            "contactlessEnabled": request.contactless_enabled,
            "onlineTransactionsEnabled": request.online_transactions_enabled,
            "internationalTransactionsEnabled": request.international_transactions_enabled,
            "atmWithdrawalsEnabled": request.atm_withdrawals_enabled,
            "auditTags": list(request.audit_tags),
            "idempotencyKey": request.idempotency_key or str(uuid.uuid4()),
        }
        resp = _post("cards/pair-vault", payload)
        return pb2.PairCardWithVaultResponse(
            success=bool(resp.get("success", False)),
            pairing_id=str(resp.get("pairingId", resp.get("id", ""))),
            card_last_4=request.card_number[-4:],
            vault_id=request.vault_id,
            error=str(resp.get("error", "")),
        )

    # -------------------------------------------------------------------------
    # DissolveCardVaultLink
    # -------------------------------------------------------------------------
    def DissolveCardVaultLink(self, request, context):
        logger.info("DissolveCardVaultLink: card=...%s vault=%s", request.card_number[-4:], request.vault_id)
        payload = {
            "cardNumber": request.card_number,
            "vaultId": request.vault_id,
            "reason": request.reason,
            "auditTags": list(request.audit_tags),
            "idempotencyKey": request.idempotency_key or str(uuid.uuid4()),
        }
        resp = _post("cards/dissolve-vault-link", payload)
        return pb2.DissolveCardVaultLinkResponse(
            success=bool(resp.get("success", False)),
            message=str(resp.get("message", "")),
            error=str(resp.get("error", "")),
        )

    # -------------------------------------------------------------------------
    # DissolveBankAccountPairing
    # -------------------------------------------------------------------------
    def DissolveBankAccountPairing(self, request, context):
        logger.info("DissolveBankAccountPairing: vault=%s account=%s bank=%s",
                     request.vault_id, request.account_number, request.bank_name)
        payload = {
            "vaultId": request.vault_id,
            "accountNumber": request.account_number,
            "bankName": request.bank_name,
            "swiftCode": request.swift_code,
            "reason": request.reason,
            "auditTags": list(request.audit_tags),
            "idempotencyKey": request.idempotency_key or str(uuid.uuid4()),
        }
        resp = _post("cards/dissolve-bank-pairing", payload)
        return pb2.DissolveBankAccountPairingResponse(
            success=bool(resp.get("success", False)),
            message=str(resp.get("message", "")),
            error=str(resp.get("error", "")),
        )

    # -------------------------------------------------------------------------
    # LoadCardWithSettlement
    # -------------------------------------------------------------------------
    def LoadCardWithSettlement(self, request, context):
        logger.info("LoadCardWithSettlement: card=...%s amount=%.2f %s vault=%s",
                     request.card_number[-4:], request.amount, request.currency, request.vault_id)
        payload = {
            "cardNumber": request.card_number,
            "amount": request.amount,
            "currency": request.currency,
            "vaultId": request.vault_id,
            "settlementType": request.settlement_type or "T0",
            "settlementImmediate": request.settlement_immediate,
            "flashSettle": request.flash_settle,
            "amlCheck": request.aml_check,
            "sanctionsCheck": request.sanctions_check,
            "kycVerification": request.kyc_verification,
            "reference": request.reference,
            "signers": list(request.signers),
            "approvedExecution": request.approved_execution,
            "dryRun": request.dry_run,
            "auditTags": list(request.audit_tags),
            "idempotencyKey": request.idempotency_key or str(uuid.uuid4()),
        }
        resp = _post("cards/load-settlement", payload)
        return pb2.LoadCardWithSettlementResponse(
            success=bool(resp.get("success", False)),
            transaction_id=str(resp.get("transactionId", "")),
            settlement_id=str(resp.get("settlementId", "")),
            amount_loaded=float(resp.get("amountLoaded", request.amount)),
            currency=str(resp.get("currency", request.currency)),
            settlement_status=str(resp.get("settlementStatus", "")),
            blockchain_anchor_hash=str(resp.get("blockchainAnchorHash", "")),
            error=str(resp.get("error", "")),
        )

    # -------------------------------------------------------------------------
    # RegisterPANWithIssuer
    # -------------------------------------------------------------------------
    def RegisterPANWithIssuer(self, request, context):
        logger.info("RegisterPANWithIssuer: card=...%s issuer=%s network=%s",
                     request.card_number[-4:], request.issuer, request.card_network)
        payload = {
            "cardNumber": request.card_number,
            "cardNetwork": request.card_network,
            "issuer": request.issuer,
            "vaultId": request.vault_id,
            "fundingSource": request.funding_source,
            "threeDSecureEnabled": request.three_d_secure_enabled,
            "contactlessEnabled": request.contactless_enabled,
            "onlineTransactionsEnabled": request.online_transactions_enabled,
            "internationalTransactionsEnabled": request.international_transactions_enabled,
            "atmWithdrawalsEnabled": request.atm_withdrawals_enabled,
            "auditTags": list(request.audit_tags),
            "idempotencyKey": request.idempotency_key or str(uuid.uuid4()),
            "cardholderName": request.cardholder_name,
            "expiryMonth": request.expiry_month,
            "expiryYear": request.expiry_year,
            "cardType": request.card_type,
            "deliveryAddress": request.delivery_address,
        }
        resp = _post("cards/register-pan", payload)
        return pb2.RegisterPANWithIssuerResponse(
            success=bool(resp.get("success", False)),
            registration_id=str(resp.get("registrationId", "")),
            issuer_response=str(resp.get("issuerResponse", "")),
            error=str(resp.get("error", "")),
        )

    # -------------------------------------------------------------------------
    # SyncCardToLedger
    # -------------------------------------------------------------------------
    def SyncCardToLedger(self, request, context):
        logger.info("SyncCardToLedger: card=...%s vault=%s", request.card_number[-4:], request.vault_id)
        payload = {
            "cardNumber": request.card_number,
            "vaultId": request.vault_id,
            "syncToMasterVault": request.sync_to_master_vault,
            "syncToUll": request.sync_to_ull,
            "syncToBanks": request.sync_to_banks,
            "syncToBlockchain": request.sync_to_blockchain,
            "auditTags": list(request.audit_tags),
            "idempotencyKey": request.idempotency_key or str(uuid.uuid4()),
        }
        resp = _post("cards/sync-ledger", payload)
        synced = resp.get("syncedSystems", [])
        return pb2.SyncCardToLedgerResponse(
            success=bool(resp.get("success", False)),
            sync_id=str(resp.get("syncId", "")),
            synced_systems=list(synced),
            blockchain_anchor_hash=str(resp.get("blockchainAnchorHash", "")),
            error=str(resp.get("error", "")),
        )

    # -------------------------------------------------------------------------
    # BroadcastCardUpdate
    # -------------------------------------------------------------------------
    def BroadcastCardUpdate(self, request, context):
        logger.info("BroadcastCardUpdate: card=...%s type=%s", request.card_number[-4:], request.update_type)
        payload = {
            "cardNumber": request.card_number,
            "vaultId": request.vault_id,
            "updateType": request.update_type,
            "updateData": dict(request.update_data),
            "targetSystems": list(request.target_systems),
            "auditTags": list(request.audit_tags),
            "idempotencyKey": request.idempotency_key or str(uuid.uuid4()),
        }
        resp = _post("cards/broadcast-update", payload)
        notified = resp.get("notifiedSystems", [])
        return pb2.BroadcastCardUpdateResponse(
            success=bool(resp.get("success", False)),
            broadcast_id=str(resp.get("broadcastId", "")),
            notified_systems=list(notified),
            error=str(resp.get("error", "")),
        )

    # -------------------------------------------------------------------------
    # GetCardDetails
    # -------------------------------------------------------------------------
    def GetCardDetails(self, request, context):
        logger.info("GetCardDetails: card=...%s", request.card_number[-4:])
        params = f"?includeBalance={str(request.include_balance).lower()}&includeTransactions={str(request.include_transactions).lower()}"
        resp = _get(f"cards/{request.card_number}/details{params}")
        limits = None
        if resp.get("cardLimits"):
            lim = resp["cardLimits"]
            limits = pb2.CardLimits(
                daily_limit=float(lim.get("dailyLimit", 0)),
                weekly_limit=float(lim.get("weeklyLimit", 0)),
                monthly_limit=float(lim.get("monthlyLimit", 0)),
                per_transaction_limit=float(lim.get("perTransactionLimit", 0)),
                atm_daily_limit=float(lim.get("atmDailyLimit", 0)),
            )
        return pb2.GetCardDetailsResponse(
            success=bool(resp.get("success", False)),
            card_last_4=str(resp.get("cardLast4", request.card_number[-4:])),
            card_network=str(resp.get("cardNetwork", "")),
            vault_id=str(resp.get("vaultId", "")),
            balance=float(resp.get("balance", 0.0)),
            currency=str(resp.get("currency", "")),
            is_active=bool(resp.get("isActive", False)),
            is_locked=bool(resp.get("isLocked", False)),
            card_limits=limits,
            error=str(resp.get("error", "")),
        )

    # -------------------------------------------------------------------------
    # GetCardBalance
    # -------------------------------------------------------------------------
    def GetCardBalance(self, request, context):
        logger.info("GetCardBalance: card=...%s", request.card_number[-4:])
        resp = _get(f"cards/{request.card_number}/balance")
        return pb2.GetCardBalanceResponse(
            success=bool(resp.get("success", False)),
            balance=float(resp.get("balance", 0.0)),
            currency=str(resp.get("currency", "")),
        )
