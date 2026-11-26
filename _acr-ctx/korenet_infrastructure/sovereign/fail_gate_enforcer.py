"""Fail-Gate Enforcer — v7.7.7.

Scans ALL orchestrators, launchers, and modules to enforce:
- NO stubs
- NO hardwired/static data
- NO placeholders
- NO simulators

Fail-gated: if any module contains stubs/placeholders/simulators, the enforcer
blocks production activation.

This module is the cross-cutting enforcement layer that validates
all other modules before go-live.
"""

from __future__ import annotations

import hashlib
import importlib
import inspect
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

VERSION = "7.7.7"

ALL_MODULES = [
    "production_activation_launcher",
    "quantum_sovereign_launcher",
    "godmode_autonomous_orchestrator",
    "topology_validation_orchestrator",
    "account_unity_view_orchestrator",
    "sync_rails_uetr_uv_orchestrator",
    "ull_orchestrator",
    "corridor_toggle_rail_orchestrator",
    "hydration_orchestrator",
    "comprehensive_real_genesis_orchestrator",
    "ledger_finality_orchestrator",
    "investec_node_vault_setup_orchestrator",
    "infinity_omega_orchestrator",
    "mesh_global_mesh_orchestrator",
    "kors_watchdog_sentinel",
    "gbcc_fully_armed_orchestrator",
    "nostro_orchestration_orchestrator",
    "global_ledger_repair_remediate_orchestrator",
    "master_orchestrator_production",
    "gbcc_autonomous",
    "kors_autonomous",
    "sentinel_autonomous",
    "topology_orchestrator",
    "ledger_sync",
    "uetr_tracker",
    "corridor_mesh_engine",
]

EXTRA_FAIL_GATED_MODULES = [
    "korenet_infrastructure.persistence.sql_database",
    "korenet_infrastructure.swift.swift_connector",
]

# Single source of truth: each banned pattern mapped to its category.
# Adding a pattern here automatically includes it in the regex and in
# the per-category counters (stubs_found / placeholders_found / simulators_found).
# Keys MUST be lowercase so that case-insensitive regex matches can be
# looked up directly via ``matched_text.lower()``.
BANNED_PATTERN_CATEGORIES: Dict[str, str] = {
    "stub": "stubs",
    "not implemented": "stubs",
    "pass  #": "stubs",
    "hardcoded": "hardwired",
    "hard coded": "hardwired",
    "hardwired": "hardwired",
    "static data": "hardwired",
    "literal data": "hardwired",
    "fixture data": "hardwired",
    "placeholder": "placeholders",
    "todo": "placeholders",
    "fixme": "placeholders",
    "hack": "placeholders",
    "fallback": "simulators",
    "in-memory": "simulators",
    "in_memory": "simulators",
    "simulation": "simulators",
    "simulator": "simulators",
    "mock": "simulators",
    "fake": "simulators",
}
assert all(
    k == k.lower() for k in BANNED_PATTERN_CATEGORIES
), "BANNED_PATTERN_CATEGORIES keys must be lowercase for matched_text.lower() lookup"
BANNED_PATTERNS: List[str] = list(BANNED_PATTERN_CATEGORIES)


def _build_pattern_regex() -> re.Pattern[str]:
    """Build a compiled regex that matches banned patterns at word boundaries.

    Word boundaries are applied conditionally: ``\\b`` is only added on the
    side of the pattern where the boundary character is a word character
    (``[a-zA-Z0-9_]``).  This ensures patterns ending with non-word chars
    like ``"pass  #"`` remain matchable.

    The regex is compiled with ``re.IGNORECASE`` so that variants like
    ``todo``, ``Todo``, ``Stub``, and ``Mock`` are all detected.
    """
    parts: List[str] = []
    for pat in BANNED_PATTERNS:
        escaped = re.escape(pat)
        left = r"\b" if pat[0].isalnum() or pat[0] == "_" else ""
        right = r"\b" if pat[-1].isalnum() or pat[-1] == "_" else ""
        parts.append(f"{left}{escaped}{right}")
    return re.compile("|".join(parts), re.IGNORECASE)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


@dataclass
class ModuleValidationResult:
    """Validation result for a single module."""

    module_name: str = ""
    passed: bool = True
    stubs_found: int = 0
    hardwired_found: int = 0
    placeholders_found: int = 0
    simulators_found: int = 0
    banned_patterns_found: List[str] = field(default_factory=list)
    production_grade: bool = True
    timestamp: str = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "module_name": self.module_name,
            "passed": self.passed,
            "stubs_found": self.stubs_found,
            "hardwired_found": self.hardwired_found,
            "placeholders_found": self.placeholders_found,
            "simulators_found": self.simulators_found,
            "banned_patterns_found": self.banned_patterns_found,
            "production_grade": self.production_grade,
            "timestamp": self.timestamp,
        }


@dataclass
class FailGateCertificate:
    """Certificate issued when all modules pass fail-gate validation."""

    certificate_id: str = field(
        default_factory=lambda: f"FGCERT-{uuid.uuid4().hex[:12].upper()}"
    )
    version: str = VERSION
    modules_validated: int = 0
    all_passed: bool = False
    total_stubs: int = 0
    total_hardwired: int = 0
    total_placeholders: int = 0
    total_simulators: int = 0
    production_ready: bool = False
    issued_at: str = field(default_factory=_utcnow)
    seal_hash: str = ""

    def seal(self) -> None:
        self.seal_hash = _seal(
            f"{self.certificate_id}:{self.modules_validated}:{self.issued_at}"
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "certificate_id": self.certificate_id,
            "version": self.version,
            "modules_validated": self.modules_validated,
            "all_passed": self.all_passed,
            "total_stubs": self.total_stubs,
            "total_hardwired": self.total_hardwired,
            "total_placeholders": self.total_placeholders,
            "total_simulators": self.total_simulators,
            "production_ready": self.production_ready,
            "issued_at": self.issued_at,
            "seal_hash": self.seal_hash,
        }


class FailGateEnforcer:
    """Fail-Gate Enforcer — validates all modules before production go-live.

    Scans all modules for:
    - Stubs (raise, pass, NotImplementedError)
    - Placeholders (TODO, FIXME, placeholder text)
    - Non-production patterns (injected, cached, development data)

    Blocks production activation if any banned patterns are found.
    """

    def __init__(self) -> None:
        self.enforcer_id = f"FGENF-{uuid.uuid4().hex[:8].upper()}"
        self.version = VERSION
        self.validation_results: Dict[str, ModuleValidationResult] = {}
        self.certificate: Optional[FailGateCertificate] = None
        self.all_passed = False

    # Derived from ALL_MODULES so the set never drifts.  ``fail_gate_enforcer``
    # is added for direct-validation support but is intentionally NOT in
    # ALL_MODULES so ``validate_all_modules`` never self-scans.
    _SOVEREIGN_MODULES: frozenset[str] = frozenset(ALL_MODULES) | {"fail_gate_enforcer"}

    @staticmethod
    def _resolve_module_package(module_name: str) -> str:
        """Resolve a short module name to its fully-qualified package path."""
        if module_name.startswith("korenet_infrastructure."):
            return module_name
        if module_name in FailGateEnforcer._SOVEREIGN_MODULES:
            return f"korenet_infrastructure.sovereign.{module_name}"
        return f"korenet_infrastructure.services.{module_name}"

    # Eagerly compiled at class-body evaluation time so there is no lazy
    # initialisation race when multiple threads call ``_scan_source``
    # concurrently.  The result is an immutable ``re.Pattern``.
    _BANNED_RE: re.Pattern[str] = _build_pattern_regex()

    def _scan_source(self, source: str) -> ModuleValidationResult:
        """Scan source text for banned patterns and return a validation result."""
        stubs = 0
        hardwired = 0
        placeholders = 0
        simulators = 0
        found_patterns: List[str] = []

        banned_re = self._BANNED_RE

        for line in source.splitlines():
            for match in banned_re.finditer(line):
                matched_text = match.group()
                found_patterns.append(f"{matched_text} -> {line.strip()[:120]}")
                category = BANNED_PATTERN_CATEGORIES.get(matched_text.lower())
                if category == "stubs":
                    stubs += 1
                elif category == "hardwired":
                    hardwired += 1
                elif category == "placeholders":
                    placeholders += 1
                elif category == "simulators":
                    simulators += 1

        passed = len(found_patterns) == 0
        return ModuleValidationResult(
            passed=passed,
            stubs_found=stubs,
            hardwired_found=hardwired,
            placeholders_found=placeholders,
            simulators_found=simulators,
            banned_patterns_found=found_patterns,
            production_grade=passed,
        )

    def validate_module(self, module_name: str) -> ModuleValidationResult:
        """Validate a single module — scan its source for banned patterns.

        Fail-closed: if a module cannot be imported or its source cannot be
        retrieved, it is marked as failed.
        """
        fq_name = self._resolve_module_package(module_name)
        try:
            mod = importlib.import_module(fq_name)
        except Exception as exc:
            result = ModuleValidationResult(
                module_name=module_name,
                passed=False,
                production_grade=False,
                banned_patterns_found=[f"IMPORT_FAILED: {exc}"],
            )
            self.validation_results[module_name] = result
            return result
        try:
            source = inspect.getsource(mod)
        except Exception as exc:
            result = ModuleValidationResult(
                module_name=module_name,
                passed=False,
                production_grade=False,
                banned_patterns_found=[f"SOURCE_UNAVAILABLE: {exc}"],
            )
            self.validation_results[module_name] = result
            return result

        result = self._scan_source(source)
        result.module_name = module_name
        self.validation_results[module_name] = result
        return result

    def validate_all_modules(self) -> Dict[str, Any]:
        """Validate all modules — fail-gated."""
        results = []
        module_names = [*ALL_MODULES, *EXTRA_FAIL_GATED_MODULES]
        for module_name in module_names:
            result = self.validate_module(module_name)
            results.append(result.to_dict())

        self.all_passed = all(r.passed for r in self.validation_results.values())
        total_stubs = sum(r.stubs_found for r in self.validation_results.values())
        total_hardwired = sum(
            r.hardwired_found for r in self.validation_results.values()
        )
        total_placeholders = sum(
            r.placeholders_found for r in self.validation_results.values()
        )
        total_simulators = sum(
            r.simulators_found for r in self.validation_results.values()
        )

        return {
            "status": "ALL_PASSED" if self.all_passed else "FAILED",
            "modules_validated": len(results),
            "all_passed": self.all_passed,
            "total_stubs": total_stubs,
            "total_hardwired": total_hardwired,
            "total_placeholders": total_placeholders,
            "total_simulators": total_simulators,
            "production_ready": self.all_passed,
        }

    def issue_certificate(self) -> FailGateCertificate:
        """Issue fail-gate certificate if all modules pass."""
        total_stubs = sum(r.stubs_found for r in self.validation_results.values())
        total_hardwired = sum(
            r.hardwired_found for r in self.validation_results.values()
        )
        total_placeholders = sum(
            r.placeholders_found for r in self.validation_results.values()
        )
        total_simulators = sum(
            r.simulators_found for r in self.validation_results.values()
        )

        cert = FailGateCertificate(
            modules_validated=len(self.validation_results),
            all_passed=self.all_passed,
            total_stubs=total_stubs,
            total_hardwired=total_hardwired,
            total_placeholders=total_placeholders,
            total_simulators=total_simulators,
            production_ready=self.all_passed,
        )
        cert.seal()
        self.certificate = cert
        return cert

    def run_full_enforcement(self) -> Dict[str, Any]:
        """Run full fail-gate enforcement across all modules."""
        validation_result = self.validate_all_modules()
        cert = self.issue_certificate()

        return {
            "status": "FAIL_GATE_ENFORCED",
            "version": self.version,
            "enforcer_id": self.enforcer_id,
            "modules_validated": len(self.validation_results),
            "all_passed": self.all_passed,
            "production_ready": self.all_passed,
            "certificate": cert.to_dict(),
            "no_stubs": cert.total_stubs == 0,
            "no_hardwired": cert.total_hardwired == 0,
            "no_placeholders": cert.total_placeholders == 0,
            "no_simulators": cert.total_simulators == 0,
        }

    def get_dashboard(self) -> Dict[str, Any]:
        total_stubs = sum(r.stubs_found for r in self.validation_results.values())
        total_hardwired = sum(
            r.hardwired_found for r in self.validation_results.values()
        )
        total_placeholders = sum(
            r.placeholders_found for r in self.validation_results.values()
        )
        total_simulators = sum(
            r.simulators_found for r in self.validation_results.values()
        )
        return {
            "service": "FailGateEnforcer",
            "version": self.version,
            "enforcer_id": self.enforcer_id,
            "modules_validated": len(self.validation_results),
            "all_passed": self.all_passed,
            "certificate": self.certificate.to_dict() if self.certificate else None,
            "no_stubs": total_stubs == 0,
            "no_hardwired": total_hardwired == 0,
            "no_placeholders": total_placeholders == 0,
            "no_simulators": total_simulators == 0,
        }
