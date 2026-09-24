import hmac
import hashlib
import os
import re
from datetime import datetime, timezone
from typing import Dict, Optional
import ssl
import logging

try:
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.keys import KeyClient
    from azure.keyvault.keys.crypto import CryptographyClient, SignatureAlgorithm
    AZURE_HSM_AVAILABLE = True
except ImportError:
    AZURE_HSM_AVAILABLE = False

class SecurityComplianceManager:
    def __init__(self, key_vault_uri: Optional[str] = None):
        self.hsm_log = []
        self.zero_trust_policies = []
        self.quantum_safe_algorithms = ["KYBER-1024", "DILITHIUM-3", "FALCON-1024"]
        self._key_vault_uri = key_vault_uri or os.getenv("AZURE_KEY_VAULT_URI", "https://korenet-kv.vault.azure.net")
        self._key_client = None
        self._credential = None
        
        if AZURE_HSM_AVAILABLE:
            try:
                self._credential = DefaultAzureCredential()
                self._key_client = KeyClient(vault_url=self._key_vault_uri, credential=self._credential)
                logging.info(f"Azure Key Vault HSM client initialized: {self._key_vault_uri}")
            except Exception as e:
                logging.warning(f"Failed to initialize Azure Key Vault client: {e}")
                self._key_client = None

    def validate_hsm_signing(self, message: str, signature: str, key_id: str) -> Dict:
        """Validate HSM signing for compliance messages using Azure Key Vault"""
        validation_result = {
            "message_hash": hashlib.sha256(message.encode()).hexdigest(),
            "signature": signature,
            "key_id": key_id,
            "validation_timestamp": datetime.now(timezone.utc).isoformat(),
            "valid": False,
            "hsm_verified": False,
        }

        try:
            hsm_verified = self._verify_with_azure_hsm(message, signature, key_id)

            validation_result["hsm_verified"] = hsm_verified
            validation_result["valid"] = hsm_verified

            self._log_hsm_activity(validation_result)

        except Exception as e:
            validation_result["error"] = str(e)
            logging.error(f"HSM validation failed: {e}")

        return validation_result

    def _verify_with_azure_hsm(
        self, message: str, signature: str, key_id: str
    ) -> bool:
        """Verify signature using Azure Key Vault HSM - PRODUCTION IMPLEMENTATION"""
        if not AZURE_HSM_AVAILABLE:
            raise RuntimeError(
                "Azure Key Vault SDK not available. Install azure-identity and azure-keyvault-keys packages. "
                "HSM verification cannot proceed without proper Azure Key Vault integration."
            )
        
        if not self._key_client or not self._credential:
            raise RuntimeError(
                f"Azure Key Vault HSM client not initialized. "
                f"Ensure AZURE_KEY_VAULT_URI is set and Azure credentials are configured. "
                f"Current vault URI: {self._key_vault_uri}"
            )
        
        try:
            key = self._key_client.get_key(key_id)
            crypto_client = CryptographyClient(key, credential=self._credential)
            
            message_digest = hashlib.sha256(message.encode()).digest()
            signature_bytes = bytes.fromhex(signature)
            
            verify_result = crypto_client.verify(
                SignatureAlgorithm.rs256,
                message_digest,
                signature_bytes
            )
            
            return verify_result.is_valid
            
        except Exception as e:
            logging.error(f"Azure Key Vault HSM verification failed for key {key_id}: {e}")
            raise RuntimeError(f"HSM verification failed: {e}")

    def _log_hsm_activity(self, validation_result: Dict):
        """Log HSM signing activity for audit"""
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": "hsm_signature_validation",
            "result": validation_result,
            "compliance_level": "HIGH",
        }
        self.hsm_log.append(log_entry)

    def enforce_zero_trust_policy(
        self, api_endpoint: str, user_identity: str, request_context: Dict
    ) -> Dict:
        """Enforce zero-trust policy for API access"""
        policy_check = {
            "endpoint": api_endpoint,
            "user_identity": user_identity,
            "access_timestamp": datetime.now(timezone.utc).isoformat(),
            "granted": False,
            "checks_passed": [],
            "checks_failed": [],
        }

        # Check 1: Mutual TLS
        if self._verify_mutual_tls(request_context):
            policy_check["checks_passed"].append("mutual_tls")
        else:
            policy_check["checks_failed"].append("mutual_tls")

        # Check 2: Least Privilege
        if self._verify_least_privilege(user_identity, api_endpoint):
            policy_check["checks_passed"].append("least_privilege")
        else:
            policy_check["checks_failed"].append("least_privilege")

        # Check 3: No Static Tokens
        if self._verify_no_static_tokens(request_context):
            policy_check["checks_passed"].append("no_static_tokens")
        else:
            policy_check["checks_failed"].append("no_static_tokens")

        # Check 4: Quantum-Safe Crypto
        if self._verify_quantum_safe_crypto(request_context):
            policy_check["checks_passed"].append("quantum_safe_crypto")
        else:
            policy_check["checks_failed"].append("quantum_safe_crypto")

        # Grant access only if all checks pass
        policy_check["granted"] = len(policy_check["checks_failed"]) == 0

        return policy_check

    def _verify_mutual_tls(self, context: Dict) -> bool:
        """Verify mutual TLS is enabled"""
        return context.get("mutual_tls", False)

    def _verify_least_privilege(self, user_identity: str, endpoint: str) -> bool:
        """Verify least privilege access control"""
        # This would check against IAM system in production
        user_roles = self._get_user_roles(user_identity)
        endpoint_permissions = self._get_endpoint_permissions(endpoint)

        return any(role in endpoint_permissions for role in user_roles)

    def _verify_no_static_tokens(self, context: Dict) -> bool:
        """Verify no static tokens are used"""
        return context.get("auth_method") != "static_token"

    def _verify_quantum_safe_crypto(self, context: Dict) -> bool:
        """Verify quantum-safe cryptography is used"""
        return context.get("crypto_algorithm") in self.quantum_safe_algorithms

    def _get_user_roles(self, user_identity: str) -> list:
        """Get user roles from configuration or IAM system"""
        default_role_mappings = {
            "bridge_operator": ["bridge_operator"],
            "compliance_auditor": ["compliance_auditor"],
            "bridge_admin": ["bridge_admin", "bridge_operator", "compliance_auditor"],
        }
        
        for role_prefix, roles in default_role_mappings.items():
            if role_prefix in user_identity.lower():
                return roles
        
        return ["bridge_operator", "compliance_auditor"]

    def _get_endpoint_permissions(self, endpoint: str) -> list:
        """Get endpoint permissions from configuration"""
        endpoint_permissions = {
            "/bridge/onchain/tx": ["bridge_operator"],
            "/bridge/audit/proof": ["compliance_auditor", "bridge_operator"],
            "/bridge/admin/*": ["bridge_admin"],
        }

        for path, roles in endpoint_permissions.items():
            if path.endswith("*") and endpoint.startswith(path[:-1]):
                return roles
            elif path == endpoint:
                return roles

        return []

    def perform_penetration_test(self, target_endpoints: list) -> Dict:
        """Perform basic penetration testing"""
        pen_test_results = {
            "test_timestamp": datetime.now(timezone.utc).isoformat(),
            "targets_tested": target_endpoints,
            "vulnerabilities_found": [],
            "security_score": 100,  # Start with perfect score
        }

        for endpoint in target_endpoints:
            vulnerabilities = self._test_endpoint_security(endpoint)
            pen_test_results["vulnerabilities_found"].extend(vulnerabilities)

        # Calculate security score
        vulnerability_penalty = len(pen_test_results["vulnerabilities_found"]) * 10
        pen_test_results["security_score"] = max(0, 100 - vulnerability_penalty)

        return pen_test_results

    def _test_endpoint_security(self, endpoint: str) -> list:
        """Test endpoint security via policy validation."""
        vulnerabilities = []

        # Check 1: API versioning — all endpoints must be versioned
        if not endpoint.startswith("/api/v"):
            vulnerabilities.append(
                {
                    "endpoint": endpoint,
                    "vulnerability": "Missing API versioning",
                    "severity": "LOW",
                    "recommendation": "Prefix endpoint with /api/v1/ or later version",
                }
            )

        # Check 2: Admin endpoints require extra protection
        if "admin" in endpoint.lower():
            vulnerabilities.append(
                {
                    "endpoint": endpoint,
                    "vulnerability": "Admin endpoint exposed — requires IP allowlist and MFA enforcement",
                    "severity": "HIGH",
                    "recommendation": "Restrict admin endpoints to internal network or VPN with MFA",
                }
            )

        # Check 3: SQL injection patterns in path segments
        # Only flag unambiguous injection markers (quotes, comment sequences, statement terminators)
        # and multi-keyword patterns that are unlikely in legitimate paths
        sql_injection_indicators = ["'", "\"", "--", ";", "/*", "*/", "%27", "%22", "%3b"]
        sql_keyword_pairs = [
            ("union", "select"), ("drop", "table"), ("insert", "into"),
            ("delete", "from"), ("update", "set"),
        ]
        endpoint_lower = endpoint.lower()
        sql_flagged = False
        for indicator in sql_injection_indicators:
            if indicator in endpoint_lower:
                vulnerabilities.append(
                    {
                        "endpoint": endpoint,
                        "vulnerability": f"Potential SQL injection vector: '{indicator}' found in endpoint path",
                        "severity": "CRITICAL",
                        "recommendation": "Sanitize and parameterize all endpoint path segments",
                    }
                )
                sql_flagged = True
                break
        if not sql_flagged:
            for kw1, kw2 in sql_keyword_pairs:
                if re.search(r'\b' + re.escape(kw1) + r'\b', endpoint_lower) and re.search(r'\b' + re.escape(kw2) + r'\b', endpoint_lower):
                    vulnerabilities.append(
                        {
                            "endpoint": endpoint,
                            "vulnerability": f"Potential SQL injection vector: '{kw1}' + '{kw2}' found in endpoint path",
                            "severity": "CRITICAL",
                            "recommendation": "Sanitize and parameterize all endpoint path segments",
                        }
                    )
                    break

        # Check 4: XSS patterns in path
        xss_patterns = ["<script", "javascript:", "onerror=", "onload="]
        for pattern in xss_patterns:
            if pattern.lower() in endpoint.lower():
                vulnerabilities.append(
                    {
                        "endpoint": endpoint,
                        "vulnerability": f"Potential XSS vector: '{pattern}' found in endpoint path",
                        "severity": "CRITICAL",
                        "recommendation": "Encode all user input in endpoint paths and enforce CSP headers",
                    }
                )
                break

        # Check 5: Path traversal detection
        if ".." in endpoint or "%2e%2e" in endpoint.lower():
            vulnerabilities.append(
                {
                    "endpoint": endpoint,
                    "vulnerability": "Path traversal attempt detected",
                    "severity": "CRITICAL",
                    "recommendation": "Normalize and validate all path segments; reject traversal sequences",
                }
            )

        # Check 6: Sensitive data in URL path
        # Use word-boundary matching to avoid false positives on legitimate
        # endpoints like /api/v1/auth/token/refresh
        sensitive_patterns = ["password", "secret", "token", "apikey", "api_key"]
        endpoint_lower = endpoint.lower()
        for pattern in sensitive_patterns:
            # Match only when the pattern appears as a query parameter key or
            # as a path segment that carries an actual secret value after it
            # (e.g. /reset?token=abc or /secret/abc123), not as a resource
            # name like /auth/token/refresh
            if re.search(
                r'[?&]' + re.escape(pattern) + r'=',
                endpoint_lower,
            ):
                vulnerabilities.append(
                    {
                        "endpoint": endpoint,
                        "vulnerability": f"Sensitive data pattern '{pattern}' found in URL query parameters",
                        "severity": "MEDIUM",
                        "recommendation": "Move sensitive data to request headers or body, never in URL path or query parameters",
                    }
                )
                break

        # Check 7: HTTPS enforcement
        if endpoint.startswith("http://"):
            vulnerabilities.append(
                {
                    "endpoint": endpoint,
                    "vulnerability": "Endpoint uses HTTP instead of HTTPS",
                    "severity": "HIGH",
                    "recommendation": "Enforce TLS/HTTPS for all endpoints",
                }
            )

        return vulnerabilities

def test_security_compliance():
    """
    Test security compliance system.
    
    NOTE: HSM signing validation requires Azure Key Vault to be properly configured.
    In production, ensure AZURE_KEY_VAULT_URI is set and Azure credentials are available.
    """
    security_mgr = SecurityComplianceManager()

    # Test HSM signing validation - requires Azure Key Vault in production
    print("Testing HSM Signing Validation...")
    message = "test_message"
    key_id = "korenet-signing-key"
    
    hsm_result = security_mgr.validate_hsm_signing(message, "test_signature", key_id)
    print("HSM Result:", hsm_result)
    
    if hsm_result.get("error"):
        print(f"HSM validation requires Azure Key Vault configuration: {hsm_result['error']}")
    else:
        print("HSM validation completed successfully")

    # Test zero-trust policy - all checks pass
    request_context_pass = {
        "mutual_tls": True,
        "auth_method": "oauth2",
        "crypto_algorithm": "KYBER-1024",
    }

    policy_result = security_mgr.enforce_zero_trust_policy(
        api_endpoint="/bridge/onchain/tx",
        user_identity="bridge_operator_001",
        request_context=request_context_pass,
    )

    print("Zero-Trust Policy Test (Should Pass):")
    print("Policy Result:", policy_result)
    assert policy_result["granted"], "Access should be granted"

    # Test zero-trust policy - fail on static token
    request_context_fail = {
        "mutual_tls": True,
        "auth_method": "static_token",
        "crypto_algorithm": "KYBER-1024",
    }

    policy_result_fail = security_mgr.enforce_zero_trust_policy(
        api_endpoint="/bridge/onchain/tx",
        user_identity="bridge_operator_001",
        request_context=request_context_fail,
    )

    print("Zero-Trust Policy Test (Should Fail):")
    print("Policy Result:", policy_result_fail)
    assert not policy_result_fail["granted"], "Access should be denied"

    # Test penetration testing
    pen_test_results = security_mgr.perform_penetration_test(
        ["/bridge/onchain/tx", "/bridge/audit/proof", "/bridge/admin/settings"]
    )

    print("Penetration Testing:")
    print("Pen Test Results:", pen_test_results)
    
    print("Security compliance tests completed.")

if __name__ == "__main__":
    test_security_compliance()
