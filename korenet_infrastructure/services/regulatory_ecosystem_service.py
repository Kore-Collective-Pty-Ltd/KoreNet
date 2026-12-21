"""Regulatory ecosystem - registrations, depositories, certifications, validations (live managers)."""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.RegulatoryEcosystem")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CONTROL_PLANES_PATH = _REPO_ROOT / "KoreNet.API" / "Fleet" / "fleet-sovereign-control-planes.json"

_sarb_pasa_mgr = None
_reg_reporting_mgr = None
_depository_mgr = None


def _get_sarb_pasa():
    global _sarb_pasa_mgr
    if _sarb_pasa_mgr is None:
        import os

        from korenet_infrastructure.services.sarb_pasa_certification import (
            SARBPASACertificationManager,
        )

        _sarb_pasa_mgr = SARBPASACertificationManager(
            entity_name=os.environ.get("KORENET_ENTITY_NAME", "KoreNet Pty Ltd"),
            entity_reg=os.environ.get("KORENET_ENTITY_REG"),
        )
    return _sarb_pasa_mgr


def _get_reg_reporting():
    global _reg_reporting_mgr
    if _reg_reporting_mgr is None:
        from korenet_infrastructure.services.regulatory_reporting import (
            RegulatoryReportingEngine,
        )

        _reg_reporting_mgr = RegulatoryReportingEngine()
    return _reg_reporting_mgr


def _get_depository():
    global _depository_mgr
    if _depository_mgr is None:
        from korenet_infrastructure.services.payment_central_securities_depository_r243 import (
            PaymentCentralSecuritiesDepositoryR243,
        )

        _depository_mgr = PaymentCentralSecuritiesDepositoryR243()
    return _depository_mgr


def _get_onboarding_store():
    from korenet_infrastructure.services.bank_onboarding_compat_store import (
        get_bank_onboarding_compat_store,
    )

    return get_bank_onboarding_compat_store()


def certifications_snapshot() -> Dict[str, Any]:
    try:
        mgr = _get_sarb_pasa()
        certs = mgr.list_certifications()
        dashboard = mgr.get_dashboard()
        return {
            "source": "SARBPASACertificationManager",
            "available": True,
            "total": len(certs),
            "dashboard": dashboard,
            "certifications": [c.to_dict() for c in certs[:50]],
        }
    except Exception as exc:
        logger.debug("Certifications snapshot failed: %s", exc)
        return {"source": "SARBPASACertificationManager", "available": False, "error": str(exc)}


def regulatory_reporting_snapshot() -> Dict[str, Any]:
    try:
        mgr = _get_reg_reporting()
        return {
            "source": "RegulatoryReportingEngine",
            "available": True,
            "dashboard": mgr.get_dashboard(),
            "templates": mgr.list_templates(),
        }
    except Exception as exc:
        return {"source": "RegulatoryReportingEngine", "available": False, "error": str(exc)}


def registrations_snapshot() -> Dict[str, Any]:
    try:
        store = _get_onboarding_store()
        dashboard = store.monitoring_dashboard()
        return {
            "source": "BankOnboardingCompatStore",
            "available": True,
            "dashboard": dashboard,
        }
    except Exception as exc:
        return {"source": "BankOnboardingCompatStore", "available": False, "error": str(exc)}


def depository_snapshot() -> Dict[str, Any]:
    try:
        mgr = _get_depository()
        items = mgr.list_all()
        return {
            "source": "PaymentCentralSecuritiesDepositoryR243",
            "available": True,
            "dashboard": mgr.get_dashboard(),
            "itemCount": len(items),
        }
    except Exception as exc:
        return {
            "source": "PaymentCentralSecuritiesDepositoryR243",
            "available": False,
            "error": str(exc),
        }


def validations_snapshot(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Aggregate validation posture from LIFE ladder, vault ecosystem, and compliance gates."""
    checks: List[Dict[str, Any]] = []

    try:
        from korenet_infrastructure.services.vault_ecosystem_orchestrator import (
            validate_ecosystem,
        )

        vault_val = validate_ecosystem(correlation_id=correlation_id, fail_closed=False)
        checks.append(
            {
                "domain": "vault_ecosystem",
                "valid": vault_val.get("valid", False),
                "source": "vault_ecosystem_orchestrator",
            }
        )
    except Exception as exc:
        checks.append({"domain": "vault_ecosystem", "valid": False, "error": str(exc)})

    try:
        from korenet_infrastructure.services.life_ecosystem_service import (
            life_ladder_dashboard,
        )

        life = life_ladder_dashboard(correlation_id=correlation_id)
        checks.append(
            {
                "domain": "life_ladder",
                "valid": bool(life.get("armedForCutover")),
                "allGreen": life.get("allGreen"),
                "armedForCutover": life.get("armedForCutover"),
                "source": "life_ecosystem_service",
                "rungs": life.get("lifeLadder"),
            }
        )
    except Exception as exc:
        checks.append({"domain": "life_ladder", "valid": False, "error": str(exc)})

    cert = certifications_snapshot()
    checks.append(
        {
            "domain": "certifications",
            "valid": cert.get("available", False),
            "source": cert.get("source"),
        }
    )

    reg = registrations_snapshot()
    checks.append(
        {
            "domain": "registrations",
            "valid": reg.get("available", False),
            "source": reg.get("source"),
        }
    )

    all_valid = all(c.get("valid") for c in checks if "valid" in c)
    return {
        "valid": all_valid,
        "checks": checks,
        "correlationId": correlation_id,
    }


def regulatory_dashboard(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    return {
        "success": True,
        "correlationId": correlation_id,
        "certifications": certifications_snapshot(),
        "regulatoryReporting": regulatory_reporting_snapshot(),
        "registrations": registrations_snapshot(),
        "depository": depository_snapshot(),
        "validations": validations_snapshot(correlation_id=correlation_id),
    }


def validate_regulatory(*, correlation_id: Optional[str] = None, fail_closed: bool = True) -> Dict[str, Any]:
    dashboard = regulatory_dashboard(correlation_id=correlation_id)
    validations = dashboard["validations"]
    checks: List[Dict[str, Any]] = list(validations.get("checks") or [])

    cert_dash = dashboard["certifications"].get("dashboard") or {}
    checks.append(
        {
            "check": "certification_manager_operational",
            "valid": dashboard["certifications"].get("available", False),
            "entityName": cert_dash.get("entity_name"),
        }
    )
    checks.append(
        {
            "check": "regulatory_reporting_operational",
            "valid": dashboard["regulatoryReporting"].get("available", False),
        }
    )
    checks.append(
        {
            "check": "bank_registration_store_operational",
            "valid": dashboard["registrations"].get("available", False),
        }
    )
    checks.append(
        {
            "check": "csd_depository_operational",
            "valid": dashboard["depository"].get("available", False),
        }
    )

    all_valid = all(c.get("valid") for c in checks)
    return {
        "success": all_valid or not fail_closed,
        "valid": all_valid,
        "status": "VALIDATED" if all_valid else "VALIDATION_FAILED",
        "correlationId": correlation_id,
        "checks": checks,
        "dashboard": dashboard,
    }


def probe_control_planes() -> List[Dict[str, Any]]:
    from korenet_infrastructure.services.fleet_health_probe import _probe_url

    if not _CONTROL_PLANES_PATH.is_file():
        return []
    doc = json.loads(_CONTROL_PLANES_PATH.read_text(encoding="utf-8"))
    results: List[Dict[str, Any]] = []
    for plane in doc.get("controlPlanes") or []:
        url = str(plane.get("url") or "")
        if not url:
            continue
        probe = _probe_url(url)
        results.append(
            {
                "id": plane.get("id"),
                "plane": plane.get("plane"),
                "url": url,
                "healthy": probe.get("statusCode", 0) in (200, 401, 403, 404),
                "statusCode": probe.get("statusCode"),
                "latencyMs": probe.get("latencyMs"),
                "dataSource": "live_http_probe",
            }
        )
    return results


def topology_hydration_snapshot() -> Dict[str, Any]:
    try:
        from korenet_infrastructure.sovereign.sa_bank_topology import (
            SA_BANKS_18,
            SABankTopologyDeployer,
        )

        deployer = SABankTopologyDeployer()
        dash = deployer.get_dashboard()
        dash["configured_banks"] = len(SA_BANKS_18)
        dash["configured_bank_keys"] = [b["key"] for b in SA_BANKS_18]
        return {"source": "SABankTopologyDeployer", "available": True, "dashboard": dash}
    except Exception as exc:
        return {"source": "SABankTopologyDeployer", "available": False, "error": str(exc)}
