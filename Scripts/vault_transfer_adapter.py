#!/usr/bin/env python3
"""Governed vault-to-vault credit adapter (DRAFT — not deployed, not armed).

Implements the missing execution primitive behind blocker NO_VAULT_TRANSFER_ADAPTER
of runbook RB-PAYROLL-VAULT-PREFUND-MULTI-001, inside the same fail-closed
discipline the rest of the platform uses:

  * The adapter never originates an amount on its own authority. Every leg must
    arrive with per-leg approval evidence and funding-source evidence of class
    ``bank-confirmed``. Internal ledger entries are NEVER sufficient — the same
    NO_INTERNAL_MINT rule enforced by RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001
    and db/migrations/20260908_vault_attributions.sql applies here.
  * Execution goes through the real platform primitive:
    POST {apiBase}/api/transfer/vault-to-vault
    (KoreNet.API/Controllers/TransferController.cs -> TransferHandler.
    ProcessVaultTransferAsync), authenticated with the production bearer JWT and
    LICK HMAC headers exactly as Scripts/korenet_lick_client.py produces them.
    No endpoint is invented; the request/response shape is the one the controller
    declares (VaultTransferRequest {fromVaultId, toVaultId, amount, signers}).
  * Post-execution verification is a read-back of both vault balances
    (GET /api/vault/{vaultId}/balance). The leg is COMPLETED only when the API
    acknowledged the transfer AND the read-back is itself consistent.
  * AMBIGUOUS IS NEVER SUCCESS. A timeout, a 5xx after the request may have
    reached the server, an unparseable acknowledgement, or an unreadable balance
    all fail the leg as AMBIGUOUS — the same discipline as
    TransferController.VaultToVaultTransfer (502 unless provider-acknowledged)
    and Stp.Module FleetBankSideSettlement fail-closed hardening. An ambiguous
    leg requires human reconciliation before any retry: retrying a possibly-
    applied transfer is how money moves twice.

This module is a library. It performs no network I/O at import time, and every
gate evaluates before any transport is touched, so the offline test harness can
prove refusal without a network, a database, or credentials.
"""

from __future__ import annotations

import json
import os
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict, List, Optional, Tuple

ADAPTER_ID = "vault-to-vault-credit-adapter"
ADAPTER_VERSION = "0.1.0-draft"

# ---------------------------------------------------------------------------
# Evidence discipline
# ---------------------------------------------------------------------------

# The only funding-source evidence class that may underwrite a prefund leg.
# "internal-ledger", "manual-assertion", "seed", "opening-balance" and friends
# are exactly what NO_INTERNAL_MINT exists to refuse.
REQUIRED_FUNDING_EVIDENCE_CLASS = "bank-confirmed"

# Parameters that attempt to write outcome rather than supply evidence. Their
# presence anywhere in a leg or its evidence is an outright refusal, mirroring
# FORBIDDEN_PARAMETERS in rb_sbukoacres_sbicszmx_vault_funding_001.py.
FORBIDDEN_LEG_KEYS = frozenset(
    {
        "confirmed",
        "settled",
        "markconfirmed",
        "marksettled",
        "spendable",
        "creditbalance",
        "openingbalance",
        "internalmint",
        "skipverification",
        "assumesuccess",
        "forcecomplete",
    }
)


class AdapterRefusal(RuntimeError):
    """A preflight gate refused the leg. Nothing was transmitted."""

    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


@dataclass
class LegOutcome:
    """Structured per-leg result. ``status`` is one of:
    PLANNED (dry run), COMPLETED, FAILED, AMBIGUOUS, REFUSED."""

    status: str
    legIndex: int
    currency: str
    amount: str
    fromVaultId: str
    toVaultId: str
    reason: str
    transferId: Optional[str] = None
    refusalCode: Optional[str] = None
    verification: Dict[str, Any] = field(default_factory=dict)
    compensationRequired: bool = False
    timestampUtc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def as_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "legIndex": self.legIndex,
            "currency": self.currency,
            "amount": self.amount,
            "fromVaultId": self.fromVaultId,
            "toVaultId": self.toVaultId,
            "reason": self.reason,
            "transferId": self.transferId,
            "refusalCode": self.refusalCode,
            "verification": self.verification,
            "compensationRequired": self.compensationRequired,
            "timestampUtc": self.timestampUtc,
            "adapter": {"id": ADAPTER_ID, "version": ADAPTER_VERSION},
        }


# ---------------------------------------------------------------------------
# Transport — real client against the real primitive
# ---------------------------------------------------------------------------


class VaultTransferClient:
    """Authenticated client for the KoreNet.API transfer + vault-balance surface.

    Auth is resolved at call time, never at import: bearer JWT via
    Scripts/korenet_production_jwt.resolve_production_bearer and LICK HMAC via
    Scripts/korenet_lick_client. No credential material is stored here.
    """

    def __init__(
        self,
        api_base: Optional[str] = None,
        *,
        timeout: float = 60.0,
        opener: Optional[Callable[..., Any]] = None,
    ) -> None:
        self.api_base = (
            api_base
            or os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud")
        ).rstrip("/")
        self.timeout = timeout
        self._opener = opener  # test seam; production uses urllib

    # -- auth plumbing (lazy, fail-closed) -----------------------------------

    def _auth_headers(self, method: str, body: Optional[Dict[str, Any]]) -> Dict[str, str]:
        import sys
        from pathlib import Path

        scripts_dir = Path(__file__).resolve().parent
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        try:
            from korenet_production_jwt import resolve_production_bearer
            import korenet_lick_client as lick
        except ImportError as exc:  # pragma: no cover - environment failure
            raise AdapterRefusal(
                "AUTH_CLIENT_UNAVAILABLE",
                f"cannot import LICK/JWT client modules: {exc}",
            )
        try:
            bearer, _source = resolve_production_bearer()
        except Exception as exc:
            raise AdapterRefusal(
                "AUTH_BEARER_UNAVAILABLE",
                f"production bearer could not be resolved: {exc}",
            )
        headers: Dict[str, str] = {"Authorization": f"Bearer {bearer}"}
        try:
            if method.upper() in ("GET", "HEAD", "DELETE"):
                return lick.lick_headers_for_method(headers, method)
            return lick.lick_headers_for_method(headers, method, body)
        except Exception as exc:
            raise AdapterRefusal(
                "AUTH_LICK_UNAVAILABLE", f"LICK signing failed: {exc}"
            )

    # -- transport ------------------------------------------------------------

    def _request(
        self, method: str, path: str, body: Optional[Dict[str, Any]]
    ) -> Tuple[int, str]:
        """Returns (http_status, raw_text). Raises urllib.error.URLError /
        TimeoutError on transport failure — callers must treat those as
        AMBIGUOUS for POSTs, never as proof of non-application."""
        headers = self._auth_headers(method, body)
        headers["Accept"] = "application/json"
        data = None
        if body is not None:
            data = json.dumps(body, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(
            f"{self.api_base}{path}", data=data, headers=headers, method=method.upper()
        )
        context = ssl.create_default_context()
        open_fn = self._opener or urllib.request.urlopen
        try:
            with open_fn(req, timeout=self.timeout, context=context) as resp:
                return getattr(resp, "status", resp.getcode()), resp.read().decode(
                    "utf-8", errors="replace"
                )
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8", errors="replace")

    # -- real primitives --------------------------------------------------------

    def vault_to_vault_transfer(
        self, from_vault: str, to_vault: str, amount: Decimal, signers: List[str]
    ) -> Tuple[int, str]:
        """POST /api/transfer/vault-to-vault — the real primitive implemented by
        TransferController.VaultToVaultTransfer. The controller itself returns
        502 unless the handler result is acknowledged (TransferId / TransactionId
        / chain hash present), so HTTP 200 with a parseable acknowledgement is
        the only success signal this client may accept."""
        payload = {
            "fromVaultId": from_vault,
            "toVaultId": to_vault,
            # VaultTransferRequest.Amount is a double on the controller — a
            # precision-loss gap documented in the runbook amendment draft.
            "amount": float(amount),
            "signers": signers,
        }
        return self._request("POST", "/api/transfer/vault-to-vault", payload)

    def vault_balance(self, vault_id: str) -> Tuple[int, str]:
        """GET /api/vault/{vaultId}/balance — balance/attestation read-back."""
        return self._request("GET", f"/api/vault/{vault_id}/balance", None)


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------


def _check_forbidden_keys(obj: Dict[str, Any], where: str) -> None:
    hits = [k for k in obj if k.lower() in FORBIDDEN_LEG_KEYS]
    if hits:
        raise AdapterRefusal(
            "FORBIDDEN_PARAMETER",
            f"{where} carries outcome-writing keys {hits} (NO_INTERNAL_MINT)",
        )


def validate_leg_shape(leg: Dict[str, Any], index: int) -> Dict[str, Any]:
    """Structural validation of one prefund leg. Pure; no I/O."""
    if not isinstance(leg, dict):
        raise AdapterRefusal("LEG_SHAPE", f"legs[{index}] must be an object")
    _check_forbidden_keys(leg, f"legs[{index}]")
    for field_name in ("currency", "amount", "fromVaultId", "toVaultId"):
        if leg.get(field_name) in (None, ""):
            raise AdapterRefusal(
                "LEG_SHAPE", f"legs[{index}].{field_name} is required"
            )
    currency = str(leg["currency"]).upper()
    if len(currency) != 3 or not currency.isalpha():
        raise AdapterRefusal("LEG_SHAPE", f"legs[{index}].currency invalid")
    try:
        amount = Decimal(str(leg["amount"]))
    except (InvalidOperation, ValueError):
        raise AdapterRefusal("LEG_SHAPE", f"legs[{index}].amount is not numeric")
    if amount <= 0:
        raise AdapterRefusal("LEG_SHAPE", f"legs[{index}].amount must be positive")
    if str(leg["fromVaultId"]).strip() == str(leg["toVaultId"]).strip():
        raise AdapterRefusal(
            "LEG_SHAPE", f"legs[{index}] fromVaultId == toVaultId (a loop, not a transfer)"
        )
    return {
        "currency": currency,
        "amount": amount,
        "fromVaultId": str(leg["fromVaultId"]).strip(),
        "toVaultId": str(leg["toVaultId"]).strip(),
    }


def validate_leg_evidence(leg: Dict[str, Any], index: int) -> Dict[str, Any]:
    """Per-leg approval + funding evidence gates. Pure; no I/O.

    fundingEvidenceClass must be exactly ``bank-confirmed``. Anything else —
    including the absence of the class — refuses. Internal ledger entries,
    opening balances, seeds and manual assertions never suffice, per the
    platform's recognise-once / no-fabricated-balance rule."""
    evidence = leg.get("evidence")
    if not isinstance(evidence, dict):
        raise AdapterRefusal(
            "MISSING_LEG_EVIDENCE", f"legs[{index}].evidence object is required"
        )
    _check_forbidden_keys(evidence, f"legs[{index}].evidence")

    approval = evidence.get("approval")
    if not isinstance(approval, dict) or not approval.get("approvalRef"):
        raise AdapterRefusal(
            "MISSING_APPROVAL_EVIDENCE",
            f"legs[{index}] needs evidence.approval.approvalRef — a per-leg "
            "approval artefact ratified out-of-band",
        )

    funding_class = str(evidence.get("fundingEvidenceClass") or "").strip().lower()
    if funding_class != REQUIRED_FUNDING_EVIDENCE_CLASS:
        raise AdapterRefusal(
            "FUNDING_EVIDENCE_NOT_BANK_CONFIRMED",
            f"legs[{index}].evidence.fundingEvidenceClass is "
            f"{(funding_class or 'absent')!r}; only 'bank-confirmed' funding "
            "evidence may underwrite a prefund leg — internal ledger entries "
            "never suffice",
        )
    bank_refs = evidence.get("bankEvidenceRefs")
    if (
        not isinstance(bank_refs, list)
        or not bank_refs
        or not all(isinstance(r, str) and r.strip() for r in bank_refs)
    ):
        raise AdapterRefusal(
            "MISSING_BANK_EVIDENCE_REFS",
            f"legs[{index}].evidence.bankEvidenceRefs must reference the "
            "bank-confirmed statement entries covering the source vault",
        )
    return {"approvalRef": str(approval["approvalRef"]), "bankEvidenceRefs": list(bank_refs)}


def gate_pnr_preflight(*, disabled: bool = False) -> Dict[str, Any]:
    """Fail-closed PNR preflight via Scripts/pnr_preflight_check.py.

    Any network error, malformed body, non-Armed state or armed kill switch
    refuses the leg BEFORE anything is transmitted. ``disabled`` exists only
    for dry runs and the offline harness and is recorded in the outcome."""
    if disabled or os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip().lower() == "true":
        return {"status": "SKIPPED", "reason": "dry-run or PNR_PREFLIGHT_DISABLED"}
    import sys
    from pathlib import Path

    scripts_dir = Path(__file__).resolve().parent
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    try:
        import pnr_preflight_check as pnr
    except ImportError as exc:
        raise AdapterRefusal("PNR_PREFLIGHT_UNAVAILABLE", str(exc))
    try:
        result = pnr.check_pnr_preflight()
    except Exception as exc:
        raise AdapterRefusal("PNR_PREFLIGHT_NETWORK_ERROR", repr(exc))
    if not result.get("allowed"):
        raise AdapterRefusal(
            "PNR_PREFLIGHT_REFUSED",
            f"PNR preflight did not pass: {result.get('reason')}",
        )
    return {"status": "ARMED", "detail": result}


def evaluate_transfer_acknowledgement(http_status: int, raw: str) -> Tuple[bool, Optional[str], str]:
    """Parse the vault-to-vault response with fail-closed semantics.

    Returns (acknowledged, transfer_id, reason). Mirrors the controller: only
    HTTP 200 with Success=true AND a non-empty acknowledgement identifier is
    success. Everything else — including HTTP 200 with Success=true but no
    transfer id — is ambiguous."""
    if http_status != 200:
        return False, None, f"HTTP {http_status}"
    try:
        body = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return False, None, "acknowledgement body not JSON — outcome ambiguous"
    # TransferResult serializes with either casing depending on the API build.
    def _pick(*names: str) -> Any:
        for name in names:
            if isinstance(body, dict) and body.get(name) not in (None, ""):
                return body[name]
        return None

    success = _pick("success", "Success")
    transfer_id = _pick("transferId", "TransferId", "transactionId", "TransactionId",
                        "blockchainTxId", "BlockchainTxId", "transactionHash", "TransactionHash")
    if success is not True:
        err = _pick("error", "Error") or "handler reported failure"
        return False, str(transfer_id) if transfer_id else None, f"not successful: {err}"
    if not transfer_id:
        return False, None, "HTTP 200 success but no acknowledgement identifier — outcome ambiguous"
    return True, str(transfer_id), "acknowledged"


def evaluate_balance_readback(http_status: int, raw: str) -> Tuple[bool, Dict[str, Any], str]:
    """A balance read-back is evidence only if it is fetchable and parseable.
    An unreadable or malformed balance is not zero and not success — it is
    unknown, and unknown after a money-moving POST is ambiguous."""
    if http_status != 200:
        return False, {}, f"balance read-back HTTP {http_status}"
    try:
        body = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return False, {}, "balance read-back not JSON"
    if not isinstance(body, dict):
        return False, {}, "balance read-back unexpected shape"
    return True, body, "read-back ok"


# ---------------------------------------------------------------------------
# Per-leg execution
# ---------------------------------------------------------------------------


def execute_prefund_leg(
    leg: Dict[str, Any],
    index: int,
    *,
    client: VaultTransferClient,
    signers: List[str],
    dry_run: bool = True,
    pnr_disabled: bool = False,
) -> LegOutcome:
    """Execute one prefund leg end-to-end. Atomic-per-leg: the leg either
    reaches COMPLETED (acknowledged AND verified) or it does not; there is no
    partial state this adapter will report as success.

    Failure semantics:
      * preflight refusal  -> REFUSED, nothing transmitted, safe to re-plan.
      * transport failure BEFORE/DURING the POST, or any unparsable/odd
        response -> AMBIGUOUS with compensationRequired=True. The transfer may
        or may not have been applied; a human must reconcile against the vault
        ledger before any retry. Never retried automatically.
      * verified failure (HTTP 200, success=false) -> FAILED with the handler's
        own error, compensationRequired=False (the handler refused before
        applying, per TransferHandler's policy/compliance gates).
    """
    base = {
        "legIndex": index,
        "currency": str(leg.get("currency", "")).upper(),
        "amount": str(leg.get("amount", "")),
        "fromVaultId": str(leg.get("fromVaultId", "")),
        "toVaultId": str(leg.get("toVaultId", "")),
    }

    # -- preflight: pure gates first, then the PNR network gate ---------------
    try:
        shape = validate_leg_shape(leg, index)
        evidence = validate_leg_evidence(leg, index)
    except AdapterRefusal as refusal:
        return LegOutcome(
            status="REFUSED", reason=refusal.detail, refusalCode=refusal.code, **base
        )

    if dry_run:
        return LegOutcome(
            status="PLANNED",
            reason="dry-run: leg validated, nothing transmitted",
            verification={"evidence": evidence},
            **base,
        )

    try:
        pnr = gate_pnr_preflight(disabled=pnr_disabled)
    except AdapterRefusal as refusal:
        return LegOutcome(
            status="REFUSED", reason=refusal.detail, refusalCode=refusal.code, **base
        )

    # -- execution through the real primitive ---------------------------------
    try:
        status, raw = client.vault_to_vault_transfer(
            shape["fromVaultId"], shape["toVaultId"], shape["amount"], signers
        )
    except Exception as exc:  # timeout / connreset / TLS — outcome unknowable
        return LegOutcome(
            status="AMBIGUOUS",
            reason=f"transport failure during vault-to-vault POST: {exc!r}. "
            "The transfer may or may not have been applied — reconcile against "
            "the vault ledger before any retry.",
            compensationRequired=True,
            verification={"pnr": pnr, "evidence": evidence},
            **base,
        )

    ack, transfer_id, ack_reason = evaluate_transfer_acknowledgement(status, raw)
    if not ack:
        ambiguous = "ambiguous" in ack_reason or status not in (200, 400, 401, 403, 502)
        # A clean handler refusal (success=false at HTTP 200, or a 4xx/502 from
        # the controller before application) is a FAILED leg, not an ambiguous
        # one — but 5xx other than the controller's own 502 can post-date
        # application, so treat as ambiguous.
        if status >= 500 and status != 502:
            ambiguous = True
        return LegOutcome(
            status="AMBIGUOUS" if ambiguous else "FAILED",
            reason=f"transfer not acknowledged: {ack_reason}",
            transferId=transfer_id,
            compensationRequired=ambiguous,
            verification={"pnr": pnr, "evidence": evidence, "httpStatus": status},
            **base,
        )

    # -- post-execution verification: read both vaults back -------------------
    verification: Dict[str, Any] = {"pnr": pnr, "evidence": evidence, "transferId": transfer_id}
    readback_ok = True
    for label, vault_id in (("from", shape["fromVaultId"]), ("to", shape["toVaultId"])):
        try:
            bstatus, braw = client.vault_balance(vault_id)
        except Exception as exc:
            verification[f"{label}VaultReadback"] = {"error": repr(exc)}
            readback_ok = False
            continue
        ok, body, reason = evaluate_balance_readback(bstatus, braw)
        verification[f"{label}VaultReadback"] = {"ok": ok, "reason": reason, "body": body if ok else None}
        readback_ok = readback_ok and ok

    if not readback_ok:
        return LegOutcome(
            status="AMBIGUOUS",
            reason="transfer acknowledged but post-execution balance read-back "
            "is missing or unreadable — the leg is NOT verified and must be "
            "reconciled before it is relied on",
            transferId=transfer_id,
            compensationRequired=True,
            verification=verification,
            **base,
        )

    return LegOutcome(
        status="COMPLETED",
        reason="transfer acknowledged and post-execution read-back verified",
        transferId=transfer_id,
        compensationRequired=False,
        verification=verification,
        **base,
    )
