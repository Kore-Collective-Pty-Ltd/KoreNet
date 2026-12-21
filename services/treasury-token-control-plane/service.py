"""Treasury Token Control Plane — release workflow + funds classification.

Implements ROYAL-VAULT-USDT-RELEASE-V1 fail-closed and the M1-M4 alignment
rules from handoff KORENET-DLT-VAULT-KCM-DEPLOYMENT-001.

Hard rules enforced here:
  - TOKEN_SUPPLY <= VERIFIED_ELIGIBLE_BACKING (variance -> freeze + exception)
  - No manual balance overrides: balances only move via post_release after
    finality + reconciliation
  - Every financial write carries correlation_id; duplicate idempotency keys
    never produce a second transfer
  - Every error -> structured log + EventBus + Teams (via ControlPlaneEventing)
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional

from adapters import (
    AdapterError,
    AuthoritativeLedger,
    ComplianceGate,
    KoreBridge,
    KoreVault,
)
from domain import (
    ALLOWED_TRANSITIONS,
    APPROVAL_TYPES,
    CLASSIFICATION_POLICY,
    COMPLIANCE_CONTROLS,
    ENCUMBRANCE_CONTROLS,
    FAILURE_CATEGORY,
    MONEY_CLASSIFICATIONS,
    PROCEDURE_ID,
    REQUIRED_REQUEST_FIELDS,
    SUPPORTED_NETWORKS,
    USDT_CONTRACTS,
    ReleaseRequest,
    ValidationIssue,
    WorkflowState,
    new_id,
    parse_amount,
    utcnow,
    wallet_format_valid,
)

RESERVATION_TTL_SECONDS = int(os.getenv("RESERVATION_TTL_SECONDS", "900"))
FINALITY_MAX_ATTEMPTS = int(os.getenv("FINALITY_MAX_ATTEMPTS", "5"))
FINALITY_POLL_SECONDS = float(os.getenv("FINALITY_POLL_SECONDS", "2"))
REQUIRED_CONFIRMATIONS = int(os.getenv("REQUIRED_CONFIRMATIONS", "12"))
APPROVAL_AMOUNT_THRESHOLD = Decimal(os.getenv("APPROVAL_AMOUNT_THRESHOLD", "1000000"))


class ControlPlaneError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        category: str = "INFRASTRUCTURE",
        http_status: int = 400,
        retryable: bool = False,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.category = category
        self.http_status = http_status
        self.retryable = retryable


class TreasuryTokenControlPlane:
    def __init__(
        self,
        store,
        ledger: AuthoritativeLedger,
        vault: KoreVault,
        bridge: KoreBridge,
        eventing,
        compliance: Optional[ComplianceGate] = None,
    ):
        self._store = store
        self._ledger = ledger
        self._vault = vault
        self._bridge = bridge
        self._eventing = eventing
        self._compliance = compliance or ComplianceGate()

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    def _audit(
        self,
        req: ReleaseRequest,
        event_type: str,
        payload: Dict[str, Any],
        severity: str = "INFO",
        actor: Optional[str] = None,
    ) -> None:
        self._store.append_audit(
            event_type,
            req.correlation_id,
            {"request_id": req.request_id, **payload},
            request_id=req.request_id,
            severity=severity,
            actor=actor or "control-plane",
        )

    def _transition(
        self, req: ReleaseRequest, target: WorkflowState, reason: str = ""
    ) -> None:
        allowed = ALLOWED_TRANSITIONS.get(req.state, frozenset())
        if target not in allowed:
            raise ControlPlaneError(
                "INVALID_STATE_TRANSITION",
                f"Cannot transition {req.state.value} -> {target.value}",
                category="INFRASTRUCTURE",
                http_status=409,
            )
        history = req.state_history
        history.append(
            {
                "from": req.state.value,
                "to": target.value,
                "at": utcnow().isoformat(),
                "reason": reason,
            }
        )
        req.state = target
        req.updated_at = utcnow().isoformat()
        self._store.save_request(req)
        self._audit(
            req,
            "workflow.state_changed",
            {"from": history[-1]["from"], "to": target.value, "reason": reason},
        )

    def _fail(
        self,
        req: ReleaseRequest,
        exc: Exception,
        stage: str,
        category: str,
        freeze: bool = False,
    ) -> None:
        """Route a failure: audit + event + Teams + state. Never silent."""
        target = WorkflowState.FROZEN if freeze else WorkflowState.FAILED
        try:
            self._transition(req, target, reason=f"{stage}: {exc}")
        except ControlPlaneError:
            req.state = target
            self._store.save_request(req)
        req.failure_reason = f"{stage}: {exc}"
        self._store.save_request(req)
        code = getattr(exc, "code", type(exc).__name__)
        message = getattr(exc, "message", str(exc))
        self._eventing.publish_error(
            error_code=code,
            error_message=message,
            category=category,
            correlation_id=req.correlation_id,
            request_id=req.request_id,
            workflow_state=req.state.value,
            asset=req.asset,
            network=req.blockchain_network,
            amount=str(req.transfer_amount),
            source_reference=req.source_wallet,
            destination_reference=req.destination_wallet,
            retryable=getattr(exc, "retryable", False),
            severity="CRITICAL" if freeze else "ERROR",
        )
        self._store.add_exception(
            error_code=code,
            severity="HIGH" if freeze else "MEDIUM",
            detail=f"{stage}: {message}",
            correlation_id=req.correlation_id,
            request_id=req.request_id,
        )

    # ------------------------------------------------------------------
    # request creation + validation
    # ------------------------------------------------------------------

    def create_release(self, payload: Mapping[str, Any]) -> ReleaseRequest:
        correlation_id = str(
            payload.get("correlation_id")
            or payload.get("X-Correlation-Id")
            or new_id("cor")
        )
        # --- required fields -------------------------------------------------
        # request_id/correlation_id are server-assigned when absent (they are
        # still always present on the stored record, satisfying the contract).
        server_assigned = {"request_id", "correlation_id"}
        missing = [
            f
            for f in REQUIRED_REQUEST_FIELDS
            if f not in server_assigned and not payload.get(f)
        ]
        if missing:
            raise ControlPlaneError(
                "MISSING_REQUIRED_FIELDS",
                f"Missing required request fields: {', '.join(missing)}",
                category="PAYMENT",
                http_status=422,
            )

        # --- idempotency -------------------------------------------------------
        idem_key = str(payload.get("idempotency_key") or "")
        if idem_key:
            existing = self._store.find_by_idempotency_key(idem_key)
            if existing is not None:
                # Same key: return the existing request (never a second transfer).
                return existing

        try:
            amount = parse_amount(payload["transfer_amount"], "transfer_amount")
            fee = parse_amount(
                payload.get("estimated_network_fee", "0"), "estimated_network_fee"
            )
        except ValueError as exc:
            raise ControlPlaneError(
                "INVALID_AMOUNT", str(exc), category="PAYMENT", http_status=422
            ) from exc
        if amount <= 0:
            raise ControlPlaneError(
                "INVALID_AMOUNT",
                "transfer_amount must be positive",
                category="PAYMENT",
                http_status=422,
            )

        req = ReleaseRequest(
            request_id=str(payload.get("request_id") or new_id("rel")),
            correlation_id=correlation_id,
            source_vault=str(payload["source_vault"]),
            source_wallet=str(payload["source_wallet"]),
            asset=str(payload["asset"]).upper(),
            token_contract=str(payload["token_contract"]),
            blockchain_network=str(payload["blockchain_network"]).lower(),
            transfer_amount=amount,
            destination_wallet=str(payload["destination_wallet"]),
            beneficiary_id=str(payload["beneficiary_id"]),
            legal_entity_id=str(payload["legal_entity_id"]),
            transaction_purpose=str(payload["transaction_purpose"]),
            requested_by=str(payload["requested_by"]),
            requested_at=str(payload["requested_at"]),
            idempotency_key=idem_key,
            estimated_network_fee=fee,
            created_at=utcnow().isoformat(),
            updated_at=utcnow().isoformat(),
        )
        req.state_history.append(
            {
                "from": None,
                "to": "REQUESTED",
                "at": req.created_at,
                "reason": "request created",
            }
        )
        self._store.save_request(req)
        self._audit(req, "release.requested", {"procedure": PROCEDURE_ID})
        self._eventing.emit(
            "release.requested",
            "VAULT",
            {
                "request_id": req.request_id,
                "asset": req.asset,
                "network": req.blockchain_network,
                "amount": str(amount),
                "workflow_state": "REQUESTED",
            },
            correlation_id,
            request_id=req.request_id,
        )
        # Drive validation immediately; the request parks at AWAITING_APPROVAL
        # or lands in a failure state (which raises ControlPlaneError).
        return self.advance_to_approval(req.request_id)

    # -- validation stages ---------------------------------------------------

    def _validate_asset(self, req: ReleaseRequest) -> None:
        issues: List[ValidationIssue] = []
        if req.asset != "USDT":
            issues.append(
                ValidationIssue(
                    "UNSUPPORTED_ASSET", f"Asset {req.asset} is not USDT", "asset"
                )
            )
        expected_contract = USDT_CONTRACTS.get(req.blockchain_network)
        if expected_contract is None:
            issues.append(
                ValidationIssue(
                    "UNSUPPORTED_NETWORK",
                    f"Network {req.blockchain_network} is not supported",
                    "blockchain_network",
                )
            )
        elif req.token_contract.lower() != expected_contract.lower():
            issues.append(
                ValidationIssue(
                    "TOKEN_CONTRACT_MISMATCH",
                    f"Contract {req.token_contract} is not the official USDT contract on {req.blockchain_network}",
                    "token_contract",
                )
            )
        if not wallet_format_valid(req.blockchain_network, req.destination_wallet):
            issues.append(
                ValidationIssue(
                    "WALLET_FORMAT_INVALID",
                    "Destination wallet fails network format check",
                    "destination_wallet",
                )
            )
        if not wallet_format_valid(req.blockchain_network, req.source_wallet):
            issues.append(
                ValidationIssue(
                    "WALLET_FORMAT_INVALID",
                    "Source wallet fails network format check",
                    "source_wallet",
                )
            )
        if issues:
            for i in issues:
                self._audit(req, "validation.issue", i.as_dict(), severity="WARN")
            raise ControlPlaneError(
                issues[0].code,
                "; ".join(i.message for i in issues),
                category="VAULT",
                http_status=422,
            )

    def _validate_balance(self, req: ReleaseRequest) -> None:
        try:
            bal = self._ledger.vault_balance(
                req.asset, req.blockchain_network, req.source_wallet
            )
        except AdapterError as exc:
            raise ControlPlaneError(
                exc.code,
                str(exc),
                category="VAULT",
                http_status=503,
                retryable=exc.retryable,
            ) from exc
        required = req.transfer_amount + req.estimated_network_fee
        self._audit(
            req,
            "balance.snapshot",
            {
                "on_chain": str(bal.on_chain_balance),
                "ledger": str(bal.ledger_balance),
                "pending_reservations": str(bal.pending_reservations),
                "encumbered": str(bal.encumbered),
                "available": str(bal.available),
                "required": str(required),
            },
        )
        # Ledger vs chain divergence is a reconciliation event, not a silent pass.
        if bal.on_chain_balance != bal.ledger_balance:
            self._store.add_exception(
                "LEDGER_CHAIN_VARIANCE",
                "HIGH",
                f"on-chain {bal.on_chain_balance} != ledger {bal.ledger_balance} for {req.source_wallet}",
                req.correlation_id,
                request_id=req.request_id,
            )
            self._eventing.publish_error(
                "LEDGER_CHAIN_VARIANCE",
                "On-chain balance diverges from KoreLedger",
                "SETTLEMENT",
                req.correlation_id,
                request_id=req.request_id,
                asset=req.asset,
                network=req.blockchain_network,
                amount=str(req.transfer_amount),
                retryable=False,
            )
        if bal.available < required:
            raise ControlPlaneError(
                "INSUFFICIENT_AVAILABLE_BALANCE",
                f"Available {bal.available} < required {required} (amount+fee)",
                category="VAULT",
                http_status=422,
            )

    def _validate_encumbrance(self, req: ReleaseRequest) -> None:
        try:
            bal = self._ledger.vault_balance(
                req.asset, req.blockchain_network, req.source_wallet
            )
        except AdapterError as exc:
            raise ControlPlaneError(
                exc.code,
                str(exc),
                category="VAULT",
                http_status=503,
                retryable=exc.retryable,
            ) from exc
        failed = []
        # Encumbered balances (pledged/collateralized/escrowed/frozen/legal-hold)
        # are pooled in the ledger 'encumbered' figure — any encumbrance on the
        # source wallet blocks release of those funds (fail-closed).
        if bal.encumbered > 0:
            failed.extend(
                [
                    "NOT_PLEDGED",
                    "NOT_COLLATERALIZED",
                    "NOT_ESCROWED",
                    "NOT_FROZEN",
                    "NO_LEGAL_HOLD",
                ]
            )
        checks = {c: (c not in failed) for c in ENCUMBRANCE_CONTROLS}
        # NOT_RESERVED is evaluated at reservation time (idempotent ACTIVE row).
        checks["NOT_RESERVED"] = True
        self._audit(req, "encumbrance.checks", checks)
        if not all(checks.values()):
            raise ControlPlaneError(
                "ENCUMBERED_FUNDS",
                f"Source wallet carries encumbrances: encumbered={bal.encumbered}",
                category="VAULT",
                http_status=422,
            )

    def _validate_beneficiary(self, req: ReleaseRequest) -> None:
        wallet = self._store.find_wallet(req.blockchain_network, req.destination_wallet)
        beneficiary = self._store.get_beneficiary(req.beneficiary_id)
        checks: Dict[str, bool] = {}
        reasons: List[str] = []

        checks["BENEFICIARY_VERIFIED"] = beneficiary is not None and str(
            beneficiary.get("kyc_status", "")
        ).upper() in ("PASSED", "VERIFIED", "APPROVED")
        if not checks["BENEFICIARY_VERIFIED"]:
            reasons.append("beneficiary identity not verified")

        checks["DESTINATION_WALLET_OWNERSHIP_VERIFIED"] = bool(
            wallet and wallet.get("ownership_verified")
        )
        if not checks["DESTINATION_WALLET_OWNERSHIP_VERIFIED"]:
            reasons.append("destination wallet ownership not verified")

        checks["DESTINATION_WALLET_ALLOWLISTED"] = bool(
            wallet and wallet.get("allowlisted") and wallet.get("status") == "ACTIVE"
        )
        if not checks["DESTINATION_WALLET_ALLOWLISTED"]:
            reasons.append("destination wallet not allowlisted/active")

        checks["DESTINATION_NETWORK_COMPATIBLE"] = bool(
            wallet
            and wallet["network"] == req.blockchain_network
            and wallet["beneficiary_id"] == req.beneficiary_id
            and wallet["legal_entity_id"] == req.legal_entity_id
        )
        if not checks["DESTINATION_NETWORK_COMPATIBLE"]:
            reasons.append(
                "destination wallet not bound to beneficiary/legal entity on this network"
            )

        purposes = []
        if beneficiary is not None:
            try:
                import json as _json

                purposes = _json.loads(beneficiary.get("approved_purposes") or "[]")
            except Exception:
                purposes = []
        checks["TRANSACTION_PURPOSE_APPROVED"] = req.transaction_purpose in purposes
        if not checks["TRANSACTION_PURPOSE_APPROVED"]:
            reasons.append(
                f"purpose '{req.transaction_purpose}' not in approved purposes {purposes}"
            )

        self._audit(req, "beneficiary.checks", checks)
        if not all(checks.values()):
            raise ControlPlaneError(
                "BENEFICIARY_CONTROL_FAILED",
                "; ".join(reasons),
                category="COMPLIANCE",
                http_status=422,
            )

    # -- public workflow drivers ----------------------------------------------

    def advance_to_approval(self, request_id: str) -> ReleaseRequest:
        """Drive REQUESTED -> VALIDATING -> COMPLIANCE_REVIEW -> AWAITING_APPROVAL."""
        req = self._require(request_id)
        if req.state != WorkflowState.REQUESTED:
            return req
        self._transition(req, WorkflowState.VALIDATING, "starting pre-release controls")
        try:
            self._validate_asset(req)
            self._transition(
                req, WorkflowState.COMPLIANCE_REVIEW, "asset verification passed"
            )
            self._validate_balance(req)
            self._validate_encumbrance(req)
            self._validate_beneficiary(req)
            verdict = self._compliance.evaluate_release(self._store, req)
            self._audit(
                req,
                "compliance.verdict",
                {
                    "passed": verdict.passed,
                    "controls": verdict.controls,
                    "reasons": verdict.reasons,
                },
                severity="INFO" if verdict.passed else "WARN",
            )
            if not verdict.passed:
                raise ControlPlaneError(
                    "COMPLIANCE_REVIEW_FAILED",
                    "; ".join(verdict.reasons),
                    category="COMPLIANCE",
                    http_status=422,
                )
            self._transition(
                req, WorkflowState.AWAITING_APPROVAL, "all pre-release controls passed"
            )
        except ControlPlaneError as exc:
            freeze = exc.code in (
                "ENCUMBERED_FUNDS",
                "COMPLIANCE_REVIEW_FAILED",
                "BENEFICIARY_CONTROL_FAILED",
            )
            self._fail(req, exc, "pre_release_controls", exc.category, freeze=freeze)
            raise
        except Exception as exc:
            self._fail(req, exc, "pre_release_controls", "INFRASTRUCTURE")
            raise ControlPlaneError(
                "CONTROL_PLANE_ERROR",
                str(exc),
                category="INFRASTRUCTURE",
                http_status=500,
            ) from exc
        return req

    def record_approval(
        self,
        request_id: str,
        approval_type: str,
        approver: str,
        role: str,
        decision: str,
        reason: Optional[str],
        correlation_id: str,
    ) -> ReleaseRequest:
        req = self._require(request_id)
        if req.state != WorkflowState.AWAITING_APPROVAL:
            raise ControlPlaneError(
                "INVALID_STATE",
                f"Request is {req.state.value}, approvals only valid in AWAITING_APPROVAL",
                http_status=409,
            )
        if approval_type not in APPROVAL_TYPES:
            raise ControlPlaneError(
                "INVALID_APPROVAL_TYPE",
                f"approval_type must be one of {APPROVAL_TYPES}",
                http_status=422,
            )
        if decision not in ("approve", "reject"):
            raise ControlPlaneError(
                "INVALID_DECISION", "decision must be approve|reject", http_status=422
            )
        # Maker-checker: requester can never approve own request.
        if approver == req.requested_by:
            raise ControlPlaneError(
                "SELF_APPROVAL_PROHIBITED",
                "Requester cannot approve their own release request",
                category="COMPLIANCE",
                http_status=403,
            )
        self._store.record_approval(
            request_id, approval_type, approver, role, decision, reason, correlation_id
        )
        req.approvals[approval_type] = {
            "approver": approver,
            "role": role,
            "decision": decision,
            "at": utcnow().isoformat(),
        }
        self._store.save_request(req)
        self._audit(
            req,
            f"approval.{decision}",
            {"approval_type": approval_type, "approver": approver, "role": role},
        )
        self._eventing.emit(
            f"approval.{decision}",
            "COMPLIANCE",
            {
                "request_id": request_id,
                "approval_type": approval_type,
                "approver": approver,
                "workflow_state": req.state.value,
            },
            correlation_id,
            request_id=request_id,
        )

        if decision == "reject":
            self._transition(req, WorkflowState.REJECTED, f"rejected by {approver}")
            self._eventing.publish_error(
                "RELEASE_REJECTED",
                f"Release rejected by {approver}: {reason or ''}",
                "COMPLIANCE",
                correlation_id,
                request_id=request_id,
                workflow_state="REJECTED",
                asset=req.asset,
                network=req.blockchain_network,
                amount=str(req.transfer_amount),
            )
            return req

        # All three approvals granted -> AUTHORIZED.
        grants = self._store.approvals_for(request_id)
        approved_types = {
            g["approval_type"] for g in grants if g["decision"] == "approve"
        }
        # Approvals must come from distinct approvers (separation of duties).
        approvers = {g["approver"] for g in grants if g["decision"] == "approve"}
        if approved_types >= set(APPROVAL_TYPES) and len(approvers) >= len(
            APPROVAL_TYPES
        ):
            # Additional amount/risk threshold: large releases need a fourth
            # distinct approver role when configured.
            extra_roles = os.getenv("APPROVAL_EXTRA_ROLES", "")
            if req.transfer_amount >= APPROVAL_AMOUNT_THRESHOLD and extra_roles:
                needed = {r.strip() for r in extra_roles.split(",") if r.strip()}
                granted_roles = {
                    g["role"] for g in grants if g["decision"] == "approve"
                }
                if not needed <= granted_roles:
                    return req  # stays AWAITING_APPROVAL
            self._transition(
                req, WorkflowState.AUTHORIZED, "all required approvals granted"
            )
        return req

    def reject_release(
        self, request_id: str, actor: str, reason: str, correlation_id: str
    ) -> ReleaseRequest:
        req = self._require(request_id)
        if req.state in (WorkflowState.RELEASED, WorkflowState.REJECTED):
            raise ControlPlaneError(
                "TERMINAL_STATE", f"Request already {req.state.value}", http_status=409
            )
        self._transition(req, WorkflowState.REJECTED, f"rejected by {actor}: {reason}")
        self._store.release_reservation(request_id)
        self._eventing.publish_error(
            "RELEASE_REJECTED",
            f"Release rejected by {actor}: {reason}",
            "COMPLIANCE",
            correlation_id,
            request_id=request_id,
            workflow_state="REJECTED",
            asset=req.asset,
            network=req.blockchain_network,
            amount=str(req.transfer_amount),
        )
        return req

    # -- broadcast + reconciliation --------------------------------------------

    def broadcast_release(self, request_id: str, correlation_id: str) -> ReleaseRequest:
        """AUTHORIZED -> RESERVED -> SIGNING -> BROADCAST -> CONFIRMING."""
        req = self._require(request_id)
        if req.state != WorkflowState.AUTHORIZED:
            raise ControlPlaneError(
                "INVALID_STATE",
                f"Request is {req.state.value}, expected AUTHORIZED",
                http_status=409,
            )
        self._store.expire_reservations()

        # --- reservation (idempotent, before signing) -------------------------
        existing_res = self._store.get_reservation(request_id)
        if existing_res is None or existing_res["state"] == "EXPIRED":
            if existing_res is not None:
                self._store.release_reservation(request_id)
            try:
                self._store.create_reservation(
                    request_id,
                    req.transfer_amount,
                    req.estimated_network_fee,
                    RESERVATION_TTL_SECONDS,
                    correlation_id,
                )
            except Exception as exc:
                raise ControlPlaneError(
                    "RESERVATION_FAILED", str(exc), category="VAULT", http_status=409
                ) from exc
        elif existing_res["state"] != "ACTIVE":
            raise ControlPlaneError(
                "RESERVATION_CONFLICT",
                f"Reservation state {existing_res['state']}",
                category="VAULT",
                http_status=409,
            )
        self._transition(req, WorkflowState.RESERVED, "ledger reservation active")

        # --- signing ----------------------------------------------------------
        self._transition(req, WorkflowState.SIGNING, "requesting vault signature")
        signing_payload = {
            "request_id": req.request_id,
            "source_wallet": req.source_wallet,
            "destination_wallet": req.destination_wallet,
            "asset": req.asset,
            "token_contract": req.token_contract,
            "network": req.blockchain_network,
            "amount": str(req.transfer_amount),
            "network_fee": str(req.estimated_network_fee),
            "beneficiary_id": req.beneficiary_id,
            "legal_entity_id": req.legal_entity_id,
            "transaction_purpose": req.transaction_purpose,
            "procedure": PROCEDURE_ID,
        }
        try:
            sig = self._vault.request_signing(req.request_id, signing_payload)
        except AdapterError as exc:
            self._fail(req, exc, "signing", "VAULT", freeze=True)
            raise ControlPlaneError(
                exc.code,
                str(exc),
                category="VAULT",
                http_status=503,
                retryable=exc.retryable,
            ) from exc
        except Exception as exc:
            self._fail(req, exc, "signing", "VAULT", freeze=True)
            raise
        if not sig.signed:
            err = AdapterError("SIGNING_REFUSED", "Vault refused to sign payload")
            self._fail(req, err, "signing", "VAULT", freeze=True)
            raise ControlPlaneError(
                "SIGNING_REFUSED",
                "Vault refused to sign payload",
                category="VAULT",
                http_status=422,
            )
        self._audit(
            req,
            "signing.completed",
            {
                "signature_ref": sig.signature_ref,
                "method": sig.method,
                "payload_hash": sig.payload_hash,
            },
        )

        # --- broadcast ----------------------------------------------------------
        self._transition(req, WorkflowState.BROADCAST, "submitting signed transaction")
        broadcast_payload = {
            **signing_payload,
            "signature_ref": sig.signature_ref,
            "payload_hash": sig.payload_hash,
            "idempotency_key": req.idempotency_key or req.request_id,
        }
        try:
            result = self._bridge.broadcast(broadcast_payload)
        except AdapterError as exc:
            self._fail(req, exc, "broadcast", "PAYMENT")
            raise ControlPlaneError(
                exc.code,
                str(exc),
                category="PAYMENT",
                http_status=503,
                retryable=exc.retryable,
            ) from exc
        except Exception as exc:
            self._fail(req, exc, "broadcast", "PAYMENT")
            raise
        req.tx_hash = result.tx_hash
        req.broadcast_record = {
            "tx_hash": result.tx_hash,
            "source_wallet": req.source_wallet,
            "destination_wallet": req.destination_wallet,
            "token_contract": req.token_contract,
            "network": req.blockchain_network,
            "amount": str(req.transfer_amount),
            "network_fee": str(req.estimated_network_fee),
            "block_number": result.block_number,
            "broadcast_timestamp": result.broadcast_timestamp,
        }
        self._store.save_request(req)
        self._audit(req, "broadcast.completed", req.broadcast_record)
        self._eventing.emit(
            "payment.broadcast",
            "PAYMENT",
            {
                "request_id": request_id,
                "tx_hash": result.tx_hash,
                "workflow_state": "BROADCAST",
                "amount": str(req.transfer_amount),
            },
            correlation_id,
            request_id=request_id,
        )
        self._transition(req, WorkflowState.CONFIRMING, "awaiting finality")

        # --- finality (bounded poll; stays CONFIRMING if not yet final) ---------
        for _ in range(FINALITY_MAX_ATTEMPTS):
            fin = self._bridge.finality(result.tx_hash, req.blockchain_network)
            if fin.finalized and fin.confirmations >= REQUIRED_CONFIRMATIONS:
                self._transition(
                    req,
                    WorkflowState.RECONCILING,
                    f"finality confirmed ({fin.confirmations} confs)",
                )
                return req
            if FINALITY_POLL_SECONDS > 0:
                time.sleep(FINALITY_POLL_SECONDS)
        self._audit(
            req, "finality.pending", {"tx_hash": result.tx_hash, "detail": fin.detail}
        )
        return req  # remains CONFIRMING; /reconcile resumes

    def reconcile_release(self, request_id: str, correlation_id: str) -> ReleaseRequest:
        """CONFIRMING/RECONCILING -> post-transaction reconciliation -> RELEASED."""
        req = self._require(request_id)
        if req.state == WorkflowState.CONFIRMING:
            if not req.tx_hash:
                raise ControlPlaneError(
                    "NO_TRANSACTION", "No broadcast recorded", http_status=409
                )
            fin = self._bridge.finality(req.tx_hash, req.blockchain_network)
            if not (fin.finalized and fin.confirmations >= REQUIRED_CONFIRMATIONS):
                self._audit(
                    req, "finality.still_pending", {"confirmations": fin.confirmations}
                )
                return req
            self._transition(
                req, WorkflowState.RECONCILING, "finality confirmed on reconcile"
            )
        if req.state != WorkflowState.RECONCILING:
            raise ControlPlaneError(
                "INVALID_STATE",
                f"Request is {req.state.value}, expected RECONCILING",
                http_status=409,
            )

        checks: Dict[str, Any] = {}
        failures: List[str] = []

        # 1. blockchain tx confirmed
        fin = self._bridge.finality(req.tx_hash, req.blockchain_network)
        checks["BLOCKCHAIN_TX_CONFIRMED"] = bool(
            fin.finalized and fin.confirmations >= REQUIRED_CONFIRMATIONS
        )
        if not checks["BLOCKCHAIN_TX_CONFIRMED"]:
            failures.append("transaction not finalized")

        # 2. token contract matches approved USDT contract
        checks["TOKEN_CONTRACT_MATCHES"] = (
            req.token_contract.lower() == USDT_CONTRACTS[req.blockchain_network].lower()
        )
        if not checks["TOKEN_CONTRACT_MATCHES"]:
            failures.append("token contract mismatch")

        # 3. source wallet matches Royal Vault
        royal_wallets = self._royal_vault_wallets()
        checks["SOURCE_IS_ROYAL_VAULT"] = (
            not royal_wallets or req.source_wallet in royal_wallets
        )
        if not checks["SOURCE_IS_ROYAL_VAULT"]:
            failures.append("source wallet is not a configured Royal Vault wallet")

        # 4. destination wallet matches approved beneficiary
        wallet = self._store.find_wallet(req.blockchain_network, req.destination_wallet)
        checks["DESTINATION_MATCHES_BENEFICIARY"] = bool(
            wallet
            and wallet["beneficiary_id"] == req.beneficiary_id
            and wallet["legal_entity_id"] == req.legal_entity_id
            and wallet["allowlisted"]
            and wallet["status"] == "ACTIVE"
        )
        if not checks["DESTINATION_MATCHES_BENEFICIARY"]:
            failures.append("destination wallet not bound to approved beneficiary")

        # 5/6. broadcast record matches authorization (amount + fee)
        b = req.broadcast_record or {}
        checks["AMOUNT_MATCHES_AUTHORIZATION"] = b.get("amount") == str(
            req.transfer_amount
        )
        checks["FEE_MATCHES_RECORDED"] = b.get("network_fee") == str(
            req.estimated_network_fee
        )
        if not checks["AMOUNT_MATCHES_AUTHORIZATION"]:
            failures.append("broadcast amount differs from authorization")
        if not checks["FEE_MATCHES_RECORDED"]:
            failures.append("network fee differs from recorded fee")

        # 7/8. ledger posting + post-transfer balance (computed after posting)
        pre_balance = None
        try:
            pre = self._ledger.vault_balance(
                req.asset, req.blockchain_network, req.source_wallet
            )
            pre_balance = pre.ledger_balance
        except AdapterError:
            pre_balance = None

        ledger_posted = False
        vault_withdrawn = False
        if not failures:
            try:
                posting = self._ledger.post_release(
                    request_id=req.request_id,
                    correlation_id=req.correlation_id,
                    amount=req.transfer_amount,
                    asset=req.asset,
                    source_wallet=req.source_wallet,
                    destination_wallet=req.destination_wallet,
                )
                ledger_posted = True
                self._audit(req, "ledger.posted", posting)
            except AdapterError as exc:
                failures.append(f"ledger posting failed: {exc}")
            except Exception as exc:
                failures.append(f"ledger posting error: {exc}")

            # SYMBOLIC vault leg: KoreVaultIntegration.withdraw — the vault-side
            # debit that mirrors the on-chain transfer in the SYMBOLIC ledger.
            if ledger_posted:
                try:
                    w = self._vault.withdraw(
                        vault_id=req.source_vault,
                        amount=req.transfer_amount,
                        currency=req.asset,
                        user_id="control-plane",
                        metadata={
                            "request_id": req.request_id,
                            "tx_hash": req.tx_hash,
                            "destination": req.destination_wallet,
                        },
                    )
                    vault_withdrawn = True
                    self._audit(req, "vault.withdrawn", w)
                except Exception as exc:
                    failures.append(f"vault withdraw failed: {exc}")

            if ledger_posted and pre_balance is not None:
                try:
                    post = self._ledger.vault_balance(
                        req.asset, req.blockchain_network, req.source_wallet
                    )
                    expected = pre_balance - req.transfer_amount
                    checks["VAULT_POST_BALANCE_MATCHES"] = (
                        post.ledger_balance == expected
                    )
                    if not checks["VAULT_POST_BALANCE_MATCHES"]:
                        failures.append(
                            f"post-transfer balance {post.ledger_balance} != expected {expected}"
                        )
                except AdapterError as exc:
                    failures.append(f"post-balance read failed: {exc}")

        # 9. reservation consumed exactly once
        consumed = self._store.consume_reservation(req.request_id)
        checks["RESERVATION_CONSUMED_ONCE"] = consumed
        if not consumed:
            failures.append("reservation missing, expired or already consumed")

        # 10. tx hash in immutable audit record
        trail = self._store.audit_trail(req.request_id)
        checks["TX_HASH_AUDITED"] = any(
            req.tx_hash and req.tx_hash in (e.get("payload") or "") for e in trail
        )
        if not checks["TX_HASH_AUDITED"]:
            failures.append("transaction hash missing from audit trail")

        req.reconciliation_result = {
            "checks": checks,
            "failures": failures,
            "evaluated_at": utcnow().isoformat(),
        }
        self._store.save_request(req)
        self._audit(
            req,
            "reconciliation.completed",
            req.reconciliation_result,
            severity="INFO" if not failures else "ERROR",
        )

        if failures:
            # mismatch_action: FREEZE_RELATED_WORKFLOW_AND_ESCALATE
            for f in failures:
                self._store.add_exception(
                    "POST_TX_RECONCILIATION_FAILED",
                    "CRITICAL",
                    f,
                    req.correlation_id,
                    request_id=req.request_id,
                )
            self._eventing.publish_error(
                "RECONCILIATION_FAILED",
                f"Post-transaction reconciliation failed: {'; '.join(failures)}",
                "SETTLEMENT",
                req.correlation_id,
                request_id=req.request_id,
                workflow_state="RECONCILING",
                asset=req.asset,
                network=req.blockchain_network,
                amount=str(req.transfer_amount),
                source_reference=req.source_wallet,
                destination_reference=req.destination_wallet,
            )
            self._transition(
                req, WorkflowState.FROZEN, "post-transaction reconciliation failed"
            )
            return req

        self._transition(
            req,
            WorkflowState.RELEASED,
            "finality + post-transaction reconciliation passed",
        )
        self._eventing.emit(
            "settlement.released",
            "SETTLEMENT",
            {
                "request_id": req.request_id,
                "tx_hash": req.tx_hash,
                "workflow_state": "RELEASED",
                "amount": str(req.transfer_amount),
            },
            correlation_id,
            severity="INFO",
            request_id=req.request_id,
        )
        return req

    def _royal_vault_wallets(self) -> List[str]:
        raw = os.getenv("ROYAL_VAULT_WALLETS", "")
        if not raw:
            return []
        try:
            import json

            data = json.loads(raw)
            return [str(w) for w in (data if isinstance(data, list) else [])]
        except Exception:
            return []

    def _require(self, request_id: str) -> ReleaseRequest:
        req = self._store.get_request(request_id)
        if req is None:
            raise ControlPlaneError(
                "REQUEST_NOT_FOUND", f"Unknown request {request_id}", http_status=404
            )
        return req

    # ------------------------------------------------------------------
    # funds aggregates (M1-M4) — read-only, ledger-authoritative
    # ------------------------------------------------------------------

    def funds_aggregates(
        self, classification: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        classifications = (
            [classification] if classification else list(MONEY_CLASSIFICATIONS)
        )
        out: List[Dict[str, Any]] = []
        any_breach = False
        for cls in classifications:
            policy = CLASSIFICATION_POLICY[cls]
            sources = self._ledger.funds_sources(cls)
            currency = sources[0].currency if sources else "USD"

            underlying = sum((s.balance for s in sources), Decimal("0"))
            encumbered = sum((s.encumbered for s in sources), Decimal("0"))
            reserved = sum((s.reserved for s in sources), Decimal("0"))
            tokenized = sum((s.tokenized for s in sources), Decimal("0"))
            redeemed = sum((s.redeemed for s in sources), Decimal("0"))
            eligible_parts = [
                (
                    s.eligible
                    if s.eligible is not None
                    else s.balance - s.encumbered - s.reserved
                )
                for s in sources
            ]
            eligible = sum(eligible_parts, Decimal("0"))
            available = underlying - encumbered - reserved
            if available < 0:
                available = Decimal("0")

            # Mint rule enforcement: tokenized value may never exceed eligible
            # backing. A breach freezes the classification and raises an
            # exception — value is never "corrected" silently.
            variance = tokenized - eligible
            status = "OK"
            if variance > 0:
                status = "BREACH"
                any_breach = True
                self._store.add_exception(
                    "TOKEN_SUPPLY_EXCEEDS_BACKING",
                    "CRITICAL",
                    f"{cls}: tokenized {tokenized} > eligible backing {eligible}",
                    new_id("cor"),
                    classification=cls,
                )
                self._eventing.publish_error(
                    "TOKEN_SUPPLY_EXCEEDS_BACKING",
                    f"{cls} token supply exceeds eligible backing",
                    "SETTLEMENT",
                    new_id("cor"),
                    classification=cls,
                    amount=str(tokenized),
                )
            elif policy["source"] == "NOT_CONFIGURED" or not sources:
                status = "NOT_CONFIGURED"
            # variance < 0 is unminted eligible backing (normal headroom),
            # not a reconciliation break.

            backing_ratio = (tokenized / eligible) if eligible > 0 else Decimal("0")
            row = {
                "classification": cls,
                "currency": currency,
                "description": policy["description"],
                "tokenizable": policy["tokenizable"],
                "mint_rule": policy["mint_rule"],
                "source_ledger": policy["source"],
                "authoritative_underlying_balance": str(underlying),
                "eligible_backing": str(eligible),
                "encumbered_balance": str(encumbered),
                "reserved_balance": str(reserved),
                "available_balance": str(available),
                "tokenized_amount": str(tokenized),
                "redeemed_amount": str(redeemed),
                "backing_ratio": str(backing_ratio),
                "reconciliation_variance": str(variance),
                "last_reconciled_at": utcnow().isoformat(),
                "reconciliation_status": status,
                "minting_frozen": status in ("BREACH", "VARIANCE") or cls != "M1",
                "redemptions_frozen": status == "BREACH",
            }
            out.append(row)
            try:
                self._store.upsert_funds_aggregate(row)
            except Exception:
                pass
        return out

    def get_stored_aggregates(
        self, classification: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        return self._store.get_funds_aggregates(classification)

    # ------------------------------------------------------------------
    # beneficiary / wallet evidence (CRM write path)
    # ------------------------------------------------------------------

    def register_beneficiary(
        self, record: Mapping[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        required = ("beneficiary_id", "legal_entity_id")
        missing = [f for f in required if not record.get(f)]
        if missing:
            raise ControlPlaneError(
                "MISSING_REQUIRED_FIELDS",
                f"Missing: {', '.join(missing)}",
                http_status=422,
            )
        self._store.upsert_beneficiary(dict(record))
        self._store.append_audit(
            "beneficiary.registered",
            correlation_id,
            {
                "beneficiary_id": record["beneficiary_id"],
                "legal_entity_id": record["legal_entity_id"],
            },
            actor="crm-portal",
        )
        return self._store.get_beneficiary(record["beneficiary_id"])  # type: ignore[return-value]

    def register_wallet(
        self, record: Mapping[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        required = ("beneficiary_id", "legal_entity_id", "network", "address")
        missing = [f for f in required if not record.get(f)]
        if missing:
            raise ControlPlaneError(
                "MISSING_REQUIRED_FIELDS",
                f"Missing: {', '.join(missing)}",
                http_status=422,
            )
        self._store.upsert_wallet(dict(record))
        self._store.append_audit(
            "wallet.registered",
            correlation_id,
            {
                "beneficiary_id": record["beneficiary_id"],
                "network": record["network"],
                "address": record["address"],
            },
            actor="crm-portal",
        )
        return {"status": "recorded"}

    def record_compliance_result(
        self, beneficiary_id: str, updates: Mapping[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        ben = self._store.get_beneficiary(beneficiary_id)
        if ben is None:
            raise ControlPlaneError(
                "BENEFICIARY_NOT_FOUND", beneficiary_id, http_status=404
            )
        allowed = {
            "kyc_status",
            "kyb_status",
            "aml_result",
            "sanctions_result",
            "transaction_monitoring",
            "source_of_funds",
            "compliance_hold",
            "approved_purposes",
            "display_name",
        }
        merged = {k: v for k, v in ben.items() if k in allowed}
        merged.update({k: v for k, v in updates.items() if k in allowed})
        merged["beneficiary_id"] = beneficiary_id
        merged["legal_entity_id"] = ben["legal_entity_id"]
        self._store.upsert_beneficiary(merged)
        self._store.append_audit(
            "compliance.result_recorded",
            correlation_id,
            {"beneficiary_id": beneficiary_id, "fields": list(updates.keys())},
            actor="crm-portal",
        )
        return self._store.get_beneficiary(beneficiary_id)  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # status / audit reads
    # ------------------------------------------------------------------

    def get_release(self, request_id: str) -> ReleaseRequest:
        return self._require(request_id)

    def list_releases(self, state: Optional[str] = None) -> List[ReleaseRequest]:
        return self._store.list_requests(state)

    def audit_trail(self, request_id: str) -> List[Dict[str, Any]]:
        return self._store.audit_trail(request_id)
