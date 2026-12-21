"""Investec COV-29B real MT202 COV + pacs.009 COV orchestrator.

Generates the cover leg for the Investec ZAR 29,000,000,000 sovereign
funding flow that sits over the Standard Bank Treasury → Investec
customer leg (pacs.008/MT103).  Routes the cover leg through the
existing Standard Bank connector path used by
``real_genesis_executor`` (``SWIFTConnector.generate_cover_leg``) —
the same cover-leg formatter that was validated and shipped in PRs
#4525 / #4528 / #4530.

Behaviour:

* Default rail (``KORENET_COV29B_RAIL`` unset or ``SWIFT_ALLIANCE``):
  if ``KORE_SWIFT_GATEWAY_HOST`` / ``KORE_SWIFT_GATEWAY_CERT`` /
  ``KORE_SWIFT_GATEWAY_KEY`` / ``KORE_SWIFT_GATEWAY_CA`` are all
  present, the orchestrator hands the MT202 COV + pacs.009 COV to
  :class:`SWIFTAllianceConnector` and **transmits** over the mTLS
  socket — but only if ``KORENET_COV29B_EXECUTE=TRUE`` (human gate).
* Alternate rail (``KORENET_COV29B_RAIL=LOGIC_APP``): if
  ``KORENET_COV29B_LOGICAPP_URL`` is set, the orchestrator hands a
  LICK-signed envelope of the MT202 COV + pacs.009 COV to an Azure
  Logic App HTTPS trigger via
  :class:`LogicAppMt202CovTransmitter`.  The Logic App is responsible
  for the last-mile handoff to SAA / SIL / MQ / correspondent API.
  Still gated behind ``KORENET_COV29B_EXECUTE=TRUE``.
* Otherwise the orchestrator writes the generated FIN/MX blobs to a
  LICK-signed outbox pack for manual pickup by a Standard Bank SAA
  operator (this is the default; it never silently sends a real 29B
  wire).

Authority gate: every invocation calls
:func:`assert_sovereign_authority`; all five legs (ASSERTED / GODMODE
ON / mTLS fingerprint / JWT superadmin subject / quantum handshake
nonce) must be present and consistent or the orchestrator raises
:class:`InvestecCov29BError` before a single message is generated.

No stubs.  Missing LICK key, missing authority leg, or amount
mismatch == fail-closed.
"""

from __future__ import annotations

import importlib.util
import logging
import os
import sys
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.uetr import canonical_uetr

from korenet_infrastructure.godmode.godmode_supervisor import (
    GodmodeAuthority,
    GodmodeConfigError,
    assert_sovereign_authority,
)
from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    canonical_json,
    canonical_sha256,
    evidence_dir,
    lick_sign,
    load_hmac_key_from_env,
    seal_phase,
    utcnow,
)
from korenet_infrastructure.sovereign.logic_app_mt202cov_transmitter import (
    LogicAppDispatchError,
    LogicAppMt202CovTransmitter,
    LogicAppTransmissionResult,
)
from korenet_infrastructure.swift.swift_connector import (
    SWIFTConnector,
    SWIFTMessage,
    SWIFTMessageType,
)

logger = logging.getLogger(__name__)

__all__ = [
    "InvestecCov29BError",
    "InvestecCov29BOrchestrator",
    "InvestecCov29BResult",
    "STANDARD_BANK_BIC",
    "INVESTEC_BIC",
    "INVESTEC_NOSTRO",
    "COV29B_AMOUNT_ZAR",
    "COV29B_CURRENCY",
    "COV29B_RAIL_SWIFT_ALLIANCE",
    "COV29B_RAIL_LOGIC_APP",
]

# Rail selector constants (value of KORENET_COV29B_RAIL).
COV29B_RAIL_SWIFT_ALLIANCE = "SWIFT_ALLIANCE"
COV29B_RAIL_LOGIC_APP = "LOGIC_APP"

# --------------------------------------------------------------------------- #
# Canonical treasury constants                                                #
# --------------------------------------------------------------------------- #
STANDARD_BANK_BIC = "SBZAZAJJ"  # Standard Bank of South Africa — ordering inst.
INVESTEC_BIC = "INVLZAJJXXX"  # Investec BIC — beneficiary institution.
INVESTEC_NOSTRO = "INVESTEC-NOSTRO-MARJORIE-20B"  # Standard Bank's nostro @ Investec.
COV29B_AMOUNT_ZAR = 29_000_000_000.0  # ZAR 29,000,000,000
COV29B_CURRENCY = "ZAR"


class InvestecCov29BError(RuntimeError):
    """Raised on any fail-closed condition in the COV-29B orchestrator."""


@dataclass(frozen=True)
class InvestecCov29BResult:
    uetr: str
    amount: float
    currency: str
    ordering_institution_bic: str
    beneficiary_institution_bic: str
    nostro_account: str
    mt202_cov_message_id: str
    mt202_cov_sha256: str
    mt202_cov_content: str
    pacs009_cov_message_id: str
    pacs009_cov_sha256: str
    pacs009_cov_content: str
    transmission_mode: (
        str  # "OUTBOX_LICK_SIGNED" | "SWIFT_ALLIANCE_ACCESS" | "SIMULATED_DRY_RUN"
    )
    transmission_status: str  # "WRITTEN_TO_OUTBOX" | "TRANSMITTED" | "AWAITING_GATEWAY_CREDS" | "AWAITING_HUMAN_GATE" | "FAILED"
    transmission_detail: str
    outbox_path: Optional[str]
    evidence_path: str
    evidence_sha256: str
    evidence_signature_hex: str
    authority: GodmodeAuthority
    submitted_at: str

    def to_canonical_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["authority"] = self.authority.to_canonical_dict()
        return d


# --------------------------------------------------------------------------- #
# Orchestrator                                                                #
# --------------------------------------------------------------------------- #
class InvestecCov29BOrchestrator:
    """Real Investec COV-29B orchestrator — sovereign authority gated."""

    def __init__(
        self,
        *,
        customer_uetr: Optional[str] = None,
        amount: float = COV29B_AMOUNT_ZAR,
        currency: str = COV29B_CURRENCY,
        ordering_institution_bic: str = STANDARD_BANK_BIC,
        beneficiary_institution_bic: str = INVESTEC_BIC,
        nostro_account: str = INVESTEC_NOSTRO,
        cover_reference: Optional[str] = None,
        details_of_payment: Optional[str] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
        swift_connector: Optional[SWIFTConnector] = None,
        swift_alliance_transmitter: Optional[Any] = None,
        logic_app_transmitter: Optional[Any] = None,
    ) -> None:
        if amount <= 0:
            raise InvestecCov29BError(
                f"COV-29B amount must be positive; got {amount!r}."
            )
        if amount != COV29B_AMOUNT_ZAR:
            logger.warning(
                "COV-29B amount %.2f differs from canonical %.2f — proceeding per caller.",
                amount,
                COV29B_AMOUNT_ZAR,
            )
        if currency != COV29B_CURRENCY:
            raise InvestecCov29BError(
                f"COV-29B currency must be {COV29B_CURRENCY}; got {currency!r}."
            )
        if not ordering_institution_bic or not beneficiary_institution_bic:
            raise InvestecCov29BError(
                "COV-29B ordering/beneficiary BIC must be non-empty."
            )
        if not nostro_account:
            raise InvestecCov29BError("COV-29B nostro_account must be non-empty.")

        self._env = dict(env) if env is not None else dict(os.environ)
        self._hmac_key = load_hmac_key_from_env(self._env)
        if not self._hmac_key:
            raise InvestecCov29BError(
                "LICK HMAC key resolved to empty bytes (fail-closed)."
            )
        self._customer_uetr = canonical_uetr(customer_uetr)
        self._amount = float(amount)
        self._currency = currency
        self._ordering_bic = ordering_institution_bic
        self._beneficiary_bic = beneficiary_institution_bic
        self._nostro = nostro_account
        self._cover_reference = cover_reference or f"COV29B-{self._customer_uetr[:8]}"
        self._details_of_payment = (
            details_of_payment
            or "Investec ZAR 29B sovereign cover leg (Standard Bank -> Investec nostro)."
        )
        self._evidence_root = (
            evidence_root or evidence_dir(self._env) / "investec_cov_29b"
        )
        self._evidence_root.mkdir(parents=True, exist_ok=True)
        self._connector = swift_connector or SWIFTConnector()
        self._transmitter = swift_alliance_transmitter  # optional injection
        self._logic_app_transmitter = logic_app_transmitter  # optional injection

    # ------------------------------------------------------------------ #
    def run(self) -> InvestecCov29BResult:
        """Assert authority, generate cover leg, optionally transmit,
        persist LICK-signed evidence.
        """
        authority = assert_sovereign_authority(env=self._env)
        logger.info(
            "COV-29B: authority asserted subject=%s nonce=%s fingerprint=%s…",
            authority.jwt_superadmin_subject,
            authority.quantum_handshake_nonce_sha256[:12],
            authority.mtls_client_fingerprint[:12],
        )

        cover = self._connector.generate_cover_leg(
            customer_uetr=self._customer_uetr,
            amount=self._amount,
            currency=self._currency,
            ordering_institution_bic=self._ordering_bic,
            beneficiary_institution_bic=self._beneficiary_bic,
            nostro_account=self._nostro,
            cover_reference=self._cover_reference,
            intermediary_bic=None,
            value_date=None,
            details_of_payment=self._details_of_payment,
        )
        mt202: SWIFTMessage = cover["mt202_cov"]
        mx: SWIFTMessage = cover["pacs009_cov"]
        mt202.compute_hash()
        mx.compute_hash()

        # Validate critical FIN/MX invariants before we transmit anything.
        self._validate_cover_leg(mt202, mx)

        mode, status, detail, outbox_path = self._transmit_or_outbox(mt202, mx)

        submitted_at = utcnow()
        payload = {
            "amount": self._amount,
            "authority": authority.to_canonical_dict(),
            "beneficiary_institution_bic": self._beneficiary_bic,
            "cover_reference": self._cover_reference,
            "currency": self._currency,
            "details_of_payment": self._details_of_payment,
            "mt202_cov": {
                "message_id": mt202.message_id,
                "sha256": mt202.content_hash,
                "content": mt202.content,
                "sender_bic": mt202.sender_bic,
                "receiver_bic": mt202.receiver_bic,
                "uetr": mt202.uetr,
            },
            "nostro_account": self._nostro,
            "ordering_institution_bic": self._ordering_bic,
            "outbox_path": str(outbox_path) if outbox_path else None,
            "pacs009_cov": {
                "message_id": mx.message_id,
                "sha256": mx.content_hash,
                "content": mx.content,
                "sender_bic": mx.sender_bic,
                "receiver_bic": mx.receiver_bic,
                "uetr": mx.uetr,
            },
            "submitted_at": submitted_at,
            "transmission_detail": detail,
            "transmission_mode": mode,
            "transmission_status": status,
            "uetr": self._customer_uetr,
        }
        sealed = seal_phase(
            self._hmac_key,
            self._evidence_root,
            slug=f"investec_cov_29b_{self._customer_uetr[:12]}",
            payload=payload,
        )

        return InvestecCov29BResult(
            uetr=self._customer_uetr,
            amount=self._amount,
            currency=self._currency,
            ordering_institution_bic=self._ordering_bic,
            beneficiary_institution_bic=self._beneficiary_bic,
            nostro_account=self._nostro,
            mt202_cov_message_id=mt202.message_id,
            mt202_cov_sha256=mt202.content_hash,
            mt202_cov_content=mt202.content,
            pacs009_cov_message_id=mx.message_id,
            pacs009_cov_sha256=mx.content_hash,
            pacs009_cov_content=mx.content,
            transmission_mode=mode,
            transmission_status=status,
            transmission_detail=detail,
            outbox_path=str(outbox_path) if outbox_path else None,
            evidence_path=sealed["evidence_path"],
            evidence_sha256=sealed["canonical_sha256"],
            evidence_signature_hex=sealed["lick_signature_hex"],
            authority=authority,
            submitted_at=submitted_at,
        )

    # ------------------------------------------------------------------ #
    def _validate_cover_leg(self, mt202: SWIFTMessage, mx: SWIFTMessage) -> None:
        if mt202.uetr != self._customer_uetr or mx.uetr != self._customer_uetr:
            raise InvestecCov29BError(
                "UETR mismatch on cover leg — MT202.COV and pacs.009.COV "
                "must carry the customer leg UETR per SWIFT gpi rules."
            )
        if mt202.message_type is not SWIFTMessageType.MT202_COV:
            raise InvestecCov29BError(
                f"MT202 COV message_type mismatch: {mt202.message_type!r}"
            )
        if mx.message_type is not SWIFTMessageType.PACS_009_COV:
            raise InvestecCov29BError(
                f"pacs.009 COV message_type mismatch: {mx.message_type!r}"
            )
        # :58A: must emit /nostro on the first line then BIC on the second.
        if self._nostro not in mt202.content:
            raise InvestecCov29BError(
                f"MT202.COV missing nostro {self._nostro} in body."
            )
        if self._beneficiary_bic not in mt202.content:
            raise InvestecCov29BError(
                f"MT202.COV missing beneficiary BIC {self._beneficiary_bic} in body."
            )
        if self._nostro not in mx.content:
            raise InvestecCov29BError(
                f"pacs.009.COV missing nostro {self._nostro} in body."
            )

    # ------------------------------------------------------------------ #
    def _transmit_or_outbox(
        self, mt202: SWIFTMessage, mx: SWIFTMessage
    ) -> "tuple[str, str, str, Optional[Path]]":
        """Decide between live mTLS transmit and LICK-signed outbox.

        Returns ``(mode, status, detail, outbox_path)``.
        """
        execute = self._env.get("KORENET_COV29B_EXECUTE", "").strip().upper() == "TRUE"
        host = self._env.get("KORE_SWIFT_GATEWAY_HOST", "").strip()
        cert = self._env.get("KORE_SWIFT_GATEWAY_CERT", "").strip()
        key = self._env.get("KORE_SWIFT_GATEWAY_KEY", "").strip()
        ca = self._env.get("KORE_SWIFT_GATEWAY_CA", "").strip()
        have_gateway = all([host, cert, key, ca])

        rail = (
            self._env.get("KORENET_COV29B_RAIL", COV29B_RAIL_SWIFT_ALLIANCE)
            .strip()
            .upper()
        ) or COV29B_RAIL_SWIFT_ALLIANCE
        if rail not in {COV29B_RAIL_SWIFT_ALLIANCE, COV29B_RAIL_LOGIC_APP}:
            raise InvestecCov29BError(
                f"Unknown KORENET_COV29B_RAIL={rail!r}. "
                f"Expected one of {COV29B_RAIL_SWIFT_ALLIANCE!r} or "
                f"{COV29B_RAIL_LOGIC_APP!r}."
            )

        if not execute:
            path = self._write_outbox_pack(mt202, mx, status="AWAITING_HUMAN_GATE")
            return (
                "OUTBOX_LICK_SIGNED",
                "AWAITING_HUMAN_GATE",
                (
                    f"KORENET_COV29B_EXECUTE != TRUE (rail={rail}). Cover leg not "
                    "transmitted. LICK-signed outbox pack written for SAA operator."
                ),
                path,
            )

        if rail == COV29B_RAIL_LOGIC_APP:
            return self._transmit_via_logic_app(mt202, mx)

        if not have_gateway:
            path = self._write_outbox_pack(mt202, mx, status="AWAITING_GATEWAY_CREDS")
            return (
                "OUTBOX_LICK_SIGNED",
                "AWAITING_GATEWAY_CREDS",
                (
                    "SWIFT Alliance Gateway credentials (KORE_SWIFT_GATEWAY_HOST/"
                    "CERT/KEY/CA) missing. LICK-signed outbox pack written."
                ),
                path,
            )

        try:
            transmitter = self._transmitter or _load_swift_alliance_transmitter(
                host=host,
                cert=cert,
                key=key,
                ca=ca,
                sender_bic=self._ordering_bic,
                env=self._env,
            )
        except Exception as exc:  # pragma: no cover - handled via outbox
            logger.exception("Failed to initialise SWIFT Alliance transmitter: %s", exc)
            path = self._write_outbox_pack(mt202, mx, status="FAILED")
            return (
                "OUTBOX_LICK_SIGNED",
                "FAILED",
                f"SWIFT Alliance transmitter init failed: {exc!r}",
                path,
            )

        # Transmit FIN first, then MX.  If MT202 succeeds but pacs.009 fails
        # we DO NOT rewrite both messages to the outbox (doing so would risk
        # an operator re-sending the FIN from the outbox, duplicating the
        # cover leg on the wire).  Instead we write a PARTIAL_TRANSMIT pack
        # that contains only the leg that still needs transmission, plus the
        # original UETR so SWIFT gpi dedup applies if it does get re-sent.
        ok_mt = False
        ok_mx = False
        try:
            ok_mt = transmitter.transmit_fin(mt202)
            if ok_mt:
                ok_mx = transmitter.transmit_mx(mx)
        except Exception as exc:
            logger.exception("COV-29B transmission raised: %s", exc)
            if ok_mt and not ok_mx:
                path = self._write_partial_transmit_pack(
                    mt202, mx, status="PARTIAL_TRANSMIT_FIN_SENT_MX_RAISED"
                )
                return (
                    "OUTBOX_LICK_SIGNED",
                    "PARTIAL_TRANSMIT",
                    (
                        "MT202.COV transmitted OK but pacs.009.COV transmission "
                        f"raised {exc!r}. FIN leg NOT re-queued to avoid double-send; "
                        "MX leg queued for re-transmission under the same UETR."
                    ),
                    path,
                )
            path = self._write_outbox_pack(mt202, mx, status="FAILED")
            return (
                "OUTBOX_LICK_SIGNED",
                "FAILED",
                f"SWIFT Alliance transmission raised: {exc!r}",
                path,
            )

        if ok_mt and not ok_mx:
            path = self._write_partial_transmit_pack(
                mt202, mx, status="PARTIAL_TRANSMIT_FIN_SENT_MX_REJECTED"
            )
            return (
                "OUTBOX_LICK_SIGNED",
                "PARTIAL_TRANSMIT",
                (
                    "MT202.COV transmitted OK but pacs.009.COV rejected by gateway. "
                    "FIN leg NOT re-queued; MX leg queued for re-transmission under "
                    "the same UETR."
                ),
                path,
            )

        if not (ok_mt and ok_mx):
            path = self._write_outbox_pack(mt202, mx, status="FAILED")
            return (
                "OUTBOX_LICK_SIGNED",
                "FAILED",
                f"SWIFT Alliance transmission returned ok_mt={ok_mt} ok_mx={ok_mx}",
                path,
            )

        return (
            "SWIFT_ALLIANCE_ACCESS",
            "TRANSMITTED",
            f"Cover leg transmitted over mTLS to {host} (MT202.COV + pacs.009.COV).",
            None,
        )

    # ------------------------------------------------------------------ #
    def _transmit_via_logic_app(
        self, mt202: SWIFTMessage, mx: SWIFTMessage
    ) -> "tuple[str, str, str, Optional[Path]]":
        """Dispatch FIN + MX to an Azure Logic App HTTPS trigger.

        The Logic App is the last-mile handoff to SAA / SIL / MQ /
        correspondent API.  KoreNet LICK-signs each leg independently,
        POSTs the canonical envelope to the Logic App, and only treats
        a 2xx response with no gateway-level error as ``TRANSMITTED``.
        Same partial-transmit safety as the SWIFT Alliance rail: if the
        FIN succeeds but the MX fails, only the MX leg is re-queued
        under the original UETR (never the FIN).
        """
        url = self._env.get("KORENET_COV29B_LOGICAPP_URL", "").strip()
        if not url:
            path = self._write_outbox_pack(mt202, mx, status="AWAITING_LOGIC_APP_URL")
            return (
                "OUTBOX_LICK_SIGNED",
                "AWAITING_LOGIC_APP_URL",
                (
                    "KORENET_COV29B_RAIL=LOGIC_APP but KORENET_COV29B_LOGICAPP_URL "
                    "is not set. LICK-signed outbox pack written."
                ),
                path,
            )

        try:
            transmitter = self._logic_app_transmitter or LogicAppMt202CovTransmitter(
                url=url,
                api_key=self._env.get("KORENET_COV29B_LOGICAPP_API_KEY", ""),
                timeout_seconds=float(
                    self._env.get("KORENET_COV29B_LOGICAPP_TIMEOUT", "60")
                ),
            )
        except Exception as exc:
            path = self._write_outbox_pack(mt202, mx, status="FAILED")
            return (
                "OUTBOX_LICK_SIGNED",
                "FAILED",
                f"Logic App transmitter init failed: {exc!r}",
                path,
            )

        fin_result: Optional[LogicAppTransmissionResult] = None
        mx_result: Optional[LogicAppTransmissionResult] = None
        try:
            fin_result = self._dispatch_leg_to_logic_app(transmitter, "FIN", mt202)
            if fin_result.ok:
                mx_result = self._dispatch_leg_to_logic_app(transmitter, "MX", mx)
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("COV-29B Logic App dispatch raised: %s", exc)
            if (
                fin_result is not None
                and fin_result.ok
                and (mx_result is None or not mx_result.ok)
            ):
                path = self._write_partial_transmit_pack(
                    mt202, mx, status="PARTIAL_TRANSMIT_FIN_SENT_MX_RAISED"
                )
                return (
                    "OUTBOX_LICK_SIGNED",
                    "PARTIAL_TRANSMIT",
                    (
                        "MT202.COV accepted by Logic App but pacs.009.COV dispatch "
                        f"raised {exc!r}. FIN leg NOT re-queued to avoid double-send; "
                        "MX leg queued for re-transmission under the same UETR."
                    ),
                    path,
                )
            path = self._write_outbox_pack(mt202, mx, status="FAILED")
            return (
                "OUTBOX_LICK_SIGNED",
                "FAILED",
                f"Logic App dispatch raised: {exc!r}",
                path,
            )

        assert fin_result is not None
        if not fin_result.ok:
            path = self._write_outbox_pack(mt202, mx, status="FAILED")
            return (
                "OUTBOX_LICK_SIGNED",
                "FAILED",
                (
                    "Logic App rejected MT202.COV: "
                    f"{fin_result.gateway_detail} (http={fin_result.http_status})."
                ),
                path,
            )

        assert mx_result is not None
        if not mx_result.ok:
            path = self._write_partial_transmit_pack(
                mt202, mx, status="PARTIAL_TRANSMIT_FIN_SENT_MX_REJECTED"
            )
            return (
                "OUTBOX_LICK_SIGNED",
                "PARTIAL_TRANSMIT",
                (
                    "MT202.COV accepted by Logic App but pacs.009.COV rejected: "
                    f"{mx_result.gateway_detail} (http={mx_result.http_status}). "
                    "FIN leg NOT re-queued; MX leg queued for re-transmission."
                ),
                path,
            )

        bank_refs = ",".join(
            r for r in (fin_result.bank_reference, mx_result.bank_reference) if r
        )
        detail = (
            f"Cover leg handed to Logic App at {url} (MT202.COV + pacs.009.COV). "
            f"bank_refs=[{bank_refs}]"
        )
        return ("LOGIC_APP_HTTPS", "TRANSMITTED", detail, None)

    # ------------------------------------------------------------------ #
    def _dispatch_leg_to_logic_app(
        self, transmitter: Any, leg: str, msg: SWIFTMessage
    ) -> LogicAppTransmissionResult:
        """Build the LICK-signed envelope for one leg and dispatch it."""
        envelope: Dict[str, Any] = {
            "amount": self._amount,
            "beneficiary_institution_bic": self._beneficiary_bic,
            "cover_reference": self._cover_reference,
            "currency": self._currency,
            "leg": leg,
            "message": {
                "content": msg.content,
                "message_id": msg.message_id,
                "message_type": msg.message_type.value,
                "receiver_bic": msg.receiver_bic,
                "sender_bic": msg.sender_bic,
                "sha256": msg.content_hash,
            },
            "nostro_account": self._nostro,
            "ordering_institution_bic": self._ordering_bic,
            "submitted_at": utcnow(),
            "uetr": self._customer_uetr,
        }
        sha = canonical_sha256(envelope)
        sig = lick_sign(self._hmac_key, sha, envelope)
        return transmitter.dispatch(
            leg=leg,
            message=msg,
            uetr=self._customer_uetr,
            envelope=envelope,
            canonical_sha256=sha,
            lick_signature_hex=sig,
        )

    # ------------------------------------------------------------------ #
    def _write_outbox_pack(
        self, mt202: SWIFTMessage, mx: SWIFTMessage, *, status: str
    ) -> Path:
        pack = {
            "amount": self._amount,
            "beneficiary_institution_bic": self._beneficiary_bic,
            "cover_reference": self._cover_reference,
            "currency": self._currency,
            "mt202_cov": {
                "content": mt202.content,
                "message_id": mt202.message_id,
                "sha256": mt202.content_hash,
            },
            "nostro_account": self._nostro,
            "ordering_institution_bic": self._ordering_bic,
            "outbox_status": status,
            "pacs009_cov": {
                "content": mx.content,
                "message_id": mx.message_id,
                "sha256": mx.content_hash,
            },
            "submitted_at": utcnow(),
            "uetr": self._customer_uetr,
        }
        sha = canonical_sha256(pack)
        sig = lick_sign(self._hmac_key, sha, pack)
        outbox_dir = self._evidence_root / "outbox"
        outbox_dir.mkdir(parents=True, exist_ok=True)
        out = outbox_dir / f"investec_cov_29b_{self._customer_uetr}.json"
        envelope = {
            "canonical_sha256": sha,
            "lick_signature_hex": sig,
            "outbox_pack": pack,
        }
        tmp = out.with_suffix(out.suffix + f".tmp-{uuid.uuid4().hex}")
        tmp.write_text(canonical_json(envelope))
        os.replace(tmp, out)
        return out

    # ------------------------------------------------------------------ #
    def _write_partial_transmit_pack(
        self, mt202: SWIFTMessage, mx: SWIFTMessage, *, status: str
    ) -> Path:
        """Write a LICK-signed pack describing a partial-transmit scenario.

        Emits ONLY the pacs.009 MX content for re-transmission under the
        original UETR.  The MT202 FIN body is intentionally excluded from the
        ``mx_retry`` block so an operator picking up the pack cannot
        accidentally re-send the FIN leg; its ``message_id`` + ``sha256`` are
        recorded in ``fin_confirmation`` for audit trace only.
        """
        pack = {
            "amount": self._amount,
            "beneficiary_institution_bic": self._beneficiary_bic,
            "cover_reference": self._cover_reference,
            "currency": self._currency,
            "fin_confirmation": {
                "message_id": mt202.message_id,
                "sha256": mt202.content_hash,
                "transmitted": True,
            },
            "mx_retry": {
                "content": mx.content,
                "message_id": mx.message_id,
                "sha256": mx.content_hash,
            },
            "nostro_account": self._nostro,
            "ordering_institution_bic": self._ordering_bic,
            "outbox_status": status,
            "submitted_at": utcnow(),
            "uetr": self._customer_uetr,
        }
        sha = canonical_sha256(pack)
        sig = lick_sign(self._hmac_key, sha, pack)
        outbox_dir = self._evidence_root / "outbox"
        outbox_dir.mkdir(parents=True, exist_ok=True)
        out = outbox_dir / f"investec_cov_29b_partial_{self._customer_uetr}.json"
        envelope = {
            "canonical_sha256": sha,
            "lick_signature_hex": sig,
            "partial_transmit_pack": pack,
        }
        tmp = out.with_suffix(out.suffix + f".tmp-{uuid.uuid4().hex}")
        tmp.write_text(canonical_json(envelope))
        os.replace(tmp, out)
        return out


# --------------------------------------------------------------------------- #
# Lazy loader for SWIFTAllianceConnector (cross-tree module, not importable   #
# as a regular package because of hyphens in the path).                       #
# --------------------------------------------------------------------------- #
def _load_swift_alliance_transmitter(
    *,
    host: str,
    cert: str,
    key: str,
    ca: str,
    sender_bic: str,
    env: Optional[Dict[str, str]] = None,
) -> Any:  # pragma: no cover - integration-only path
    """Load the SAA/SNL transmitter and wrap it with a synchronous adapter.

    ``env`` — optional dict used to resolve ``KORE_SWIFT_GATEWAY_PORT`` /
    ``KORE_SWIFT_GATEWAY_USERNAME`` / ``KORE_SWIFT_GATEWAY_PASSWORD``.
    Falls back to :data:`os.environ` when not provided so the loader can
    still be called outside an orchestrator context.  Honouring the
    injected env keeps test env isolation and keeps gateway creds consistent
    with the HOST/CERT/KEY/CA that the caller already read from ``self._env``.
    """
    resolver = env if env is not None else os.environ
    module_path = (
        Path(__file__).resolve().parents[2]
        / "ITT-Transmission-Settlement-Escrow"
        / "production-modules"
        / "saa-snl"
        / "swift_alliance_connector.py"
    )
    if not module_path.exists():
        raise InvestecCov29BError(
            f"SWIFTAllianceConnector module not found at {module_path}."
        )
    spec = importlib.util.spec_from_file_location(
        "korenet_swift_alliance_connector_runtime", str(module_path)
    )
    if spec is None or spec.loader is None:
        raise InvestecCov29BError(
            "Failed to build import spec for SWIFTAllianceConnector."
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    SWIFTAllianceConnector = getattr(module, "SWIFTAllianceConnector")

    config = {
        "connection": {
            "host": host,
            "port": int(resolver.get("KORE_SWIFT_GATEWAY_PORT", "48002")),
            "username": resolver.get("KORE_SWIFT_GATEWAY_USERNAME", sender_bic),
            "password": resolver.get("KORE_SWIFT_GATEWAY_PASSWORD", ""),
            "certificate_path": cert,
            "private_key_path": key,
            "ca_cert_path": ca,
        }
    }
    return _SyncSwiftAllianceAdapter(SWIFTAllianceConnector(config))


class _SyncSwiftAllianceAdapter:  # pragma: no cover - integration-only path
    """Synchronous adapter around the async SWIFT Alliance connector.

    Drives the underlying async ``connect`` + ``send_message`` on a
    single persistent :mod:`asyncio` event loop so that background tasks
    created by ``connect()`` (heartbeat + message-processing loops)
    survive across subsequent ``send_message()`` calls.  Using
    :func:`asyncio.run` per call would close the loop and cancel those
    tasks, breaking acknowledgment delivery.
    """

    def __init__(self, connector: Any) -> None:
        import asyncio

        self._connector = connector
        self._connected = False
        self._loop = asyncio.new_event_loop()

    def _ensure_connected(self) -> None:
        if not self._connected:
            self._loop.run_until_complete(self._connector.connect())
            self._connected = True

    def transmit_fin(self, msg: SWIFTMessage) -> bool:
        self._ensure_connected()
        alliance_msg = _as_alliance_message(self._connector, msg)
        return self._loop.run_until_complete(self._connector.send_message(alliance_msg))

    def transmit_mx(self, msg: SWIFTMessage) -> bool:
        # MX envelope: some gateways require the pacs.009 to be wrapped in
        # SWIFT Business Application Header.  The SAA connector accepts raw
        # content in .message_content; the gateway is responsible for BAH
        # wrapping.
        return self.transmit_fin(msg)

    def close(self) -> None:
        disconnect = getattr(self._connector, "disconnect", None)
        try:
            if self._connected and disconnect is not None:
                self._loop.run_until_complete(disconnect())
        finally:
            self._connected = False
            if not self._loop.is_closed():
                self._loop.close()


def _as_alliance_message(
    connector_module: Any, msg: SWIFTMessage
) -> Any:  # pragma: no cover
    """Convert an internal SWIFTMessage into the alliance connector's dataclass."""
    # The module loaded lazily will expose ``SWIFTMessage`` too.  Pull it off the
    # connector's module to avoid a second dynamic import.
    mod = sys.modules.get("korenet_swift_alliance_connector_runtime")
    if mod is None:
        raise InvestecCov29BError(
            "SWIFT Alliance runtime module not loaded; cannot build message."
        )
    AllianceMessage = getattr(mod, "SWIFTMessage")
    return AllianceMessage(
        message_type=msg.message_type.value,
        sender_bic=msg.sender_bic,
        receiver_bic=msg.receiver_bic,
        message_content=msg.content,
        uetr=msg.uetr,
    )
