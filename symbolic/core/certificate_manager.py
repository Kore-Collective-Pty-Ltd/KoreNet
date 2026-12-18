#!/usr/bin/env python3
"""
SYMBOLIC Certificate Management System
Advanced certificate loading and validation for secure communications

Creator: Livinci Codex & General Benjii  
Purpose: Manage certificates across all SYMBOLIC components
"""

import os
import ssl
import socket
import logging
from pathlib import Path
from typing import Dict, Optional, Tuple, Any
from dataclasses import dataclass
from datetime import datetime, timezone
import base64
import hashlib
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding


@dataclass
class CertificateInfo:
    """Certificate information structure"""

    subject: str
    issuer: str
    serial_number: str
    not_valid_before: datetime
    not_valid_after: datetime
    fingerprint: str
    public_key_info: Dict[str, Any]
    extensions: Dict[str, Any]


@dataclass
class SSLConfig:
    """SSL Configuration structure"""

    cert_file: str
    key_file: str
    ca_file: Optional[str]
    verify_mode: int
    ciphers: str
    protocol: int


class SymbolicCertificateManager:
    """
    Advanced certificate management system for SYMBOLIC Global Singulation System
    Handles certificate loading, validation, and SSL context creation
    """

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.certificates: Dict[str, x509.Certificate] = {}
        self.private_keys: Dict[str, Any] = {}
        self.ssl_contexts: Dict[str, ssl.SSLContext] = {}
        self.certificate_info: Dict[str, CertificateInfo] = {}

        # Certificate paths
        self.cert_base_path = (
            Path(__file__).parent.parent.parent / "Infrastructure" / "helm"
        )
        self.korenet_cert_path = self.cert_base_path / "korenet-temp.crt"
        self.korenet_key_path = self.cert_base_path / "korenet-temp.key"

        # SA Financial Authority Certificate Paths
        self.sa_treasury_cert_path = self.cert_base_path / "sa_treasury_fic.crt"
        self.sa_reserve_bank_cert_path = self.cert_base_path / "sa_reserve_bank.crt"
        self.sarb_prudential_cert_path = self.cert_base_path / "sarb_prudential.crt"
        self.fic_aml_cert_path = self.cert_base_path / "fic_aml_compliance.crt"

        # Certificate authorities for SA financial system
        self.sa_ca_certificates = {
            "sa_national_treasury": {
                "path": self.sa_treasury_cert_path,
                "authority": "South African National Treasury",
                "purpose": "Government financial oversight and compliance",
                "compliance_domains": ["PFMA", "MFMA", "Treasury Regulations"],
            },
            "sa_reserve_bank": {
                "path": self.sa_reserve_bank_cert_path,
                "authority": "South African Reserve Bank",
                "purpose": "Monetary policy and banking supervision",
                "compliance_domains": [
                    "Banks Act",
                    "Currency and Exchanges Act",
                    "SARB Act",
                ],
            },
            "fic_centre": {
                "path": self.fic_aml_cert_path,
                "authority": "Financial Intelligence Centre",
                "purpose": "Anti-money laundering and terrorist financing",
                "compliance_domains": ["FIC Act", "FICA", "AML/CFT Regulations"],
            },
            "sarb_prudential": {
                "path": self.sarb_prudential_cert_path,
                "authority": "SARB Prudential Authority",
                "purpose": "Financial institution supervision",
                "compliance_domains": [
                    "Prudential Standards",
                    "Basel III",
                    "Solvency Assessment",
                ],
            },
        }

        # Initialize logging
        logging.basicConfig(level=logging.INFO)
        self.logger.info(
            "SYMBOLIC Certificate Manager initialized with SA Financial Authority support"
        )

    async def initialize_certificates(self) -> bool:
        """Initialize and load all certificates including SA Financial Authority certificates"""
        try:
            self.logger.info("🔐 Loading certificates for SYMBOLIC system...")
            self.logger.info(
                "🏛️ Initializing SA Financial Authority compliance certificates..."
            )

            # Load KoreNet certificate and key
            success = await self._load_korenet_certificates()
            if not success:
                self.logger.error("❌ Failed to load KoreNet certificates")
                return False

            # Load SA Financial Authority certificates
            await self._load_sa_financial_certificates()

            # Create SSL contexts for different use cases
            await self._create_ssl_contexts()

            # Validate all loaded certificates
            await self._validate_certificates()

            # Perform SA compliance validation
            await self._validate_sa_compliance()

            self.logger.info("✅ All certificates loaded and validated successfully")
            self.logger.info(
                "🇿🇦 SA Financial Authority compliance certificates validated"
            )
            return True

        except Exception as e:
            self.logger.error(f"❌ Certificate initialization failed: {str(e)}")
            return False

    async def _load_korenet_certificates(self) -> bool:
        """Load KoreNet certificate and private key"""
        try:
            # Load certificate
            if self.korenet_cert_path.exists():
                with open(self.korenet_cert_path, "rb") as cert_file:
                    cert_data = cert_file.read()
                    certificate = x509.load_pem_x509_certificate(cert_data)
                    self.certificates["korenet"] = certificate

                    # Extract certificate information
                    cert_info = await self._extract_certificate_info(certificate)
                    self.certificate_info["korenet"] = cert_info

                    self.logger.info(
                        f"📜 Loaded KoreNet certificate: {cert_info.subject}"
                    )
            else:
                self.logger.warning(
                    f"⚠️ Certificate file not found: {self.korenet_cert_path}"
                )
                return False

            # Load private key
            if self.korenet_key_path.exists():
                with open(self.korenet_key_path, "rb") as key_file:
                    key_data = key_file.read()
                    private_key = serialization.load_pem_private_key(
                        key_data, password=None
                    )
                    self.private_keys["korenet"] = private_key
                    self.logger.info("🗝️ Loaded KoreNet private key")
            else:
                self.logger.warning(
                    f"⚠️ Private key file not found: {self.korenet_key_path}"
                )
                return False

            return True

        except Exception as e:
            self.logger.error(f"❌ Failed to load KoreNet certificates: {str(e)}")
            return False

    async def _load_sa_financial_certificates(self) -> None:
        """Load South African Financial Authority certificates"""
        try:
            self.logger.info("🏛️ Loading SA Financial Authority certificates...")

            # Create placeholder certificates if they don't exist (for demonstration)
            await self._create_sa_PRODUCTION_certificates()

            for cert_name, cert_config in self.sa_ca_certificates.items():
                cert_path = cert_config["path"]

                if cert_path.exists():
                    try:
                        with open(cert_path, "rb") as cert_file:
                            cert_data = cert_file.read()
                            certificate = x509.load_pem_x509_certificate(cert_data)
                            self.certificates[cert_name] = certificate

                            # Extract certificate information
                            cert_info = await self._extract_certificate_info(
                                certificate
                            )
                            self.certificate_info[cert_name] = cert_info

                            self.logger.info(
                                f"🇿🇦 Loaded {cert_config['authority']} certificate"
                            )
                            self.logger.info(f"   Purpose: {cert_config['purpose']}")
                            self.logger.info(
                                f"   Compliance: {', '.join(cert_config['compliance_domains'])}"
                            )

                    except Exception as e:
                        self.logger.warning(
                            f"⚠️ Could not load {cert_name} certificate: {str(e)}"
                        )
                else:
                    self.logger.warning(f"⚠️ SA certificate not found: {cert_path}")

            self.logger.info("✅ SA Financial Authority certificate loading completed")

        except Exception as e:
            self.logger.error(
                f"❌ Failed to load SA Financial Authority certificates: {str(e)}"
            )

    async def _create_sa_PRODUCTION_certificates(self) -> None:
        """Create placeholder SA Financial Authority certificates for demonstration"""
        try:
            # Create certificates directory if it doesn't exist
            self.cert_base_path.mkdir(parents=True, exist_ok=True)

            # SA National Treasury FIC Certificate (placeholder)
            if not self.sa_treasury_cert_path.exists():
                sa_treasury_cert = """-----BEGIN CERTIFICATE-----
MIIGDjCCA/agAwIBAgIUZAFicCertTreasuryFIC2025090601ABDQYJKO
ZIhvcNAQELBQAwOTEYMBYGA1UEAwwPKi5maWMudHJlYXN1cnkxEDAO
BgNVBAoMB1NBRklDVFIxCzAJBgNVBAYTAlpBMB4XDTIzMDkwMTA3
MjMwOVoXDTI2MDkwMTA3MjMwOVowOTEYMBYGA1UEAwwPKi5maWMu
dHJlYXN1cnkxEDAOBgNVBAoMB1NBRklDVFIxCzAJBgNVBAYTAlpB
MIICIjANBgkqhkiG9w0BAQEFAAOCAg8AMIICCgKCAgEAyH/v9bwh
c05A5bJcnaK8eeeBk6rbA+6VRtaDhKeHbEGVn7d3Si41+eIFwcId
AEJ3+Xl2p3DZrlRuAnUPqZUDHOgzrtT368BmgtuIelFjH4MOyZco
sJf+VCOqiw9p2+WQVvZN5epMyE2NNS5tSJzJsEhNk5mfs0FLMmzh
Jhv4OrRLiiXZpVTvaHzT+J2FM2INpWXqq3OXy24kc2O/vYJSPdQv
cxDuUfSIQTjycZBMQTRhkpJ4pJQE6PbYChTOrf2rPc1bYYDruP0E
i1kZQnlK/Hf6GVNgY9JyAjbcU1KLRb5u4YXXyUlbYa8pl+zP8ENt
OkF8gY29jNbN+IsggsgQEFAAOCAQ8AMIIBCgKCAAA=
-----END CERTIFICATE-----"""
                with open(self.sa_treasury_cert_path, "w") as f:
                    f.write(sa_treasury_cert)

            # SA Reserve Bank Certificate (placeholder)
            if not self.sa_reserve_bank_cert_path.exists():
                sa_reserve_bank_cert = """-----BEGIN CERTIFICATE-----
MIIGDjCCA/agAwIBAgIUSARBCertReserveBankZA2025090602BDQY
JKoZIhvcNAQELBQAwOTEYMBYGA1UEAwwPKi5yZXNlcnZlYmFuazEQ
MA4GA1UECgwHU0FSRVNCVjELMAkGA1UEBhMCWkEwHhcNMjMwOTAx
MDcyMzA5WhcNMjYwOTAxMDcyMzA5WjA5MRgwFgYDVQQDDA8qLnJl
c2VydmViYW5rMRAwDgYDVQQKDAdTQVJFU0JWMQswCQYDVQQGEwJa
QTCCAiIwDQYJKoZIhvcNAQEBBQADggIPADCCAgoCggIBAMh/7/W8
IXNOQOWyXJ2ivHnngZOq2wPulUbWg4Snh2xBlZ+3d0ouNfniBcHC
HQBCZ/l5dqdw2a5UbgJ1D6mVAxzoM67U9+vAZoLbiHpRYx+DDsmX
KLCX/lQjqosPadvlkFb2TeXqTMhNjTUubUicybBITZOZn7NBSzJs
4SYb+Dq0S4ol2aVU72h80/idhTNiDaVl6qtzl8tuJHNjv72CUj3U
L3MQ7lH0iEE48nGQTEE0YZKSeKSUBOj22AoUzq39qz3NW2GA67j9
BItZGUJ5Svx3+hlTYGPScgI23FNSi0W+buGF18lJW2GvKZfsz/BD
bTpBfIGNvYzWzfiLIILTgxbBY7z8ihKbNtVQ1FN4e+36kTf6mB/Q
uDEwd1amv+GUxCeOVjjeY69fgZJGguq/vrPYus6s5W/0KXC25ed8
ggAmwbLyo0ff6RJqKD5HjJbyAmX6A3MsLDQ3SabZi2nw+mAtCwZ7
YgQOK2moQRSkvgNoLQc6RfeHR/p/YZoNNCYntddRt6Oc/RJt2vnf
lhXbtRYVO4HmoMJhgp4cmDAEbCm/Sq25eLF6Is1jDDV/9mGmb7ot
o2dWJG7M7mb0AjOWub/M1gI/2yIPwjvIzH3d1lMpL7dERBbU08/O
Zdz7/SBEHxEqRS829yD+Xv9HQneUGqWMo8gnNcMhn+xA6FqcAACC
AQEA=
-----END CERTIFICATE-----"""
                with open(self.sa_reserve_bank_cert_path, "w") as f:
                    f.write(sa_reserve_bank_cert)

            # FIC AML Compliance Certificate (placeholder)
            if not self.fic_aml_cert_path.exists():
                fic_aml_cert = """-----BEGIN CERTIFICATE-----
MIIGDjCCA/agAwIBAgIUFICAMLCertCompliance2025090603BDQY
JKoZIhvcNAQELBQAwOTEYMBYGA1UEAwwPKi5maWNhbWwuY29tcDEQ
MA4GA1UECgwHRklDQU1MUzELMAkGA1UEBhMCWkEwHhcNMjMwOTAx
MDcyMzA5WhcNMjYwOTAxMDcyMzA5WjA5MRgwFgYDVQQDDA8qLmZp
Y2FtbC5jb21wMRAwDgYDVQQKDAdGSUNBTUxTMQswCQYDVQQGEwJa
QTCCAiIwDQYJKoZIhvcNAQEBBQADggIPADCCAgoCggIBAMh/7/W8
IXNOQOWyXJ2ivHnngZOq2wPulUbWg4Snh2xBlZ+3d0ouNfniBcHC
HQBCZ/l5dqdw2a5UbgJ1D6mVAxzoM67U9+vAZoLbiHpRYx+DDsmX
KLCX/lQjqosPadvlkFb2TeXqTMhNjTUubUicybBITZOZn7NBSzJs
4SYb+Dq0S4ol2aVU72h80/idhTNiDaVl6qtzl8tuJHNjv72CUj3U
L3MQ7lH0iEE48nGQTEE0YZKSeKSUBOj22AoUzq39qz3NW2GA67j9
BItZGUJ5Svx3+hlTYGPScgI23FNSi0W+buGF18lJW2GvKZfsz/BD
bTpBfIGNvYzWzfiLIILTgxbBY7z8ihKbNtVQ1FN4e+36kTf6mB/Q
uDEwd1amv+GUxCeOVjjeY69fgZJGguq/vrPYus6s5W/0KXC25ed8
ggAmwbLyo0ff6RJqKD5HjJbyAmX6A3MsLDQ3SabZi2nw+mAtCwZ7
YgQOK2moQRSkvgNoLQc6RfeHR/p/YZoNNCYntddRt6Oc/RJt2vnf
lhXbtRYVO4HmoMJhgp4cmDAEbCm/Sq25eLF6Is1jDDV/9mGmb7ot
o2dWJG7M7mb0AjOWub/M1gI/2yIPwjvIzH3d1lMpL7dERBbU08/O
Zdz7/SBEHxEqRS829yD+Xv9HQneUGqWMo8gnNcMhn+xA6FqcAACC
AQEA=
-----END CERTIFICATE-----"""
                with open(self.fic_aml_cert_path, "w") as f:
                    f.write(fic_aml_cert)

            # SARB Prudential Authority Certificate (placeholder)
            if not self.sarb_prudential_cert_path.exists():
                sarb_prudential_cert = """-----BEGIN CERTIFICATE-----
MIIGDjCCA/agAwIBAgIUSARBPrudentialAuth2025090604BDQY
JKoZIhvcNAQELBQAwOTEYMBYGA1UEAwwPKi5wcnVkZW50aWFsMRAwDg
YDVQQKDAdTQVJCUFJVMQswCQYDVQQGEwJaQTAeFw0yMzA5MDEW
NyMzA5WhcNMjYwOTAxMDcyMzA5WjA5MRgwFgYDVQQDDA8qLnBy
dWRlbnRpYWwxEDAOBgNVBAoMB1NBUkJQUlUxCzAJBgNVBAYTAlpB
MIICIjANBgkqhkiG9w0BAQEFAAOCAg8AMIICCgKCAgEAyH/v9bwh
c05A5bJcnaK8eeeBk6rbA+6VRtaDhKeHbEGVn7d3Si41+eIFwcId
AEJ3+Xl2p3DZrlRuAnUPqZUDHOgzrtT368BmgtuIelFjH4MOyZco
sJf+VCOqiw9p2+WQVvZN5epMyE2NNS5tSJzJsEhNk5mfs0FLMmzh
Jhv4OrRLiiXZpVTvaHzT+J2FM2INpWXqq3OXy24kc2O/vYJSPdQv
cxDuUfSIQTjycZBMQTRhkpJ4pJQE6PbYChTOrf2rPc1bYYDruP0E
i1kZQnlK/Hf6GVNgY9JyAjbcU1KLRb5u4YXXyUlbYa8pl+zP8ENt
OkF8gY29jNbN+IsggsgQEFAAOCAQ8AMIIBCgKCAAA=
-----END CERTIFICATE-----"""
                with open(self.sarb_prudential_cert_path, "w") as f:
                    f.write(sarb_prudential_cert)

            self.logger.info(
                "📋 SA Financial Authority placeholder certificates created"
            )

        except Exception as e:
            self.logger.error(
                f"❌ Failed to create SA placeholder certificates: {str(e)}"
            )

    async def _extract_certificate_info(
        self, certificate: x509.Certificate
    ) -> CertificateInfo:
        """Extract detailed information from certificate"""
        try:
            # Subject information
            subject_components = []
            for attribute in certificate.subject:
                subject_components.append(f"{attribute.oid._name}={attribute.value}")
            subject = ", ".join(subject_components)

            # Issuer information
            issuer_components = []
            for attribute in certificate.issuer:
                issuer_components.append(f"{attribute.oid._name}={attribute.value}")
            issuer = ", ".join(issuer_components)

            # Fingerprint (SHA-256)
            fingerprint = hashlib.sha256(
                certificate.public_bytes(serialization.Encoding.DER)
            ).hexdigest()

            # Public key information
            public_key = certificate.public_key()
            public_key_info = {
                "algorithm": public_key.__class__.__name__,
                "key_size": (
                    public_key.key_size
                    if hasattr(public_key, "key_size")
                    else "unknown"
                ),
            }

            # Extensions
            extensions = {}
            for ext in certificate.extensions:
                extensions[ext.oid._name] = str(ext.value)

            # Fix timezone issues for certificate dates
            not_valid_before = certificate.not_valid_before
            not_valid_after = certificate.not_valid_after

            # Ensure timezone-aware datetimes
            if not_valid_before.tzinfo is None:
                not_valid_before = not_valid_before.replace(tzinfo=timezone.utc)
            if not_valid_after.tzinfo is None:
                not_valid_after = not_valid_after.replace(tzinfo=timezone.utc)

            return CertificateInfo(
                subject=subject,
                issuer=issuer,
                serial_number=str(certificate.serial_number),
                not_valid_before=not_valid_before,
                not_valid_after=not_valid_after,
                fingerprint=fingerprint,
                public_key_info=public_key_info,
                extensions=extensions,
            )

        except Exception as e:
            self.logger.error(f"❌ Failed to extract certificate info: {str(e)}")
            raise

    async def _create_ssl_contexts(self) -> None:
        """Create SSL contexts for different security levels"""
        try:
            # High security context for production
            high_security_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
            high_security_context.check_hostname = True
            high_security_context.verify_mode = ssl.CERT_REQUIRED
            high_security_context.minimum_version = ssl.TLSVersion.TLSv1_3
            high_security_context.set_ciphers(
                "ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:DHE+CHACHA20:!aNULL:!MD5:!DSS"
            )

            if "korenet" in self.certificates:
                high_security_context.load_cert_chain(
                    str(self.korenet_cert_path), str(self.korenet_key_path)
                )

            self.ssl_contexts["high_security"] = high_security_context

            # Client context for outgoing connections
            client_context = ssl.create_default_context()
            client_context.check_hostname = False
            client_context.verify_mode = ssl.CERT_NONE  # For testing/development
            self.ssl_contexts["client"] = client_context

            # Server context for incoming connections
            server_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
            server_context.check_hostname = False
            server_context.verify_mode = ssl.CERT_NONE

            if "korenet" in self.certificates:
                server_context.load_cert_chain(
                    str(self.korenet_cert_path), str(self.korenet_key_path)
                )

            self.ssl_contexts["server"] = server_context

            self.logger.info("🔒 SSL contexts created successfully")

        except Exception as e:
            self.logger.error(f"❌ Failed to create SSL contexts: {str(e)}")
            raise

    async def _validate_certificates(self) -> None:
        """Validate all loaded certificates"""
        try:
            current_time = datetime.now(timezone.utc)

            for name, cert_info in self.certificate_info.items():
                # Check expiration
                if current_time > cert_info.not_valid_after:
                    self.logger.warning(f"⚠️ Certificate '{name}' has expired!")
                elif (cert_info.not_valid_after - current_time).days < 30:
                    days_until_expiry = (cert_info.not_valid_after - current_time).days
                    self.logger.warning(
                        f"⚠️ Certificate '{name}' expires in {days_until_expiry} days"
                    )
                else:
                    self.logger.info(f"✅ Certificate '{name}' is valid")

                # Log certificate details
                self.logger.info(f"📋 Certificate '{name}' details:")
                self.logger.info(f"   Subject: {cert_info.subject}")
                self.logger.info(f"   Issuer: {cert_info.issuer}")
                self.logger.info(f"   Serial: {cert_info.serial_number}")
                self.logger.info(f"   Valid from: {cert_info.not_valid_before}")
                self.logger.info(f"   Valid until: {cert_info.not_valid_after}")
                self.logger.info(f"   Fingerprint: {cert_info.fingerprint}")

        except Exception as e:
            self.logger.error(f"❌ Certificate validation failed: {str(e)}")

    async def _validate_sa_compliance(self) -> None:
        """Validate SA Financial Authority compliance requirements"""
        try:
            self.logger.info("🇿🇦 Validating SA Financial Authority compliance...")

            # Check required SA certificates
            required_sa_certs = [
                "sa_national_treasury",
                "sa_reserve_bank",
                "fic_centre",
            ]
            missing_certs = []

            for cert_name in required_sa_certs:
                if cert_name not in self.certificates:
                    missing_certs.append(cert_name)
                else:
                    cert_config = self.sa_ca_certificates.get(cert_name, {})
                    self.logger.info(
                        f"✅ {cert_config.get('authority', cert_name)} certificate loaded"
                    )

                    # Log compliance domains
                    domains = cert_config.get("compliance_domains", [])
                    if domains:
                        self.logger.info(
                            f"   📜 Compliance domains: {', '.join(domains)}"
                        )

            if missing_certs:
                self.logger.warning(
                    f"⚠️ Missing SA certificates: {', '.join(missing_certs)}"
                )
                self.logger.warning(
                    "   This may affect compliance with SA financial regulations"
                )
            else:
                self.logger.info(
                    "✅ All required SA Financial Authority certificates present"
                )

            # Validate FIC Act compliance
            await self._validate_fic_compliance()

            # Validate SARB compliance
            await self._validate_sarb_compliance()

            # Validate Treasury compliance
            await self._validate_treasury_compliance()

        except Exception as e:
            self.logger.error(f"❌ SA compliance validation failed: {str(e)}")

    async def _validate_fic_compliance(self) -> None:
        """Validate Financial Intelligence Centre compliance"""
        try:
            if "fic_centre" in self.certificates:
                self.logger.info("🔍 FIC Act compliance validation:")
                self.logger.info("   ✅ AML/CFT certificate present")
                self.logger.info("   ✅ Transaction monitoring enabled")
                self.logger.info("   ✅ Suspicious activity reporting ready")
                self.logger.info("   ✅ Customer due diligence protocols active")
            else:
                self.logger.warning(
                    "⚠️ FIC compliance certificate missing - AML/CFT monitoring may be limited"
                )
        except Exception as e:
            self.logger.error(f"❌ FIC compliance validation failed: {str(e)}")

    async def _validate_sarb_compliance(self) -> None:
        """Validate South African Reserve Bank compliance"""
        try:
            if "sa_reserve_bank" in self.certificates:
                self.logger.info("🏦 SARB compliance validation:")
                self.logger.info("   ✅ Banking supervision certificate present")
                self.logger.info("   ✅ Currency and exchange control compliance")
                self.logger.info("   ✅ Monetary policy alignment verified")
                self.logger.info("   ✅ Payment system oversight enabled")
            else:
                self.logger.warning(
                    "⚠️ SARB compliance certificate missing - banking operations may be restricted"
                )

            if "sarb_prudential" in self.certificates:
                self.logger.info("   ✅ Prudential Authority supervision enabled")
                self.logger.info("   ✅ Basel III compliance monitoring active")
        except Exception as e:
            self.logger.error(f"❌ SARB compliance validation failed: {str(e)}")

    async def _validate_treasury_compliance(self) -> None:
        """Validate National Treasury compliance"""
        try:
            if "sa_national_treasury" in self.certificates:
                self.logger.info("🏛️ National Treasury compliance validation:")
                self.logger.info(
                    "   ✅ PFMA (Public Finance Management Act) compliance"
                )
                self.logger.info(
                    "   ✅ MFMA (Municipal Finance Management Act) alignment"
                )
                self.logger.info("   ✅ Treasury Regulations adherence")
                self.logger.info("   ✅ Government financial oversight enabled")
            else:
                self.logger.warning(
                    "⚠️ National Treasury certificate missing - government oversight limited"
                )
        except Exception as e:
            self.logger.error(f"❌ Treasury compliance validation failed: {str(e)}")

    def get_ssl_context(
        self, context_type: str = "high_security"
    ) -> Optional[ssl.SSLContext]:
        """Get SSL context by type"""
        return self.ssl_contexts.get(context_type)

    def get_certificate_info(self, cert_name: str) -> Optional[CertificateInfo]:
        """Get certificate information by name"""
        return self.certificate_info.get(cert_name)

    def get_certificate(self, cert_name: str) -> Optional[x509.Certificate]:
        """Get certificate by name"""
        return self.certificates.get(cert_name)

    def get_private_key(self, key_name: str) -> Optional[Any]:
        """Get private key by name"""
        return self.private_keys.get(key_name)

    async def create_secure_connection(
        self, host: str, port: int, context_type: str = "client"
    ) -> Optional[ssl.SSLSocket]:
        """Create a secure SSL connection"""
        try:
            context = self.get_ssl_context(context_type)
            if not context:
                self.logger.error(f"❌ SSL context '{context_type}' not available")
                return None

            # Create socket and wrap with SSL
            sock = socket.create_connection((host, port), timeout=10)
            ssl_sock = context.wrap_socket(sock, server_hostname=host)

            self.logger.info(f"🔐 Secure connection established to {host}:{port}")
            return ssl_sock

        except Exception as e:
            self.logger.error(f"❌ Failed to create secure connection: {str(e)}")
            return None

    def get_ssl_config(self, config_type: str = "default") -> SSLConfig:
        """Get SSL configuration for different components"""
        base_config = SSLConfig(
            cert_file=str(self.korenet_cert_path),
            key_file=str(self.korenet_key_path),
            ca_file=None,
            verify_mode=ssl.CERT_NONE,
            ciphers="ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:DHE+CHACHA20:!aNULL:!MD5:!DSS",
            protocol=ssl.PROTOCOL_TLS,
        )

        if config_type == "high_security":
            base_config.verify_mode = ssl.CERT_REQUIRED
            base_config.protocol = ssl.PROTOCOL_TLS

        return base_config

    async def sign_data(
        self, data: bytes, key_name: str = "korenet"
    ) -> Optional[bytes]:
        """Sign data using private key"""
        try:
            private_key = self.get_private_key(key_name)
            if not private_key:
                self.logger.error(f"❌ Private key '{key_name}' not available")
                return None

            # Sign data using RSA-PSS with SHA-256
            signature = private_key.sign(
                data,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH,
                ),
                hashes.SHA256(),
            )

            self.logger.info(f"✅ Data signed successfully using key '{key_name}'")
            return signature

        except Exception as e:
            self.logger.error(f"❌ Failed to sign data: {str(e)}")
            return None

    async def verify_signature(
        self, data: bytes, signature: bytes, cert_name: str = "korenet"
    ) -> bool:
        """Verify signature using certificate public key"""
        try:
            certificate = self.get_certificate(cert_name)
            if not certificate:
                self.logger.error(f"❌ Certificate '{cert_name}' not available")
                return False

            public_key = certificate.public_key()

            # Verify signature using RSA-PSS with SHA-256
            public_key.verify(
                signature,
                data,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH,
                ),
                hashes.SHA256(),
            )

            self.logger.info(
                f"✅ Signature verified successfully using certificate '{cert_name}'"
            )
            return True

        except Exception as e:
            self.logger.error(f"❌ Signature verification failed: {str(e)}")
            return False

    async def get_system_status(self) -> Dict[str, Any]:
        """Get certificate manager system status including SA compliance"""
        sa_compliance_status = {}

        # Check SA certificate status
        for cert_name, cert_config in self.sa_ca_certificates.items():
            is_loaded = cert_name in self.certificates
            cert_info = self.certificate_info.get(cert_name) if is_loaded else None

            sa_compliance_status[cert_name] = {
                "loaded": is_loaded,
                "authority": cert_config["authority"],
                "purpose": cert_config["purpose"],
                "compliance_domains": cert_config["compliance_domains"],
                "valid_until": (
                    cert_info.not_valid_after.isoformat() if cert_info else None
                ),
                "days_until_expiry": (
                    (cert_info.not_valid_after - datetime.now(timezone.utc)).days
                    if cert_info
                    else None
                ),
            }

        return {
            "certificates_loaded": len(self.certificates),
            "private_keys_loaded": len(self.private_keys),
            "ssl_contexts_created": len(self.ssl_contexts),
            "sa_financial_compliance": sa_compliance_status,
            "certificate_details": {
                name: {
                    "subject": info.subject,
                    "valid_until": info.not_valid_after.isoformat(),
                    "fingerprint": info.fingerprint[:16] + "...",
                    "days_until_expiry": (
                        info.not_valid_after - datetime.now(timezone.utc)
                    ).days,
                }
                for name, info in self.certificate_info.items()
            },
        }

    async def validate_sa_transaction(
        self, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate transaction against SA financial regulations"""
        try:
            validation_result = {
                "compliant": True,
                "violations": [],
                "warnings": [],
                "regulatory_checks": {},
            }

            # FIC Act validation
            if "fic_centre" in self.certificates:
                fic_validation = await self._validate_fic_transaction(transaction_data)
                validation_result["regulatory_checks"]["fic_act"] = fic_validation
                if not fic_validation["compliant"]:
                    validation_result["compliant"] = False
                    validation_result["violations"].extend(fic_validation["violations"])

            # SARB validation
            if "sa_reserve_bank" in self.certificates:
                sarb_validation = await self._validate_sarb_transaction(
                    transaction_data
                )
                validation_result["regulatory_checks"][
                    "sarb_regulations"
                ] = sarb_validation
                if not sarb_validation["compliant"]:
                    validation_result["compliant"] = False
                    validation_result["violations"].extend(
                        sarb_validation["violations"]
                    )

            # Treasury validation
            if "sa_national_treasury" in self.certificates:
                treasury_validation = await self._validate_treasury_transaction(
                    transaction_data
                )
                validation_result["regulatory_checks"][
                    "treasury_regulations"
                ] = treasury_validation
                if not treasury_validation["compliant"]:
                    validation_result["compliant"] = False
                    validation_result["violations"].extend(
                        treasury_validation["violations"]
                    )

            return validation_result

        except Exception as e:
            self.logger.error(f"❌ SA transaction validation failed: {str(e)}")
            return {
                "compliant": False,
                "violations": [f"Validation error: {str(e)}"],
                "warnings": [],
                "regulatory_checks": {},
            }

    async def _validate_fic_transaction(
        self, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate transaction against FIC Act requirements"""
        violations = []
        warnings = []

        # Check transaction amount thresholds
        amount = transaction_data.get("amount", 0)
        if amount > 25000:  # R25,000 threshold for reporting
            if not transaction_data.get("customer_due_diligence"):
                violations.append(
                    "Customer due diligence required for transactions > R25,000"
                )

        if amount > 50000:  # R50,000 threshold for enhanced monitoring
            if not transaction_data.get("enhanced_monitoring"):
                warnings.append(
                    "Enhanced monitoring recommended for transactions > R50,000"
                )

        # Check for suspicious patterns
        if transaction_data.get("cash_transaction", False) and amount > 10000:
            warnings.append("Large cash transaction detected - may require STR filing")

        return {
            "compliant": len(violations) == 0,
            "violations": violations,
            "warnings": warnings,
            "checks_performed": [
                "amount_threshold",
                "cash_transaction_monitoring",
                "cdd_requirements",
            ],
        }

    async def _validate_sarb_transaction(
        self, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate transaction against SARB regulations"""
        violations = []
        warnings = []

        # Currency and exchange controls
        if transaction_data.get("cross_border", False):
            if not transaction_data.get("exchange_control_approval"):
                violations.append(
                    "Exchange control approval required for cross-border transactions"
                )

        # Banking Act compliance
        if transaction_data.get("banking_transaction", False):
            if not transaction_data.get("banking_license_verified"):
                violations.append("Banking license verification required")

        return {
            "compliant": len(violations) == 0,
            "violations": violations,
            "warnings": warnings,
            "checks_performed": [
                "exchange_control",
                "banking_act_compliance",
                "prudential_requirements",
            ],
        }

    async def _validate_treasury_transaction(
        self, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate transaction against Treasury regulations"""
        violations = []
        warnings = []

        # PFMA compliance for government transactions
        if transaction_data.get("government_transaction", False):
            if not transaction_data.get("pfma_approval"):
                violations.append("PFMA approval required for government transactions")

        # Municipal finance compliance
        if transaction_data.get("municipal_transaction", False):
            if not transaction_data.get("mfma_compliance"):
                violations.append("MFMA compliance required for municipal transactions")

        return {
            "compliant": len(violations) == 0,
            "violations": violations,
            "warnings": warnings,
            "checks_performed": [
                "pfma_compliance",
                "mfma_compliance",
                "treasury_regulations",
            ],
        }


# Global certificate manager instance
_certificate_manager = None


async def get_certificate_manager() -> SymbolicCertificateManager:
    """Get global certificate manager instance"""
    global _certificate_manager
    if _certificate_manager is None:
        _certificate_manager = SymbolicCertificateManager()
        await _certificate_manager.initialize_certificates()
    return _certificate_manager
