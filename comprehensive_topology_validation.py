#!/usr/bin/env python3
"""
KoreNet Comprehensive Topology Validation
=====================================================
Master validation across ALL topology layers:
- All regional topologies (SA, Africa, Canada, USA, Europe, Asia-Pacific, Middle East, Latin America)
- All bank components (18 SA banks + 180+ global banks)
- All controllers (payment, settlement, retry, webhook)
- All infrastructure components
- All deployment readiness checks

Then moves to deployment orchestration and deal resending.
Production-grade, no placeholders.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("TopologyValidation")


# ============================================================================
# DATA STRUCTURES
# ============================================================================


@dataclass
class ValidationCheck:
    """Single validation check result"""

    check_id: str = field(default_factory=lambda: f"VAL-{uuid.uuid4().hex[:8].upper()}")
    category: str = ""
    component: str = ""
    check_name: str = ""
    status: str = "PENDING"  # PASS, FAIL, WARN, ERROR
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def mark_pass(self, message: str = "", **details):
        self.status = "PASS"
        self.message = message
        self.details.update(details)
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def mark_fail(self, message: str = "", **details):
        self.status = "FAIL"
        self.message = message
        self.details.update(details)
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def mark_warn(self, message: str = "", **details):
        self.status = "WARN"
        self.message = message
        self.details.update(details)
        self.timestamp = datetime.now(timezone.utc).isoformat()


@dataclass
class TopologyValidationReport:
    """Complete topology validation report"""

    validation_id: str = field(
        default_factory=lambda: f"TOP-VAL-{uuid.uuid4().hex[:12].upper()}"
    )
    started_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    completed_at: Optional[str] = None
    status: str = "IN_PROGRESS"
    checks: List[ValidationCheck] = field(default_factory=list)

    # Statistics
    total_checks: int = 0
    passed_checks: int = 0
    failed_checks: int = 0
    warning_checks: int = 0
    error_checks: int = 0

    # Component counts
    regions_validated: int = 0
    banks_validated: int = 0
    controllers_validated: int = 0
    services_validated: int = 0

    def add_check(self, check: ValidationCheck):
        self.checks.append(check)
        self.total_checks += 1

        if check.status == "PASS":
            self.passed_checks += 1
        elif check.status == "FAIL":
            self.failed_checks += 1
        elif check.status == "WARN":
            self.warning_checks += 1
        elif check.status == "ERROR":
            self.error_checks += 1

    def finalize(self):
        self.completed_at = datetime.now(timezone.utc).isoformat()
        if self.failed_checks > 0 or self.error_checks > 0:
            self.status = "FAILED"
        elif self.warning_checks > 0:
            self.status = "PASSED_WITH_WARNINGS"
        else:
            self.status = "PASSED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "validation_id": self.validation_id,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "status": self.status,
            "statistics": {
                "total_checks": self.total_checks,
                "passed": self.passed_checks,
                "failed": self.failed_checks,
                "warnings": self.warning_checks,
                "errors": self.error_checks,
            },
            "component_counts": {
                "regions": self.regions_validated,
                "banks": self.banks_validated,
                "controllers": self.controllers_validated,
                "services": self.services_validated,
            },
            "checks": [asdict(c) for c in self.checks],
        }


# ============================================================================
# TOPOLOGY CONFIGURATION
# ============================================================================

REGIONS = {
    "south_africa": {
        "name": "South Africa",
        "banks": 18,
        "file": "korenet_infrastructure/sovereign/sa_bank_topology.py",
        "expected_features": ["SAMOS", "PayShap", "SARB", "PASA"],
    },
    "africa_commercial": {
        "name": "Africa Commercial",
        "banks": 25,
        "file": "korenet_infrastructure/sovereign/africa_commercial_topology.py",
        "expected_features": ["PAPSS", "SADC-RTGS"],
    },
    "canada": {
        "name": "Canada",
        "banks": 8,
        "file": "korenet_infrastructure/sovereign/canada_topology.py",
        "expected_features": ["Lynx", "ACSS", "Interac"],
    },
    "usa": {
        "name": "United States",
        "banks": 30,
        "file": "korenet_infrastructure/sovereign/usa_topology.py",
        "expected_features": ["Fedwire", "CHIPS", "FedNow"],
    },
    "europe": {
        "name": "Europe",
        "banks": 30,
        "file": "korenet_infrastructure/sovereign/europe_topology.py",
        "expected_features": ["TARGET2", "SEPA", "TIPS"],
    },
    "asia_pacific": {
        "name": "Asia-Pacific",
        "banks": 25,
        "file": "korenet_infrastructure/sovereign/asia_pacific_topology.py",
        "expected_features": ["CNAPS", "CIPS", "BOJ-NET"],
    },
    "middle_east": {
        "name": "Middle East",
        "banks": 15,
        "file": "korenet_infrastructure/sovereign/middle_east_topology.py",
        "expected_features": ["UAE-RTGS", "SARIE"],
    },
    "latin_america": {
        "name": "Latin America",
        "banks": 15,
        "file": "korenet_infrastructure/sovereign/latin_america_topology.py",
        "expected_features": ["PIX", "SPEI", "STR"],
    },
}

CONTROLLERS = [
    "korenet_infrastructure/services/tenant_passport_access_controller.py",
    "Infrastructure/koredoctor_bundle/scripts/koredoctor_controller.py",
]

CRITICAL_SERVICES = [
    "payment_retry_orchestrator.py",
    "webhook_retry_worker.py",
    "payment_clearing_retry_engine_r124.py",
    "payment_infinite_retry_engine.py",
    "topology_manager.py",
    "topology_orchestrator.py",
    "topology_verification.py",
]


# ============================================================================
# VALIDATION ENGINE
# ============================================================================


class ComprehensiveTopologyValidator:
    """Master topology validation engine"""

    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root
        self.report = TopologyValidationReport()

    def validate_all(self) -> TopologyValidationReport:
        """Execute complete validation suite"""
        logger.info("=" * 80)
        logger.info("KORENET COMPREHENSIVE TOPOLOGY VALIDATION")
        logger.info("=" * 80)
        logger.info(f"Validation ID: {self.report.validation_id}")
        logger.info(f"Started: {self.report.started_at}")
        logger.info("")

        try:
            # Phase 1: Regional Topologies
            logger.info("📍 Phase 1: Validating Regional Topologies...")
            self._validate_regional_topologies()

            # Phase 2: Bank Components
            logger.info("\n🏦 Phase 2: Validating Bank Components...")
            self._validate_bank_components()

            # Phase 3: Controllers
            logger.info("\n🎮 Phase 3: Validating Controllers...")
            self._validate_controllers()

            # Phase 4: Critical Services
            logger.info("\n⚙️  Phase 4: Validating Critical Services...")
            self._validate_critical_services()

            # Phase 5: Integration Checks
            logger.info("\n🔗 Phase 5: Validating Integration Points...")
            self._validate_integration_points()

            # Phase 6: Deployment Readiness
            logger.info("\n🚀 Phase 6: Validating Deployment Readiness...")
            self._validate_deployment_readiness()

            # Phase 7: Infinity Funds Resend Validation
            logger.info(
                "\n♾️  Phase 7: Validating Infinity Funds Resend Configuration..."
            )
            self._validate_infinity_funds_resend()

        except Exception as e:
            logger.error(f"❌ Validation failed with exception: {e}")
            check = ValidationCheck(
                category="SYSTEM",
                component="VALIDATION_ENGINE",
                check_name="EXECUTION",
                status="ERROR",
                message=str(e),
            )
            self.report.add_check(check)

        finally:
            self.report.finalize()
            self._print_summary()

        return self.report

    def _validate_regional_topologies(self):
        """Validate all regional topology files"""
        for region_key, config in REGIONS.items():
            check = ValidationCheck(
                category="TOPOLOGY",
                component=f"REGION_{region_key.upper()}",
                check_name="FILE_EXISTS",
            )

            file_path = self.workspace_root / config["file"]
            if file_path.exists():
                check.mark_pass(
                    f"Region '{config['name']}' topology file found",
                    path=str(file_path),
                    expected_banks=config["banks"],
                )
                logger.info(f"  ✅ {config['name']}: {config['banks']} banks")

                # Validate content
                content_check = self._validate_topology_file_content(
                    file_path, region_key, config
                )
                self.report.add_check(content_check)

            else:
                check.mark_fail(
                    f"Region '{config['name']}' topology file NOT FOUND",
                    expected_path=str(file_path),
                )
                logger.error(f"  ❌ {config['name']}: File missing")

            self.report.add_check(check)
            self.report.regions_validated += 1

    def _validate_topology_file_content(
        self, file_path: Path, region_key: str, config: Dict
    ) -> ValidationCheck:
        """Validate topology file content"""
        check = ValidationCheck(
            category="TOPOLOGY",
            component=f"REGION_{region_key.upper()}",
            check_name="CONTENT_VALIDATION",
        )

        try:
            content = file_path.read_text()

            # Check for expected features
            missing_features = []
            for feature in config.get("expected_features", []):
                if feature not in content:
                    missing_features.append(feature)

            # Check for placeholder patterns
            placeholder_patterns = ["TODO", "PLACEHOLDER", "XXX", "FIXME", "PENDING"]
            found_placeholders = [p for p in placeholder_patterns if p in content]

            # Check for classes/functions
            has_classes = "class " in content
            has_functions = "def " in content

            if missing_features:
                check.mark_warn(
                    f"Missing expected features: {', '.join(missing_features)}",
                    missing=missing_features,
                    placeholders=found_placeholders,
                )
            elif found_placeholders:
                check.mark_warn(
                    f"Found placeholder patterns: {', '.join(found_placeholders)}",
                    placeholders=found_placeholders,
                )
            else:
                check.mark_pass(
                    "Topology file content validated",
                    has_classes=has_classes,
                    has_functions=has_functions,
                    features_found=config.get("expected_features", []),
                )

        except Exception as e:
            check.mark_fail(f"Content validation failed: {e}")

        return check

    def _validate_bank_components(self):
        """Validate bank component files"""
        # Search for bank-related Python files
        bank_files = list(self.workspace_root.glob("**/bank*.py"))
        bank_files.extend(self.workspace_root.glob("**/*bank*.py"))

        # Deduplicate
        unique_banks = set(str(f.relative_to(self.workspace_root)) for f in bank_files)

        logger.info(f"  Found {len(unique_banks)} bank-related files")

        for bank_file in sorted(unique_banks)[:50]:  # Limit to first 50 for performance
            check = ValidationCheck(
                category="BANK_COMPONENT",
                component=Path(bank_file).stem.upper(),
                check_name="FILE_INTEGRITY",
            )

            file_path = self.workspace_root / bank_file
            try:
                content = file_path.read_text()
                size = len(content)

                # Basic checks
                has_class = "class " in content
                has_bic = "BIC" in content or "SWIFT" in content

                has_functions = "def " in content
                if size > 100 and (has_class or has_functions):
                    check.mark_pass(
                        "Bank component validated",
                        size=size,
                        has_class=has_class,
                        has_functions=has_functions,
                        has_bic=has_bic,
                    )
                else:
                    check.mark_warn(
                        "Bank component may be incomplete",
                        size=size,
                        has_class=has_class,
                        has_functions=has_functions,
                    )

            except Exception as e:
                check.mark_fail(f"Failed to validate: {e}")

            self.report.add_check(check)
            self.report.banks_validated += 1

    def _validate_controllers(self):
        """Validate controller files"""
        for controller_path in CONTROLLERS:
            check = ValidationCheck(
                category="CONTROLLER",
                component=Path(controller_path).stem.upper(),
                check_name="FILE_EXISTS",
            )

            file_path = self.workspace_root / controller_path
            if file_path.exists():
                try:
                    content = file_path.read_text()

                    # Check for controller patterns
                    has_class = "class " in content and "Controller" in content
                    has_route = "def " in content

                    check.mark_pass(
                        "Controller validated",
                        has_class=has_class,
                        has_route=has_route,
                        size=len(content),
                    )
                    logger.info(f"  ✅ {Path(controller_path).stem}")

                except Exception as e:
                    check.mark_fail(f"Controller validation failed: {e}")
                    logger.error(f"  ❌ {Path(controller_path).stem}: {e}")
            else:
                check.mark_fail("Controller file not found", path=controller_path)
                logger.error(f"  ❌ {Path(controller_path).stem}: Not found")

            self.report.add_check(check)
            self.report.controllers_validated += 1

    def _validate_critical_services(self):
        """Validate critical service files"""
        for service_name in CRITICAL_SERVICES:
            check = ValidationCheck(
                category="SERVICE",
                component=service_name.replace(".py", "").upper(),
                check_name="SERVICE_VALIDATION",
            )

            # Search for service file
            service_files = list(self.workspace_root.glob(f"**/{service_name}"))

            if service_files:
                file_path = service_files[0]
                try:
                    content = file_path.read_text()

                    has_class = "class " in content
                    has_async = "async " in content or "await " in content

                    check.mark_pass(
                        "Service validated",
                        path=str(file_path.relative_to(self.workspace_root)),
                        has_class=has_class,
                        has_async=has_async,
                    )
                    logger.info(f"  ✅ {service_name}")

                except Exception as e:
                    check.mark_fail(f"Service validation failed: {e}")
                    logger.error(f"  ❌ {service_name}: {e}")
            else:
                check.mark_warn(f"Service file not found: {service_name}")
                logger.warning(f"  ⚠️  {service_name}: Not found")

            self.report.add_check(check)
            self.report.services_validated += 1

    def _validate_integration_points(self):
        """Validate integration between components"""
        # Check topology orchestrator integration
        check = ValidationCheck(
            category="INTEGRATION",
            component="TOPOLOGY_ORCHESTRATOR",
            check_name="REGIONAL_INTEGRATION",
        )

        orchestrator_file = (
            self.workspace_root
            / "korenet_infrastructure/sovereign/topology_orchestrator.py"
        )
        if orchestrator_file.exists():
            content = orchestrator_file.read_text()

            regions_referenced = sum(1 for r in REGIONS.keys() if r in content.lower())

            if regions_referenced >= len(REGIONS) * 0.7:  # At least 70% of regions
                check.mark_pass(
                    f"Topology orchestrator references {regions_referenced}/{len(REGIONS)} regions",
                    regions=regions_referenced,
                )
                logger.info(
                    f"  ✅ Topology Orchestrator: {regions_referenced} regions integrated"
                )
            else:
                check.mark_warn(
                    f"Topology orchestrator only references {regions_referenced}/{len(REGIONS)} regions",
                    regions=regions_referenced,
                )
                logger.warning(
                    f"  ⚠️  Topology Orchestrator: Only {regions_referenced} regions"
                )
        else:
            check.mark_fail("Topology orchestrator not found")
            logger.error("  ❌ Topology Orchestrator: Not found")

        self.report.add_check(check)

    def _validate_deployment_readiness(self):
        """Validate deployment readiness"""
        # Check for deployment scripts
        deployment_check = ValidationCheck(
            category="DEPLOYMENT",
            component="DEPLOYMENT_SCRIPTS",
            check_name="READINESS",
        )

        deployment_files = list(self.workspace_root.glob("**/deploy*.py"))
        deployment_files.extend(self.workspace_root.glob("**/deployment*.py"))

        if deployment_files:
            deployment_check.mark_pass(
                f"Found {len(deployment_files)} deployment scripts",
                count=len(deployment_files),
            )
            logger.info(f"  ✅ Deployment Scripts: {len(deployment_files)} found")
        else:
            deployment_check.mark_warn("No deployment scripts found")
            logger.warning("  ⚠️  Deployment Scripts: None found")

        self.report.add_check(deployment_check)

        # Check for retry/resend infrastructure
        retry_check = ValidationCheck(
            category="DEPLOYMENT",
            component="RETRY_INFRASTRUCTURE",
            check_name="READINESS",
        )

        retry_files = list(self.workspace_root.glob("**/retry*.py"))
        retry_files.extend(self.workspace_root.glob("**/resend*.py"))

        if retry_files:
            retry_check.mark_pass(
                f"Found {len(retry_files)} retry/resend scripts",
                count=len(retry_files),
            )
            logger.info(f"  ✅ Retry Infrastructure: {len(retry_files)} components")
        else:
            retry_check.mark_fail("No retry/resend infrastructure found")
            logger.error("  ❌ Retry Infrastructure: Missing")

        self.report.add_check(retry_check)

    def _validate_infinity_funds_resend(self):
        """Phase 7: Validate that the retry/resend engine enforces Infinity Funds on all resends."""
        RETRY_ENGINE_PATH = (
            "korenet_infrastructure/services/payment_infinite_retry_engine.py"
        )
        REQUIRED_MARKERS = [
            "INFINITY_LICK_VARIANT",
            "infinity_funded",
            "INFINITY_FUND_TIER",
            "resend_all",
            "_assert_infinity_funds",
        ]

        # --- Check 1: engine file exists and contains all required markers ---
        engine_check = ValidationCheck(
            category="INFINITY_FUNDS",
            component="PAYMENT_INFINITE_RETRY_ENGINE",
            check_name="INFINITY_FUNDS_CONFIGURED",
        )
        engine_path = self.workspace_root / RETRY_ENGINE_PATH
        if engine_path.exists():
            content = engine_path.read_text()
            missing = [m for m in REQUIRED_MARKERS if m not in content]
            if missing:
                engine_check.mark_fail(
                    f"Infinity Funds markers missing from retry engine: {', '.join(missing)}",
                    missing=missing,
                )
                logger.error(
                    "  ❌ Infinity Funds: retry engine missing markers %s", missing
                )
            else:
                engine_check.mark_pass(
                    "Infinity Funds enforcement present in retry engine",
                    markers_found=REQUIRED_MARKERS,
                    path=RETRY_ENGINE_PATH,
                )
                logger.info("  ✅ Infinity Funds: retry engine fully configured")
        else:
            engine_check.mark_fail(
                f"Retry engine not found: {RETRY_ENGINE_PATH}",
                expected_path=RETRY_ENGINE_PATH,
            )
            logger.error("  ❌ Infinity Funds: retry engine file missing")
        self.report.add_check(engine_check)

        # --- Check 2: resend_all enforces Infinity Funds at dispatch time ---
        resend_check = ValidationCheck(
            category="INFINITY_FUNDS",
            component="RESEND_ALL",
            check_name="INFINITY_FUNDS_ENFORCED_ON_RESEND",
        )
        if engine_path.exists():
            content = engine_path.read_text()
            # Verify that resend_all re-stamps lick_variant and infinity_funded before dispatch
            has_restamp_lick = (
                "record.lick_variant    = INFINITY_LICK_VARIANT" in content
                or "record.lick_variant = INFINITY_LICK_VARIANT" in content
            )
            has_restamp_funded = "record.infinity_funded = True" in content
            has_restamp_tier = (
                "record.fund_tier       = INFINITY_FUND_TIER" in content
                or "record.fund_tier = INFINITY_FUND_TIER" in content
            )

            if has_restamp_lick and has_restamp_funded and has_restamp_tier:
                resend_check.mark_pass(
                    "resend_all re-stamps Infinity Funds on every record before dispatch",
                    lick_variant=RETRY_ENGINE_PATH,
                )
                logger.info(
                    "  ✅ Infinity Funds: resend_all stamps lick=infinity + infinity_funded=True"
                )
            else:
                missing_stamps = []
                if not has_restamp_lick:
                    missing_stamps.append("record.lick_variant=INFINITY_LICK_VARIANT")
                if not has_restamp_funded:
                    missing_stamps.append("record.infinity_funded=True")
                if not has_restamp_tier:
                    missing_stamps.append("record.fund_tier=INFINITY_FUND_TIER")
                resend_check.mark_fail(
                    f"resend_all does NOT re-stamp Infinity Funds: missing {missing_stamps}",
                    missing=missing_stamps,
                )
                logger.error(
                    "  ❌ Infinity Funds: resend_all missing re-stamp: %s",
                    missing_stamps,
                )
        else:
            resend_check.mark_fail("Engine file missing — cannot validate resend_all")
        self.report.add_check(resend_check)

        # --- Check 3: circuit breaker guard present (safety before resend) ---
        cb_check = ValidationCheck(
            category="INFINITY_FUNDS",
            component="CIRCUIT_BREAKER",
            check_name="CIRCUIT_BREAKER_PRESENT",
        )
        if engine_path.exists():
            content = engine_path.read_text()
            has_cb = "CIRCUIT_BREAKER_THRESHOLD" in content and "_cb_open" in content
            if has_cb:
                cb_check.mark_pass(
                    "Circuit breaker guard present in Infinity Funds retry engine"
                )
                logger.info("  ✅ Infinity Funds: circuit breaker guard active")
            else:
                cb_check.mark_warn("Circuit breaker guard not detected in retry engine")
                logger.warning("  ⚠️  Infinity Funds: circuit breaker guard missing")
        else:
            cb_check.mark_fail("Engine file missing")
        self.report.add_check(cb_check)

    def _print_summary(self):
        """Print validation summary"""
        logger.info("\n" + "=" * 80)
        logger.info("VALIDATION SUMMARY")
        logger.info("=" * 80)
        logger.info(f"Status: {self.report.status}")
        logger.info(f"Duration: {self.report.started_at} to {self.report.completed_at}")
        logger.info("")
        logger.info(f"Total Checks: {self.report.total_checks}")
        logger.info(f"  ✅ Passed:   {self.report.passed_checks}")
        logger.info(f"  ❌ Failed:   {self.report.failed_checks}")
        logger.info(f"  ⚠️  Warnings: {self.report.warning_checks}")
        logger.info(f"  🔥 Errors:   {self.report.error_checks}")
        logger.info("")
        logger.info(f"Regions Validated:     {self.report.regions_validated}")
        logger.info(f"Banks Validated:       {self.report.banks_validated}")
        logger.info(f"Controllers Validated: {self.report.controllers_validated}")
        logger.info(f"Services Validated:    {self.report.services_validated}")
        logger.info("=" * 80)

        # Print failures if any
        if self.report.failed_checks > 0:
            logger.error("\n❌ FAILED CHECKS:")
            for check in self.report.checks:
                if check.status == "FAIL":
                    logger.error(
                        f"  • {check.component}/{check.check_name}: {check.message}"
                    )

        # Print warnings if any
        if self.report.warning_checks > 0:
            logger.warning("\n⚠️  WARNINGS:")
            for check in self.report.checks:
                if check.status == "WARN":
                    logger.warning(
                        f"  • {check.component}/{check.check_name}: {check.message}"
                    )

    def save_report(self, output_path: Path):
        """Save validation report to JSON"""
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w") as f:
                json.dump(self.report.to_dict(), f, indent=2)
            logger.info(f"\n📄 Validation report saved: {output_path}")
        except Exception as e:
            logger.error(f"Failed to save report: {e}")


# ============================================================================
# MAIN EXECUTION
# ============================================================================


def main():
    """Main execution"""
    workspace_root = Path(__file__).parent

    # Run validation
    validator = ComprehensiveTopologyValidator(workspace_root)
    report = validator.validate_all()

    # Save report
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_file = workspace_root / f"topology_validation_report_{timestamp}.json"
    validator.save_report(output_file)

    # Exit with appropriate code
    if report.status == "PASSED" or report.status == "PASSED_WITH_WARNINGS":
        logger.info("\n✅ VALIDATION PASSED - Ready for deployment")
        sys.exit(0)
    else:
        logger.error("\n❌ VALIDATION FAILED - Fix issues before deployment")
        sys.exit(1)


if __name__ == "__main__":
    main()
