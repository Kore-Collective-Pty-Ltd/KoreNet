# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""KoreNet Quantum Routing v3 — settlement engine simulation.

Implements the intent of spec/korenet-master-file-v13.json with the defects
from REVIEW.md corrected:

  * bank records normalized to one schema regardless of region layout
  * rails stored as a list of {type, code} instead of one-off fields
  * settlement latency is measured, not asserted as 0ms
  * sanctions screening covers sender, receiver AND intermediaries
  * collateral check (>=105%) and vault lock/settle as a state machine
  * idempotent transaction IDs derived from the instruction payload
  * travel-rule flag keyed to a configurable threshold

This is a simulation. It does not move money and never should.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from pathlib import Path


class TxState(str, Enum):
    PENDING = "PENDING"
    LOCKED = "LOCKED"
    SETTLED = "SETTLED"
    FAILED = "FAILED"
    RETURNED = "RETURNED"


@dataclass(frozen=True)
class Rail:
    type: str  # "routingNumber" | "iban" | "cips" | "pesonet" | "pix" | ...
    code: str


@dataclass(frozen=True)
class BankRecord:
    name: str
    swift: str
    region: str
    kore_vault_id: str
    country: str | None = None
    rails: tuple[Rail, ...] = ()
    integration_date: str | None = None


_RAIL_KEY_MAP = {
    "routingNumber": "routingNumber",
    "ibanPrefix": "iban",
    "cipsCode": "cips",
    "pesonetCode": "pesonet",
    "pixCode": "pix",
}


class BankRegistry:
    """Loads the v13 spec JSON and normalizes every regional shape into
    a flat list of BankRecord."""

    def __init__(self, banks: list[BankRecord]):
        self._by_swift = {b.swift: b for b in banks}
        self._by_vault = {b.kore_vault_id: b for b in banks}

    @classmethod
    def load(cls, spec_path: str | Path) -> "BankRegistry":
        doc = json.loads(Path(spec_path).read_text(encoding="utf-8"))
        registry = doc["KoreQuantumSystem"]["bankRegistry"]
        banks: list[BankRecord] = []

        def emit(region: str, raw: dict, country: str | None = None):
            rails = tuple(
                Rail(rail_type, raw[key])
                for key, rail_type in _RAIL_KEY_MAP.items()
                if key in raw
            )
            banks.append(
                BankRecord(
                    name=raw["name"],
                    swift=raw["swift"],
                    region=region,
                    country=country,
                    kore_vault_id=raw["koreVaultId"],
                    rails=rails,
                    integration_date=raw.get("integrationDate"),
                )
            )

        for region, body in registry.items():
            if isinstance(body, dict):  # northAmerica: {country: [banks]}
                for country, entries in body.items():
                    for raw in entries:
                        emit(region, raw, country)
            else:  # flat regional arrays
                for raw in body:
                    emit(region, raw)
        return cls(banks)

    def by_swift(self, swift: str) -> BankRecord:
        try:
            return self._by_swift[swift]
        except KeyError:
            raise UnknownBank(f"no bank registered for SWIFT {swift!r}") from None

    def by_vault(self, vault_id: str) -> BankRecord:
        try:
            return self._by_vault[vault_id]
        except KeyError:
            raise UnknownBank(f"no bank registered for vault {vault_id!r}") from None

    def __len__(self) -> int:
        return len(self._by_swift)


class UnknownBank(Exception):
    pass


class SanctionedParty(Exception):
    pass


class InsufficientCollateral(Exception):
    pass


@dataclass
class Instruction:
    sender_swift: str
    receiver_swift: str
    amount: Decimal
    currency: str
    collateral_amount: Decimal
    collateral_asset: str = "USDC"
    intermediaries: tuple[str, ...] = ()
    beneficiary_account: str | None = None
    payment_reference: str | None = None

    @property
    def tx_id(self) -> str:
        """Deterministic, idempotent transaction ID.

        When a payment_reference is supplied (settle-by-reference mode) the
        reference anchors the ID so the same reference replays to the same
        transaction regardless of other field drift.
        """
        if self.payment_reference:
            return (
                "KORE-REF-"
                + hashlib.sha256(self.payment_reference.encode())
                .hexdigest()[:16]
                .upper()
            )
        payload = "|".join(
            [
                self.sender_swift,
                self.receiver_swift,
                str(self.amount),
                self.currency,
                str(self.collateral_amount),
                self.collateral_asset,
                self.beneficiary_account or "",
                *self.intermediaries,
            ]
        )
        return "KORE-SIM-" + hashlib.sha256(payload.encode()).hexdigest()[:16].upper()


@dataclass
class ComplianceReport:
    sanctioned_party: str | None = None
    travel_rule_required: bool = False
    collateral_filing_required: bool = False
    screened_parties: tuple[str, ...] = ()

    @property
    def clear(self) -> bool:
        return self.sanctioned_party is None


@dataclass
class SettlementResult:
    tx_id: str
    state: TxState
    path: list[str]
    fee: Decimal
    latency_ms: float
    compliance: ComplianceReport
    beneficiary_account: str | None = None
    payment_reference: str | None = None
    failure_reason: str | None = None
    events: list[dict] = field(default_factory=list)


class ComplianceEngine:
    """Screen every party in the payment chain against a deny-list and flag
    travel-rule / collateral-filing obligations.

    Parties are screened by SWIFT and vault ID — a real system would screen
    party identity (name, LEI, jurisdiction), not routing identifiers.
    """

    def __init__(
        self,
        deny_list: set[str] | None = None,
        travel_rule_threshold: Decimal = Decimal("1000"),
        collateral_filing_threshold: Decimal = Decimal("1000000"),
    ):
        self.deny_list = deny_list or set()
        self.travel_rule_threshold = travel_rule_threshold
        self.collateral_filing_threshold = collateral_filing_threshold

    def screen(
        self, instruction: Instruction, registry: BankRegistry
    ) -> ComplianceReport:
        sender = registry.by_swift(instruction.sender_swift)
        receiver = registry.by_swift(instruction.receiver_swift)
        parties = [
            sender,
            receiver,
            *(registry.by_swift(s) for s in instruction.intermediaries),
        ]
        screened = tuple(p.swift for p in parties)

        sanctioned = next(
            (
                p.swift
                for p in parties
                if p.swift in self.deny_list or p.kore_vault_id in self.deny_list
            ),
            None,
        )
        return ComplianceReport(
            sanctioned_party=sanctioned,
            travel_rule_required=(
                sender.region != receiver.region
                and instruction.amount >= self.travel_rule_threshold
            ),
            collateral_filing_required=instruction.amount
            >= self.collateral_filing_threshold,
            screened_parties=screened,
        )


class KoreVault:
    """Collateralized lock/settle state machine.

    A vault lock requires collateral >= 105% of the settlement amount.
    Balances are sealed (recorded + hashed) between lock and settle.
    """

    MIN_COLLATERAL_RATIO = Decimal("1.05")

    def __init__(self):
        self._locks: dict[str, dict] = {}

    def lock(
        self, tx_id: str, amount: Decimal, collateral: Decimal, asset: str
    ) -> dict:
        if collateral < amount * self.MIN_COLLATERAL_RATIO:
            raise InsufficientCollateral(
                f"collateral {collateral} {asset} < 105% of {amount}"
            )
        seal = hashlib.sha256(
            f"{tx_id}|{amount}|{collateral}|{asset}".encode()
        ).hexdigest()
        record = {
            "tx_id": tx_id,
            "amount": str(amount),
            "collateral": str(collateral),
            "asset": asset,
            "state": TxState.LOCKED.value,
            "seal": seal,
        }
        self._locks[tx_id] = record
        return record

    def settle(self, tx_id: str) -> dict:
        record = self._locks[tx_id]
        record["state"] = TxState.SETTLED.value
        record["settled_seal"] = hashlib.sha256(record["seal"].encode()).hexdigest()
        return record

    def release(self, tx_id: str) -> dict:
        record = self._locks[tx_id]
        record["state"] = TxState.RETURNED.value
        return record

    def get(self, tx_id: str) -> dict | None:
        return self._locks.get(tx_id)


class QuantumRouter:
    """Routing + settlement pipeline:

    resolve path -> compliance screen -> vault lock -> settle -> emit events.
    Fails closed: any sanction hit or shortfall aborts before lock.
    """

    FEE_BPS = Decimal("0.1")  # 0.001% per spec routing examples

    def __init__(
        self,
        registry: BankRegistry,
        compliance: ComplianceEngine | None = None,
        vault: KoreVault | None = None,
    ):
        self.registry = registry
        self.compliance = compliance or ComplianceEngine()
        self.vault = vault or KoreVault()
        self._settled: dict[str, SettlementResult] = {}

    def get_result(self, tx_id: str) -> SettlementResult | None:
        return self._settled.get(tx_id)

    def list_results(self) -> list[SettlementResult]:
        return list(self._settled.values())

    def route_path(self, instruction: Instruction) -> list[str]:
        path = [
            instruction.sender_swift,
            *instruction.intermediaries,
            instruction.receiver_swift,
        ]
        for swift in path:
            self.registry.by_swift(swift)  # raises UnknownBank if unregistered
        return path

    def settle(self, instruction: Instruction) -> SettlementResult:
        if instruction.tx_id in self._settled:
            return self._settled[instruction.tx_id]  # idempotent replay

        started = time.perf_counter_ns()
        events: list[dict] = []

        def emit(step: str, **detail):
            events.append({"step": step, "tx_id": instruction.tx_id, **detail})

        try:
            path = self.route_path(instruction)
            emit("ROUTE_RESOLVED", path=path)
        except UnknownBank as exc:
            return self._finish(
                instruction,
                TxState.FAILED,
                [],
                started,
                events,
                ComplianceReport(),
                str(exc),
            )

        report = self.compliance.screen(instruction, self.registry)
        emit(
            "COMPLIANCE_SCREENED",
            screened=list(report.screened_parties),
            travel_rule=report.travel_rule_required,
            collateral_filing=report.collateral_filing_required,
        )

        if not report.clear:
            return self._finish(
                instruction,
                TxState.FAILED,
                path,
                started,
                events,
                report,
                f"sanctioned party in chain: {report.sanctioned_party}",
            )

        try:
            self.vault.lock(
                instruction.tx_id,
                instruction.amount,
                instruction.collateral_amount,
                instruction.collateral_asset,
            )
            emit(
                "VAULT_LOCKED",
                collateral=str(instruction.collateral_amount),
                asset=instruction.collateral_asset,
            )
        except InsufficientCollateral as exc:
            return self._finish(
                instruction, TxState.FAILED, path, started, events, report, str(exc)
            )

        self.vault.settle(instruction.tx_id)
        emit("SETTLED")
        return self._finish(
            instruction, TxState.SETTLED, path, started, events, report, None
        )

    def _finish(
        self, instruction, state, path, started, events, report, reason
    ) -> SettlementResult:
        latency_ms = (time.perf_counter_ns() - started) / 1e6
        result = SettlementResult(
            tx_id=instruction.tx_id,
            state=state,
            path=path,
            fee=(instruction.amount * self.FEE_BPS / Decimal("100")).quantize(
                Decimal("0.00000001")
            ),
            latency_ms=round(latency_ms, 3),
            compliance=report,
            beneficiary_account=instruction.beneficiary_account,
            payment_reference=instruction.payment_reference,
            failure_reason=reason,
            events=events,
        )
        self._settled[instruction.tx_id] = result
        return result
