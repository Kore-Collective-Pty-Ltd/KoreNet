"""Idempotency — duplicate payment detection across retries.

Uses only identifiers actually present in the applicable message
(spec.idempotency.rules.doNotInventMissingIdentifiers). The same DLT
transaction hash can never settle multiple payments.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set


@dataclass
class PaymentIdentity:
    payment_id: str = ""
    msg_id: str = ""
    instr_id: str = ""
    end_to_end_id: str = ""
    tx_id: str = ""
    uetr: str = ""
    dlt_network_id: str = ""
    dlt_transaction_hash: str = ""

    def candidate_keys(self) -> List[str]:
        """Only non-empty identifiers — never invented."""
        pairs = [
            ("MsgId", self.msg_id),
            ("InstrId", self.instr_id),
            ("EndToEndId", self.end_to_end_id),
            ("TxId", self.tx_id),
            ("UETR", self.uetr),
            ("DLTNetworkId", self.dlt_network_id),
            ("DLTTransactionHash", self.dlt_transaction_hash),
        ]
        return [f"{k}={v.strip()}" for k, v in pairs if v and str(v).strip()]


class IdempotencyStore:
    def __init__(self):
        self._seen: Dict[str, str] = {}          # key -> payment_id
        self._payment_keys: Dict[str, Set[str]] = {}
        self._dlt_tx_owner: Dict[str, str] = {}  # "network:hash" -> payment_id

    @staticmethod
    def _key(payment_id: str, ident_key: str) -> str:
        return hashlib.sha256(f"{payment_id}|{ident_key}".encode()).hexdigest()

    def check_and_register(self, identity: PaymentIdentity) -> Optional[str]:
        """Returns the conflicting payment_id if a duplicate is detected,
        else registers the identity and returns None."""
        # same DLT transaction cannot settle multiple payments
        if identity.dlt_network_id and identity.dlt_transaction_hash:
            dlt_key = f"{identity.dlt_network_id}:{identity.dlt_transaction_hash.lower()}"
            owner = self._dlt_tx_owner.get(dlt_key)
            if owner and owner != identity.payment_id:
                return owner

        conflicts: List[str] = []
        for ident in identity.candidate_keys():
            # identifiers are matched globally, not per-payment, so retries of
            # the same logical payment under a new internal id are caught
            global_key = hashlib.sha256(ident.encode()).hexdigest()
            owner = self._seen.get(global_key)
            if owner and owner != identity.payment_id:
                conflicts.append(owner)
        if conflicts:
            return conflicts[0]

        for ident in identity.candidate_keys():
            global_key = hashlib.sha256(ident.encode()).hexdigest()
            self._seen[global_key] = identity.payment_id
        if identity.dlt_network_id and identity.dlt_transaction_hash:
            self._dlt_tx_owner[f"{identity.dlt_network_id}:{identity.dlt_transaction_hash.lower()}"] = identity.payment_id
        self._payment_keys[identity.payment_id] = set(identity.candidate_keys())
        return None

    def is_registered(self, identity: PaymentIdentity) -> bool:
        return identity.payment_id in self._payment_keys
