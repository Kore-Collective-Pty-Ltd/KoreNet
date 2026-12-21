"""Bridge Oracle proof model - internal sovereign M-of-N attestation.

The oracle does NOT lift trust to an external third party. It uses an internal
sovereign attestor quorum: each attestor holds a distinct HMAC-SHA256 key and
signs the canonical settlement *value hash*. Settlement proof is valid only
when:

* every presented attestation has a valid signature for its signer, AND
* no attestor signs a *conflicting* value hash (active disagreement), AND
* the number of distinct agreeing attestors >= quorum (M-of-N), AND
* destination finality confirmations >= the corridor minimum, AND
* source?destination value drift <= the corridor threshold.

Any failure raises :class:`BridgeError` - the bridge halts (fail-closed).
"""

from __future__ import annotations

import hashlib
import hmac
import json
from decimal import Decimal
from typing import Dict, List, Optional

from korenet_infrastructure.api.business_module_base import utc_now

from .models import BridgeError, BridgeErrorCode, OracleAttestation, OracleProof


def compute_value_hash(
    *,
    transfer_id: str,
    direction: str,
    asset_symbol: str,
    amount: Decimal,
    source_account: str,
    dest_account: str,
    source_evidence: Dict[str, object],
    dest_evidence: Dict[str, object],
) -> str:
    """Deterministic canonical hash over the settlement evidence."""
    canonical = json.dumps(
        {
            "transferId": transfer_id,
            "direction": direction,
            "asset": asset_symbol,
            "amount": f"{amount:f}",
            "sourceAccount": source_account,
            "destAccount": dest_account,
            "sourceEvidence": source_evidence,
            "destEvidence": dest_evidence,
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return "0x" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _sign(key: str, value_hash: str, timestamp: str) -> str:
    msg = f"{value_hash}\n{timestamp}".encode("utf-8")
    return hmac.new(key.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def _verify(key: str, value_hash: str, timestamp: str, signature: str) -> bool:
    expected = _sign(key, value_hash, timestamp)
    return hmac.compare_digest(expected, signature)


class BridgeOracle:
    """Internal sovereign attestor quorum over settlement proofs."""

    def __init__(self, signer_keys: Dict[str, str], *, quorum: int, quorum_size: int):
        self._keys = dict(signer_keys)
        self._quorum = int(quorum)
        self._quorum_size = int(quorum_size)

    @property
    def configured(self) -> bool:
        return len(self._keys) >= self._quorum and self._quorum > 0

    def attest_all(self, value_hash: str) -> List[OracleAttestation]:
        """Produce real HMAC attestations from every configured attestor.

        Fails closed when fewer attestors are configured than the quorum - the
        bridge can never reach quorum on an unconfigured corridor.
        """
        if not self.configured:
            raise BridgeError(
                BridgeErrorCode.ORACLE_QUORUM_SHORTFALL,
                f"Oracle attestor set ({len(self._keys)}) is smaller than the "
                f"required quorum ({self._quorum}); corridor is not provisioned.",
                http_status=503,
                context={"configured": len(self._keys), "quorum": self._quorum},
            )
        ts = utc_now()
        return [
            OracleAttestation(
                signer_id=signer_id,
                value_hash=value_hash,
                timestamp=ts,
                signature=_sign(key, value_hash, ts),
            )
            for signer_id, key in self._keys.items()
        ]

    def verify(
        self,
        *,
        expected_value_hash: str,
        attestations: List[OracleAttestation],
        finality_confirmations: int,
        min_finality_confirmations: int,
        drift_bps: int,
        drift_threshold_bps: int,
        reorg_detected: bool = False,
    ) -> OracleProof:
        """Verify attestations + finality + drift. Fail-closed on any breach."""
        if reorg_detected:
            raise BridgeError(
                BridgeErrorCode.CHAIN_REORG,
                "Chain reorganisation / ambiguous finality detected - refusing settlement.",
                http_status=409,
            )

        agreeing: Dict[str, OracleAttestation] = {}
        dissent: List[str] = []
        for att in attestations:
            key = self._keys.get(att.signer_id)
            if key is None:
                raise BridgeError(
                    BridgeErrorCode.ORACLE_BAD_SIGNATURE,
                    f"Attestation from unknown signer '{att.signer_id}'.",
                    http_status=403,
                    context={"signer": att.signer_id},
                )
            if not _verify(key, att.value_hash, att.timestamp, att.signature):
                raise BridgeError(
                    BridgeErrorCode.ORACLE_BAD_SIGNATURE,
                    f"Invalid attestation signature from signer '{att.signer_id}'.",
                    http_status=403,
                    context={"signer": att.signer_id},
                )
            if att.value_hash != expected_value_hash:
                # Active conflicting attestation - a real disagreement, not absence.
                dissent.append(att.signer_id)
            else:
                agreeing[att.signer_id] = att

        if dissent:
            raise BridgeError(
                BridgeErrorCode.ORACLE_DISAGREEMENT,
                f"Oracle disagreement: {len(dissent)} attestor(s) signed a "
                f"conflicting value hash - halting.",
                http_status=409,
                context={"dissent": dissent},
            )

        if len(agreeing) < self._quorum:
            raise BridgeError(
                BridgeErrorCode.ORACLE_QUORUM_SHORTFALL,
                f"Oracle quorum shortfall: {len(agreeing)} agreeing < "
                f"{self._quorum} required.",
                http_status=409,
                context={"agreeing": len(agreeing), "quorum": self._quorum},
            )

        if finality_confirmations < min_finality_confirmations:
            raise BridgeError(
                BridgeErrorCode.FINALITY_NOT_REACHED,
                f"Destination finality {finality_confirmations} < required "
                f"{min_finality_confirmations} confirmations.",
                http_status=409,
                context={
                    "confirmations": finality_confirmations,
                    "required": min_finality_confirmations,
                },
            )

        if drift_bps > drift_threshold_bps:
            raise BridgeError(
                BridgeErrorCode.RECONCILE_DRIFT,
                f"Reconciliation drift {drift_bps}bps exceeds threshold "
                f"{drift_threshold_bps}bps.",
                http_status=409,
                context={"driftBps": drift_bps, "thresholdBps": drift_threshold_bps},
            )

        return OracleProof(
            quorum_met=True,
            quorum_required=self._quorum,
            quorum_size=self._quorum_size,
            agreed_value_hash=expected_value_hash,
            attestations=list(agreeing.values()),
            dissent=dissent,
            finality_confirmations=finality_confirmations,
            drift_bps=drift_bps,
        )


def compute_drift_bps(source_amount: Decimal, dest_amount: Decimal) -> int:
    """Drift between locked (source) and minted/released (dest) value, in bps."""
    if source_amount <= 0:
        return 10_000  # treat zero/negative source as maximal drift (fail-closed)
    diff = abs(source_amount - dest_amount)
    return int((diff / source_amount) * Decimal(10_000))
