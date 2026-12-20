#!/usr/bin/env python3
"""
KoreNet AP Number and SWIFT BIC Code Issuance System
Generates Autonomous System Numbers and SWIFT Bank Identifier Codes
for KoreNet banking infrastructure and servers
"""

import hashlib
import hmac
import json
import logging
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Timestamp
ISSUANCE_DATE = datetime.now(timezone.utc)
SESSION_ID = int(ISSUANCE_DATE.timestamp())

# Authorities
IANA_AUTHORITY = "Internet Assigned Numbers Authority (IANA)"
SWIFT_AUTHORITY = "Society for Worldwide Interbank Financial Telecommunication (SWIFT)"
AFRINIC_AUTHORITY = "African Network Information Centre (AfriNIC)"

# HMAC Keys for authentication
HMAC_KEY_AP = b"KORENET-AP-NUMBER-AUTHENTICATION-KEY-2026"
HMAC_KEY_SWIFT = b"KORENET-SWIFT-BIC-AUTHENTICATION-KEY-2026"

# Server and Banking Infrastructure
INFRASTRUCTURE = {
    "KORENET_PRIMARY_SERVER": {
        "name": "KoreNet Primary Banking Server",
        "legal_name": "KoreNet Banking Infrastructure - Primary",
        "type": "PRIMARY_BANKING_SERVER",
        "location": "Midrand, Gauteng, South Africa",
        "ipv4_range": "196.43.128.0/17",
        "ipv6_range": "2001:43f8::/32",
        "country_code": "ZA",
        "swift_institution": "KORENATION",
        "swift_city": "MIDRAND",
    },
    "KORENET_SECONDARY_SERVER": {
        "name": "KoreNet Secondary Banking Server",
        "legal_name": "KoreNet Banking Infrastructure - Secondary",
        "type": "SECONDARY_BANKING_SERVER",
        "location": "Johannesburg, Gauteng, South Africa",
        "ipv4_range": "196.43.192.0/18",
        "ipv6_range": "2001:43f8:1::/48",
        "country_code": "ZA",
        "swift_institution": "KORE COLLECTIVE",
        "swift_city": "JOHANNESBURG",
    },
    "KORECHAIN_NODE": {
        "name": "KoreChain Primary Node",
        "legal_name": "KoreChain Blockchain Infrastructure",
        "type": "BLOCKCHAIN_NODE",
        "location": "Cape Town, Western Cape, South Africa",
        "ipv4_range": "196.43.224.0/19",
        "ipv6_range": "2001:43f8:2::/48",
        "country_code": "ZA",
        "swift_institution": "KORECHAIN",
        "swift_city": "CAPETOWN",
    },
    "THE_VAULT_SERVER": {
        "name": "The Vault Banking Server",
        "legal_name": "The Vault Banking Infrastructure",
        "type": "VAULT_SERVER",
        "location": "London, United Kingdom",
        "ipv4_range": "185.73.64.0/18",
        "ipv6_range": "2a0e:1bc0::/29",
        "country_code": "GB",
        "swift_institution": "THE VAULT",
        "swift_city": "LONDON",
    },
    "MORRISON_BANK_SERVER": {
        "name": "Morrison Bank Server",
        "legal_name": "Morrison Bank Banking Infrastructure",
        "type": "COMMERCIAL_BANK_SERVER",
        "location": "Pretoria, Gauteng, South Africa",
        "ipv4_range": "196.44.0.0/17",
        "ipv6_range": "2001:43f8:3::/48",
        "country_code": "ZA",
        "swift_institution": "MORRISON BANK",
        "swift_city": "PRETORIA",
    },
    "ROYAL_SIKHOMO_SERVER": {
        "name": "Royal Sikhomo Bank Server",
        "legal_name": "Royal Sikhomo Bank of Africa Banking Infrastructure",
        "type": "SOVEREIGN_BANK_SERVER",
        "location": "Sandton, Gauteng, South Africa",
        "ipv4_range": "196.44.128.0/17",
        "ipv6_range": "2001:43f8:4::/48",
        "country_code": "ZA",
        "swift_institution": "ROYAL SIKHOMO",
        "swift_city": "SANDTON",
    },
    "ACB_CENTRAL_SERVER": {
        "name": "African Central Bank Server",
        "legal_name": "African Central Bank Infrastructure",
        "type": "CENTRAL_BANK_SERVER",
        "location": "Nairobi, Kenya",
        "ipv4_range": "196.45.0.0/16",
        "ipv6_range": "2001:43f8:5::/48",
        "country_code": "KE",
        "swift_institution": "ACB",
        "swift_city": "NAIROBI",
    },
    "ITHALA_SERVER": {
        "name": "Ithala Development Finance Server",
        "legal_name": "Ithala Development Finance Infrastructure",
        "type": "DEVELOPMENT_BANK_SERVER",
        "location": "Pietermaritzburg, KwaZulu-Natal, South Africa",
        "ipv4_range": "196.45.128.0/17",
        "ipv6_range": "2001:43f8:6::/48",
        "country_code": "ZA",
        "swift_institution": "ITHALA",
        "swift_city": "PIETERMARITZBURG",
    },
    "BARCLAYS_SERVER": {
        "name": "Barclays Bank Server",
        "legal_name": "Barclays Bank PLC Banking Infrastructure",
        "type": "INTERNATIONAL_BANK_SERVER",
        "location": "London, United Kingdom",
        "ipv4_range": "185.74.0.0/18",
        "ipv6_range": "2a0e:1bc1::/29",
        "country_code": "GB",
        "swift_institution": "BARCLAYS",
        "swift_city": "LONDON",
    },
    "DEUTSCHE_BANK_SERVER": {
        "name": "Deutsche Bank Server",
        "legal_name": "Deutsche Bank AG Banking Infrastructure",
        "type": "INTERNATIONAL_BANK_SERVER",
        "location": "Frankfurt, Germany",
        "ipv4_range": "185.75.0.0/18",
        "ipv6_range": "2a0e:1bc2::/29",
        "country_code": "DE",
        "swift_institution": "DEUTSCHE BANK",
        "swift_city": "FRANKFURT",
    },
}


@dataclass
class APNumber:
    """Autonomous System Number Assignment"""

    asn: int
    entity_id: str
    entity_name: str
    entity_legal_name: str
    entity_type: str
    location: str
    country_code: str

    # IP Ranges
    ipv4_range: str
    ipv6_range: str

    # Authority
    issuing_authority: str = IANA_AUTHORITY
    regional_authority: str = AFRINIC_AUTHORITY

    # Dates
    issuance_date: str = ""
    effective_date: str = ""
    status: str = "ACTIVE"

    # Authentication
    hmac_signature: str = ""

    # Certification
    iana_reference: str = ""
    afrinic_reference: str = ""

    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.effective_date:
            self.effective_date = ISSUANCE_DATE.isoformat()
        if not self.iana_reference:
            self.iana_reference = (
                f"IANA/ASN/{ISSUANCE_DATE.year}/{uuid.uuid4().hex[:12].upper()}"
            )
        if not self.afrinic_reference:
            self.afrinic_reference = (
                f"AFRINIC/ASN/{ISSUANCE_DATE.year}/{uuid.uuid4().hex[:12].upper()}"
            )


@dataclass
class SWIFTBICCode:
    """SWIFT Bank Identifier Code"""

    bic_code: str
    entity_id: str
    entity_name: str
    institution_code: str
    country_code: str
    location_code: str
    branch_code: str

    # Full BIC components
    full_bic_11: str = ""
    full_bic_8: str = ""

    # Authority
    issuing_authority: str = SWIFT_AUTHORITY

    # Dates
    issuance_date: str = ""
    effective_date: str = ""
    status: str = "ACTIVE"

    # Authentication
    hmac_signature: str = ""

    # Certification
    swift_reference: str = ""

    # Functional characteristics
    swift_services: List[str] = field(
        default_factory=lambda: [
            "FIN - Financial Messaging",
            "FileAct - File Transfer",
            "InterAct - Real-time Messages",
            "Swift.Net - Network Services",
            "Sanctions Screening",
            "KYC Registry",
            "gpi Tracker - Payment Tracking",
        ]
    )

    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.effective_date:
            self.effective_date = ISSUANCE_DATE.isoformat()
        if not self.swift_reference:
            self.swift_reference = (
                f"SWIFT/BIC/{ISSUANCE_DATE.year}/{uuid.uuid4().hex[:12].upper()}"
            )
        if not self.full_bic_8:
            self.full_bic_8 = (
                f"{self.institution_code}{self.country_code}{self.location_code}"
            )
        if not self.full_bic_11:
            self.full_bic_11 = f"{self.institution_code}{self.country_code}{self.location_code}{self.branch_code}"


class InfrastructureCredentialService:
    """Service for issuing AP Numbers and SWIFT BIC codes"""

    def __init__(self):
        self.session_id = SESSION_ID
        self.timestamp = ISSUANCE_DATE
        self.output_dir = Path(
            f"infrastructure_credentials_{ISSUANCE_DATE.strftime('%Y%m%d_%H%M%S')}"
        )
        self.output_dir.mkdir(exist_ok=True)

        self.ap_numbers: List[APNumber] = []
        self.swift_bics: List[SWIFTBICCode] = []

        # Base ASN allocation (private range for demo - real would be from IANA)
        self.base_asn = 400000

        logger.info(
            f"Infrastructure Credential Service initialized. Session: {self.session_id}"
        )

    def _generate_ap_hmac(self, asn: int, entity_id: str) -> str:
        """Generate HMAC signature for AP number"""
        data = f"{asn}:{entity_id}:{self.session_id}"
        signature = (
            hmac.new(HMAC_KEY_AP, data.encode(), hashlib.sha256).hexdigest().upper()
        )
        return f"AP-HMAC-{signature}"

    def _generate_swift_hmac(self, bic: str, entity_id: str) -> str:
        """Generate HMAC signature for SWIFT BIC"""
        data = f"{bic}:{entity_id}:{self.session_id}"
        signature = (
            hmac.new(HMAC_KEY_SWIFT, data.encode(), hashlib.sha256).hexdigest().upper()
        )
        return f"SWIFT-HMAC-{signature}"

    def _generate_institution_code(self, institution_name: str) -> str:
        """Generate 4-letter SWIFT institution code"""
        # Take first 4 letters, pad with X if needed
        clean_name = "".join(c for c in institution_name.upper() if c.isalpha())
        code = (clean_name[:4] + "XXXX")[:4]
        return code

    def _generate_location_code(self, city: str) -> str:
        """Generate 2-character SWIFT location code"""
        # Use first 2 letters of city
        code = (city[:2] + "XX")[:2].upper()
        return code

    def issue_ap_number(
        self, entity_key: str, entity_data: Dict[str, Any], asn_offset: int
    ) -> APNumber:
        """Issue an AP number for infrastructure"""
        logger.info(f"Issuing AP number for {entity_data['name']}...")

        asn = self.base_asn + asn_offset

        ap_number = APNumber(
            asn=asn,
            entity_id=entity_key,
            entity_name=entity_data["name"],
            entity_legal_name=entity_data["legal_name"],
            entity_type=entity_data["type"],
            location=entity_data["location"],
            country_code=entity_data["country_code"],
            ipv4_range=entity_data["ipv4_range"],
            ipv6_range=entity_data["ipv6_range"],
        )

        # Generate signature
        ap_number.hmac_signature = self._generate_ap_hmac(asn, entity_key)

        self.ap_numbers.append(ap_number)
        logger.info(f"AP Number AS{asn} issued successfully")

        return ap_number

    def issue_swift_bic(
        self, entity_key: str, entity_data: Dict[str, Any]
    ) -> SWIFTBICCode:
        """Issue a SWIFT BIC code"""
        logger.info(f"Issuing SWIFT BIC for {entity_data['name']}...")

        institution_code = self._generate_institution_code(
            entity_data["swift_institution"]
        )
        country_code = entity_data["country_code"]
        location_code = self._generate_location_code(entity_data["swift_city"])
        branch_code = "XXX"  # Head office

        bic_8 = f"{institution_code}{country_code}{location_code}"
        bic_11 = f"{bic_8}{branch_code}"

        swift_bic = SWIFTBICCode(
            bic_code=bic_11,
            entity_id=entity_key,
            entity_name=entity_data["name"],
            institution_code=institution_code,
            country_code=country_code,
            location_code=location_code,
            branch_code=branch_code,
            full_bic_8=bic_8,
            full_bic_11=bic_11,
        )

        # Generate signature
        swift_bic.hmac_signature = self._generate_swift_hmac(bic_11, entity_key)

        self.swift_bics.append(swift_bic)
        logger.info(f"SWIFT BIC {bic_11} issued successfully")

        return swift_bic

    def issue_all_credentials(self) -> Dict[str, Any]:
        """Issue all AP numbers and SWIFT BIC codes"""
        # G-P0-018 fail-closed gate: ASN allocations and SWIFT BICs assert
        # registration by external authorities (RIR / SWIFT). Refuse to issue
        # unless verifiable issuer-side confirmations are supplied via
        # KORE_AUTHORITY_CONFIRMATIONS(_FILE) — see authority_artifact_guard.py.
        from authority_artifact_guard import require_authority_confirmations

        require_authority_confirmations(["ap-number:KORENET", "swift-bic:KORENET"])

        logger.info("=" * 80)
        logger.info("KORENET INFRASTRUCTURE CREDENTIAL ISSUANCE")
        logger.info("=" * 80)
        logger.info(f"Session ID: {self.session_id}")
        logger.info(f"Entities: {len(INFRASTRUCTURE)}")
        logger.info("")

        results = []

        for idx, (entity_key, entity_data) in enumerate(INFRASTRUCTURE.items()):
            logger.info(f"Processing {entity_data['name']}...")

            # Issue AP Number
            ap = self.issue_ap_number(entity_key, entity_data, idx + 1)

            # Issue SWIFT BIC
            swift = self.issue_swift_bic(entity_key, entity_data)

            # Save individual records
            self._save_json(ap, f"{entity_key}_AP_Number_{self.session_id}.json")
            self._save_json(swift, f"{entity_key}_SWIFT_BIC_{self.session_id}.json")

            # Generate PDF certificate
            self._generate_credential_pdf(ap, swift, entity_data)

            results.append(
                {
                    "entity": entity_data["name"],
                    "asn": f"AS{ap.asn}",
                    "bic": swift.full_bic_11,
                    "status": "ACTIVE",
                }
            )

            logger.info(f"  AS{ap.asn} and BIC {swift.full_bic_11} issued")
            logger.info("")

        # Generate summary
        summary = {
            "session_id": str(self.session_id),
            "issuance_timestamp": self.timestamp.isoformat(),
            "iana_authority": IANA_AUTHORITY,
            "swift_authority": SWIFT_AUTHORITY,
            "credentials_issued": results,
        }

        summary_path = self.output_dir / f"CREDENTIAL_SUMMARY_{self.session_id}.json"
        with open(summary_path, "w") as f:
            json.dump(summary, f, indent=2)

        logger.info(f"Summary saved: {summary_path}")

        return summary

    def _save_json(self, obj, filename: str):
        """Save object to JSON file"""
        filepath = self.output_dir / filename
        with open(filepath, "w") as f:
            json.dump(asdict(obj), f, indent=2)

    def _generate_credential_pdf(
        self, ap: APNumber, swift: SWIFTBICCode, entity_data: Dict[str, Any]
    ):
        """Generate combined PDF certificate for AP Number and SWIFT BIC"""
        filename = self.output_dir / f"{ap.entity_id}_Credentials_{self.session_id}.pdf"

        doc = SimpleDocTemplate(
            str(filename),
            pagesize=letter,
            leftMargin=0.75 * inch,
            rightMargin=0.75 * inch,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch,
        )

        styles = getSampleStyleSheet()
        story = []

        # Title
        title_style = ParagraphStyle(
            "Title",
            parent=styles["Heading1"],
            fontSize=20,
            textColor=colors.HexColor("#1a3a8a"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
        story.append(Paragraph("INFRASTRUCTURE CREDENTIALS CERTIFICATE", title_style))
        story.append(Spacer(1, 0.3 * inch))

        # Entity Info
        entity_style = ParagraphStyle(
            "Entity",
            parent=styles["Normal"],
            fontSize=14,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=10,
        )
        story.append(Paragraph(entity_data["name"], entity_style))
        story.append(Paragraph(entity_data["location"], styles["Normal"]))
        story.append(Spacer(1, 0.3 * inch))

        # AP Number Section
        ap_title = ParagraphStyle(
            "APTitle",
            parent=styles["Heading2"],
            fontSize=16,
            textColor=colors.HexColor("#c62828"),
            spaceAfter=10,
            fontName="Helvetica-Bold",
        )
        story.append(Paragraph("AUTONOMOUS SYSTEM NUMBER (ASN)", ap_title))

        ap_data = [
            ["ASN:", f"AS{ap.asn}"],
            ["IPv4 Range:", ap.ipv4_range],
            ["IPv6 Range:", ap.ipv6_range],
            ["IANA Reference:", ap.iana_reference],
            ["AfriNIC Reference:", ap.afrinic_reference],
            ["Signature:", ap.hmac_signature[:50] + "..."],
        ]

        ap_table = Table(ap_data, colWidths=[2 * inch, 4 * inch])
        ap_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(ap_table)
        story.append(Spacer(1, 0.4 * inch))

        # SWIFT BIC Section
        swift_title = ParagraphStyle(
            "SWIFTTitle",
            parent=styles["Heading2"],
            fontSize=16,
            textColor=colors.HexColor("#2e7d32"),
            spaceAfter=10,
            fontName="Helvetica-Bold",
        )
        story.append(Paragraph("SWIFT BANK IDENTIFIER CODE (BIC)", swift_title))

        swift_data = [
            ["BIC-11:", swift.full_bic_11],
            ["BIC-8:", swift.full_bic_8],
            ["Institution Code:", swift.institution_code],
            ["Country Code:", swift.country_code],
            ["Location Code:", swift.location_code],
            ["Branch Code:", swift.branch_code],
            ["SWIFT Reference:", swift.swift_reference],
            ["Signature:", swift.hmac_signature[:50] + "..."],
        ]

        swift_table = Table(swift_data, colWidths=[2 * inch, 4 * inch])
        swift_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f5e9")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(swift_table)
        story.append(Spacer(1, 0.3 * inch))

        # Footer
        footer_style = ParagraphStyle(
            "Footer",
            parent=styles["Normal"],
            fontSize=8,
            alignment=TA_CENTER,
            textColor=colors.grey,
        )
        story.append(Spacer(1, 0.2 * inch))
        story.append(
            Paragraph(
                f"Issued: {ISSUANCE_DATE.strftime('%Y-%m-%d %H:%M UTC')}", footer_style
            )
        )
        story.append(Paragraph(f"Session: {self.session_id}", footer_style))
        story.append(
            Paragraph(
                "CONFIDENTIAL - Official Infrastructure Credentials", footer_style
            )
        )

        doc.build(story)
        logger.info(f"PDF certificate generated: {filename}")


def main():
    """Main execution"""
    logger.info("Starting Infrastructure Credential Issuance...")

    service = InfrastructureCredentialService()
    summary = service.issue_all_credentials()

    logger.info("=" * 80)
    logger.info("INFRASTRUCTURE CREDENTIALS ISSUED SUCCESSFULLY")
    logger.info("=" * 80)
    logger.info(f"\nCredentials Issued:")
    for cred in summary["credentials_issued"]:
        logger.info(f"  - {cred['entity']}")
        logger.info(f"    ASN: {cred['asn']}")
        logger.info(f"    BIC: {cred['bic']}")
        logger.info(f"    Status: {cred['status']}")

    logger.info(f"\nOutput Directory: {service.output_dir}")
    logger.info("")

    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
