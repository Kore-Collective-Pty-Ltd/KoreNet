"""
Admin Routes for Manual Reconciliation and Monitoring
"""

import logging

from config.bank_config import get_all_banks, get_bank_by_id
from flask import Blueprint, jsonify, request
from models.reconciliation_models import (
    LedgerEntry,
    LedgerStatus,
    ReconciliationLog,
    Settlement,
    get_session,
)
from services.reconciliation_service import reconcile_all_providers, reconcile_provider

admin_bp = Blueprint("admin", __name__)
logger = logging.getLogger(__name__)


@admin_bp.route("/admin/reconcile", methods=["POST"])
def admin_reconcile():
    """
    Trigger manual reconciliation
    Query params: provider (optional, specific bank or 'all')
    """
    provider = request.args.get("provider", "all")

    if provider == "all":
        results = reconcile_all_providers()
        return jsonify({"status": "reconciliation_completed", "results": results}), 200
    else:
        if provider not in get_all_banks():
            return (
                jsonify(
                    {"status": "error", "message": f"Unknown provider: {provider}"}
                ),
                400,
            )

        result = reconcile_provider(provider)
        return jsonify({"status": "reconciliation_completed", "result": result}), 200


@admin_bp.route("/admin/unmatched", methods=["GET"])
def admin_unmatched():
    """Get unmatched settlements and pending ledgers"""
    provider = request.args.get("provider")

    session = get_session()
    try:
        unmatched_query = session.query(Settlement).filter_by(matched=False)
        pending_query = session.query(LedgerEntry).filter(
            LedgerEntry.status == LedgerStatus.PENDING
        )

        if provider:
            unmatched_query = unmatched_query.filter_by(provider=provider)
            pending_query = pending_query.filter_by(provider=provider)

        unmatched = unmatched_query.all()
        pending = pending_query.all()

        return (
            jsonify(
                {
                    "unmatched_settlements": [
                        {
                            "id": s.id,
                            "provider": s.provider,
                            "transaction_id": s.provider_transaction_id,
                            "amount": s.amount,
                            "currency": s.currency,
                            "account": s.account_number,
                        }
                        for s in unmatched
                    ],
                    "pending_ledgers": [
                        {
                            "id": l.id,
                            "provider": l.provider,
                            "customer_ref": l.customer_ref,
                            "amount": l.amount,
                            "settled_amount": l.settled_amount,
                            "currency": l.currency,
                            "account": l.account_number,
                        }
                        for l in pending
                    ],
                }
            ),
            200,
        )
    finally:
        session.close()


@admin_bp.route("/admin/stats", methods=["GET"])
def admin_stats():
    """Get reconciliation statistics"""
    session = get_session()
    try:
        stats = {}

        for provider in get_all_banks():
            total_settlements = (
                session.query(Settlement).filter_by(provider=provider).count()
            )
            matched_settlements = (
                session.query(Settlement)
                .filter_by(provider=provider, matched=True)
                .count()
            )
            pending_ledgers = (
                session.query(LedgerEntry)
                .filter_by(provider=provider, status=LedgerStatus.PENDING)
                .count()
            )

            bank_info = get_bank_by_id(provider)

            stats[provider] = {
                "name": bank_info["name"] if bank_info else provider,
                "swift_code": bank_info["swift_code"] if bank_info else "N/A",
                "total_settlements": total_settlements,
                "matched_settlements": matched_settlements,
                "unmatched_settlements": total_settlements - matched_settlements,
                "pending_ledgers": pending_ledgers,
            }

        return jsonify({"stats": stats}), 200
    finally:
        session.close()


@admin_bp.route("/admin/logs", methods=["GET"])
def admin_logs():
    """Get recent reconciliation logs"""
    limit = request.args.get("limit", 50, type=int)
    provider = request.args.get("provider")

    session = get_session()
    try:
        query = session.query(ReconciliationLog).order_by(
            ReconciliationLog.run_at.desc()
        )

        if provider:
            query = query.filter_by(provider=provider)

        logs = query.limit(limit).all()

        return (
            jsonify(
                {
                    "logs": [
                        {
                            "id": log.id,
                            "provider": log.provider,
                            "run_at": log.run_at.isoformat() if log.run_at else None,
                            "note": log.note,
                            "success": log.success,
                            "settlements_processed": log.settlements_processed,
                            "ledgers_matched": log.ledgers_matched,
                        }
                        for log in logs
                    ]
                }
            ),
            200,
        )
    finally:
        session.close()


@admin_bp.route("/admin/health", methods=["GET"])
def admin_health():
    """Admin health check"""
    return jsonify({"status": "healthy"}), 200
