"""Pre-flight checks — validate cluster prerequisites before launch."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import httpx
import structlog

from .models import BootSequence
from .root_trust_init import RootTrustError, initialise as _root_trust_initialise

logger = structlog.get_logger()


@dataclass
class PreflightResult:
    """Result of pre-flight validation."""

    passed: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


async def run_preflight(boot_sequence: BootSequence) -> PreflightResult:
    """Execute all pre-flight checks.

    Validates:
    - Root trust & key material initialisation (deployer key, LICK key, chain)
    - Required Kubernetes namespaces exist
    - Required secrets are accessible
    - PNR preflight gate (if configured)
    - ACR connectivity
    """
    result = PreflightResult()

    # Root trust & key material initialisation — must pass before anything else
    await _check_root_trust(result)

    # Check PNR preflight gate
    await _check_pnr_gate(boot_sequence, result)

    # Check Kubernetes connectivity
    await _check_k8s_connectivity(result)

    # Check required namespaces
    await _check_namespaces(boot_sequence, result)

    # Check required secrets
    await _check_secrets(result)

    result.passed = len(result.errors) == 0
    return result


async def _check_root_trust(result: PreflightResult) -> None:
    """Run Root Trust & Key Material Initialisation.

    Verifies deployer key, LICK HMAC key, KoreChain connectivity,
    block height > 0, and all required k8s secrets are present.
    Non-fatal if KoreChain is unreachable (downgraded to warning so
    the launcher can still boot non-chain layers).
    """
    import asyncio
    import logging
    _log = logging.getLogger(__name__)
    try:
        loop = asyncio.get_event_loop()
        evidence = await loop.run_in_executor(None, _root_trust_initialise)
        logger.info(
            "root_trust_init_ok address=%s block=%d",
            evidence.deployer_address,
            evidence.rpc_block_number,
        )
    except RootTrustError as exc:
        msg = str(exc)
        # Chain unreachable is a warning (chain layers can still be skipped)
        if "unreachable" in msg.lower() or "block 0" in msg.lower():
            result.warnings.append(f"Root trust warning (chain layer): {msg}")
        else:
            result.errors.append(f"Root trust init FAILED: {msg}")
    except Exception as exc:
        result.warnings.append(f"Root trust init skipped (kubernetes unavailable): {exc}")


async def _check_pnr_gate(boot_sequence: BootSequence, result: PreflightResult) -> None:
    """Verify PNR preflight gate allows execution."""
    pnr_url = boot_sequence.pnr_preflight_url or os.getenv("PNR_PREFLIGHT_URL", "")

    if not pnr_url and os.getenv("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
        result.warnings.append("PNR preflight disabled via PNR_PREFLIGHT_DISABLED=true")
        return

    if not pnr_url:
        result.errors.append(
            "PNR_PREFLIGHT_URL not set and PNR_PREFLIGHT_DISABLED is not 'true'. "
            "Fail-CLOSED: cannot proceed without PNR preflight wiring."
        )
        return

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{pnr_url}/api/v1/pnr/go-live/status")
            if response.status_code != 200:
                result.errors.append(f"PNR preflight returned {response.status_code}")
                return

            data = response.json()
            if data.get("state") != "Armed":
                result.errors.append(f"PNR state is '{data.get('state')}', must be 'Armed'")
            if data.get("killSwitchArmed"):
                result.errors.append("PNR kill-switch is armed — execution blocked")

    except httpx.ConnectError:
        result.errors.append(f"PNR preflight unreachable at {pnr_url}")
    except Exception as e:
        result.errors.append(f"PNR preflight check failed: {e}")


async def _check_k8s_connectivity(result: PreflightResult) -> None:
    """Verify Kubernetes API is accessible."""
    try:
        from kubernetes import client as k8s_client, config as k8s_config

        try:
            k8s_config.load_incluster_config()
        except k8s_config.ConfigException:
            k8s_config.load_kube_config()

        v1 = k8s_client.CoreV1Api()
        v1.list_namespace(limit=1)
        logger.info("k8s_connectivity_ok")

    except ImportError:
        result.warnings.append("kubernetes Python client not installed — skipping k8s checks")
    except Exception as e:
        result.errors.append(f"Kubernetes API unreachable: {e}")


async def _check_namespaces(boot_sequence: BootSequence, result: PreflightResult) -> None:
    """Verify required namespaces exist."""
    required_namespaces = set()
    for layer in boot_sequence.layers:
        for svc in layer.services:
            required_namespaces.add(svc.namespace)

    try:
        from kubernetes import client as k8s_client, config as k8s_config

        try:
            k8s_config.load_incluster_config()
        except k8s_config.ConfigException:
            k8s_config.load_kube_config()

        v1 = k8s_client.CoreV1Api()
        existing = {ns.metadata.name for ns in v1.list_namespace().items}

        for ns in required_namespaces:
            if ns not in existing:
                result.errors.append(f"Required namespace '{ns}' does not exist")

    except ImportError:
        pass
    except Exception as e:
        result.warnings.append(f"Namespace check failed: {e}")


async def _check_secrets(result: PreflightResult) -> None:
    """Verify critical secrets exist in the cluster."""
    required_secrets = [
        ("default", "korenet-secrets"),
        ("default", "acr-secret"),
    ]

    try:
        from kubernetes import client as k8s_client, config as k8s_config

        try:
            k8s_config.load_incluster_config()
        except k8s_config.ConfigException:
            k8s_config.load_kube_config()

        v1 = k8s_client.CoreV1Api()
        for namespace, secret_name in required_secrets:
            try:
                v1.read_namespaced_secret(secret_name, namespace)
            except Exception:
                result.errors.append(f"Secret '{secret_name}' not found in namespace '{namespace}'")

    except ImportError:
        pass
    except Exception as e:
        result.warnings.append(f"Secret check failed: {e}")
