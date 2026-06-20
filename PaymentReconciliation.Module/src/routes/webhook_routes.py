"""
PACS Webhook Routes for Universal Settlement Processing
Receives settlements from /api/pacs/webhook endpoint
"""

import json
import logging

from config.bank_config import PACS_MESSAGE_TYPE, get_bank_by_swift
from flask import Blueprint, jsonify, request
from models.reconciliation_models import Settlement, get_session
from services.reconciliation_service import attempt_match

webhook_bp = Blueprint("webhook", __name__)
logger = logging.getLogger(__name__)


@webhook_bp.route("/webhook/pacs", methods=["POST"])
def pacs_webhook():
    """
    Universal PACS webhook endpoint
    Receives ISO 20022 PACS.008 settlements from all banks
    """
    try:
        data = request.json
        headers = dict(request.headers)

        logger.info(f"Received PACS webhook: {json.dumps(data, indent=2)}")

        message_type = headers.get("X-PACS-Message-Type", "")
        if message_type != PACS_MESSAGE_TYPE:
            logger.warning(f"Unexpected PACS message type: {message_type}")

        transaction_id = data.get("transaction_id") or data.get("transactionId")
        amount = float(data.get("amount", 0))
        currency = data.get("currency", "USD")

        beneficiary = data.get("beneficiary", {})
        swift_code = beneficiary.get("swift_code") or beneficiary.get("swiftCode")
        account_number = beneficiary.get("account_number") or beneficiary.get(
            "accountNumber"
        )

        bank_config = get_bank_by_swift(swift_code) if swift_code else None

        if not bank_config:
            logger.error(f"Unknown SWIFT code: {swift_code}")
            return (
                jsonify(
                    {"status": "error", "message": f"Unknown SWIFT code: {swift_code}"}
                ),
                400,
            )

        provider = bank_config["id"]

        session = get_session()
        try:
            existing = (
                session.query(Settlement)
                .filter_by(provider_transaction_id=transaction_id)
                .first()
            )

            if existing:
                logger.info(f"Settlement {transaction_id} already processed")
                return jsonify({"status": "already_processed"}), 200

            pacs008 = data.get("pacs008", {})
            message_id = None
            if pacs008:
                doc = pacs008.get("Document", {})
                grp_hdr = doc.get("CstmrCdtTrfInitn", {}).get("GrpHdr", {})
                message_id = grp_hdr.get("MsgId")

            settlement = Settlement(
                provider=provider,
                provider_transaction_id=transaction_id,
                account_number=account_number,
                amount=amount,
                currency=currency,
                status=data.get("status", "SUCCESS"),
                matched=False,
                pacs_message_id=message_id,
                swift_reference=swift_code,
                uetr=data.get("uetr"),
                trn=data.get("trn"),
                webhook_data=json.dumps(data),
            )

            session.add(settlement)
            session.commit()

            if settlement.status == "SUCCESS":
                matched = attempt_match(session, settlement)
                logger.info(f"Settlement {transaction_id} matched: {matched}")

            return (
                jsonify(
                    {
                        "status": "acknowledged",
                        "settlement_id": settlement.id,
                        "provider": provider,
                        "matched": settlement.matched,
                    }
                ),
                200,
            )

        finally:
            session.close()

    except Exception as e:
        logger.exception("PACS webhook processing failed")
        return jsonify({"status": "error", "message": str(e)}), 500


@webhook_bp.route("/webhook/health", methods=["GET"])
def webhook_health():
    """Health check endpoint"""
    return jsonify({"status": "healthy"}), 200
