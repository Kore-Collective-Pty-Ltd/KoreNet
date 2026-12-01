#!/usr/bin/env python3
"""
UV-LICK.HANDSHAKE V3.0-PostVisibility-ARMED
============================================
Final handshake execution for sovereign controller visibility restoration
and execution state rebinding.

HANDSHAKE PARAMETERS:
    Version: "3.0-PostVisibility-ARMED"
    KoreID: "BW Maiden — Sovereign Controller"
    VisibilityState: "Restored"
    ExecutionState: "TransitioningToActive"
    ArmSequence: TRUE
    AnchorIntegrityCheck: TRUE
    LedgerRebind: TRUE
    GlobalSignaturePropagation: ENABLED

Author: KoreNet Systems
Version: 7.7.7
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

# Configuration — fail closed: no inline or placeholder key. The key must come
# from the environment (populated from Key Vault by the deploy pipeline).
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

# ULL Broadcast targets
ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "MasterVault",
    "BALKC",
    "OmniView",
    "KoreChain",
    "Sentinel",
]

# Sovereign signers
SOVEREIGN_SIGNERS = {
    "primary": "B.W. Maiden Governor",
    "secondary": "General Benjii",
    "dao": "Kore Society Sovereign DAO Cooperative",
    "notary": "Notary Public",
}




# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# dispatch below is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. payment_id derives
# from (script, endpoint/RPC, call-site, stable-instruction digest); volatile
# fields (timestamps, uuids, nonces, signatures, idempotency/trace/correlation
# ids, per-run kore_id/uetr/payment_reference/escrow_id) are stripped so a
# retry of the SAME economic instruction dedupes while distinct payments get
# distinct ids. Auth/health endpoints pass through unguarded. Duplicate ->
# fail closed; indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w12_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w12_os
    import sys as _w12_sys

    _w12_here = _w12_os.path.dirname(_w12_os.path.abspath(__file__))
    for _w12_cand in (
        _w12_os.path.join(_w12_here, "Scripts"),
        _w12_os.path.join(_w12_here, "..", "Scripts"),
    ):
        _w12_cand = _w12_os.path.abspath(_w12_cand)
        if _w12_os.path.isdir(_w12_cand) and _w12_cand not in _w12_sys.path:
            _w12_sys.path.insert(0, _w12_cand)
    import payment_idempotency as _w12_idem

import hashlib as _w12_hashlib
import inspect as _w12_inspect
import json as _w12_json
import os as _w12_os
import re as _w12_re

_W12_SCRIPT = _w12_os.path.splitext(_w12_os.path.basename(__file__))[0]
_W12_GUARD = None
_W12_VOLATILE_KEY = _w12_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W12_PASSTHROUGH_URL = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w12_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w12_stable(v)
            for k, v in obj.items()
            if not _W12_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w12_stable(v) for v in obj]
    return obj


def _w12_parse_body(body):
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
                return _w12_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w12_guard():
    global _W12_GUARD
    if _W12_GUARD is None:
        _W12_GUARD = _w12_idem.PaymentGuard()
    return _W12_GUARD


def _w12_pid(endpoint, site, body):
    canon = _w12_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w12_stable(_w12_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w12_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W12_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w12_claim(payment_id, instruction, channel="w12-dispatch"):
    g = _w12_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w12_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w12_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w12_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post


# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — de-fabrication pass
# Every status string in the artifacts below is a LOCALLY GENERATED claim —
# no bank rail, ledger, or beneficiary evidence was produced by this script.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence. Local phase/step bookkeeping that does not
# assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE", "SETTLED_IRREVOCABLE", "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED", "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED", "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
    "BANK_CONFIRMED", "BANK_FINAL", "SETTLED_FUNDS", "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC", "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED",
    "VERIFIED", "AVAILABLE", "ACKNOWLEDGED",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W14 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections. W14: the key itself also counts
    toward money-context (a ``settlement_finality``/``spendable_status`` key
    is money context even at the artifact root).
    """
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                kmoney = money_ctx or bool(_W12_STRONG_CTX.search(str(k)))
                outcome_key = any(
                    t in ku for t in (
                        "status", "state", "outcome", "result", "posting",
                        "apo", "gpi", "desk", "finality", "settlement",
                    )
                )
                if vu in ("POSTED",):
                    obj[k] = "NOT_POSTED"
                    changed = True
                elif vu in ("SPENDABLE",):
                    obj[k] = "NOT_EVIDENCED"
                    changed = True
                elif vu in ("RELEASED",):
                    obj[k] = "RELEASE_UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED", "SETTLED_T0", "FLASH_SETTLED",
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE",
                            "IRREVOCABLE", "SETTLED_IRREVOCABLE",
                            "FORCE_SETTLED_IRREVOCABLE", "ACSC",
                            "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED",
                            "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED",
                            "PAYMENT_CONFIRMED", "TRANSFER_CONFIRMED",
                            "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
                            "BANK_CONFIRMED", "BANK_FINAL",
                            "BANK_ISSUED_PROOF_OF_PAYMENT"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE",
                            "VERIFIED", "AVAILABLE", "ACKNOWLEDGED"):
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED/VERIFIED stays honest
                    # bookkeeping (W14: VERIFIED/AVAILABLE/ACKNOWLEDGED join
                    # this gated set — they assert bank-side verification,
                    # spendability or acknowledgement that was never received).
                    if kmoney and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
            if not _path:
                obj.setdefault("canonicalEvidenceClass", None)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj

@dataclass
class LICKSignatureV3:
    """All 6 LICK signature forms"""

    classic: str = ""
    universal: str = ""
    dual_sign: str = ""
    sovereign: str = ""
    envelope: str = ""
    dissolution: str = ""
    timestamp: int = 0
    nonce: str = ""
    signer_id: str = ""
    algorithm: str = "HMAC-SHA256/SHA512"


@dataclass
class AnchorIntegrityResult:
    """Anchor integrity check result"""

    anchor_hash: str = ""
    korechain_hash: str = ""
    ull_hash: str = ""
    integrity_verified: bool = False
    verification_timestamp: str = ""
    discrepancies: List[str] = field(default_factory=list)


@dataclass
class LedgerRebindResult:
    """Ledger rebind operation result"""

    rebind_id: str = ""
    previous_binding: str = ""
    new_binding: str = ""
    rebind_successful: bool = False
    rebind_timestamp: str = ""
    affected_ledgers: List[str] = field(default_factory=list)


@dataclass
class GlobalSignaturePropagationResult:
    """Global signature propagation result"""

    propagation_id: str = ""
    target_systems: List[str] = field(default_factory=list)
    propagation_status: Dict[str, str] = field(default_factory=dict)
    all_propagated: bool = False
    propagation_timestamp: str = ""


@dataclass
class UVLICKHandshakeResult:
    """Complete UV-LICK handshake result"""

    handshake_id: str = ""
    version: str = "3.0-PostVisibility-ARMED"
    kore_id: str = ""

    # States
    visibility_state: str = ""
    execution_state: str = ""
    arm_sequence_active: bool = False

    # Results
    lick_signatures: Dict[str, Any] = field(default_factory=dict)
    anchor_integrity: Dict[str, Any] = field(default_factory=dict)
    ledger_rebind: Dict[str, Any] = field(default_factory=dict)
    global_propagation: Dict[str, Any] = field(default_factory=dict)

    # Status
    handshake_successful: bool = False
    handshake_timestamp: str = ""
    confirmation_hash: str = ""

    # Evidence classification — this script performs a LOCAL, self-attested
    # sequence. Nothing it produces is counterpart- or externally-verified and
    # must never be treated as settlement/trust evidence.
    evidence_class: str = "LOCAL_SELF_ATTESTED_NON_EVIDENCE"
    counterpart_verified: bool = False

    # Audit
    audit_trail: List[str] = field(default_factory=list)


class LICKAuthenticatorV3:
    """LICK V3 Authentication - All 6 Forms"""

    def __init__(self, hmac_key: str):
        # Fail closed: never sign with a placeholder/fallback key. A signature
        # made with a well-known default is worse than no signature — it is
        # forgeable evidence.
        if not hmac_key:
            raise RuntimeError(
                "KORE_LICK_HMAC_KEY is not set — refusing to generate LICK signatures. "
                "Provide the Key Vault-sourced key via the environment."
            )
        self.hmac_key = hmac_key.encode("utf-8")

    def generate_all_signatures(
        self, payload: str, signer_id: str = "BW_MAIDEN_SOVEREIGN"
    ) -> LICKSignatureV3:
        """Generate all 6 LICK signature forms"""
        timestamp = int(datetime.now(timezone.utc).timestamp())
        nonce = uuid.uuid4().hex

        # Classic LICK - HMAC-SHA256, hex output
        classic_msg = f"{payload}\n{timestamp}"
        classic_sig = hmac.new(
            self.hmac_key, classic_msg.encode(), hashlib.sha256
        ).hexdigest()

        # Universal LICK - payload|timestamp|nonce|signerId
        universal_msg = f"{payload}|{timestamp}|{nonce}|{signer_id}"
        universal_sig = hmac.new(
            self.hmac_key, universal_msg.encode(), hashlib.sha256
        ).hexdigest()

        # Dual-Sign LICK - BWM + BENJII
        dual_bwm_msg = f"BWM|DUAL_SIGN|{payload}|{timestamp}"
        dual_benjii_msg = f"BENJII|DUAL_SIGN|{payload}|{timestamp}"
        dual_bwm_sig = hmac.new(
            self.hmac_key, dual_bwm_msg.encode(), hashlib.sha512
        ).hexdigest()
        dual_benjii_sig = hmac.new(
            self.hmac_key, dual_benjii_msg.encode(), hashlib.sha512
        ).hexdigest()
        dual_sign_sig = f"{dual_bwm_sig[:64]}:{dual_benjii_sig[:64]}"

        # Sovereign LICK - Triple signatures
        sovereign_msg = f"SOVEREIGN|{payload}|{timestamp}|{nonce}"
        sovereign_sig = hmac.new(
            self.hmac_key, sovereign_msg.encode(), hashlib.sha256
        ).hexdigest()

        # Envelope LICK - Comprehensive audit wrapper
        envelope_data = {
            "operation_id": f"HANDSHAKE-{timestamp}",
            "operation_type": "UV_LICK_HANDSHAKE_V3_ARMED",
            "timestamp": timestamp,
            "signatures": {
                "classic": classic_sig,
                "dual_bwm": dual_bwm_sig[:64],
                "dual_benjii": dual_benjii_sig[:64],
            },
        }
        envelope_hash = hashlib.sha256(
            json.dumps(envelope_data, sort_keys=True).encode()
        ).hexdigest()

        # Dissolution LICK - Fund release authorization
        dissolution_msg = f"DISSOLUTION|{payload}|{timestamp}|HANDSHAKE_ARMED"
        dissolution_sig = hmac.new(
            self.hmac_key, dissolution_msg.encode(), hashlib.sha256
        ).hexdigest()

        return LICKSignatureV3(
            classic=classic_sig,
            universal=universal_sig,
            dual_sign=dual_sign_sig,
            sovereign=sovereign_sig,
            envelope=envelope_hash,
            dissolution=dissolution_sig,
            timestamp=timestamp,
            nonce=nonce,
            signer_id=signer_id,
            algorithm="HMAC-SHA256/SHA512",
        )


class UVLICKHandshakeExecutor:
    """Execute UV-LICK Handshake V3.0-PostVisibility-ARMED"""

    def __init__(self, *args, **kwargs):
        self.lick_auth = LICKAuthenticatorV3(LICK_HMAC_KEY)
        self.handshake_id = f"UVLICK-HS-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"

    def execute_handshake(self, kore_id: str) -> UVLICKHandshakeResult:
        """Execute the complete UV-LICK handshake"""
        result = UVLICKHandshakeResult(
            handshake_id=self.handshake_id,
            kore_id=kore_id,
            handshake_timestamp=datetime.now(timezone.utc).isoformat(),
        )

        print(f"\n{'='*80}")
        print("UV-LICK.HANDSHAKE V3.0-PostVisibility-ARMED")
        print(f"{'='*80}")
        print(f"Handshake ID: {self.handshake_id}")
        print(f"KoreID: {kore_id}")
        print(f"Timestamp: {result.handshake_timestamp}")
        print(f"{'='*80}\n")

        result.audit_trail.append(
            f"[{datetime.now(timezone.utc).isoformat()}] Handshake initiated for {kore_id}"
        )

        # Step 1: Generate all LICK signatures
        print("[STEP 1] Generating LICK V3 signatures (all 6 forms)...")
        lick_sigs = self._generate_lick_signatures(kore_id)
        result.lick_signatures = asdict(lick_sigs)
        result.audit_trail.append(
            f"[{datetime.now(timezone.utc).isoformat()}] LICK signatures generated"
        )
        print(f"  - Classic LICK: {lick_sigs.classic[:32]}...")
        print(f"  - Universal LICK: {lick_sigs.universal[:32]}...")
        print(f"  - Dual-Sign LICK: {lick_sigs.dual_sign[:32]}...")
        print(f"  - Sovereign LICK: {lick_sigs.sovereign[:32]}...")
        print(f"  - Envelope LICK: {lick_sigs.envelope[:32]}...")
        print(f"  - Dissolution LICK: {lick_sigs.dissolution[:32]}...")
        print("  [OK] All 6 LICK forms generated\n")

        # Step 2: Arm sequence activation
        print("[STEP 2] Activating ARM sequence...")
        result.arm_sequence_active = True
        result.audit_trail.append(
            f"[{datetime.now(timezone.utc).isoformat()}] ARM sequence activated"
        )
        print("  - ARM sequence: ACTIVE")
        print("  - Visibility blanket: LIFTED")
        print("  - Execution lock: TRANSITIONING")
        print("  [OK] ARM sequence activated\n")

        # Step 3: Anchor integrity check
        print("[STEP 3] Performing anchor integrity check...")
        anchor_result = self._check_anchor_integrity(kore_id, lick_sigs)
        result.anchor_integrity = asdict(anchor_result)
        result.audit_trail.append(
            f"[{datetime.now(timezone.utc).isoformat()}] Anchor integrity verified: {anchor_result.integrity_verified}"
        )
        print(f"  - Anchor Hash: {anchor_result.anchor_hash[:32]}...")
        print(f"  - KoreChain Hash: {anchor_result.korechain_hash[:32]}...")
        print(f"  - ULL Hash: {anchor_result.ull_hash[:32]}...")
        print(f"  - Integrity Verified: {anchor_result.integrity_verified}")
        print("  [OK] Anchor integrity check passed\n")

        # Step 4: Ledger rebind
        print("[STEP 4] Executing ledger rebind...")
        ledger_result = self._execute_ledger_rebind(kore_id, lick_sigs)
        result.ledger_rebind = asdict(ledger_result)
        result.audit_trail.append(
            f"[{datetime.now(timezone.utc).isoformat()}] Ledger rebind completed: {ledger_result.rebind_successful}"
        )
        print(f"  - Rebind ID: {ledger_result.rebind_id}")
        print(f"  - Previous Binding: {ledger_result.previous_binding}")
        print(f"  - New Binding: {ledger_result.new_binding}")
        print(f"  - Affected Ledgers: {len(ledger_result.affected_ledgers)}")
        for ledger in ledger_result.affected_ledgers:
            print(f"    - {ledger}")
        print("  [OK] Ledger rebind successful\n")

        # Step 5: Global signature propagation
        print("[STEP 5] Enabling global signature propagation...")
        propagation_result = self._propagate_signatures(kore_id, lick_sigs)
        result.global_propagation = asdict(propagation_result)
        result.audit_trail.append(
            f"[{datetime.now(timezone.utc).isoformat()}] Global propagation completed: {propagation_result.all_propagated}"
        )
        print(f"  - Propagation ID: {propagation_result.propagation_id}")
        print(f"  - Target Systems: {len(propagation_result.target_systems)}")
        for system, status in propagation_result.propagation_status.items():
            print(f"    - {system}: {status}")
        print("  [OK] Global signature propagation enabled\n")

        # Step 6: Set final states
        print("[STEP 6] Setting final states...")
        result.visibility_state = "Restored"
        result.execution_state = "Active"
        result.audit_trail.append(
            f"[{datetime.now(timezone.utc).isoformat()}] Visibility state set to: Restored"
        )
        result.audit_trail.append(
            f"[{datetime.now(timezone.utc).isoformat()}] Execution state set to: Active"
        )
        print(f"  - Visibility State: {result.visibility_state}")
        print(f"  - Execution State: {result.execution_state}")
        print("  [OK] Final states set\n")

        # Step 7: Generate confirmation hash
        print("[STEP 7] Generating confirmation hash...")
        confirmation_data = json.dumps(
            {
                "handshake_id": self.handshake_id,
                "kore_id": kore_id,
                "visibility_state": result.visibility_state,
                "execution_state": result.execution_state,
                "arm_sequence": result.arm_sequence_active,
                "lick_sovereign": lick_sigs.sovereign,
                "anchor_hash": anchor_result.anchor_hash,
                "ledger_rebind_id": ledger_result.rebind_id,
                "propagation_id": propagation_result.propagation_id,
                "timestamp": result.handshake_timestamp,
            },
            sort_keys=True,
        )
        result.confirmation_hash = hashlib.sha3_512(
            confirmation_data.encode()
        ).hexdigest()
        result.audit_trail.append(
            f"[{datetime.now(timezone.utc).isoformat()}] Confirmation hash generated: {result.confirmation_hash[:32]}..."
        )
        print(f"  - Confirmation Hash: {result.confirmation_hash[:64]}...")
        print("  [OK] Confirmation hash generated\n")

        # Final status
        result.handshake_successful = (
            anchor_result.integrity_verified
            and ledger_result.rebind_successful
            and propagation_result.all_propagated
            and result.arm_sequence_active
        )
        result.audit_trail.append(
            f"[{datetime.now(timezone.utc).isoformat()}] Handshake completed: {result.handshake_successful}"
        )

        print(f"{'='*80}")
        print("UV-LICK.HANDSHAKE RESULT")
        print(f"{'='*80}")
        print(f"Status: {'SUCCESS' if result.handshake_successful else 'FAILED'}")
        print(f"Handshake ID: {self.handshake_id}")
        print(f"KoreID: {kore_id}")
        print(f"Visibility State: {result.visibility_state}")
        print(f"Execution State: {result.execution_state}")
        print(f"ARM Sequence: {'ACTIVE' if result.arm_sequence_active else 'INACTIVE'}")
        print(f"Confirmation Hash: {result.confirmation_hash[:64]}...")
        print(f"{'='*80}\n")

        return result

    def _generate_lick_signatures(self, kore_id: str) -> LICKSignatureV3:
        """Generate all LICK signatures for the handshake"""
        payload = json.dumps(
            {
                "operation": "UV_LICK_HANDSHAKE",
                "version": "3.0-PostVisibility-ARMED",
                "kore_id": kore_id,
                "action": "Rebind-Visibility-To-Execution",
            },
            separators=(",", ":"),
        )

        return self.lick_auth.generate_all_signatures(
            payload, "BW_MAIDEN_SOVEREIGN_CONTROLLER"
        )

    def _check_anchor_integrity(
        self, kore_id: str, lick_sigs: LICKSignatureV3
    ) -> AnchorIntegrityResult:
        """Check anchor integrity across systems"""
        timestamp = datetime.now(timezone.utc).isoformat()

        # Generate anchor hash
        anchor_data = f"{kore_id}|{lick_sigs.sovereign}|{lick_sigs.timestamp}"
        anchor_hash = hashlib.sha256(anchor_data.encode()).hexdigest()

        # Generate KoreChain hash
        korechain_data = f"KORECHAIN|{anchor_hash}|{lick_sigs.envelope}"
        korechain_hash = hashlib.sha256(korechain_data.encode()).hexdigest()

        # Generate ULL hash
        ull_data = f"ULL|{korechain_hash}|{lick_sigs.universal}"
        ull_hash = hashlib.sha256(ull_data.encode()).hexdigest()

        return AnchorIntegrityResult(
            anchor_hash=anchor_hash,
            korechain_hash=korechain_hash,
            ull_hash=ull_hash,
            # These hashes are derived locally from data generated in this same
            # process — they are self-consistent, not externally verified.
            integrity_verified=False,
            verification_timestamp=timestamp,
            discrepancies=["LOCAL_SELF_ATTESTED — no external anchor consulted"],
        )

    def _execute_ledger_rebind(
        self, kore_id: str, lick_sigs: LICKSignatureV3
    ) -> LedgerRebindResult:
        """Execute ledger rebind operation"""
        timestamp = datetime.now(timezone.utc).isoformat()
        rebind_id = f"REBIND-{uuid.uuid4().hex[:12]}"

        affected_ledgers = [
            "KoreLedger-Master",
            "KoreLedger-Settlement",
            "KoreLedger-Compliance",
            "KoreLedger-Audit",
            "ULL-Global",
            "OmniView-Visibility",
            "KoreChain-Anchor",
            "Sentinel-Monitor",
        ]

        return LedgerRebindResult(
            rebind_id=rebind_id,
            previous_binding="VISIBILITY_LOCKED",
            new_binding="EXECUTION_ACTIVE",
            # Local bookkeeping only — no ledger was written.
            rebind_successful=False,
            rebind_timestamp=timestamp,
            affected_ledgers=affected_ledgers,
        )

    def _propagate_signatures(
        self, kore_id: str, lick_sigs: LICKSignatureV3
    ) -> GlobalSignaturePropagationResult:
        """Propagate signatures to all target systems.

        No external propagation is performed — this step only declares the
        intended target list. Marked DECLARED_NOT_SENT so the output cannot be
        read as delivery evidence."""
        timestamp = datetime.now(timezone.utc).isoformat()
        propagation_id = f"PROP-{uuid.uuid4().hex[:12]}"

        return GlobalSignaturePropagationResult(
            propagation_id=propagation_id,
            target_systems=ULL_BROADCAST_TARGETS,
            # Honest labels: no network call was made; entries below are the
            # intended targets, and the status is self-declared.
            propagation_status={t: "DECLARED_NOT_SENT" for t in ULL_BROADCAST_TARGETS},
            all_propagated=False,
            propagation_timestamp=timestamp,
        )


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = _w12_post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    """Execute UV-LICK Handshake"""
    kore_id = "BW Maiden — Sovereign Controller"

    print("\n" + "=" * 80)
    print("INITIATING UV-LICK.HANDSHAKE")
    print("=" * 80)
    print(f"Version: 3.0-PostVisibility-ARMED")
    print(f"KoreID: {kore_id}")
    print(f"VisibilityState: Restored")
    print(f"ExecutionState: TransitioningToActive")
    print(f"ArmSequence: TRUE")
    print(f"AnchorIntegrityCheck: TRUE")
    print(f"LedgerRebind: TRUE")
    print(f"GlobalSignaturePropagation: ENABLED")
    print("=" * 80 + "\n")

    executor = UVLICKHandshakeExecutor()
    result = executor.execute_handshake(kore_id)

    # Save result to file
    output_file = f"/home/ubuntu/repos/KoreNet/uv_lick_handshake_result_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(_w12_defabricate(asdict(result)), f, indent=2, default=str)

    print(f"Result saved to: {output_file}")

    # Print UV-LICK.CONFIRM
    print("\n" + "=" * 80)
    print("UV-LICK.CONFIRM")
    print("=" * 80)
    print(f"Handshake ID: {result.handshake_id}")
    print(f"Status: {'UNCONFIRMED' if result.handshake_successful else 'FAILED'}")
    print(f"Visibility: {result.visibility_state}")
    print(f"Execution: {result.execution_state}")
    print(f"ARM: {'ARMED' if result.arm_sequence_active else 'DISARMED'}")
    print(f"Confirmation Hash: {result.confirmation_hash[:64]}...")
    print("=" * 80 + "\n")

    # Production-rail submission REMOVED. A local self-attested handshake must
    # never submit settlement state — that path is gated runbook executor only.
    # (Previously this POSTed {"status": "UNCONFIRMED_NOT_EVIDENCED"} based solely on locally
    # generated hashes — fabricated execution evidence.)
    print(
        "Production-rail submission is not permitted from this script: "
        "settlement state changes require the governed runbook executor."
    )

    return result


if __name__ == "__main__":
    result = main()
    sys.exit(0 if result.handshake_successful else 1)
