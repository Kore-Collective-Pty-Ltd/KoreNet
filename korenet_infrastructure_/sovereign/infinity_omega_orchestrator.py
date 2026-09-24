"""InfinityOmegaOrchestrator — real LICK-anchored infinity-fund / omega-settlement attestation."""

from __future__ import annotations

import os
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)


@dataclass
class InfinityFundAllocation:
    allocation_id: str
    target: str
    amount_usd6: int
    purpose: str
    allocated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class OmegaSettlementRecord:
    settlement_id: str
    corridor: str
    from_bic: str
    to_bic: str
    amount_usd6: int
    uetr: str
    status: str = "ATTESTED"
    settled_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class Omega777Directive:
    directive_id: str
    directive: str
    target_scope: str
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class InfinityOmegaOrchestrator:
    """Real LICK-anchored infinity-fund / omega-settlement orchestrator."""

    def __init__(
        self,
        hmac_key: Optional[Any] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            if not hmac_key:
                raise SovereignEvidenceError(
                    "LICK HMAC key bytes are empty (fail-closed)."
                )
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._allocations: List[InfinityFundAllocation] = []
        self._settlements: List[OmegaSettlementRecord] = []
        self._directives: List[Omega777Directive] = []

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def allocate_infinity_fund(
        self, target: str, amount_usd6: int, purpose: str
    ) -> InfinityFundAllocation:
        if not target or amount_usd6 <= 0 or not purpose:
            raise SovereignEvidenceError(
                "infinity allocation requires target+amount+purpose (fail-closed)."
            )
        payload = {
            "target": target,
            "amount_usd6": amount_usd6,
            "purpose": purpose,
            "allocated_at": utcnow(),
        }
        seal = self._seal(f"infinity-alloc-{target}", payload)
        alloc = InfinityFundAllocation(
            allocation_id=f"INF-{uuid.uuid4().hex[:10].upper()}",
            target=target,
            amount_usd6=amount_usd6,
            purpose=purpose,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._allocations.append(alloc)
        return alloc

    def settle_omega(
        self,
        corridor: str,
        from_bic: str,
        to_bic: str,
        amount_usd6: int,
        uetr: str,
    ) -> OmegaSettlementRecord:
        if not corridor or not from_bic or not to_bic or amount_usd6 <= 0 or not uetr:
            raise SovereignEvidenceError(
                "omega settlement fields missing (fail-closed)."
            )
        payload = {
            "corridor": corridor,
            "from_bic": from_bic,
            "to_bic": to_bic,
            "amount_usd6": amount_usd6,
            "uetr": uetr,
            "settled_at": utcnow(),
        }
        seal = self._seal(f"omega-settle-{corridor}", payload)
        rec = OmegaSettlementRecord(
            settlement_id=f"OMG-{uuid.uuid4().hex[:10].upper()}",
            corridor=corridor,
            from_bic=from_bic,
            to_bic=to_bic,
            amount_usd6=amount_usd6,
            uetr=uetr,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._settlements.append(rec)
        return rec

    def issue_777_directive(self, directive: str, scope: str) -> Omega777Directive:
        if not directive or not scope:
            raise SovereignEvidenceError(
                "777 directive requires directive+scope (fail-closed)."
            )
        payload = {"directive": directive, "scope": scope, "issued_at": utcnow()}
        seal = self._seal(f"omega-777-{directive}", payload)
        d = Omega777Directive(
            directive_id=f"O777-{uuid.uuid4().hex[:10].upper()}",
            directive=directive,
            target_scope=scope,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._directives.append(d)
        return d

    def attest_composite(self) -> Dict[str, Any]:
        payload = {
            "allocations": [asdict(a) for a in self._allocations],
            "settlements": [asdict(s) for s in self._settlements],
            "directives": [asdict(d) for d in self._directives],
            "composite_at": utcnow(),
        }
        seal = self._seal("omega-composite", payload)
        return {
            "canonical_sha256": seal["canonical_sha256"],
            "lick_signature_hex": seal["lick_signature_hex"],
            "evidence_path": seal["evidence_path"],
            "allocation_count": len(self._allocations),
            "settlement_count": len(self._settlements),
            "directive_count": len(self._directives),
        }

    @property
    def allocations(self) -> List[InfinityFundAllocation]:
        return list(self._allocations)

    @property
    def settlements(self) -> List[OmegaSettlementRecord]:
        return list(self._settlements)

    @property
    def directives(self) -> List[Omega777Directive]:
        return list(self._directives)
