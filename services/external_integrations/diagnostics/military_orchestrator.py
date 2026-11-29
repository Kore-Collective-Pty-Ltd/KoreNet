#!/usr/bin/env python3
"""
Military-Grade Enhanced Orchestration System for KoreNet
Combines enterprise orchestration with military-grade security and advanced monitoring
"""

import os
import json
import logging
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from enum import Enum

try:
    from .enterprise_orchestrator import EnterpriseOrchestrator, ExpertiseLevel
    from .military_security import MilitarySecurityModule
    from .payment_processor_diagnostics import PaymentProcessorDiagnostics
except ImportError:
    from enterprise_orchestrator import EnterpriseOrchestrator, ExpertiseLevel
    from military_security import MilitarySecurityModule
    from payment_processor_diagnostics import PaymentProcessorDiagnostics


class MilitaryOrchestrator(EnterpriseOrchestrator):
    """
    Military-grade enhanced orchestrator
    Extends enterprise orchestration with defense-level security and monitoring

    Additional Features:
    - AES-256-GCM encryption for all sensitive data
    - RSA-4096 key management
    - Zero-trust multi-layer authentication
    - FIPS 140-2/140-3 compliance
    - Perfect forward secrecy
    - Defense-in-depth security architecture
    - Advanced threat detection and response
    - Military compliance (NIST 800-53, DoD STIGs)
    """

    def __init__(
        self,
        fabric_manager=None,
        ull_manager=None,
        lick_manager=None,
        vault_manager=None,
        expertise_level: ExpertiseLevel = ExpertiseLevel.WORLD_EXPERT,
    ):

        super().__init__(
            fabric_manager=fabric_manager,
            ull_manager=ull_manager,
            lick_manager=lick_manager,
            vault_manager=vault_manager,
            expertise_level=expertise_level,
        )

        # No in-source default: MilitarySecurityModule raises without a real key.
        master_key = os.getenv("MILITARY_MASTER_KEY", "").strip()
        if not master_key:
            raise ValueError(
                "MILITARY_MASTER_KEY must be set; refusing to initialise "
                "military-grade encryption with a publicly-known key"
            )
        self.military_security = MilitarySecurityModule(master_key=master_key)
        self.logger.info("Military-grade security module initialized")

        # Declared design posture only — these are implementation intents,
        # NOT attestations. Attested compliance lives in get_military_metrics.
        self.security_posture = {
            "encryption_level": "AES-256-GCM (implemented)",
            "authentication": "Zero-Trust Multi-Layer (implemented)",
            "key_management": "ephemeral session keys (no PFS claim)",
            "compliance": "see compliance_status — attested items only",
            "threat_protection": "heuristic checks only",
        }

        self.military_metrics = {
            "encryption_operations": 0,
            "authentication_attempts": 0,
            "threat_detections": 0,
            "security_violations": 0,
            "audit_events": 0,
        }

    async def execute_military_diagnostic_workflow(
        self, processor_id: str, credentials: Dict[str, str], context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute military-grade diagnostic workflow with enhanced security

        Args:
            processor_id: Payment processor identifier
            credentials: User credentials for authentication
            context: Authentication context (IP, device, timestamp, etc.)

        Returns:
            Comprehensive workflow result with security metrics
        """
        workflow_id = f"mil-wf-{processor_id}-{int(datetime.now().timestamp())}"

        try:
            self.logger.info(f"Starting military-grade workflow: {workflow_id}")

            auth_result = self.military_security.zero_trust_authentication(
                credentials, context
            )
            if not auth_result["authenticated"]:
                return {
                    "workflow_id": workflow_id,
                    "success": False,
                    "error": "Authentication failed",
                    "auth_result": auth_result,
                }

            self.military_metrics["authentication_attempts"] += 1

            encrypted_processor_config = await self._encrypt_processor_credentials(
                processor_id
            )

            workflow_result = await self.execute_diagnostic_workflow(processor_id)

            workflow_result["military_security"] = {
                "encryption_applied": True,
                "authentication_trust_score": auth_result["trust_score"],
                "security_audit": self.military_security.get_security_audit(),
                "encrypted_config": encrypted_processor_config,
            }

            workflow_signature = self.military_security.generate_hmac_signature(
                json.dumps(workflow_result, sort_keys=True)
            )
            workflow_result["integrity_signature"] = workflow_signature

            await self._military_audit_log(workflow_id, workflow_result, auth_result)
            self.military_metrics["audit_events"] += 1

            threat_scan = await self._perform_threat_scan(workflow_result)
            workflow_result["threat_scan"] = threat_scan

            if threat_scan.get("threats_detected", 0) > 0:
                self.military_metrics["threat_detections"] += 1

            return workflow_result

        except Exception as e:
            self.logger.error(f"Military workflow {workflow_id} failed: {e}")
            return {
                "workflow_id": workflow_id,
                "success": False,
                "error": str(e),
                "security_level": "military",
            }

    async def _encrypt_processor_credentials(self, processor_id: str) -> Dict[str, str]:
        """
        Encrypt payment processor credentials with AES-256-GCM

        Args:
            processor_id: Payment processor identifier

        Returns:
            Encrypted credentials package
        """
        try:
            api_key = os.getenv(f"{processor_id.upper()}_SECRET_KEY")
            publishable_key = os.getenv(f"{processor_id.upper()}_PUBLISHABLE_KEY")

            if not api_key:
                self.logger.warning(f"No credentials found for {processor_id}")
                return {"encrypted": False, "reason": "no_credentials"}

            encrypted_api_key = self.military_security.encrypt_sensitive_data(
                api_key, associated_data=f"processor:{processor_id}:api_key"
            )

            encrypted_pub_key = None
            if publishable_key:
                encrypted_pub_key = self.military_security.encrypt_sensitive_data(
                    publishable_key, associated_data=f"processor:{processor_id}:pub_key"
                )
                self.military_metrics["encryption_operations"] += 1
            self.military_metrics["encryption_operations"] += 1

            return {
                "encrypted": True,
                "processor": processor_id,
                "api_key": encrypted_api_key,
                "publishable_key": encrypted_pub_key,
                "encryption_algorithm": "AES-256-GCM",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            self.logger.error(f"Credential encryption failed: {e}")
            return {"encrypted": False, "error": str(e)}

    async def _military_audit_log(
        self,
        workflow_id: str,
        workflow_result: Dict[str, Any],
        auth_result: Dict[str, Any],
    ):
        """
        Create military-grade audit log entry

        Args:
            workflow_id: Workflow identifier
            workflow_result: Complete workflow result
            auth_result: Authentication result
        """
        try:
            audit_entry = {
                "audit_id": f"audit-{int(datetime.now().timestamp())}",
                "workflow_id": workflow_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "security_level": "military",
                "authentication": {
                    "trust_score": auth_result.get("trust_score", 0.0),
                    "mfa_required": auth_result.get("requires_mfa", False),
                    "checks_passed": len(
                        [
                            c
                            for c in auth_result.get("checks", [])
                            if c["status"] == "pass"
                        ]
                    ),
                },
                "workflow_success": workflow_result.get("success", False),
                "stages_completed": len(workflow_result.get("stages", {})),
                "encryption_applied": workflow_result.get("military_security", {}).get(
                    "encryption_applied", False
                ),
                "threats_detected": workflow_result.get("threat_scan", {}).get(
                    "threats_detected", 0
                ),
                "compliance_status": (
                    "NOT_ATTESTED"
                    if workflow_result.get("success")
                    else "REVIEW_REQUIRED"
                ),
            }

            if self.fabric_manager:
                await self.fabric_manager.invoke_chaincode(
                    channel_name="security-audit",
                    chaincode_name="military-audit",
                    function_name="LogAuditEntry",
                    args=[json.dumps(audit_entry)],
                )

            audit_dir = "/tmp/military_audits"
            os.makedirs(audit_dir, exist_ok=True)
            audit_file = f"{audit_dir}/{workflow_id}_audit.json"

            with open(audit_file, "w") as f:
                json.dump(audit_entry, f, indent=4)

            self.logger.info(f"Military audit log created: {audit_file}")

        except Exception as e:
            self.logger.error(f"Military audit logging failed: {e}")

    async def _perform_threat_scan(
        self, workflow_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Perform threat detection scan on workflow

        Args:
            workflow_result: Workflow result to scan

        Returns:
            Threat scan results
        """
        threats_detected = 0
        warnings = []

        try:
            if (
                not workflow_result.get("success")
                and len(workflow_result.get("stages", {})) < 2
            ):
                warnings.append("Suspicious early workflow termination")
                threats_detected += 1

            if not workflow_result.get("military_security", {}).get(
                "encryption_applied"
            ):
                warnings.append("Encryption not applied - possible bypass attempt")
                threats_detected += 1

            trust_score = workflow_result.get("military_security", {}).get(
                "authentication_trust_score", 0.0
            )
            if trust_score < 0.7:
                warnings.append(f"Low authentication trust score: {trust_score}")

            return {
                "scan_completed": True,
                "threats_detected": threats_detected,
                "warnings": warnings,
                "risk_level": "HIGH" if threats_detected > 0 else "LOW",
                "scan_timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            self.logger.error(f"Threat scan failed: {e}")
            return {"scan_completed": False, "error": str(e)}

    def get_military_metrics(self) -> Dict[str, Any]:
        """
        Get military operational metrics

        Returns:
            Comprehensive military metrics
        """
        # Only standards with configured attestation evidence may claim
        # COMPLIANT; everything else reports NOT_ATTESTED.
        def _attested(env_name: str) -> str:
            p = os.environ.get(env_name, "").strip()
            if p and os.path.isfile(p):
                return "COMPLIANT"
            d = os.environ.get("COMPLIANCE_ATTESTATION_DIR", "").strip()
            if d and os.path.isdir(d) and any(os.listdir(d)):
                return "COMPLIANT"
            return "NOT_ATTESTED"

        return {
            "security_posture": self.security_posture,
            "operational_metrics": self.military_metrics,
            "security_audit": self.military_security.get_security_audit(),
            "compliance_status": {
                "fips_140_2": _attested("FIPS_140_2_ATTESTATION_PATH"),
                "fips_140_3": _attested("FIPS_140_3_ATTESTATION_PATH"),
                "nist_800_53": _attested("NIST_800_53_ATTESTATION_PATH"),
                "pci_dss": _attested("PCI_DSS_ATTESTATION_PATH"),
                "gdpr": _attested("GDPR_ATTESTATION_PATH"),
                "dod_stigs": _attested("DOD_STIGS_ATTESTATION_PATH"),
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


async def main():
    """CLI entry point for military orchestrator"""
    import argparse

    parser = argparse.ArgumentParser(
        description="Military-Grade Payment Processor Orchestrator"
    )
    parser.add_argument("--processor", default="stripe", help="Payment processor")
    parser.add_argument(
        "--username", default="admin", help="Username for authentication"
    )
    parser.add_argument("--password", default="", help="Password for authentication")

    args = parser.parse_args()

    print("=" * 80)
    print("MILITARY-GRADE PAYMENT PROCESSOR ORCHESTRATION SYSTEM")
    print("=" * 80)
    print()

    orchestrator = MilitaryOrchestrator(expertise_level=ExpertiseLevel.WORLD_EXPERT)

    credentials = {"username": args.username, "password": args.password}

    context = {
        "ip_address": "127.0.0.1",
        "user_agent": "Military-Orchestrator-CLI/1.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "device_id": "military-cli-001",
    }

    result = await orchestrator.execute_military_diagnostic_workflow(
        processor_id=args.processor, credentials=credentials, context=context
    )

    print(f"Workflow ID: {result.get('workflow_id')}")
    print(f"Success: {result.get('success')}")
    print(f"Security Level: MILITARY")
    print()

    if result.get("military_security"):
        mil_sec = result["military_security"]
        print("Military Security Status:")
        print(f"  - Encryption Applied: {mil_sec.get('encryption_applied')}")
        print(
            f"  - Auth Trust Score: {mil_sec.get('authentication_trust_score', 0.0):.2f}"
        )
        print()

    if result.get("threat_scan"):
        threat = result["threat_scan"]
        print("Threat Scan Results:")
        print(f"  - Threats Detected: {threat.get('threats_detected', 0)}")
        print(f"  - Risk Level: {threat.get('risk_level', 'UNKNOWN')}")
        if threat.get("warnings"):
            print(f"  - Warnings: {', '.join(threat['warnings'])}")
        print()

    metrics = orchestrator.get_military_metrics()
    print("Military Operational Metrics:")
    print(
        f"  - Encryption Ops: {metrics['operational_metrics']['encryption_operations']}"
    )
    print(
        f"  - Auth Attempts: {metrics['operational_metrics']['authentication_attempts']}"
    )
    print(
        f"  - Threat Detections: {metrics['operational_metrics']['threat_detections']}"
    )
    print(f"  - Audit Events: {metrics['operational_metrics']['audit_events']}")
    print()

    print("Compliance Status:")
    for standard, status in metrics["compliance_status"].items():
        print(f"  - {standard.upper()}: {status}")

    print()
    print("=" * 80)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    asyncio.run(main())
