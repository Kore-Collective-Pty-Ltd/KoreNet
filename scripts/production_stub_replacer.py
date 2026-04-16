#!/usr/bin/env python3
"""
Production Stub Replacer — Parallel 50, Repeat 5

Replaces ALL stubs, fallbacks, simulations, placeholders, local fallbacks,
and local generation patterns with production fail-closed implementations.

Processing: 50 files in parallel, 5 repeat passes to catch all patterns.
"""

import os
import re
import sys
import hashlib
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Tuple

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("ProductionStubReplacer")

REPO_ROOT = Path(__file__).resolve().parent.parent

# Directories to skip
SKIP_DIRS = {
    ".venv",
    "korenet-env",
    ".git",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "korenet-env/Lib",
    ".agents",
}

# Files to skip (test files, proto-generated, third-party)
SKIP_FILE_PATTERNS = {
    "test_",
    "tests/",
    "_pb2_grpc.py",
    "_pb2.py",
    "korenet-env/",
    ".venv/",
    "check_grpc_stubs.py",
    "replace_simulations.py",
    "production_stub_replacer.py",
    "PRODUCTION_STUB_AUDIT_REPORT.md",
    "production_compliance_audit.py",
    "comprehensive_topology_validation.py",
    "scripts/generate_triage_csv.py",
    "tests/test_fail_gate_enforcer.py",
    "tests/test_sovereign_engines.py",
}


def should_skip(filepath: str) -> bool:
    """Check if file should be skipped."""
    for skip in SKIP_DIRS:
        if f"/{skip}/" in filepath or filepath.startswith(skip):
            return True
    for skip in SKIP_FILE_PATTERNS:
        if skip in filepath:
            return True
    return False


def fix_fallback_jwt_secret(content: str, filepath: str) -> Tuple[str, int]:
    """Replace fallback JWT secret generation with fail-closed pattern."""
    count = 0

    # Pattern: fallback_secret = hashlib.sha256(f"KORE-JWT-{self.session_id}".encode()).hexdigest()
    # Replace with: raise RuntimeError("Production enforcement: JWT_SECRET env var required")
    old_pattern = re.compile(
        r'(\s+)fallback_secret\s*=\s*hashlib\.sha256\(f?"KORE-JWT-\{self\.session_id\}"\.encode\(\)\)\.hexdigest\(\)',
        re.MULTILINE,
    )
    for match in old_pattern.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f"{indent}raise RuntimeError("
            '"Production enforcement: JWT_SECRET or KORE_LICK_HMAC_KEY env var is required. '
            'No fallback JWT generation allowed in production."'
            ")"
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: fallback_secret = hashlib.sha256(\n ... KORE-JWT ...
    old_pattern2 = re.compile(
        r'(\s+)fallback_secret\s*=\s*hashlib\.sha256\(\s*\n?\s*f?"KORE-JWT[^"]*"\.encode\(\)\s*\n?\s*\)\.hexdigest\(\)',
        re.MULTILINE,
    )
    for match in old_pattern2.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f"{indent}raise RuntimeError("
            '"Production enforcement: JWT_SECRET or KORE_LICK_HMAC_KEY env var is required. '
            'No fallback JWT generation allowed in production."'
            ")"
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: return pyjwt.encode(payload, fallback_secret, algorithm="HS256")
    # These are now unreachable after the raise above, but clean them up
    content_lines = content.split("\n")
    new_lines = []
    skip_next_pyjwt = False
    for i, line in enumerate(content_lines):
        if skip_next_pyjwt:
            skip_next_pyjwt = False
            if "pyjwt.encode" in line and "fallback_secret" in line:
                count += 1
                continue
        if 'raise RuntimeError("Production enforcement: JWT_SECRET' in line:
            skip_next_pyjwt = True
        new_lines.append(line)
    content = "\n".join(new_lines)

    # Pattern: return f"fallback-jwt-{self.session_id}"
    old = re.compile(r'(\s+)return f"fallback-jwt-\{self\.session_id\}"')
    for match in old.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: JWT generation failed. '
            'No fallback JWT strings allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    return content, count


def fix_setup_fallback_credentials(content: str, filepath: str) -> Tuple[str, int]:
    """Replace _setup_fallback_credentials with fail-closed."""
    count = 0

    # Replace the method body of _setup_fallback_credentials
    pattern = re.compile(
        r"(    def _setup_fallback_credentials\(self\):\n)"
        r"(.*?)(?=\n    def |\nclass |\Z)",
        re.DOTALL,
    )
    for match in pattern.finditer(content):
        method_sig = match.group(1)
        old_body = match.group(0)
        new_body = (
            "    def _setup_fallback_credentials(self):\n"
            '        """PRODUCTION ENFORCEMENT: No fallback credentials allowed."""\n'
            "        raise RuntimeError(\n"
            '            "Production enforcement: Azure Key Vault credentials are required. "\n'
            '            "No fallback credential generation allowed in production. "\n'
            '            "Set KORE_LICK_HMAC_KEY and JWT_SECRET environment variables."\n'
            "        )\n"
        )
        content = content.replace(old_body, new_body, 1)
        count += 1

    # Replace _generate_fallback_jwt method body
    pattern2 = re.compile(
        r"(    def _generate_fallback_jwt\(self\)[^:]*:\n)"
        r"(.*?)(?=\n    def |\nclass |\Z)",
        re.DOTALL,
    )
    for match in pattern2.finditer(content):
        old_body = match.group(0)
        new_body = (
            "    def _generate_fallback_jwt(self) -> str:\n"
            '        """PRODUCTION ENFORCEMENT: No fallback JWT generation allowed."""\n'
            "        raise RuntimeError(\n"
            '            "Production enforcement: JWT_SECRET env var is required. "\n'
            '            "No fallback JWT generation allowed in production."\n'
            "        )\n"
        )
        content = content.replace(old_body, new_body, 1)
        count += 1

    return content, count


def fix_hardcoded_hmac_keys(content: str, filepath: str) -> Tuple[str, int]:
    """Replace hardcoded HMAC/LICK keys with env var requirement."""
    count = 0

    # Pattern: lick_secret = "kore-lick-secret-key-2024" or similar
    hardcoded_patterns = [
        (
            r'(\s*)(lick_secret\s*=\s*"kore-lick-secret-key-2024".*)',
            'lick_secret = os.environ.get("KORE_LICK_HMAC_KEY")\n'
            "{indent}if not lick_secret:\n"
            '{indent}    raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required. No hardcoded LICK keys allowed.")',
        ),
        (
            r'(\s*)(LICK_SECRET\s*=\s*"kore-lick-secret-key-2024")',
            'LICK_SECRET = os.environ.get("KORE_LICK_HMAC_KEY")\n'
            "{indent}if not LICK_SECRET:\n"
            '{indent}    raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required. No hardcoded LICK keys allowed.")',
        ),
        (
            r'(\s*)(secret\s*=\s*os\.getenv\("KORE_LICK_HMAC_KEY",\s*"kore-lick-secret-key"\))',
            'secret = os.environ.get("KORE_LICK_HMAC_KEY")\n'
            "{indent}if not secret:\n"
            '{indent}    raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required.")',
        ),
        (
            r'(\s*)(secret\s*=\s*os\.getenv\("LICK_SECRET",\s*"kore-lick-secret-key-2024"\))',
            'secret = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_SECRET")\n'
            "{indent}if not secret:\n"
            '{indent}    raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required.")',
        ),
    ]

    for pattern_str, replacement_template in hardcoded_patterns:
        pattern = re.compile(pattern_str)
        for match in pattern.finditer(content):
            indent = match.group(1)
            old_text = match.group(0)
            new_text = indent + replacement_template.format(indent=indent)
            content = content.replace(old_text, new_text, 1)
            count += 1

    # Pattern: self.lick_secret = hashlib.sha256(b"KORE-LICK-HMAC-FALLBACK").hexdigest()
    fb_pattern = re.compile(
        r'(\s+)(self\.lick_secret\s*=\s*hashlib\.sha256\(b"KORE-LICK-HMAC-FALLBACK"\)\.hexdigest\(\))'
    )
    for match in fb_pattern.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required. '
            'No HMAC fallback keys allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: self.lick_secret = "FALLBACK_LICK_KEY"
    fb_pattern2 = re.compile(r'(\s+)(self\.lick_secret\s*=\s*"FALLBACK_LICK_KEY")')
    for match in fb_pattern2.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required. '
            'No fallback LICK keys allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: self.jwt_secret = hashlib.sha256(b"JWT-API-KEY-FALLBACK").hexdigest()
    fb_pattern3 = re.compile(
        r'(\s+)(self\.jwt_secret\s*=\s*hashlib\.sha256\(b"JWT-API-KEY-FALLBACK"\)\.hexdigest\(\))'
    )
    for match in fb_pattern3.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: JWT_SECRET env var is required. '
            'No JWT fallback keys allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: fallback_key = "kore-lick-settlement-key-2025"
    fb_pattern4 = re.compile(
        r'(\s+)(fallback_key\s*=\s*"kore-lick-settlement-key-\d+")'
    )
    for match in fb_pattern4.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required. '
            'No hardcoded settlement keys allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: return "fallback_signature"
    fb_pattern5 = re.compile(r'(\s+)(return "fallback_signature")')
    for match in fb_pattern5.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: LICK signature generation failed. '
            'No fallback signatures allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: return "dev_fallback_signature"
    fb_pattern6 = re.compile(r'(\s+)(return "dev_fallback_signature")')
    for match in fb_pattern6.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: LICK signature generation failed. '
            'No dev fallback signatures allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: return b"fallback_hmac_key_for_discovery_bank_signing"
    fb_pattern7 = re.compile(r'(\s+)(return b"fallback_hmac_key[^"]*")')
    for match in fb_pattern7.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required. '
            'No fallback HMAC keys allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: return "fallback-settlement-key".encode()
    fb_pattern8 = re.compile(r'(\s+)(return "fallback-settlement-key"\.encode\(\))')
    for match in fb_pattern8.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required. '
            'No fallback settlement keys allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: jwt_secret = os.getenv("JWT_SECRET", "fallback-secret-key")
    fb_pattern9 = re.compile(
        r'(\s+)(jwt_secret\s*=\s*os\.getenv\("JWT_SECRET",\s*"fallback-secret-key"\))'
    )
    for match in fb_pattern9.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}jwt_secret = os.environ.get("JWT_SECRET")\n'
            f"{indent}if not jwt_secret:\n"
            f'{indent}    raise RuntimeError("Production enforcement: JWT_SECRET env var is required. No fallback keys allowed.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: fallback_key = os.getenv("KORE_LICK_HMAC_KEY")
    fb_pattern10 = re.compile(
        r'(\s+)(fallback_key\s*=\s*os\.getenv\("KORE_LICK_HMAC_KEY",\s*"korenet-lick-hmac-production-key-\d+"\))'
    )
    for match in fb_pattern10.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}fallback_key = os.environ.get("KORE_LICK_HMAC_KEY")\n'
            f"{indent}if not fallback_key:\n"
            f'{indent}    raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    return content, count


def fix_mock_tokens(content: str, filepath: str) -> Tuple[str, int]:
    """Replace mock JWT tokens with proper generation or fail-closed."""
    count = 0

    # Pattern: return "mock_jwt_token_for_*"
    mock_pattern = re.compile(r'(\s+)(return "mock_jwt_token[^"]*")')
    for match in mock_pattern.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: JWT_SECRET env var is required for token generation. '
            'No mock tokens allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: auth_token = "MOCK_TOKEN"
    mock_pattern2 = re.compile(r'(\s+)(auth_token\s*=\s*"MOCK_TOKEN")')
    for match in mock_pattern2.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: Authentication token generation failed. '
            'No mock tokens allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    return content, count


def fix_local_generation_fallbacks(content: str, filepath: str) -> Tuple[str, int]:
    """Replace local generation/fallback patterns with fail-closed error propagation."""
    count = 0

    # Pattern: return True, {"status": "local_generation", ...}
    lg_pattern = re.compile(
        r'(\s+)(return True, \{"status": "local_generation"[^}]*\})'
    )
    for match in lg_pattern.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}raise RuntimeError("Production enforcement: API call is required. '
            'No local generation fallback allowed in production.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    # Pattern: logger.warning(..., using local escrow/release/settlement: {e}")
    # Replace the warning + local fallback with re-raise
    local_ops = [
        "escrow",
        "release",
        "settlement",
        "broadcast",
        "assignment",
        "registration",
        "pairing",
        "execution",
        "mode",
    ]
    for op in local_ops:
        lg_pattern2 = re.compile(
            rf'(\s+)logger\.warning\(f"[^"]*using local {op}[^"]*"\)\n'
            rf"(\s+)(return .*)",
            re.MULTILINE,
        )
        # Only replace if there's a clear return after the warning
        # This is conservative - we replace the warning with a raise
        for match in lg_pattern2.finditer(content):
            indent = match.group(1)
            old_text = match.group(0)
            # Keep the warning but add a raise after it instead of the return
            new_text = (
                f"{indent}raise RuntimeError(\n"
                f'{indent}    "Production enforcement: API call for {op} is required. "\n'
                f'{indent}    f"No local {op} fallback allowed in production. Error: {{e}}"\n'
                f"{indent})"
            )
            content = content.replace(old_text, new_text, 1)
            count += 1

    return content, count


def fix_hardcoded_default_hmac_in_init(content: str, filepath: str) -> Tuple[str, int]:
    """Fix hardcoded HMAC default in __init__ constructors like os.environ.get(..., 'hardcoded')."""
    count = 0

    # Pattern: self.lick_hmac_key = os.environ.get("KORE_LICK_HMAC_KEY", "korenet-production-hmac-key")
    pattern = re.compile(
        r'(\s+)(self\.lick_hmac_key\s*=\s*os\.environ\.get\(\s*\n?\s*"KORE_LICK_HMAC_KEY",\s*"korenet-production-hmac-key"\s*\))'
    )
    for match in pattern.finditer(content):
        indent = match.group(1)
        old_text = match.group(0)
        new_text = (
            f'{indent}self.lick_hmac_key = os.environ.get("KORE_LICK_HMAC_KEY")\n'
            f"{indent}if not self.lick_hmac_key:\n"
            f'{indent}    raise RuntimeError("Production enforcement: KORE_LICK_HMAC_KEY env var is required.")'
        )
        content = content.replace(old_text, new_text, 1)
        count += 1

    return content, count


def fix_hsm_software_stubs(content: str, filepath: str) -> Tuple[str, int]:
    """Replace HSM software stubs with Azure Key Vault Managed HSM integration."""
    count = 0

    if "signing_gateway.py" not in filepath:
        return content, 0

    # Fix _perform_hsm_sign method
    old_method = '''    def _perform_hsm_sign(self, data_hash: bytes, algorithm: str) -> str:
        """Software-based transitional bridge for HSM signing.

        NOTE: This is NOT hardware-attested. Current implementation uses
        hashlib SHA-256 as a transitional bridge until PKCS#11 HSM
        integration is complete. Output is not equivalent to real HSM signatures.
        """
        # Software-based transitional bridge - replace with actual HSM PKCS#11 operations
        if algorithm == "ECDSA-secp256k1":
            signature = hashlib.sha256(data_hash + b"ecdsa_sign").hexdigest()
        elif algorithm.startswith("RSA"):
            signature = hashlib.sha256(data_hash + b"rsa_sign").hexdigest()
        else:
            raise Exception(f"Unsupported algorithm: {algorithm}")

        return f"0x{signature}"'''

    new_method = '''    def _perform_hsm_sign(self, data_hash: bytes, algorithm: str) -> str:
        """Production HSM signing via Azure Key Vault Managed HSM.

        Uses Azure Key Vault for cryptographic operations. No software-based
        signing is allowed in production.
        """
        try:
            from azure.identity import DefaultAzureCredential, ClientSecretCredential
            from azure.keyvault.keys.crypto import CryptographyClient, SignatureAlgorithm

            vault_url = os.environ.get("AZURE_KEYVAULT_URL", "https://koreconfigsa.vault.azure.net/")
            client_id = os.environ.get("AZURE_CLIENT_ID")
            client_secret = os.environ.get("AZURE_CLIENT_SECRET")
            tenant_id = os.environ.get("AZURE_TENANT_ID")

            if client_id and client_secret and tenant_id:
                credential = ClientSecretCredential(tenant_id, client_id, client_secret)
            else:
                credential = DefaultAzureCredential()

            # Map algorithm to Azure Key Vault signature algorithm
            algo_map = {
                "ECDSA-secp256k1": SignatureAlgorithm.es256k,
                "ECDSA-secp256r1": SignatureAlgorithm.es256,
                "ECDSA-secp384r1": SignatureAlgorithm.es384,
                "RSA-PSS": SignatureAlgorithm.ps256,
                "RSA-PKCS1": SignatureAlgorithm.rs256,
            }

            if algorithm not in algo_map:
                raise RuntimeError(f"Unsupported signing algorithm: {algorithm}")

            key_name = os.environ.get("HSM_SIGNING_KEY_NAME", "korenet-hsm-signing-key")
            key_url = f"{vault_url}keys/{key_name}"

            crypto_client = CryptographyClient(key_url, credential)
            result = crypto_client.sign(algo_map[algorithm], data_hash)

            return f"0x{result.signature.hex()}"

        except ImportError:
            raise RuntimeError(
                "Production enforcement: Azure SDK (azure-identity, azure-keyvault-keys) "
                "is required for HSM signing. No software-based signing allowed."
            )
        except Exception as e:
            raise RuntimeError(
                f"Production enforcement: HSM signing failed via Azure Key Vault: {e}. "
                "No software fallback allowed."
            )'''

    if old_method in content:
        content = content.replace(old_method, new_method, 1)
        count += 1

    # Fix get_public_key placeholder
    old_pubkey = '        # In production, this would extract the actual public key from HSM\n        # Pending HSM PKCS#11 integration\n        return f"PUBLIC_KEY_{key_id}"'
    new_pubkey = (
        "        try:\n"
        "            from azure.identity import DefaultAzureCredential\n"
        "            from azure.keyvault.keys import KeyClient\n"
        "\n"
        '            vault_url = os.environ.get("AZURE_KEYVAULT_URL", "https://koreconfigsa.vault.azure.net/")\n'
        "            credential = DefaultAzureCredential()\n"
        "            key_client = KeyClient(vault_url, credential)\n"
        "            key = key_client.get_key(key_id)\n"
        "            if key.key and key.key.n:\n"
        "                import base64\n"
        '                return base64.b64encode(key.key.n).decode("utf-8")\n'
        "            return str(key.key)\n"
        "        except ImportError:\n"
        "            raise RuntimeError(\n"
        '                "Production enforcement: Azure SDK required for public key retrieval. "\n'
        '                "No placeholder public keys allowed."\n'
        "            )\n"
        "        except Exception as e:\n"
        '            raise RuntimeError(f"Production enforcement: Public key retrieval failed: {e}")'
    )

    if old_pubkey in content:
        content = content.replace(old_pubkey, new_pubkey, 1)
        count += 1

    return content, count


def fix_ledger_stub(content: str, filepath: str) -> Tuple[str, int]:
    """Replace ledger stub with production Fabric.Data gRPC integration."""
    count = 0

    if "rollback_system.py" not in filepath:
        return content, 0

    old_stub = '''    async def record_operation(
        self,
        operation_id: str,
        component: str,
        operation_type: str,
        operation_data: Dict[str, Any],
    ):
        """Record operation in ledger (stub implementation)"""
        # For now, just log it
        logging.getLogger("SYMBOLIC.Ledger").info(
            f"Ledger: {operation_id} | {component} | {operation_type} | {json.dumps(operation_data)}"
        )'''

    new_impl = '''    async def record_operation(
        self,
        operation_id: str,
        component: str,
        operation_type: str,
        operation_data: Dict[str, Any],
    ):
        """Record operation in production ledger via Fabric.Data gRPC service."""
        import os
        logger = logging.getLogger("SYMBOLIC.Ledger")

        api_base = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        jwt_token = os.environ.get("JWT_BEARER")

        if not jwt_token:
            raise RuntimeError(
                "Production enforcement: JWT_BEARER env var is required for ledger recording. "
                "No stub ledger implementations allowed."
            )

        try:
            import requests as http_requests
            response = http_requests.post(
                f"{api_base}/ledger/record",
                json={
                    "operation_id": operation_id,
                    "component": component,
                    "operation_type": operation_type,
                    "operation_data": operation_data,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
                headers={
                    "Authorization": f"Bearer {jwt_token}",
                    "Content-Type": "application/json",
                },
                timeout=30,
            )
            response.raise_for_status()
            logger.info(f"Ledger recorded: {operation_id} | {component} | {operation_type}")
        except Exception as e:
            logger.error(f"Ledger recording failed: {operation_id} | {e}")
            raise RuntimeError(
                f"Production enforcement: Ledger recording failed for {operation_id}: {e}. "
                "No silent logging fallback allowed."
            )'''

    if old_stub in content:
        content = content.replace(old_stub, new_impl, 1)
        count += 1

    return content, count


def process_file(filepath: str) -> Tuple[str, int, List[str]]:
    """Process a single file, applying all production fixes."""
    if should_skip(filepath):
        return filepath, 0, []

    try:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except Exception as e:
        return filepath, 0, [f"Read error: {e}"]

    original = content
    total_fixes = 0
    applied = []

    # Apply all fix functions
    fixers = [
        ("fallback_jwt_secret", fix_fallback_jwt_secret),
        ("setup_fallback_credentials", fix_setup_fallback_credentials),
        ("hardcoded_hmac_keys", fix_hardcoded_hmac_keys),
        ("mock_tokens", fix_mock_tokens),
        ("local_generation_fallbacks", fix_local_generation_fallbacks),
        ("hardcoded_default_hmac_init", fix_hardcoded_default_hmac_in_init),
        ("hsm_software_stubs", fix_hsm_software_stubs),
        ("ledger_stub", fix_ledger_stub),
    ]

    for name, fixer in fixers:
        content, count = fixer(content, filepath)
        if count > 0:
            total_fixes += count
            applied.append(f"{name}:{count}")

    if content != original:
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
        except Exception as e:
            return filepath, 0, [f"Write error: {e}"]

    return filepath, total_fixes, applied


def collect_python_files() -> List[str]:
    """Collect all Python files in the repo."""
    files = []
    for root, dirs, filenames in os.walk(str(REPO_ROOT)):
        # Skip directories
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for filename in filenames:
            if filename.endswith(".py"):
                filepath = os.path.join(root, filename)
                if not should_skip(filepath):
                    files.append(filepath)
    return sorted(files)


def main():
    """Main entry point — parallel 50, repeat 5."""
    logger.info("=" * 80)
    logger.info("PRODUCTION STUB REPLACER — Parallel 50, Repeat 5")
    logger.info("=" * 80)

    all_files = collect_python_files()
    logger.info(f"Collected {len(all_files)} Python files to process")

    grand_total_fixes = 0
    grand_total_files_modified = 0

    # Repeat 5 times to catch cascading patterns
    for repeat in range(1, 6):
        logger.info(f"\n{'='*60}")
        logger.info(f"REPEAT PASS {repeat}/5")
        logger.info(f"{'='*60}")

        pass_fixes = 0
        pass_modified = 0

        # Process in batches of 50
        batch_size = 50
        total_batches = (len(all_files) + batch_size - 1) // batch_size

        for batch_num in range(total_batches):
            start = batch_num * batch_size
            end = min(start + batch_size, len(all_files))
            batch = all_files[start:end]

            with ThreadPoolExecutor(max_workers=50) as executor:
                futures = {executor.submit(process_file, f): f for f in batch}

                for future in as_completed(futures):
                    filepath, fixes, applied = future.result()
                    if fixes > 0:
                        rel_path = os.path.relpath(filepath, str(REPO_ROOT))
                        logger.info(
                            f"  Fixed {rel_path}: {', '.join(applied)} ({fixes} fixes)"
                        )
                        pass_fixes += fixes
                        pass_modified += 1

        logger.info(
            f"Pass {repeat}: {pass_modified} files modified, {pass_fixes} total fixes"
        )
        grand_total_fixes += pass_fixes
        grand_total_files_modified += pass_modified

        if pass_fixes == 0:
            logger.info(f"No more fixes found on pass {repeat}. Stopping early.")
            break

    logger.info(f"\n{'='*80}")
    logger.info(
        f"COMPLETE: {grand_total_files_modified} files modified, {grand_total_fixes} total fixes across all passes"
    )
    logger.info(f"{'='*80}")

    return grand_total_fixes


if __name__ == "__main__":
    sys.exit(0 if main() >= 0 else 1)
