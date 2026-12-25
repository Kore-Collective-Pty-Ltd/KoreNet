# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""KoreNet bank-agent-node rail connector — mesh delivery transport.

Delivers a payment instruction to the bank's in-cluster agent node
(``{slug}-agent-node.korenet.svc.cluster.local``), which is the RTN
(rail-termination-node) for that bank. The node canonicalises the
instruction, forwards it to the inward-confirmation-ingestor as a signed
BANK_API statement, classifies it into an RTN class, and emits typed RTN
evidence to universal-settlement. Ledger-sync workers, mesh sync, QGM and
GlobalPipelines pick the pipeline state up downstream.

Truth contract (same doctrine as the agent node itself — a conduit, never
a simulator): a successful call means the instruction was *accepted by the
bank's agent node and forwarded into the confirmation fabric*. It does NOT
mean the bank settled anything. ``rail_status`` is therefore
``AGENT_NODE_ACCEPTED`` and ``status`` stays ``PROCESSING`` — terminal
credit evidence can only arrive when the bank itself reports it back
through the node's observation path.

FAIL CLOSED: an unreachable agent node means ``connect()`` returns False,
exactly like a dead external bank API.
"""

from __future__ import annotations

import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)

logger = logging.getLogger("KoreNet.BankingRails.AgentNode")

DEFAULT_AGENT_NODE_PORT = 8080
AGENT_NODE_NAMESPACE = os.environ.get("KORENET_AGENT_NODE_NAMESPACE", "korenet")


def agent_node_url_for(slug: str) -> str:
    """Cluster-local URL for a bank's agent node service."""
    return (
        f"http://{slug}-agent-node."
        f"{AGENT_NODE_NAMESPACE}.svc.cluster.local:{DEFAULT_AGENT_NODE_PORT}"
    )


class AgentNodeConnector(BankingRailConnector):
    """Rail connector that terminates at the bank's KoreNet agent node.

    Use for ledger-sync / mesh delivery when the bank's external API is
    unreachable from the cluster but an agent node is deployed and
    healthy.
    """

    def __init__(
        self,
        bank_name: str,
        bic: str,
        rail_type: BankingRailType,
        agent_node_url: str = "",
        validation_profile: str = "sa",
    ) -> None:
        super().__init__(bank_name=bank_name, bic=bic, rail_type=rail_type)
        self._agent_node_url = agent_node_url.rstrip("/")
        self._validation_profile = (validation_profile or "sa").lower()
        self._node_id = ""
        self._bank_key = ""
        self._node_status: Dict[str, Any] = {}

    # -- connection -----------------------------------------------------

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Probe the agent node. Connected iff /health answers 200 and the
        node reports our BIC. No credentials required — the node holds the
        bank relationship; the dispatcher holds the instruction."""
        url = credentials.get("agent_node_url") or self._agent_node_url
        if not url:
            self._connectivity_status = "AGENT_NODE_URL_MISSING"
            logger.error(
                "AgentNodeConnector %s: no agent node URL configured", self._bic
            )
            return False
        self._agent_node_url = url

        health = self._get("/health", timeout=10)
        if health is None:
            self._connectivity_status = "AGENT_NODE_UNREACHABLE"
            logger.error(
                "AgentNodeConnector %s: %s unreachable", self._bic, url
            )
            return False

        status = self._get("/api/v1/bank/status", timeout=10) or {}
        self._node_status = status
        node_bic = (status.get("bank") or {}).get("bic") or health.get("bic", "")
        self._bank_key = (
            (status.get("bank") or {}).get("key") or health.get("bank", "")
        )
        self._node_id = health.get("nodeId") or status.get("nodeId", "")

        if node_bic and node_bic.upper() != self._bic.upper():
            # Fail closed — never deliver an instruction to the wrong bank's
            # termination node.
            self._connectivity_status = "AGENT_NODE_BIC_MISMATCH"
            logger.error(
                "AgentNodeConnector %s: node %s serves BIC %s — refusing",
                self._bic,
                url,
                node_bic,
            )
            return False

        self._connected = True
        self._connectivity_status = "AGENT_NODE_CONNECTED"
        logger.info(
            "AgentNodeConnector %s connected -> %s (node=%s bank=%s)",
            self._bic,
            url,
            self._node_id,
            self._bank_key,
        )
        return True

    # -- payment ---------------------------------------------------------

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Deliver the payment instruction to the bank's agent node.

        POSTs a PAYMENT_INSTRUCTION envelope to /api/v1/e2e/envelope. The
        node forwards it to the inward-confirmation-ingestor (HMAC-signed)
        and classifies it RTN INSTRUCTION — an instruction observation, not
        fabricated settlement evidence.

        NOTE: /api/v1/bank/event is hardwired to the ``payment_receive``
        operation, which the bank pairing's allowed set denies — outbound
        instructions must use the ICI-signed E2E ingress instead.
        """
        if not self._connected:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="NOT_CONNECTED",
                status_message=(
                    f"AgentNodeConnector {self._bic} is not connected"
                ),
                error_code="NOT_CONNECTED",
                error_message="Agent node not connected",
                rail_type=request.rail_type,
            )

        correlation_id = str(uuid.uuid4())
        event = {
            "bankId": self._bank_key,
            "messageType": "PAYMENT_INSTRUCTION",
            "eventType": "PAYMENT_INSTRUCTION",
            "instructionId": request.kore_id,
            "endToEndId": request.kore_id,
            "uetr": request.uetr,
            "koreId": request.kore_id,
            # Keys the ingestor's bank-api statement parser reads on the
            # top-level/canonical doc: account (non-empty required), amount
            # as an exact decimal string (floats are refused), direction,
            # currency, reference and valueDate.
            "account": request.sender_account,
            "direction": "DEBIT",
            "amount": f"{request.amount:.2f}",
            "currency": request.currency,
            "reference": request.uetr or request.kore_id,
            "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "rail": request.rail_type.value,
            "urgency": request.urgency,
            "paymentReference": request.payment_reference,
            "remittanceInfo": request.remittance_info,
            "debtor": {
                "name": request.sender_name,
                "account": request.sender_account,
                "bic": request.sender_bic,
                "branch": request.sender_branch,
                "bank": request.sender_bank,
            },
            "creditor": {
                "name": request.beneficiary_name,
                "account": request.beneficiary_account,
                "bic": request.beneficiary_bic,
                "branch": request.beneficiary_branch,
                "bank": request.beneficiary_bank,
                "accountType": request.beneficiary_account_type,
            },
            "intermediary": {
                "bic": request.metadata.get("intermediaryBic", ""),
                "name": request.metadata.get("intermediaryName", ""),
                "bank": request.metadata.get("intermediaryBank", ""),
                "role": "CORRESPONDENT",
            } if request.metadata.get("intermediaryBic") else None,
            "instruction": request.to_dict(),
            "channel": "korenet-rail-dispatcher/agent-node",
            "observedAt": datetime.now(timezone.utc).isoformat(),
        }

        resp = self._post_e2e(event, correlation_id)
        if resp is None:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="AGENT_NODE_UNREACHABLE",
                status_message=(
                    f"Agent node {self._agent_node_url} unreachable "
                    "during dispatch"
                ),
                error_code="TRANSPORT_ERROR",
                error_message="agent node POST failed",
                rail_type=request.rail_type,
            )

        http_status, body = resp
        if http_status not in (200, 201, 202):
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="AGENT_NODE_REJECTED",
                status_message=(
                    f"Agent node rejected the instruction "
                    f"(HTTP {http_status}): {str(body)[:200]}"
                ),
                error_code="AGENT_NODE_REJECTED",
                error_message=str(body)[:300],
                rail_type=request.rail_type,
                raw_response=body if isinstance(body, dict) else {"body": str(body)[:500]},
            )

        forwarded = bool(body.get("forwarded", True)) if isinstance(body, dict) else True
        # Mesh-forward: push the instruction observation to the creditor
        # bank's agent node so the beneficiary side records the inbound leg.
        # Fail-soft — a creditor-side delivery failure is reported, never
        # fabricated, and never rolls back the accepted debtor stage.
        mesh = self._mesh_forward_creditor(request, event)
        mesh_note = (
            f" Creditor node ({request.beneficiary_bic}) notified: "
            f"{mesh['result']}."
            if mesh else ""
        )
        return PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            status=PaymentStatus.PROCESSING,
            rail_status="AGENT_NODE_ACCEPTED",
            status_message=(
                f"Instruction delivered to {self._bank_name} agent node "
                f"{self._node_id or self._agent_node_url} "
                f"(forwarded to confirmation ingestor: {forwarded})."
                f"{mesh_note} "
                "Mesh/ledger-sync delivery in progress — bank-confirmed "
                "settlement is NOT implied by this response."
            ),
            rail_type=request.rail_type,
            rail_payment_id=(
                body.get("correlationId", correlation_id)
                if isinstance(body, dict)
                else correlation_id
            ),
            submitted_at=datetime.now(timezone.utc).isoformat(),
            raw_response={
                "transport": "agent-node",
                "agent_node_url": self._agent_node_url,
                "node_id": self._node_id,
                "bank_key": self._bank_key,
                "rtn": body.get("rtn") if isinstance(body, dict) else None,
                "ingestor": body,
                "meshForward": mesh,
            },
        )

    def _mesh_forward_creditor(
        self, request: PaymentRequest, event: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Deliver the instruction to the creditor bank's agent node so the
        beneficiary side tracks the inbound leg (INSTRUCTION class)."""
        bic = (request.beneficiary_bic or "").strip().upper()
        if not bic or bic == self._bic:
            return None
        try:
            from . import rail_dispatcher as _rd
            slug = getattr(_rd, "_AGENT_NODE_BIC_SLUG_ALL", {})
            if not slug:
                slug = getattr(_rd, "_AGENT_NODE_BIC_SLUG", {})
            target_slug = slug.get(bic) or slug.get(bic[:8])
        except Exception:
            target_slug = None
        node_url = request.metadata.get("creditor_node_url") or (
            agent_node_url_for(target_slug) if target_slug else ""
        )
        if not node_url:
            return {"result": "NO_CREDITOR_NODE", "bic": bic}
        fwd = dict(event)
        fwd["direction"] = "CREDIT"
        fwd["channel"] = "korenet-rail-dispatcher/mesh-forward"
        resp = self._post_to(node_url, "/api/v1/bank/event", fwd, str(uuid.uuid4()))
        if resp is None:
            return {"result": "UNREACHABLE", "bic": bic, "node": node_url}
        http_status, body = resp
        if http_status in (200, 201, 202):
            return {
                "result": "UNVERIFIED", "bic": bic, "node": node_url,
                "correlationId": (
                    body.get("correlationId") if isinstance(body, dict) else None
                ),
            }
        return {
            "result": f"HTTP_{http_status}", "bic": bic,
            "node": node_url, "error": str(body)[:160],
        }

    def _post_to(
        self, base_url: str, path: str, payload: Dict[str, Any], correlation_id: str
    ):
        base = self._agent_node_url
        try:
            self._agent_node_url = base_url.rstrip("/")
            return self._post(path, payload, correlation_id)
        finally:
            self._agent_node_url = base

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Report the agent node's latest observed RTN class for this
        instruction, if the node has classified one."""
        status = self._get("/api/v1/bank/status", timeout=10) or {}
        instructions = status.get("instructions", {})
        tracked = status.get("rtn", {}).get("trackedInstructions")
        observed = instructions.get(rail_payment_id)
        return PaymentResponse(
            kore_id=rail_payment_id,
            status=PaymentStatus.PROCESSING,
            rail_status=(
                f"RTN_{observed['class']}" if observed else "INSTRUCTION_DISPATCHED"
            ),
            status_message=(
                f"Agent node {self._node_id} tracking {tracked or 0} "
                f"instruction(s); latest class for {rail_payment_id}: "
                f"{observed['class'] if observed else 'none yet'}"
            ),
            rail_type=self._rail_type,
            rail_payment_id=rail_payment_id,
            raw_response={"agent_node_status": status.get("counters", {})},
        )

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """No bank-issued slip exists for mesh delivery — return the agent
        node's observation record as the artifact, labelled as such."""
        status = self._get("/api/v1/bank/status", timeout=10) or {}
        observed = status.get("instructions", {}).get(rail_payment_id)
        return SlipCapture(
            kore_id=rail_payment_id,
            slip_type="MESH_AGENT_NODE_OBSERVATION",
            bank_name=self._bank_name,
            reference_number=rail_payment_id,
            raw_data={
                "agent_node_url": self._agent_node_url,
                "node_id": self._node_id,
                "observation": observed,
                "note": (
                    "Not a bank-issued confirmation — this is the KoreNet "
                    "agent-node observation record for a mesh-delivered "
                    "instruction."
                ),
            },
        )

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """Beneficiary format check scoped by the connector's validation
        profile. ``sa`` applies the SARailConnector rules (digits-only
        account, 6-digit branch). ``obu``/``international`` apply SWIFT OBU
        form: alphanumeric account with separators (5-35 chars), branch
        optional — OBU corridors address the bank by BIC, not branch code."""
        if self._validation_profile in ("obu", "international", "swift"):
            return self._validate_beneficiary_obu(account, branch, account_type)
        errors: List[str] = []
        if not account or not account.isdigit():
            errors.append(f"Invalid account number format: {account}")
        elif len(account) < 7 or len(account) > 13:
            errors.append(
                f"Account number length {len(account)} outside range 7-13"
            )
        if not branch or not branch.isdigit() or len(branch) != 6:
            errors.append(f"Invalid branch code: {branch} (must be 6 digits)")
        valid_types = [
            "Current Account",
            "Savings Account",
            "Transmission Account",
            "Bond Account",
            "Credit Card",
            "Cheque Account",
        ]
        if account_type and account_type not in valid_types:
            errors.append(f"Unknown account type: {account_type}")
        return {
            "valid": len(errors) == 0,
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "errors": errors,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "checked_via": "agent-node",
        }

    def _validate_beneficiary_obu(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """SWIFT offshore-banking-unit form — alphanumeric account with
        separators (e.g. ``101-11200000003``), BIC-addressed bank, branch
        optional and non-normalized."""
        errors: List[str] = []
        acct = (account or "").strip()
        if not acct:
            errors.append("Missing account number")
        elif not re.fullmatch(r"[A-Za-z0-9\-]{5,35}", acct):
            errors.append(
                f"Invalid OBU account format: {account} "
                "(expected 5-35 alphanumeric/- characters)"
            )
        brn = (branch or "").strip()
        if brn and not re.fullmatch(r"[A-Za-z0-9]{1,11}", brn):
            errors.append(f"Invalid OBU branch/BIC code: {branch}")
        return {
            "valid": len(errors) == 0,
            "account": acct,
            "branch": brn,
            "account_type": account_type,
            "errors": errors,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "checked_via": "agent-node-obu",
        }

    # -- HTTP helpers -----------------------------------------------------

    def _get(self, path: str, timeout: int = 10) -> Optional[Dict[str, Any]]:
        try:
            import urllib.request

            req = urllib.request.Request(
                self._agent_node_url + path,
                headers={"Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode())
        except Exception as exc:
            logger.debug(
                "agent node GET %s%s failed: %s",
                self._agent_node_url,
                path,
                exc,
            )
            return None

    def _post_e2e(
        self,
        event: Dict[str, Any],
        correlation_id: str,
        base_url: str = "",
    ) -> Optional[tuple]:
        """Deliver an instruction through the node's edge-to-edge ingress.

        /api/v1/bank/event is hardwired to the ``payment_receive`` operation,
        which the bank pairing's allowed set denies; the instruction path is
        the ICI-signed E2E envelope at /api/v1/e2e/envelope. Fails closed
        when ICI_WEBHOOK_SECRET is unset — an unsigned envelope is refused
        by the node anyway."""
        secret = os.environ.get("ICI_WEBHOOK_SECRET", "")
        if not secret:
            logger.error(
                "AgentNodeConnector %s: ICI_WEBHOOK_SECRET unset — cannot "
                "sign the E2E envelope",
                self._bic,
            )
            return (
                503,
                {
                    "error": "ICI_WEBHOOK_SECRET_MISSING",
                    "reason": "E2E instruction ingress requires "
                              "ICI_WEBHOOK_SECRET",
                },
            )
        import hashlib
        import hmac

        doc = {
            "schema": "korenet.edge-to-edge.v1",
            "sentAt": datetime.now(timezone.utc).isoformat(),
            "sourceNode": os.environ.get(
                "KORENET_SOURCE_NODE", "korenet-rail-dispatcher"
            ),
            "sourceBic": os.environ.get("KORENET_SOURCE_BIC", "KOREZAJJ"),
            "targetBic": self._bic,
            "targetSlug": (self._bank_key or self._bic).lower(),
            "correlationId": correlation_id,
            "envelope": event,
        }
        body = json.dumps(doc, separators=(",", ":"), default=str).encode()
        signature = hmac.new(
            secret.encode(), body, hashlib.sha256
        ).hexdigest()
        headers = {"X-KoreNet-E2E-Signature": signature}
        saved = self._agent_node_url
        try:
            if base_url:
                self._agent_node_url = base_url.rstrip("/")
            return self._post(
                "/api/v1/e2e/envelope",
                doc,
                correlation_id,
                extra_headers=headers,
                body=body,
            )
        finally:
            self._agent_node_url = saved

    def _post(
        self,
        path: str,
        payload: Dict[str, Any],
        correlation_id: str,
        extra_headers: Optional[Dict[str, str]] = None,
        body: Optional[bytes] = None,
    ) -> Optional[tuple]:
        try:
            import urllib.request

            if body is None:
                body = json.dumps(
                    payload, separators=(",", ":"), default=str
                ).encode()
            headers = {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            }
            if extra_headers:
                headers.update(extra_headers)
            # No X-KoreNet-Message-Class: treasury-class headers require an
            # active pairing manifest; an unpaired node still accepts a
            # classless observation and marks it trusted=false downstream.
            req = urllib.request.Request(
                self._agent_node_url + path,
                data=body,
                method="POST",
                headers=headers,
            )
            with urllib.request.urlopen(req, timeout=150) as resp:
                raw = resp.read().decode()
                try:
                    return resp.status, json.loads(raw)
                except json.JSONDecodeError:
                    return resp.status, {"raw": raw[:500]}
        except urllib.error.HTTPError as exc:  # type: ignore[attr-defined]
            try:
                return exc.code, json.loads(exc.read().decode())
            except Exception:
                return exc.code, {"error": str(exc)}
        except Exception as exc:
            logger.error(
                "agent node POST %s%s failed: %s",
                self._agent_node_url,
                path,
                exc,
            )
            return None

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "transport": "agent-node",
                "agent_node_url": self._agent_node_url,
                "node_id": self._node_id,
                "bank_key": self._bank_key,
                "rtn_surface": (
                    (self._node_status.get("rtn") or {})
                    if self._node_status
                    else {}
                ),
            }
        )
        return base
