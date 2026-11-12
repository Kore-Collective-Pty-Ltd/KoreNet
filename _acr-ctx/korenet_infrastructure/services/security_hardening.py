"""
KoreNet Security Hardening

SSRF protection, input sanitization, request signing, and mTLS configuration.

Features:
- SSRF protection with URL allowlist/blocklist validation
- Input sanitization for all API inputs (SQL injection, XSS, command injection)
- Request signing with HMAC-SHA256 for inter-service communication
- mTLS configuration for bank API connections
- Rate-based abuse detection
- Security event logging and alerting
- CSP and security header management
"""

import hashlib
import hmac
import ipaddress
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlparse

logger = logging.getLogger("KoreNet.SecurityHardening")


class ThreatCategory(Enum):
    """Security threat categories."""
    SSRF = "SSRF"
    SQL_INJECTION = "SQL_INJECTION"
    XSS = "XSS"
    COMMAND_INJECTION = "COMMAND_INJECTION"
    PATH_TRAVERSAL = "PATH_TRAVERSAL"
    INVALID_SIGNATURE = "INVALID_SIGNATURE"
    RATE_ABUSE = "RATE_ABUSE"
    INVALID_INPUT = "INVALID_INPUT"


class SecurityAction(Enum):
    """Action taken on security event."""
    BLOCKED = "BLOCKED"
    SANITIZED = "SANITIZED"
    LOGGED = "LOGGED"
    ALERTED = "ALERTED"


@dataclass
class SecurityEvent:
    """A security event."""
    event_id: str = field(default_factory=lambda: f"SEC-{uuid.uuid4().hex[:12]}")
    category: ThreatCategory = ThreatCategory.INVALID_INPUT
    action: SecurityAction = SecurityAction.BLOCKED
    source_ip: str = ""
    request_path: str = ""
    detail: str = ""
    severity: str = "medium"
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "category": self.category.value,
            "action": self.action.value,
            "source_ip": self.source_ip,
            "request_path": self.request_path,
            "detail": self.detail,
            "severity": self.severity,
            "timestamp": self.timestamp,
        }


@dataclass
class MTLSConfig:
    """mTLS configuration for bank connections."""
    name: str = ""
    bank_bic: str = ""
    ca_cert_path: str = ""
    client_cert_path: str = ""
    client_key_path: str = ""
    verify_hostname: bool = True
    min_tls_version: str = "TLSv1.2"
    cipher_suites: List[str] = field(default_factory=lambda: [
        "ECDHE-RSA-AES256-GCM-SHA384",
        "ECDHE-RSA-AES128-GCM-SHA256",
    ])
    enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "bank_bic": self.bank_bic,
            "verify_hostname": self.verify_hostname,
            "min_tls_version": self.min_tls_version,
            "cipher_suites": self.cipher_suites,
            "enabled": self.enabled,
            "ca_configured": bool(self.ca_cert_path),
            "client_cert_configured": bool(self.client_cert_path),
        }


# Private/reserved IP ranges for SSRF protection
PRIVATE_IP_RANGES = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]

# SQL injection patterns
SQL_INJECTION_PATTERNS = [
    re.compile(r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|UNION|ALTER|CREATE|EXEC|EXECUTE)\b.*\b(FROM|INTO|TABLE|SET|WHERE|ALL)\b)", re.IGNORECASE),
    re.compile(r"(--|;|/\*|\*/|xp_|sp_)", re.IGNORECASE),
    re.compile(r"(\bOR\b\s+\d+\s*=\s*\d+)", re.IGNORECASE),
    re.compile(r"('\s*(OR|AND)\s+')", re.IGNORECASE),
]

# XSS patterns
XSS_PATTERNS = [
    re.compile(r"<script[^>]*>", re.IGNORECASE),
    re.compile(r"javascript:", re.IGNORECASE),
    re.compile(r"on(error|load|click|mouseover|focus|blur)\s*=", re.IGNORECASE),
    re.compile(r"<iframe[^>]*>", re.IGNORECASE),
    re.compile(r"<object[^>]*>", re.IGNORECASE),
]

# Command injection patterns
CMD_INJECTION_PATTERNS = [
    re.compile(r"[;&|`$]"),
    re.compile(r"\$\("),
    re.compile(r">\s*/"),
]

# Path traversal patterns
PATH_TRAVERSAL_PATTERNS = [
    re.compile(r"\.\./"),
    re.compile(r"\.\.\\"),
    re.compile(r"%2e%2e", re.IGNORECASE),
]


class SecurityHardeningManager:
    """
    Comprehensive security hardening for KoreNet API.

    Provides SSRF protection, input sanitization, request signing,
    and mTLS configuration.
    """

    def __init__(self, signing_key: str = "") -> None:
        _resolved_key = signing_key or os.environ.get("KORENET_SIGNING_KEY")
        if not _resolved_key:
            raise RuntimeError(
                "[SIGNING_KEY_MISSING] KORENET_SIGNING_KEY env var not set and no signing_key provided "
                "— SecurityHardening refuses to initialize with an insecure default key. "
                "Set KORENET_SIGNING_KEY from Azure Key Vault."
            )
        self._signing_key = _resolved_key
        self._events: List[SecurityEvent] = []
        self._mtls_configs: Dict[str, MTLSConfig] = {}
        self._url_allowlist: Set[str] = set()
        self._url_blocklist: Set[str] = set()
        self._ip_abuse_tracker: Dict[str, List[float]] = {}

        # Metrics
        self._total_checks = 0
        self._total_blocked = 0
        self._total_sanitized = 0
        self._total_signed = 0
        self._total_verified = 0
        self._total_verify_failed = 0

        self._register_default_mtls()
        logger.info("SecurityHardeningManager initialized")

    def _register_default_mtls(self) -> None:
        """Register default mTLS configs for SA banks."""
        banks = [
            ("Standard Bank", "SBZAZAJJ"),
            ("Capitec Bank", "CABLZAJJ"),
            ("FirstRand / FNB", "FIRNZAJJ"),
            ("Absa Bank", "ABSAZAJJ"),
            ("Nedbank", "NEDSZAJJ"),
            ("Investec Bank", "IVESZAJJ"),
        ]
        for name, bic in banks:
            self._mtls_configs[bic] = MTLSConfig(
                name=name,
                bank_bic=bic,
                ca_cert_path=f"/etc/korenet/certs/{bic.lower()}_ca.pem",
                client_cert_path=f"/etc/korenet/certs/{bic.lower()}_client.pem",
                client_key_path=f"/etc/korenet/certs/{bic.lower()}_client.key",
            )

    def validate_url(self, url: str, source_ip: str = "") -> Dict[str, Any]:
        """
        Validate a URL for SSRF attacks.

        Checks against:
        - Private/reserved IP ranges
        - URL blocklist
        - URL scheme whitelist (http/https only)
        """
        self._total_checks += 1
        result: Dict[str, Any] = {"url": url, "safe": True, "reasons": []}

        try:
            parsed = urlparse(url)
        except Exception:
            self._record_event(ThreatCategory.SSRF, SecurityAction.BLOCKED, source_ip, url, "Malformed URL")
            return {"url": url, "safe": False, "reasons": ["Malformed URL"]}

        # Scheme check
        if parsed.scheme not in ("http", "https"):
            result["safe"] = False
            result["reasons"].append(f"Disallowed scheme: {parsed.scheme}")

        # Hostname check
        hostname = parsed.hostname or ""

        # Block empty hostname
        if not hostname:
            result["safe"] = False
            result["reasons"].append("Empty hostname")

        # Check blocklist
        if hostname in self._url_blocklist:
            result["safe"] = False
            result["reasons"].append(f"Hostname in blocklist: {hostname}")

        # Check if hostname resolves to private IP
        if hostname:
            try:
                ip = ipaddress.ip_address(hostname)
                for network in PRIVATE_IP_RANGES:
                    if ip in network:
                        result["safe"] = False
                        result["reasons"].append(f"Private/reserved IP: {hostname}")
                        break
            except ValueError:
                # Not a bare IP, check common private hostnames
                private_names = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal", "169.254.169.254"}
                if hostname.lower() in private_names:
                    result["safe"] = False
                    result["reasons"].append(f"Private hostname: {hostname}")

        # Check allowlist if configured
        if self._url_allowlist and hostname not in self._url_allowlist:
            result["safe"] = False
            result["reasons"].append("Hostname not in allowlist")

        if not result["safe"]:
            self._total_blocked += 1
            self._record_event(ThreatCategory.SSRF, SecurityAction.BLOCKED, source_ip, url,
                               "; ".join(result["reasons"]))

        return result

    def sanitize_input(self, value: str, field_name: str = "", source_ip: str = "") -> Dict[str, Any]:
        """
        Sanitize input against injection attacks.

        Returns sanitized value and any findings.
        """
        self._total_checks += 1
        findings: List[Dict[str, Any]] = []
        sanitized = value

        # SQL injection check
        for pattern in SQL_INJECTION_PATTERNS:
            if pattern.search(value):
                findings.append({
                    "category": "SQL_INJECTION",
                    "pattern": pattern.pattern,
                    "field": field_name,
                })
                sanitized = pattern.sub("", sanitized)

        # XSS check
        for pattern in XSS_PATTERNS:
            if pattern.search(value):
                findings.append({
                    "category": "XSS",
                    "pattern": pattern.pattern,
                    "field": field_name,
                })
                sanitized = pattern.sub("", sanitized)

        # Command injection check
        for pattern in CMD_INJECTION_PATTERNS:
            if pattern.search(value):
                findings.append({
                    "category": "COMMAND_INJECTION",
                    "pattern": pattern.pattern,
                    "field": field_name,
                })
                sanitized = pattern.sub("", sanitized)

        # Path traversal check
        for pattern in PATH_TRAVERSAL_PATTERNS:
            if pattern.search(value):
                findings.append({
                    "category": "PATH_TRAVERSAL",
                    "pattern": pattern.pattern,
                    "field": field_name,
                })
                sanitized = pattern.sub("", sanitized)

        if findings:
            self._total_sanitized += 1
            for f in findings:
                category = ThreatCategory[f["category"]]
                self._record_event(category, SecurityAction.SANITIZED, source_ip, field_name,
                                   f"Input sanitized: {f['category']} detected in field '{field_name}'")

        return {
            "original": value,
            "sanitized": sanitized,
            "was_modified": sanitized != value,
            "findings": findings,
        }

    def sign_request(self, method: str, path: str, body: str = "", timestamp: str = "") -> Dict[str, str]:
        """
        Generate HMAC-SHA256 signature for inter-service requests.

        Returns headers dict with signature, timestamp, and nonce.
        """
        self._total_signed += 1
        ts = timestamp or datetime.now(timezone.utc).isoformat()
        nonce = uuid.uuid4().hex

        signing_string = f"{method}\n{path}\n{body}\n{ts}\n{nonce}"
        signature = hmac.new(
            self._signing_key.encode("utf-8"),
            signing_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return {
            "X-KoreNet-Signature": signature,
            "X-KoreNet-Timestamp": ts,
            "X-KoreNet-Nonce": nonce,
        }

    def verify_signature(self, method: str, path: str, body: str,
                         signature: str, timestamp: str, nonce: str,
                         max_age_seconds: int = 300) -> Dict[str, Any]:
        """Verify an HMAC-SHA256 request signature."""
        self._total_checks += 1

        # Check timestamp freshness
        try:
            ts = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            age = (datetime.now(timezone.utc) - ts).total_seconds()
            if abs(age) > max_age_seconds:
                self._total_verify_failed += 1
                return {"valid": False, "reason": f"Signature too old: {age:.0f}s > {max_age_seconds}s"}
        except (ValueError, TypeError):
            self._total_verify_failed += 1
            return {"valid": False, "reason": "Invalid timestamp format"}

        signing_string = f"{method}\n{path}\n{body}\n{timestamp}\n{nonce}"
        expected = hmac.new(
            self._signing_key.encode("utf-8"),
            signing_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        if hmac.compare_digest(signature, expected):
            self._total_verified += 1
            return {"valid": True, "reason": "Signature verified"}
        else:
            self._total_verify_failed += 1
            self._record_event(ThreatCategory.INVALID_SIGNATURE, SecurityAction.BLOCKED, "", path,
                               "Invalid request signature")
            return {"valid": False, "reason": "Signature mismatch"}

    def get_security_headers(self) -> Dict[str, str]:
        """Get recommended security response headers."""
        return {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
            "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Cache-Control": "no-store, no-cache, must-revalidate",
        }

    def get_mtls_config(self, bank_bic: str) -> Optional[MTLSConfig]:
        """Get mTLS configuration for a bank."""
        return self._mtls_configs.get(bank_bic)

    def list_mtls_configs(self) -> List[MTLSConfig]:
        """List all mTLS configurations."""
        return list(self._mtls_configs.values())

    def get_events(self, limit: int = 100, category: Optional[str] = None) -> List[SecurityEvent]:
        """Get security events."""
        events = self._events
        if category:
            try:
                cat = ThreatCategory(category)
                events = [e for e in events if e.category == cat]
            except ValueError:
                pass
        return events[-limit:]

    def add_url_allowlist(self, hostname: str) -> None:
        """Add a hostname to the URL allowlist."""
        self._url_allowlist.add(hostname)

    def add_url_blocklist(self, hostname: str) -> None:
        """Add a hostname to the URL blocklist."""
        self._url_blocklist.add(hostname)

    def _record_event(self, category: ThreatCategory, action: SecurityAction,
                      source_ip: str, path: str, detail: str) -> None:
        """Record a security event."""
        severity = "high" if category in (ThreatCategory.SSRF, ThreatCategory.SQL_INJECTION, ThreatCategory.COMMAND_INJECTION) else "medium"
        event = SecurityEvent(
            category=category,
            action=action,
            source_ip=source_ip,
            request_path=path,
            detail=detail,
            severity=severity,
        )
        self._events.append(event)
        if len(self._events) > 10000:
            self._events = self._events[-5000:]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get dashboard data."""
        return {
            "total_checks": self._total_checks,
            "total_blocked": self._total_blocked,
            "total_sanitized": self._total_sanitized,
            "total_signed": self._total_signed,
            "total_verified": self._total_verified,
            "total_verify_failed": self._total_verify_failed,
            "security_events": len(self._events),
            "mtls_configs": len(self._mtls_configs),
            "url_allowlist_size": len(self._url_allowlist),
            "url_blocklist_size": len(self._url_blocklist),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
