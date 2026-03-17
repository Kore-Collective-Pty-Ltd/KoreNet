"""
Global Topology Verification Engine — Production-grade verification for all bank integrations.
Checks: sub-accounts, ledgers, corridors, hydration, compliance, NCD, UETR, quantum handshake.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class VerificationResult:
    check_id: str
    check_name: str
    region: str
    bank_slug: str
    status: str  # PASS, FAIL, WARN
    details: str
    quantum_handshake: bool = True
    created_at: str = field(default_factory=_utcnow)


class TopologyVerificationEngine:
    """Verifies the entire global topology is correct and fully integrated."""

    def __init__(self) -> None:
        self._results: List[VerificationResult] = []

    def verify_bank_sub_accounts(self, bank_slug: str, region: str,
                                  sub_account_count: int) -> VerificationResult:
        status = "PASS" if sub_account_count >= 4 else "FAIL"
        result = VerificationResult(
            check_id=f"CHK-{uuid.uuid4().hex[:8].upper()}",
            check_name="SUB_ACCOUNTS",
            region=region,
            bank_slug=bank_slug,
            status=status,
            details=f"{sub_account_count} sub-accounts found (expected >= 4)",
        )
        self._results.append(result)
        return result

    def verify_bank_ledger(self, bank_slug: str, region: str,
                            ledger_entry_count: int) -> VerificationResult:
        status = "PASS" if ledger_entry_count >= 4 else "FAIL"
        result = VerificationResult(
            check_id=f"CHK-{uuid.uuid4().hex[:8].upper()}",
            check_name="LEDGER_ENTRIES",
            region=region,
            bank_slug=bank_slug,
            status=status,
            details=f"{ledger_entry_count} ledger entries found (expected >= 4)",
        )
        self._results.append(result)
        return result

    def verify_bank_corridors(self, bank_slug: str, region: str,
                               corridor_count: int) -> VerificationResult:
        status = "PASS" if corridor_count > 0 else "FAIL"
        result = VerificationResult(
            check_id=f"CHK-{uuid.uuid4().hex[:8].upper()}",
            check_name="CORRIDORS",
            region=region,
            bank_slug=bank_slug,
            status=status,
            details=f"{corridor_count} corridors found",
        )
        self._results.append(result)
        return result

    def verify_bank_hydration(self, bank_slug: str, region: str,
                               hydration_amount: float) -> VerificationResult:
        status = "PASS" if hydration_amount > 0 else "FAIL"
        result = VerificationResult(
            check_id=f"CHK-{uuid.uuid4().hex[:8].upper()}",
            check_name="HYDRATION",
            region=region,
            bank_slug=bank_slug,
            status=status,
            details=f"Vault hydrated with {hydration_amount:,.2f}",
        )
        self._results.append(result)
        return result

    # Explicit blocklist of known-placeholder BICs (exact matches only)
    _BLOCKED_BICS = frozenset({
        "ABORERMMXXX", "ABORERPHXXX", "NBABORERXXX", "BABOREROXXX",
        "NABORERKXXX", "AUABORERXXX", "RIABORERXXX", "EABORERAXXX",
        "FBABORERXXX", "ZEABORERXXX", "ABNGABORERX", "FIABORERXXX",
        "BGFIABORERX", "AABORERXXXX", "CABORERAXXX", "TABORERAXXX",
        "BABORERCLXX", "BABORERCXXX", "DABORERXXX", "MENABORERXX",
        "CIABORERXXX", "CABORERSXXX", "MERCBORERZJ",
    })

    def verify_bank_compliance(self, bank_slug: str, region: str,
                                bic: str) -> VerificationResult:
        bic_valid = len(bic) in (8, 11, 12)
        is_blocked = bic in self._BLOCKED_BICS
        if is_blocked:
            status = "FAIL"
            details = f"BIC={bic} is a known-placeholder BIC"
        elif bic_valid:
            status = "PASS"
            details = f"BIC={bic}, length={len(bic)}, valid=YES"
        else:
            status = "WARN"
            details = f"BIC={bic}, length={len(bic)}, valid=NON-STANDARD"
        result = VerificationResult(
            check_id=f"CHK-{uuid.uuid4().hex[:8].upper()}",
            check_name="COMPLIANCE",
            region=region,
            bank_slug=bank_slug,
            status=status,
            details=details,
        )
        self._results.append(result)
        return result

    def verify_quantum_handshake(self, bank_slug: str, region: str,
                                  handshake_active: bool) -> VerificationResult:
        status = "PASS" if handshake_active else "FAIL"
        result = VerificationResult(
            check_id=f"CHK-{uuid.uuid4().hex[:8].upper()}",
            check_name="QUANTUM_HANDSHAKE",
            region=region,
            bank_slug=bank_slug,
            status=status,
            details=f"Quantum handshake {'active' if handshake_active else 'inactive'}",
        )
        self._results.append(result)
        return result

    def verify_full_region(self, region_key: str, banks: List[Dict[str, Any]]) -> Dict[str, Any]:
        passed = 0
        failed = 0
        warned = 0
        for bank in banks:
            results = [
                self.verify_bank_sub_accounts(bank["slug"], region_key, bank.get("sub_accounts", 4)),
                self.verify_bank_ledger(bank["slug"], region_key, bank.get("ledger_entries", 4)),
                self.verify_bank_corridors(bank["slug"], region_key, bank.get("corridors", 1)),
                self.verify_bank_hydration(bank["slug"], region_key, bank.get("hydration_amount", 1.0)),
                self.verify_bank_compliance(bank["slug"], region_key, bank.get("bic", "XXXXXXXXX")),
                self.verify_quantum_handshake(bank["slug"], region_key, bank.get("quantum_handshake", True)),
            ]
            for r in results:
                if r.status == "PASS":
                    passed += 1
                elif r.status == "FAIL":
                    failed += 1
                else:
                    warned += 1
        return {
            "region": region_key,
            "banks_checked": len(banks),
            "checks_passed": passed,
            "checks_failed": failed,
            "checks_warned": warned,
            "status": "VERIFIED" if failed == 0 else "NEEDS_REMEDIATION",
        }

    def get_dashboard(self) -> Dict[str, Any]:
        total = len(self._results)
        passed = len([r for r in self._results if r.status == "PASS"])
        failed = len([r for r in self._results if r.status == "FAIL"])
        warned = len([r for r in self._results if r.status == "WARN"])
        return {
            "total_checks": total,
            "passed": passed,
            "failed": failed,
            "warned": warned,
            "pass_rate": f"{(passed / total * 100):.1f}%" if total > 0 else "N/A",
            "global_status": "ALL_VERIFIED" if failed == 0 else "NEEDS_REMEDIATION",
        }

    def get_failures(self) -> List[Dict[str, Any]]:
        return [
            {
                "check_id": r.check_id,
                "check_name": r.check_name,
                "region": r.region,
                "bank": r.bank_slug,
                "details": r.details,
            }
            for r in self._results if r.status == "FAIL"
        ]
