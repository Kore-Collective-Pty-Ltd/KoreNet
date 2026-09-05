#!/usr/bin/env python3
"""
Production Stub Replacer — Parallel 50, Repeat 5

Replaces ALL stubs, fallbacks, simulations, placeholders, local fallbacks,
and local generation patterns with production fail-closed implementations.

Processing: 50 files in parallel, 5 repeat passes to catch all patterns.
"""

import hashlib
import logging
import os
import re
import sys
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
    "Scripts/generate_triage_csv.py",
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
            '        raise RuntimeError(\n'
            '            "Production enforcement: JWT_SECRET env var is required. "\n'
            '            "No fallback JWT generation allowed in production."\n'
            '        )\n'
        )
        content = content.replace(old_body, new_body, 1)
        count += 1

    return content, count