#!/usr/bin/env python3
"""
Arm Citibank CitiConnect with full sovereign stack + SUPERADMIN universal mTLS.

Used by bootstrap, preflight, approve, and execute scripts so every path shares:
- KORENET_SOVEREIGN_STACK_OVERRIDE / MTLS_SUPERADMIN / QUANTUM sovereign flags
- CitiConnect production hosts (citiconnect.citigroup.com)
- Normalized SUPERADMIN PEM from Key Vault (koreconfigsa) when not in env
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict

REPO_ROOT = Path(__file__).resolve().parents[2]

# api.citi.com resolves on corporate networks where citiconnect.citigroup.com may not.
CITICONNECT_API_BASE = os.environ.get(
    "CITIBANK_API_BASE_URL_DEFAULT",
    "https://api.citi.com/citiconnect/v1",
)
CITICONNECT_AUTH_URL = os.environ.get(
    "CITIBANK_AUTH_URL_DEFAULT",
    "https://api.citi.com/oauth2/token",
)


def _repo_on_path() -> None:
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))


def arm_full_sovereign_stack(*, load_mtls: bool = True) -> Dict[str, Any]:
    """
    Arm process env for full sovereign stack + universal SUPERADMIN mTLS.
    Returns audit-friendly status (no secret material).
    """
    _repo_on_path()

    os.environ.setdefault("KORENET_SOVEREIGN_STACK_OVERRIDE", "1")
    os.environ.setdefault("KORENET_MTLS_SUPERADMIN_OVERRIDE", "1")
    os.environ.setdefault("KORENET_QUANTUM_SOVEREIGN_OVERRIDE", "1")
    os.environ.setdefault("CITIBANK_MTLS_REQUIRED", "1")
    os.environ.setdefault("NO_STUBS", "1")
    os.environ.setdefault("STRICT_PRODUCTION", "1")
    os.environ.setdefault("PRODUCTION_MODE", "1")
    os.environ.setdefault("NO_MOCKS", "1")

    if not os.environ.get("KUBERNETES_SERVICE_HOST", "").strip():
        # Force resolvable api.citi.com edge (citiconnect.citigroup.com often has no public DNS).
        os.environ["CITIBANK_API_BASE_URL"] = CITICONNECT_API_BASE
        os.environ["CITIBANK_AUTH_URL"] = CITICONNECT_AUTH_URL

    mtls_loaded = False
    if load_mtls:
        from korenet_mtls_config import (  # noqa: WPS433
            get_mtls_manager,
            load_superadmin_mtls_into_environ,
            reload_mtls_manager,
        )

        if os.environ.get("KORENET_SUPERADMIN_MTLS_CERT", "").strip():
            reload_mtls_manager()
        else:
            load_superadmin_mtls_into_environ()
        mtls_loaded = get_mtls_manager().is_loaded

    from korenet_infrastructure.sovereign.sovereign_stack_override import (  # noqa: WPS433
        evaluate_sovereign_stack_override,
        sovereign_override_payload,
    )

    override = evaluate_sovereign_stack_override(mtls_superadmin_hint=True)
    return {
        "sovereignStackOverride": sovereign_override_payload(override),
        "mtlsSuperadminUniversal": mtls_loaded,
        "citibankApiBaseUrl": os.environ.get("CITIBANK_API_BASE_URL", ""),
        "citibankAuthUrl": os.environ.get("CITIBANK_AUTH_URL", ""),
        "correlationId": os.environ.get("CORRELATION_ID", ""),
    }
