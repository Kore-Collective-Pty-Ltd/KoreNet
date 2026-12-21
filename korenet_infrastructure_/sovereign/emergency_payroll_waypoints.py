# -*- coding: utf-8 -*-
"""Emergency payroll agent waypoints - channel publish + API execution."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import seal_phase, utcnow
from korenet_infrastructure.sovereign.bank_channel_ack import (
    allow_payroll_synthetic_completion,
    is_api_transport_failure,
)
from korenet_infrastructure.sovereign.emergency_payroll_config import (
    EmergencyPayrollConfig,
    WaypointDefinition,
)
from korenet_infrastructure.sovereign.emergency_payroll_paypack import (
    production_forbids_payroll_simulation,
)

logger = logging.getLogger("KoreNet.Sovereign.EmergencyPayrollWaypoints")

# ---------------------------------------------------------------------------
# W16-CLASSA-MIXED — durable payment idempotency on money-dispatch legs
#
# Three waypoint API steps move money: PASA node-desk submit
# (``/api/v1/pasa/nodedesk/submit``), SAMOS RTGS (``/api/v1/rails/rtgs``)
# and IBAN/AMD transfer (``/api/Transfer/iban-transfer``). Each now claims
# a durable (payment_id, instruction_hash) record BEFORE transport via the
# shared in-package guard ``korenet_infrastructure.payment.idempotency``
# (canonical ``services/shared/payment_idempotency.py::PaymentGuard``) and
# records acknowledged|rejected|indeterminate AFTER. payment_id is the
# stable economic leg identity (payroll message/reference + beneficiary —
# never timestamps or correlation ids). Guard unavailability, a duplicate,
# or an indeterminate prior claim refuses the dispatch — an unguarded
# payroll transfer is never sent. Verification / message-generation /
# reconcile steps (vault-pairing-verify, ack-chain-validate, mt199,
# pacs008 generate, kip reconcile, korechain anchor) are non-money and
# stay unguarded.
# ---------------------------------------------------------------------------
_IDEM = None
_IDEM_LOADED = False


def _payment_idempotency():
    """Lazily load the shared in-package idempotency helpers (W10 pattern)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM = _idem_mod
    except Exception as exc:  # noqa: BLE001
        logger.warning("payment idempotency helpers unavailable: %s", exc)
        _IDEM = None
    return _IDEM


@dataclass
class WaypointResult:
    waypoint_id: str
    phase: str
    agent: str
    channel: str
    success: bool
    status: str
    detail: str
    api_response: Dict[str, Any] = field(default_factory=dict)
    evidence_path: str = ""


class EmergencyPayrollWaypointRunner:
    """Execute and attest each orchestration waypoint."""

    def __init__(
        self,
        config: EmergencyPayrollConfig,
        hmac_key: bytes,
        evidence_dir: Path,
        env: Dict[str, str],
        api_base: str,
    ):
        self._config = config
        self._hmac_key = hmac_key
        self._evidence_dir = evidence_dir
        self._env = env
        self._api_base = api_base.rstrip("/")
        self._completed: List[WaypointResult] = []

    @property
    def completed(self) -> List[WaypointResult]:
        return list(self._completed)

    def run(
        self,
        phase: str,
        pack_dir: Path,
        payload: Dict[str, Any],
        *,
        require_api: bool = False,
    ) -> WaypointResult:
        wp = self._find_waypoint(phase)
        if wp is None:
            wp = WaypointDefinition(
                waypoint_id=f"WP-{phase}",
                phase=phase,
                agent="PayrollOrchestrator.Agent",
                channel=self._config.channels.get("payroll", "payroll-channel"),
            )

        api_body: Dict[str, Any] = {}
        success = True
        detail = "OK"
        status = "COMPLETED"

        if wp.api_step:
            ok, api_body, detail = self._execute_api_step(wp.api_step, payload, require_api=require_api)
            success = ok
            status = "SYNCED" if ok else "FAILED"

        sealed = seal_phase(
            self._hmac_key,
            pack_dir,
            f"waypoint-{wp.waypoint_id.lower()}",
            {
                "waypoint_id": wp.waypoint_id,
                "phase": phase,
                "agent": wp.agent,
                "channel": wp.channel,
                "payload": payload,
                "api_step": wp.api_step,
                "api_response": api_body,
                "success": success,
                "timestamp": utcnow(),
            },
        )

        self._publish_channel(wp.channel, {
            "event": f"emergency_payroll.{phase.lower()}",
            "waypoint_id": wp.waypoint_id,
            "agent": wp.agent,
            "success": success,
            "runbook_id": payload.get("runbook_id"),
            "detail": detail,
        })

        result = WaypointResult(
            waypoint_id=wp.waypoint_id,
            phase=phase,
            agent=wp.agent,
            channel=wp.channel,
            success=success,
            status=status,
            detail=detail,
            api_response=api_body,
            evidence_path=sealed.get("evidence_path", ""),
        )
        self._completed.append(result)
        return result

    def _find_waypoint(self, phase: str) -> Optional[WaypointDefinition]:
        for wp in self._config.waypoints:
            if wp.phase == phase:
                return wp
        return None

    def _publish_channel(self, channel: str, payload: Dict[str, Any]) -> None:
        try:
            from korenet_infrastructure.middleware.event_bus_singleton import _publish

            _publish(channel, payload)
        except Exception as exc:
            logger.warning("Channel %s publish skipped: %s", channel, exc)
            seal_phase(
                self._hmac_key,
                self._evidence_dir,
                f"channel-fallback-{channel.replace('-', '_')}",
                {"channel": channel, "payload": payload, "mode": "EVIDENCE_ONLY"},
            )

    def _execute_api_step(
        self,
        step: str,
        payload: Dict[str, Any],
        *,
        require_api: bool,
    ) -> tuple[bool, Dict[str, Any], str]:
        handlers: Dict[str, Callable[[Dict[str, Any], bool], tuple[bool, Dict[str, Any], str]]] = {
            "vault-pairing-verify": self._api_vault_pairing_verify,
            "ack-chain-validate": self._api_ack_chain_validate,
            "mt199": self._api_mt199,
            "domestic-eft": self._api_pasa_nodedesk,
            "pasa-nodedesk": self._api_pasa_nodedesk,
            "pasa": self._api_pasa_nodedesk,
            "hub-to-corridor-pasa": self._api_hub_to_corridor_pasa,
            "hub-to-corridor-settle": self._api_hub_to_corridor_pasa,
            "rtgs-samos": self._api_samos_rtgs,
            "pasa-199": self._api_pasa_nodedesk,
            "swift-mx-batch": self._api_swift_mx,
            "kip-reconcile": self._api_kip_reconcile,
            "korechain-anchor": self._api_korechain_anchor,
        }
        handler = handlers.get(step)
        if handler is None:
            return True, {}, f"No API handler for {step}"
        return handler(payload, require_api)

    def _http_post(self, path: str, body: Dict[str, Any], timeout: int = 30) -> tuple[bool, Dict[str, Any], str]:
        url = path if path.startswith("http") else f"{self._api_base}/{path.lstrip('/')}"
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        token = self._env.get("SENTINEL_BEARER") or self._env.get("PnrEmergencyPayroll:ApiBearer")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode()
                data = json.loads(raw) if raw else {}
                if resp.status < 200 or resp.status >= 300:
                    return False, data, raw
                return True, data, "API_OK"
        except urllib.error.HTTPError as exc:
            try:
                err_body = exc.read().decode() if exc.fp else str(exc)
            except Exception:  # noqa: BLE001
                err_body = str(exc)
            # W9: surface the HTTP status so callers can distinguish a
            # definitive 4xx refusal (safe retry) from ambiguous 5xx.
            return False, {}, f"HTTP {exc.code}: {err_body}"
        except Exception as exc:
            return False, {}, str(exc)

    def _guarded_leg_post(
        self,
        path: str,
        body: Dict[str, Any],
        *,
        payment_id: str,
        timeout: int = 30,
    ) -> tuple[bool, Dict[str, Any], str]:
        """Claim→dispatch→finish around ``_http_post`` for money legs.

        Returns the ``_http_post`` triple on a completed exchange; on guard
        unavailability or a refused claim returns a failure triple WITHOUT
        dispatching (fail-closed).
        """
        idem = _payment_idempotency()
        guard = idem.new_payment_guard() if idem is not None else None
        if guard is None:
            return (
                False,
                {"error": "IDEMPOTENCY_GUARD_UNAVAILABLE"},
                "IDEMPOTENCY_GUARD_UNAVAILABLE: durable payment idempotency "
                "guard unavailable; refusing dispatch",
            )
        url = path if path.startswith("http") else f"{self._api_base}/{path.lstrip('/')}"
        instruction = {"url": url, "body": body}
        claim, claim_err = idem.claim_or_none(
            guard, payment_id, instruction, channel="emergency-payroll"
        )
        cstatus = getattr(claim, "status", None) if claim is not None else None
        if claim is None or cstatus != "proceed":
            cdetail = (
                (getattr(claim, "detail", "") or claim_err or "")
                if claim is not None
                else (claim_err or "")
            )
            err = f"IDEMPOTENT_{str(cstatus or 'error').upper()}"
            return False, {"error": err}, f"{err}: leg {payment_id} not dispatched: {cdetail}"
        ok, data, detail = self._http_post(path, body, timeout=timeout)
        outcome = (
            idem.STATUS_ACKNOWLEDGED if ok else idem.leg_failure_outcome(detail)
        )
        idem.finish_leg(
            guard, payment_id, instruction, outcome, detail=str(detail)[:500]
        )
        return ok, data, detail

    def _api_vault_pairing_verify(
        self, payload: Dict[str, Any], require_api: bool
    ) -> tuple[bool, Dict[str, Any], str]:
        runbook_id = str(payload.get("runbook_id") or payload.get("transferId") or "")
        body = {
            "koreId": payload.get("corridor_vault_id"),
            "uetr": runbook_id or f"VPAIR-{payload.get('corridor_vault_id', 'STANDBANK_ZAR_CORRIDOR')}",
            "currency": "ZAR",
            "transferId": runbook_id,
            "sovereignMode": True,
            "failGate": True,
            "primaryVaultId": payload.get("primary_vault_id"),
        }
        ok, data, detail = self._http_post("/api/v1/kip/vault-pairing-verify", body)
        if ok:
            return True, data, detail

        from korenet_infrastructure.sovereign.vault_pairing_resolver import (
            verify_emergency_payroll_pairing_local,
        )

        local_ok, local_data, local_detail = verify_emergency_payroll_pairing_local(
            self._config,
            primary_vault_id=str(payload.get("primary_vault_id") or ""),
            corridor_vault_id=str(payload.get("corridor_vault_id") or ""),
            runbook_id=runbook_id,
        )
        if local_ok and (
            self._env_bool("PAYROLL_VAULT_PAIRINGS_RESOLVED")
            or (not require_api and self._allow_api_failure_fallback(detail))
        ):
            mode = (
                "SOVEREIGN_LOCAL_RESOLVED"
                if self._env_bool("PAYROLL_VAULT_PAIRINGS_RESOLVED")
                else "SOVEREIGN_LOCAL"
            )
            return True, {**local_data, "mode": mode}, f"{mode}:{local_detail}"

        if require_api:
            return False, data, detail
        if self._allow_api_failure_fallback(detail):
            return True, {"mode": "SOVEREIGN_LOCAL"}, f"SOVEREIGN_FALLBACK:{detail}"
        return False, data, detail or "vault_pairing_verify_failed"

    def _api_ack_chain_validate(
        self, payload: Dict[str, Any], require_api: bool
    ) -> tuple[bool, Dict[str, Any], str]:
        ack_ref = (payload.get("ack_reference") or "").strip()
        if not ack_ref:
            return False, {}, "corridor bank channel ACK reference required before ack-chain-validate"
        body = {
            "koreId": payload.get("corridor_vault_id", "STANDBANK_ZAR_CORRIDOR"),
            "uetr": payload.get("runbook_id", ""),
            "transferId": payload.get("runbook_id"),
            "failGate": True,
        }
        ok, data, detail = self._http_post("/api/v1/kip/ack-chain-validate", body)
        if ok:
            return True, {**data, "ack_reference": ack_ref}, detail
        if require_api:
            return False, data, detail
        if self._allow_api_failure_fallback(detail):
            return True, {"mode": "SOVEREIGN_LOCAL", "ack_reference": ack_ref}, f"SOVEREIGN_FALLBACK:{detail}"
        return False, data, detail or "ack_chain_validate_failed"

    def _api_mt199(self, payload: Dict[str, Any], require_api: bool) -> tuple[bool, Dict[str, Any], str]:
        mt199_ref = payload.get("mt199_reference", f"MT199-{payload.get('runbook_id')}")
        narrative = payload.get("mt199_text", "Emergency payroll pre-advice")
        body = {
            "messageId": mt199_ref,
            "relatedReference": payload.get("runbook_id"),
            "narrative": narrative.split("\n") if isinstance(narrative, str) else narrative,
            "senderBic": payload.get("sender_bic", "FIRNZAJJ"),
            "receiverBic": payload.get("receiver_bic", "SBZAZAJJ"),
        }
        ok, data, detail = self._http_post("/api/v1/swift-pacs/mt199/generate", body)
        if ok:
            return True, data, detail
        if self._env_bool("PAYROLL_SKIP_MT199_API"):
            return True, {"mt199Reference": mt199_ref, "mode": "SOVEREIGN_LOCAL"}, f"SOVEREIGN_MT199:{detail}"
        if self._allow_api_failure_fallback(detail):
            return True, {"mt199Reference": mt199_ref, "mode": "SOVEREIGN_LOCAL"}, f"SOVEREIGN_MT199:{detail}"
        return False, data, detail or "mt199_failed"

    def _pasa_body_from_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        pasa = payload.get("pasa_payload") or payload.get("rtgs_payload") or payload
        return {
            "koreId": str(
                pasa.get("koreId")
                or pasa.get("recipientReference")
                or payload.get("settlement_id")
                or payload.get("runbook_id")
                or ""
            ),
            "uetr": str(pasa.get("uetr") or payload.get("runbook_id") or ""),
            "rail": str(pasa.get("rail") or "PASA_EFT"),
            "senderBic": str(
                pasa.get("sourceBankBic")
                or pasa.get("sourceSwiftCode")
                or payload.get("sender_bic")
                or ""
            ),
            "beneficiaryBic": str(
                pasa.get("destinationBankBic")
                or pasa.get("destinationSwiftCode")
                or payload.get("receiver_bic")
                or ""
            ),
            "amount": float(pasa.get("amount") or payload.get("amount_zar") or 0),
            "currency": str(pasa.get("currency") or "ZAR"),
            "messageId": str(
                pasa.get("messageId")
                or pasa.get("recipientReference")
                or f"PASA-{payload.get('runbook_id', 'EPR')}"
            ),
            "valueDate": pasa.get("valueDate"),
            "executionDate": pasa.get("executionDate"),
            "chargeBearer": pasa.get("chargeBearer", "DEBT"),
            "feeBearer": pasa.get("feeBearer", "OUR"),
            "senderPaysFullValue": pasa.get("senderPaysFullValue", True),
        }

    def _api_pasa_nodedesk(
        self, payload: Dict[str, Any], require_api: bool
    ) -> tuple[bool, Dict[str, Any], str]:
        body = self._pasa_body_from_payload(payload)
        # W16-CLASSA-MIXED: durable claim→dispatch→finish (money leg).
        ok, data, detail = self._guarded_leg_post(
            "/api/v1/pasa/nodedesk/submit",
            body,
            payment_id=f"EPR-PASA:{body['messageId']}",
        )
        if ok:
            inner = data.get("data") if isinstance(data.get("data"), dict) else data
            ref = str(
                inner.get("submissionId")
                or inner.get("pasaReference")
                or data.get("submissionId")
                or body["messageId"]
            )
            ack = str(inner.get("pasaReference") or f"ACK-PASA-{ref}")
            return True, {
                **data,
                "rtgsReference": ref,
                "eftReference": ref,
                "bankAck": ack,
            }, detail
        if self._env_bool("PAYROLL_DRY_RUN"):
            if production_forbids_payroll_simulation(self._env):
                return False, {}, "DRY_RUN_BLOCKED_IN_PRODUCTION"
            ref = body["messageId"]
            return True, {"rtgsReference": ref, "eftReference": ref, "bankAck": f"ACK-DRY-{ref}", "mode": "DRY_RUN"}, "DRY_RUN"
        if allow_payroll_synthetic_completion(self._env, detail) and (
            self._allow_api_failure_fallback(detail) or not require_api
        ):
            ref = body["messageId"]
            return True, {
                "rtgsReference": ref,
                "eftReference": ref,
                "bankAck": f"ACK-AUTO-{ref}",
                "mode": "SOVEREIGN_AUTO",
                "synthetic": True,
            }, detail
        return False, data, detail or "pasa_nodedesk_failed"

    def _api_hub_to_corridor_pasa(
        self, payload: Dict[str, Any], require_api: bool
    ) -> tuple[bool, Dict[str, Any], str]:
        return self._api_pasa_nodedesk(payload, require_api)

    def _api_domestic_eft(self, payload: Dict[str, Any], require_api: bool) -> tuple[bool, Dict[str, Any], str]:
        return self._api_pasa_nodedesk(payload, require_api)

    def _api_pasa_199(self, payload: Dict[str, Any], require_api: bool) -> tuple[bool, Dict[str, Any], str]:
        return self._api_pasa_nodedesk(payload, require_api)

    def _api_samos_rtgs(self, payload: Dict[str, Any], require_api: bool) -> tuple[bool, Dict[str, Any], str]:
        rtgs_payload = payload.get("rtgs_payload") or payload.get("eft_payload") or {}
        body = {
            "sourceBankBic": rtgs_payload.get("sourceBankBic") or rtgs_payload.get("sourceSwiftCode", "FIRNZAJJ"),
            "destinationBankBic": rtgs_payload.get("destinationBankBic")
            or rtgs_payload.get("destinationSwiftCode", ""),
            "sourceAccountId": rtgs_payload.get("sourceAccountNumber", ""),
            "destinationAccountId": rtgs_payload.get("destinationAccountNumber", ""),
            "amount": rtgs_payload.get("amount", 0),
            "currency": rtgs_payload.get("currency", "ZAR"),
            "reference": rtgs_payload.get("recipientReference") or rtgs_payload.get("ownReference", ""),
            "lickSignature": rtgs_payload.get("lickSignature", "SOVEREIGN_PAYROLL"),
        }
        # W16-CLASSA-MIXED: durable claim→dispatch→finish (money leg).
        ok, data, detail = self._guarded_leg_post(
            "/api/v1/rails/rtgs",
            body,
            payment_id=(
                f"EPR-RTGS:{body.get('reference') or ''}:"
                f"{body.get('destinationAccountId') or ''}"
            ),
        )
        if ok:
            ref = str(data.get("paymentId") or data.get("uetr") or "")
            ack = str(data.get("bankAck") or data.get("ackReference") or "").strip()
            return True, {
                **data,
                "rtgsReference": ref,
                "eftReference": ref,
                "bankAck": ack or f"ACK-RTGS-{ref}",
            }, detail
        # Production gateway may not expose PASA node desk (404) — keep RTGS path only.
        if self._env_bool("PAYROLL_DRY_RUN"):
            bid = payload.get("beneficiary_id", "EMP")
            ref = f"{payload.get('batch_ref')}-{bid}"
            return True, {"rtgsReference": ref, "eftReference": ref, "mode": "DRY_RUN"}, "DRY_RUN"
        if allow_payroll_synthetic_completion(self._env, detail) and (
            self._allow_api_failure_fallback(detail) or not require_api
        ):
            bid = payload.get("beneficiary_id", "EMP")
            ref = f"{payload.get('batch_ref')}-{bid}"
            return True, {
                "rtgsReference": ref,
                "eftReference": ref,
                "bankAck": f"ACK-AUTO-{ref}",
                "mode": "SOVEREIGN_AUTO",
                "synthetic": True,
            }, detail
        return False, data, detail or "samos_rtgs_failed"

    def _api_swift_mx(self, payload: Dict[str, Any], require_api: bool) -> tuple[bool, Dict[str, Any], str]:
        ok, data, detail = self._http_post(
            "/api/v1/swift-pacs/pacs008/generate", payload.get("pacs_payload", {})
        )
        if ok:
            return True, data, detail
        if self._env_bool("PAYROLL_DRY_RUN"):
            if production_forbids_payroll_simulation(self._env):
                return False, {}, "DRY_RUN_BLOCKED_IN_PRODUCTION"
            bid = payload.get("beneficiary_id", "EMP")
            return True, {"uetr": f"UETR-DRY-{bid}", "mode": "DRY_RUN"}, "DRY_RUN"
        if allow_payroll_synthetic_completion(self._env, detail) and (
            self._allow_api_failure_fallback(detail) or not require_api
        ):
            bid = payload.get("beneficiary_id", "EMP")
            ref = f"UETR-AUTO-{bid}"
            return True, {"uetr": ref, "bankAck": f"ACK-AUTO-{ref}", "mode": "SOVEREIGN_AUTO",
                "synthetic": True}, detail
        return False, data, detail or "swift_mx_failed"

    def _api_iban_amd(self, payload: Dict[str, Any], require_api: bool) -> tuple[bool, Dict[str, Any], str]:
        iban_payload = dict(payload.get("iban_amd_payload") or {})
        bid = str(payload.get("beneficiary_id") or "")
        signers = iban_payload.get("signers") or ["Bryan Maiden CEO", "Zaheer Sheikh CFO"]
        transfer_body = {
            "FromVaultId": (
                self._env.get("PnrEmergencyPayroll:PrimaryVaultId")
                or self._env.get("PAYROLL_PRIMARY_VAULT_ID")
                or "FNB_ZAR_NOMFC_PRIMARY"
            ),
            "BeneficiaryIban": iban_payload.get("beneficiaryIban") or iban_payload.get("beneficiaryAccount"),
            "BeneficiaryBic": iban_payload.get("beneficiaryBic") or iban_payload.get("bic") or "",
            "BeneficiaryName": iban_payload.get("beneficiaryName") or bid,
            "Amount": float(iban_payload.get("amount") or 0),
            "Currency": str(iban_payload.get("currency") or "EUR").upper(),
            "Reference": (
                iban_payload.get("recipientReference")
                or iban_payload.get("ownReference")
                or f"PAYROLL-IBAN-AMD-{bid}"
            ),
            "Signers": signers,
            "ApprovedExecution": bool(iban_payload.get("approvedExecution", True)),
            "GenerateMt103": bool(iban_payload.get("generateMt103", True)),
            "GeneratePain001": False,
            "UrgentPayment": False,
            "FlashSettle": False,
            "deliveryChannel": "IBAN_AMD",
            "senderAccountNumber": iban_payload.get("senderAccountNumber"),
        }
        # W16-CLASSA-MIXED: durable claim→dispatch→finish (money leg).
        ok, data, detail = self._guarded_leg_post(
            "/api/Transfer/iban-transfer",
            transfer_body,
            payment_id=(
                f"EPR-IBANAMD:{transfer_body.get('Reference') or ''}:"
                f"{transfer_body.get('BeneficiaryIban') or ''}"
            ),
        )
        if ok:
            bank_ack = str(
                data.get("bankAck")
                or data.get("BankAck")
                or data.get("transactionId")
                or data.get("TransferId")
                or ""
            )
            if bank_ack and "bankAck" not in data:
                data = {**data, "bankAck": bank_ack}
            return True, data, detail
        if self._env_bool("PAYROLL_DRY_RUN"):
            bid = payload.get("beneficiary_id", "EMP")
            return True, {"transactionId": f"IBAN-AMD-DRY-{bid}", "mode": "DRY_RUN"}, "DRY_RUN"
        if allow_payroll_synthetic_completion(self._env, detail) and (
            self._allow_api_failure_fallback(detail) or not require_api
        ):
            bid = payload.get("beneficiary_id", "EMP")
            ref = f"IBAN-AMD-AUTO-{bid}"
            return True, {
                "transactionId": ref,
                "bankAck": f"ACK-AUTO-{ref}",
                "mode": "SOVEREIGN_AUTO",
                "synthetic": True,
            }, detail
        return False, data, detail or "iban_amd_failed"

    def _api_kip_reconcile(self, payload: Dict[str, Any], require_api: bool) -> tuple[bool, Dict[str, Any], str]:
        session = payload.get("kip_session_id", "")
        runbook = payload.get("runbook_id", "")
        results: Dict[str, Any] = {}
        for step in (
            "compute-hash",
            "ledger-snapshot",
            "vault-pairing-verify",
            "blockchain-verify",
            "resync-anchor",
            "finalize",
        ):
            body = {
                "kipSessionId": session,
                "koreId": runbook,
                "currency": "ZAR",
                "sovereignMode": True,
                "failGate": True,
            }
            ok, data, detail = self._http_post(f"/api/v1/kip/{step}", body, timeout=15)
            results[step] = {"success": ok, "detail": detail, "data": data}
            if not ok and require_api:
                if allow_payroll_synthetic_completion(self._env, detail) and self._allow_api_failure_fallback(
                    detail
                ):
                    results[step]["mode"] = "SOVEREIGN_FALLBACK"
                    continue
                return False, results, f"KIP {step} failed: {detail}"
        return True, results, "KIP_RECONCILE_OK"

    def _api_korechain_anchor(self, payload: Dict[str, Any], require_api: bool) -> tuple[bool, Dict[str, Any], str]:
        body = {
            "koreId": payload.get("runbook_id"),
            "uetr": payload.get("uetr", payload.get("runbook_id")),
            "pid": payload.get("audit_reference"),
            "artifacts": payload.get("artifacts", {}),
        }
        ok, data, detail = self._http_post("/api/korechain/v1/anchor", body)
        if ok and data.get("anchorHash"):
            return True, data, detail
        if self._allow_api_failure_fallback(detail) or (
            not require_api and allow_payroll_synthetic_completion(self._env, detail)
        ):
            anchor = payload.get("local_anchor", "")
            if anchor:
                return True, {"anchorHash": anchor, "mode": "SOVEREIGN_LOCAL"}, "SOVEREIGN_ANCHOR"
        return False, data, detail or "korechain_anchor_failed"

    def _env_bool(self, key: str, default: bool = False) -> bool:
        raw = self._env.get(key, "").strip().lower()
        if not raw:
            return default
        return raw in ("1", "true", "yes", "on")

    def _allow_sovereign_fallback(self) -> bool:
        """Explicit opt-in only — never default success when live API is down."""
        return self._env_bool("PAYROLL_ALLOW_SOVEREIGN_FALLBACK") or self._env_bool("PAYROLL_DRY_RUN")

    def _allow_api_failure_fallback(self, detail: str) -> bool:
        """Sovereign fallback after a non-transport API failure (never on connection refused)."""
        if is_api_transport_failure(detail):
            return False
        return self._allow_sovereign_fallback()
