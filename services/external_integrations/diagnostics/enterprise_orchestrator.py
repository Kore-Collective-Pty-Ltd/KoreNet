#!/usr/bin/env python3
"""
Enterprise Payment Processor Orchestration System for KoreNet
World-class orchestration, monitoring, validation, and deployment automation
"""

import os
import json
import logging
import asyncio
import socket
import subprocess
import sys
import time
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import hmac
from enum import Enum
from urllib.parse import urlparse

try:
    from .stripe_diagnostic import StripeEnvironmentDiagnostic
    from .payment_processor_diagnostics import PaymentProcessorDiagnostics
    from .military_security import MilitarySecurityModule
except ImportError:
    try:
        from stripe_diagnostic import StripeEnvironmentDiagnostic
        from payment_processor_diagnostics import PaymentProcessorDiagnostics
        from military_security import MilitarySecurityModule
    except ImportError:
        # Optional deps (e.g. the ``stripe`` package) may be absent; the
        # orchestrator stays importable and degrades honestly.
        StripeEnvironmentDiagnostic = None
        try:
            from payment_processor_diagnostics import PaymentProcessorDiagnostics
        except ImportError:
            PaymentProcessorDiagnostics = None
        try:
            from military_security import MilitarySecurityModule
        except ImportError:
            MilitarySecurityModule = None


class ExpertiseLevel(Enum):
    """Expertise levels for diagnostic operations"""

    STANDARD = "standard"
    ADVANCED = "advanced"
    EXPERT = "expert"
    MASTER = "master"
    ENTERPRISE = "enterprise"
    WORLD_EXPERT = "world_expert"


class EnterpriseOrchestrator:
    """
    Enterprise-grade orchestration for payment processor diagnostics
    Implements multi-layer integration, monitoring, and deployment automation
    """

    def __init__(
        self,
        fabric_manager=None,
        ull_manager=None,
        lick_manager=None,
        vault_manager=None,
        expertise_level: ExpertiseLevel = ExpertiseLevel.ENTERPRISE,
    ):
        self.logger = logging.getLogger(__name__)
        self.fabric_manager = fabric_manager
        self.ull_manager = ull_manager
        self.lick_manager = lick_manager
        self.vault_manager = vault_manager
        self.expertise_level = expertise_level

        self.diagnostic_engine = (
            PaymentProcessorDiagnostics(fabric_channel_manager=fabric_manager)
            if PaymentProcessorDiagnostics is not None
            else None
        )

        self.orchestration_state = {
            "active_workflows": [],
            "health_metrics": {},
            "compliance_status": {},
            "deployment_status": {},
        }

        self.integration_endpoints = {
            "fabric": os.getenv("FABRIC_GRPC_ENDPOINT", ""),
            "ull": os.getenv("ULL_API_ENDPOINT", ""),
            "lick": os.getenv("LICK_SERVICE_ENDPOINT", ""),
            "vault": os.getenv("VAULT_API_ENDPOINT", ""),
        }

    # ---------------------------------------------------------- real probes
    @staticmethod
    def _probe_http(url: str, timeout: float = 5.0) -> Dict[str, Any]:
        """GET ``url`` and report reachability honestly (no fabricated pass)."""
        import urllib.error
        import urllib.request

        started = time.monotonic()
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                latency_ms = round((time.monotonic() - started) * 1000, 1)
                return {
                    "reachable": True,
                    "http_status": resp.status,
                    "latency_ms": latency_ms,
                }
        except urllib.error.HTTPError as exc:
            latency_ms = round((time.monotonic() - started) * 1000, 1)
            # An HTTP error still proves the endpoint is reachable.
            return {
                "reachable": True,
                "http_status": exc.code,
                "latency_ms": latency_ms,
            }
        except Exception as exc:
            latency_ms = round((time.monotonic() - started) * 1000, 1)
            return {
                "reachable": False,
                "http_status": None,
                "latency_ms": latency_ms,
                "error": type(exc).__name__,
            }

    @staticmethod
    def _probe_tcp(endpoint: str, timeout: float = 5.0) -> Dict[str, Any]:
        """TCP connect to a ``host:port`` or URL-style endpoint."""
        started = time.monotonic()
        host = endpoint
        port = 443
        parsed = urlparse(endpoint if "://" in endpoint else f"tcp://{endpoint}")
        if parsed.hostname:
            host = parsed.hostname
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        elif ":" in endpoint:
            host, _, p = endpoint.rpartition(":")
            try:
                port = int(p)
            except ValueError:
                pass
        try:
            with socket.create_connection((host, port), timeout=timeout):
                latency_ms = round((time.monotonic() - started) * 1000, 1)
                return {"reachable": True, "latency_ms": latency_ms}
        except Exception as exc:
            latency_ms = round((time.monotonic() - started) * 1000, 1)
            return {
                "reachable": False,
                "latency_ms": latency_ms,
                "error": type(exc).__name__,
            }

    def _probe_integration(self, name: str) -> Dict[str, Any]:
        """Probe one configured integration endpoint; unconfigured = fail."""
        endpoint = self.integration_endpoints.get(name, "")
        if not endpoint:
            return {
                "configured": False,
                "reachable": False,
                "detail": f"{name.upper()} endpoint not configured",
            }
        if name == "fabric":
            probe = self._probe_tcp(endpoint)
        else:
            base = endpoint.rstrip("/")
            probe = self._probe_http(f"{base}/health")
            if not probe.get("reachable"):
                probe = self._probe_http(base)
        return {"configured": True, "endpoint": endpoint, **probe}

    async def _collect_health_checks(self) -> Dict[str, Dict[str, Any]]:
        """Real per-integration reachability probes."""
        checks: Dict[str, Dict[str, Any]] = {}
        for name in ("fabric", "ull", "lick", "vault"):
            try:
                checks[name] = await asyncio.to_thread(self._probe_integration, name)
            except Exception as exc:  # probe must never raise
                checks[name] = {
                    "configured": bool(self.integration_endpoints.get(name)),
                    "reachable": False,
                    "error": type(exc).__name__,
                }
        return checks

    # ------------------------------------------------------------- audit trail
    @staticmethod
    def _audit_trail_path() -> Path:
        return Path(
            os.getenv("ENTERPRISE_AUDIT_TRAIL_PATH", "/tmp/korenet_enterprise_audit.jsonl")
        )

    def _audit_emit(self, event: Dict[str, Any]) -> bool:
        """Append one JSONL audit event; True only when the write succeeds."""
        try:
            path = self._audit_trail_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(event, default=str) + "\n")
            return True
        except Exception as exc:
            self.logger.error(f"Audit trail write failed: {exc}")
            return False

    # ----------------------------------------------------------- cluster tools
    @staticmethod
    def _run_cmd(cmd: List[str], timeout: int = 120) -> Tuple[bool, str]:
        """Run a local CLI; returns (success, combined output tail)."""
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            output = (proc.stdout or "") + (proc.stderr or "")
            return proc.returncode == 0, output[-2000:]
        except FileNotFoundError:
            return False, f"{cmd[0]} not installed"
        except subprocess.TimeoutExpired:
            return False, f"{cmd[0]} timed out after {timeout}s"
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}"

    async def execute_diagnostic_workflow(
        self, processor_id: str, workflow_type: str = "comprehensive"
    ) -> Dict[str, Any]:
        """
        Execute diagnostic workflow based on expertise level
        """
        workflow_id = f"wf-{processor_id}-{datetime.now().timestamp()}"

        try:
            self.logger.info(
                f"Starting {self.expertise_level.value} workflow: {workflow_id}"
            )

            workflow_result = {
                "workflow_id": workflow_id,
                "processor": processor_id,
                "expertise_level": self.expertise_level.value,
                "stages": {},
            }

            workflow_result["stages"]["standard"] = await self._run_standard_diagnostic(
                processor_id
            )

            if self.expertise_level.value in [
                "advanced",
                "expert",
                "master",
                "enterprise",
                "world_expert",
            ]:
                workflow_result["stages"]["advanced"] = (
                    await self._run_advanced_integration(processor_id)
                )

            if self.expertise_level.value in [
                "expert",
                "master",
                "enterprise",
                "world_expert",
            ]:
                workflow_result["stages"]["expert"] = await self._run_expert_monitoring(
                    processor_id
                )

            if self.expertise_level.value in ["master", "enterprise", "world_expert"]:
                workflow_result["stages"]["master"] = await self._run_master_security(
                    processor_id
                )

            if self.expertise_level.value in ["enterprise", "world_expert"]:
                workflow_result["stages"]["enterprise"] = (
                    await self._run_enterprise_compliance(processor_id)
                )

            if self.expertise_level.value == "world_expert":
                workflow_result["stages"]["world_expert"] = (
                    await self._run_world_expert_deployment(processor_id)
                )

            workflow_result["success"] = all(
                stage.get("success", False)
                for stage in workflow_result["stages"].values()
            )
            workflow_result["timestamp"] = datetime.now(timezone.utc).isoformat()

            if self.fabric_manager:
                await self._log_workflow_to_fabric(workflow_result)

            return workflow_result

        except Exception as e:
            self.logger.error(f"Workflow {workflow_id} failed: {e}")
            return {"workflow_id": workflow_id, "success": False, "error": str(e)}

    async def _run_standard_diagnostic(self, processor_id: str) -> Dict[str, Any]:
        """Standard diagnostic level"""
        if self.diagnostic_engine is None:
            return {
                "success": False,
                "error": "diagnostic engine unavailable "
                "(payment_processor_diagnostics import failed)",
            }
        result = await self.diagnostic_engine.run_processor_diagnostic(
            processor_id, auto_repair=False, save_pdf=False
        )
        return {
            "success": result.get("status", {}).get("success", False),
            "data": result,
        }

    async def _run_advanced_integration(self, processor_id: str) -> Dict[str, Any]:
        """Advanced cross-module integration"""
        integration_result = {
            "fabric_integrated": False,
            "ull_integrated": False,
            "lick_integrated": False,
            "vault_integrated": False,
        }

        try:
            if self.fabric_manager:
                integration_result["fabric_integrated"] = await self._integrate_fabric(
                    processor_id
                )

            if self.ull_manager:
                integration_result["ull_integrated"] = await self._integrate_ull(
                    processor_id
                )

            if self.lick_manager:
                integration_result["lick_integrated"] = await self._integrate_lick(
                    processor_id
                )

            if self.vault_manager:
                integration_result["vault_integrated"] = await self._integrate_vault(
                    processor_id
                )

            return {
                "success": any(integration_result.values()),
                "integrations": integration_result,
            }
        except Exception as e:
            self.logger.error(f"Advanced integration failed: {e}")
            return {"success": False, "error": str(e)}

    async def _run_expert_monitoring(self, processor_id: str) -> Dict[str, Any]:
        """Expert-level monitoring and validation"""
        monitoring_data = {
            "health_checks": [],
            "performance_metrics": {},
            "validation_results": {},
        }

        try:
            monitoring_data["health_checks"] = await self._perform_health_checks(
                processor_id
            )

            monitoring_data["performance_metrics"] = (
                await self._collect_performance_metrics(processor_id)
            )

            monitoring_data["validation_results"] = await self._validate_configuration(
                processor_id
            )

            health = monitoring_data.get("health_checks") or []
            measured_ok = all(
                c.get("status") in ("pass", "not_configured") for c in health
            )
            config_ok = all(
                v for k, v in (monitoring_data.get("validation_results") or {}).items()
            )
            return {"success": bool(measured_ok and config_ok), "monitoring": monitoring_data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _run_master_security(self, processor_id: str) -> Dict[str, Any]:
        """Master-level security with LICK authentication"""
        security_result = {
            "lick_authenticated": False,
            "credentials_encrypted": False,
            "audit_trail_enabled": False,
        }

        try:
            if self.lick_manager:
                lick_secret = os.getenv("LICK_SECRET_KEY")
                if lick_secret:
                    timestamp = str(int(datetime.now().timestamp()))
                    signature = hmac.new(
                        lick_secret.encode(),
                        f"{processor_id}:{timestamp}".encode(),
                        hashlib.sha256,
                    ).hexdigest()

                    security_result["lick_authenticated"] = True
                    security_result["lick_signature"] = signature
                    security_result["lick_timestamp"] = timestamp

            security_result["credentials_encrypted"] = await self._verify_encryption(
                processor_id
            )

            security_result["audit_trail_enabled"] = await self._enable_audit_trail(
                processor_id
            )

            return {
                "success": all(
                    [
                        security_result["lick_authenticated"],
                        security_result["credentials_encrypted"],
                    ]
                ),
                "security": security_result,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _run_enterprise_compliance(self, processor_id: str) -> Dict[str, Any]:
        """Enterprise compliance and governance"""
        compliance_result = {
            "pci_dss_compliant": False,
            "gdpr_compliant": False,
            "audit_ready": False,
            "compliance_report_generated": False,
        }

        try:
            compliance_result["pci_dss_compliant"] = await self._check_pci_compliance(
                processor_id
            )

            compliance_result["gdpr_compliant"] = await self._check_gdpr_compliance(
                processor_id
            )

            compliance_result["audit_ready"] = await self._verify_audit_readiness(
                processor_id
            )

            report_path = await self._generate_compliance_report(processor_id)
            compliance_result["compliance_report_path"] = report_path
            compliance_result["compliance_report_generated"] = bool(report_path)

            return {
                "success": compliance_result["audit_ready"],
                "compliance": compliance_result,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _run_world_expert_deployment(self, processor_id: str) -> Dict[str, Any]:
        """World expert deployment automation"""
        deployment_result = {
            "helm_chart_deployed": False,
            "aks_integrated": False,
            "ingress_configured": False,
            "ssl_enabled": False,
            "monitoring_dashboard_deployed": False,
        }

        try:
            deployment_result["helm_chart_deployed"] = await self._deploy_helm_chart(
                processor_id
            )

            deployment_result["aks_integrated"] = await self._configure_aks_integration(
                processor_id
            )

            deployment_result["ingress_configured"] = await self._configure_ingress(
                processor_id
            )

            deployment_result["ssl_enabled"] = await self._enable_ssl(processor_id)

            deployment_result["monitoring_dashboard_deployed"] = (
                await self._deploy_monitoring_dashboard(processor_id)
            )

            return {
                "success": all(
                    [
                        deployment_result["helm_chart_deployed"],
                        deployment_result["aks_integrated"],
                    ]
                ),
                "deployment": deployment_result,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _integrate_fabric(self, processor_id: str) -> bool:
        """Integrate with Fabric blockchain"""
        try:
            if not self.fabric_manager:
                return False
            await self.fabric_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="processor-diagnostic",
                function_name="RegisterProcessor",
                args=[processor_id],
            )
            return True
        except:
            return False

    async def _integrate_ull(self, processor_id: str) -> bool:
        """Integrate with Universal Liquidity Ledger via a real manager call."""
        return await self._call_manager_hook(self.ull_manager, "ull", processor_id)

    async def _integrate_lick(self, processor_id: str) -> bool:
        """Integrate with LICK certificate management via a real manager call."""
        return await self._call_manager_hook(self.lick_manager, "lick", processor_id)

    async def _integrate_vault(self, processor_id: str) -> bool:
        """Integrate with Vault system via a real manager call."""
        return await self._call_manager_hook(self.vault_manager, "vault", processor_id)

    @staticmethod
    async def _call_manager_hook(manager: Any, kind: str, processor_id: str) -> bool:
        """Invoke a real registration/integration hook on a manager object.

        Returns False (never a bare ``bool(manager)``) when no manager is
        wired or the manager exposes no callable integration API.
        """
        if manager is None:
            return False
        for meth in ("register_processor", "register", "integrate", "notify"):
            fn = getattr(manager, meth, None)
            if callable(fn):
                try:
                    result = fn(processor_id)
                    if asyncio.iscoroutine(result):
                        result = await result
                    return result is not False
                except Exception as exc:
                    logging.getLogger(__name__).error(
                        f"{kind} manager hook {meth} failed: {exc}"
                    )
                    return False
        return False

    async def _perform_health_checks(self, processor_id: str) -> List[Dict[str, Any]]:
        """Real health checks — live probes of configured integrations."""
        probes = await self._collect_health_checks()
        checks: List[Dict[str, Any]] = []
        for name, probe in probes.items():
            if not probe.get("configured"):
                status = "not_configured"
            elif probe.get("reachable"):
                status = "pass"
            else:
                status = "fail"
            checks.append(
                {
                    "check": f"{name}_connectivity",
                    "status": status,
                    "latency_ms": probe.get("latency_ms"),
                    "detail": probe.get("detail") or probe.get("error"),
                }
            )
        cred_env = f"{processor_id.upper()}_API_KEY"
        cred_present = bool(
            os.environ.get(cred_env) or os.environ.get(f"{processor_id.upper()}_SECRET_KEY")
        )
        checks.append(
            {
                "check": "credential_validity",
                "status": "pass" if cred_present else "fail",
                "detail": f"{cred_env} present" if cred_present else f"{cred_env} not set",
            }
        )
        return checks

    async def _collect_performance_metrics(self, processor_id: str) -> Dict[str, Any]:
        """Performance metrics measured from real probe latencies."""
        probes = await self._collect_health_checks()
        latencies = [
            p["latency_ms"] for p in probes.values() if p.get("latency_ms") is not None
        ]
        reachable = sum(1 for p in probes.values() if p.get("reachable"))
        total = len(probes)
        return {
            "response_time_ms": round(sum(latencies) / len(latencies), 1)
            if latencies
            else None,
            "success_rate": round(reachable / total * 100, 1) if total else None,
            "error_rate": round((total - reachable) / total * 100, 1) if total else None,
            "probes": {
                name: {
                    "reachable": p.get("reachable"),
                    "latency_ms": p.get("latency_ms"),
                }
                for name, p in probes.items()
            },
        }

    async def _validate_configuration(self, processor_id: str) -> Dict[str, bool]:
        """Validate configuration — real env-presence checks, not canned True."""
        up = processor_id.upper()
        checks = {
            "api_keys_valid": bool(
                os.environ.get(f"{up}_API_KEY") or os.environ.get(f"{up}_SECRET_KEY")
            ),
            "fabric_endpoint_configured": bool(self.integration_endpoints.get("fabric")),
            "ull_endpoint_configured": bool(self.integration_endpoints.get("ull")),
            "lick_endpoint_configured": bool(self.integration_endpoints.get("lick")),
            "vault_endpoint_configured": bool(self.integration_endpoints.get("vault")),
            "lick_signing_key_configured": bool(os.environ.get("LICK_SECRET_KEY")),
            "audit_trail_writable": self._audit_trail_writable(),
        }
        return checks

    def _audit_trail_writable(self) -> bool:
        try:
            path = self._audit_trail_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            return os.access(path.parent, os.W_OK)
        except Exception:
            return False

    async def _verify_encryption(self, processor_id: str) -> bool:
        """Verify credential encryption by a real encrypt/decrypt round-trip.

        Uses MilitarySecurityModule only when MILITARY_MASTER_KEY is
        configured; without a key there is no encryption to verify -> False.
        """
        try:
            from military_security import MilitarySecurityModule
        except ImportError:
            try:
                from .military_security import MilitarySecurityModule
            except ImportError:
                return False
        if not os.environ.get("MILITARY_MASTER_KEY"):
            return False
        try:
            sec = MilitarySecurityModule()
            probe = f"enc-probe-{processor_id}-{int(time.time())}"
            package = sec.encrypt_sensitive_data(
                probe, associated_data=f"processor:{processor_id}:probe"
            )
            return sec.decrypt_sensitive_data(package) == probe
        except Exception as exc:
            self.logger.error(f"Encryption round-trip verification failed: {exc}")
            return False

    async def _enable_audit_trail(self, processor_id: str) -> bool:
        """Enable audit trail logging — actually appends an audit event."""
        return self._audit_emit(
            {
                "event": "enterprise_orchestrator.audit_trail_enabled",
                "processor": processor_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "trail": str(self._audit_trail_path()),
            }
        )

    async def _check_pci_compliance(self, processor_id: str) -> bool:
        """PCI-DSS: True only when an attestation artifact is configured.

        This diagnostic cannot certify PCI-DSS itself; it verifies that the
        operator has supplied attestation evidence via
        ``PCI_DSS_ATTESTATION_PATH`` (or ``COMPLIANCE_ATTESTATION_DIR``).
        """
        return self._attestation_present("PCI_DSS_ATTESTATION_PATH")

    async def _check_gdpr_compliance(self, processor_id: str) -> bool:
        """GDPR: True only when an attestation artifact is configured."""
        return self._attestation_present("GDPR_ATTESTATION_PATH")

    @staticmethod
    def _attestation_present(env_name: str) -> bool:
        path = os.environ.get(env_name, "").strip()
        if path and Path(path).is_file():
            return True
        att_dir = os.environ.get("COMPLIANCE_ATTESTATION_DIR", "").strip()
        if att_dir and Path(att_dir).is_dir():
            return any(Path(att_dir).iterdir())
        return False

    async def _verify_audit_readiness(self, processor_id: str) -> bool:
        """Audit readiness: audit trail must be writable and emitting."""
        return self._audit_trail_writable() and self._audit_emit(
            {
                "event": "enterprise_orchestrator.audit_readiness_probe",
                "processor": processor_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    async def _generate_compliance_report(self, processor_id: str) -> Optional[str]:
        """Generate compliance report containing MEASURED results only."""
        report_dir = Path(
            os.getenv("COMPLIANCE_REPORT_DIR", "/tmp/compliance_reports")
        )
        try:
            report_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.logger.error(f"Compliance report dir unavailable: {exc}")
            return None
        report_path = (
            report_dir
            / f"{processor_id}_compliance_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        report = {
            "processor": processor_id,
            "pci_dss": "ATTESTED" if self._attestation_present("PCI_DSS_ATTESTATION_PATH") else "NOT_ATTESTED",
            "gdpr": "ATTESTED" if self._attestation_present("GDPR_ATTESTATION_PATH") else "NOT_ATTESTED",
            "audit_trail": str(self._audit_trail_path()),
            "audit_readiness": await self._verify_audit_readiness(processor_id),
            "note": "this report records measured checks only; it is not a "
            "certification",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        try:
            with open(report_path, "w") as f:
                json.dump(report, f, indent=4)
        except OSError as exc:
            self.logger.error(f"Compliance report write failed: {exc}")
            return None
        return str(report_path)

    async def _deploy_helm_chart(self, processor_id: str) -> bool:
        """Deploy Helm chart — real ``helm upgrade --install`` when configured.

        Requires ``ORCHESTRATOR_HELM_CHART``; release/namespace default to the
        processor id. Returns False (logged) when helm or config is absent.
        """
        chart = os.environ.get("ORCHESTRATOR_HELM_CHART", "").strip()
        if not chart:
            self.logger.warning("ORCHESTRATOR_HELM_CHART not set; skipping deploy")
            return False
        release = os.environ.get("ORCHESTRATOR_HELM_RELEASE", processor_id).strip()
        namespace = os.environ.get(
            "ORCHESTRATOR_HELM_NAMESPACE", "external-integrations"
        ).strip()
        ok, out = self._run_cmd(
            [
                "helm", "upgrade", "--install", release, chart,
                "-n", namespace, "--wait", "--timeout", "5m",
            ]
        )
        if not ok:
            self.logger.error(f"helm deploy failed: {out}")
        return ok

    async def _configure_aks_integration(self, processor_id: str) -> bool:
        """Verify AKS cluster reachability via kubectl (real check)."""
        ok, out = self._run_cmd(["kubectl", "cluster-info"], timeout=30)
        if not ok:
            self.logger.error(f"kubectl cluster-info failed: {out}")
        return ok

    async def _configure_ingress(self, processor_id: str) -> bool:
        """Ensure ingress: apply manifest if configured, else verify existing."""
        manifest = os.environ.get("ORCHESTRATOR_INGRESS_MANIFEST", "").strip()
        if manifest:
            ok, out = self._run_cmd(["kubectl", "apply", "-f", manifest], timeout=60)
            if not ok:
                self.logger.error(f"kubectl apply ingress failed: {out}")
            return ok
        name = os.environ.get("ORCHESTRATOR_INGRESS_NAME", "").strip()
        namespace = os.environ.get(
            "ORCHESTRATOR_HELM_NAMESPACE", "external-integrations"
        ).strip()
        if not name:
            self.logger.warning("ORCHESTRATOR_INGRESS_MANIFEST/NAME not set")
            return False
        ok, _ = self._run_cmd(
            ["kubectl", "get", "ingress", name, "-n", namespace], timeout=30
        )
        return ok

    async def _enable_ssl(self, processor_id: str) -> bool:
        """Verify TLS is configured on the target ingress (real check)."""
        name = os.environ.get("ORCHESTRATOR_INGRESS_NAME", "").strip()
        namespace = os.environ.get(
            "ORCHESTRATOR_HELM_NAMESPACE", "external-integrations"
        ).strip()
        if not name:
            return False
        ok, out = self._run_cmd(
            [
                "kubectl", "get", "ingress", name, "-n", namespace,
                "-o", "jsonpath={.spec.tls}",
            ],
            timeout=30,
        )
        return ok and bool(out.strip() and out.strip() != "null")

    async def _deploy_monitoring_dashboard(self, processor_id: str) -> bool:
        """Deploy monitoring dashboard — real helm install when configured."""
        chart = os.environ.get("ORCHESTRATOR_MONITORING_HELM_CHART", "").strip()
        if not chart:
            self.logger.warning(
                "ORCHESTRATOR_MONITORING_HELM_CHART not set; skipping"
            )
            return False
        release = os.environ.get(
            "ORCHESTRATOR_MONITORING_RELEASE", "processor-monitoring"
        ).strip()
        namespace = os.environ.get(
            "ORCHESTRATOR_HELM_NAMESPACE", "external-integrations"
        ).strip()
        ok, out = self._run_cmd(
            [
                "helm", "upgrade", "--install", release, chart,
                "-n", namespace, "--wait", "--timeout", "5m",
            ]
        )
        if not ok:
            self.logger.error(f"monitoring helm deploy failed: {out}")
        return ok

    async def _log_workflow_to_fabric(self, workflow_result: Dict[str, Any]):
        """Log workflow execution to Fabric"""
        try:
            if self.fabric_manager:
                await self.fabric_manager.invoke_chaincode(
                    channel_name="external-integrations",
                    chaincode_name="processor-diagnostic",
                    function_name="LogWorkflow",
                    args=[json.dumps(workflow_result)],
                )
        except Exception as e:
            self.logger.error(f"Failed to log workflow to Fabric: {e}")


async def main():
    """CLI entry point"""
    import argparse

    parser = argparse.ArgumentParser(
        description="Enterprise Payment Processor Orchestrator"
    )
    parser.add_argument("--processor", default="stripe", help="Payment processor")
    parser.add_argument(
        "--level",
        choices=[e.value for e in ExpertiseLevel],
        default="enterprise",
        help="Expertise level",
    )

    args = parser.parse_args()

    level = ExpertiseLevel(args.level)
    orchestrator = EnterpriseOrchestrator(expertise_level=level)

    result = await orchestrator.execute_diagnostic_workflow(args.processor)

    print(f"\n{'='*70}")
    print(f"ENTERPRISE ORCHESTRATION - {level.value.upper()} LEVEL")
    print(f"{'='*70}")
    print(f"Workflow ID: {result.get('workflow_id')}")
    print(f"Success: {result.get('success')}")
    print(f"Stages Completed: {len(result.get('stages', {}))}")
    print(f"{'='*70}\n")

    for stage_name, stage_data in result.get("stages", {}).items():
        print(f"{stage_name.upper()}: {'✓' if stage_data.get('success') else '✗'}")

    return bool(result.get("success"))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_once = os.getenv("RUN_ONCE", "").strip().lower() in ("1", "true", "yes")
    interval_seconds = int(os.getenv("DIAGNOSTIC_INTERVAL_SECONDS", "300"))

    while True:
        ok = asyncio.run(main())
        if run_once:
            sys.exit(0 if ok else 1)

        logging.info(
            "Diagnostic workflow complete; sleeping %s seconds before next cycle",
            interval_seconds,
        )
        time.sleep(interval_seconds)
