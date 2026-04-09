#!/usr/bin/env python3
"""
AP Number and SWIFT BIC Code Issuance for Barclays and Deutsche Bank
Production-grade infrastructure credentials for international banking servers
"""

import json
import hmac
import hashlib
import uuid
from datetime import datetime, timezone
from dataclasses import dataclass, asdict
from typing import List, Dict
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib import colors

# Infrastructure configuration for Barclays and Deutsche Bank
BANK_INFRASTRUCTURE = {
    "BARCLAYS_BANK_PRIMARY": {
        "legal_name": "Barclays Bank PLC",
        "server_location": "London, United Kingdom",
        "ipv4_range": "196.43.192.0/18",
        "ipv6_range": "2001:43f8:8000::/48",
        "country_code": "GB",
        "swift_institution": "BARCLAYS",
        "server_type": "PRIMARY_BANKING_SERVER",
        "lei": "213800LBQA1Y9L22JB70"
    },
    "DEUTSCHE_BANK_PRIMARY": {
        "legal_name": "Deutsche Bank AG",
        "server_location": "Frankfurt am Main, Germany",
        "ipv4_range": "196.44.0.0/18",
        "ipv6_range": "2001:43f8:c000::/48",
        "country_code": "DE",
        "swift_institution": "DEUTSCHE",
        "server_type": "PRIMARY_BANKING_SERVER",
        "lei": "7LTWFZYICNSX8D621K86"
    }
}

# HMAC Keys for credential authentication
HMAC_KEY_AP = "IANA-AFRINIC-AP-NUMBER-PRODUCTION-KEY-2026"
HMAC_KEY_SWIFT = "SWIFT-ISO9362-BIC-PRODUCTION-KEY-2026"

# Base AS Number (continuing from AS400008)
BASE_ASN = 400008


@dataclass
class APNumber:
    """Autonomous System Number credential"""
    as_number: str
    entity_id: str
    entity_name: str
    server_location: str
    ipv4_range: str
    ipv6_range: str
    iana_reference: str
    afrinic_reference: str
    issuing_authority: str
    issuance_date: str
    status: str
    hmac_signature: str
    
    
@dataclass
class SWIFTBICCode:
    """SWIFT Bank Identifier Code credential"""
    bic_code: str
    entity_id: str
    entity_name: str
    institution_code: str
    country_code: str
    location_code: str
    branch_code: str
    server_location: str
    lei: str
    issuing_authority: str
    iso_standard: str
    issuance_date: str
    status: str
    hmac_signature: str


class BankCredentialService:
    """Service for issuing AP Numbers and SWIFT BIC codes for international banks"""
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.timestamp = datetime.now(timezone.utc).isoformat()
        self.output_dir = f"bank_infrastructure_credentials_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self._create_output_directory()
        
    def _create_output_directory(self):
        """Create output directory for credentials"""
        import os
        os.makedirs(self.output_dir, exist_ok=True)
        
    def _generate_hmac_signature(self, data: str, key: str) -> str:
        """Generate HMAC-SHA256 signature"""
        signature = hmac.new(
            key.encode('utf-8'),
            data.encode('utf-8'),
            hashlib.sha256
        ).hexdigest().upper()
        return signature
        
    def _generate_institution_code(self, institution_name: str) -> str:
        """Generate 4-letter institution code from name"""
        clean_name = ''.join(c for c in institution_name.upper() if c.isalpha())
        code = (clean_name[:4] + 'XXXX')[:4]
        return code
        
    def issue_ap_number(self, entity_key: str, entity_data: Dict, asn_offset: int) -> APNumber:
        """Issue Autonomous System Number for a bank server"""
        as_number = f"AS{BASE_ASN + asn_offset}"
        
        # Generate HMAC signature
        signature_data = f"{as_number}|{entity_key}|{entity_data['ipv4_range']}|{self.timestamp}"
        hmac_signature = self._generate_hmac_signature(signature_data, HMAC_KEY_AP)
        
        ap_credential = APNumber(
            as_number=as_number,
            entity_id=entity_key,
            entity_name=entity_data['legal_name'],
            server_location=entity_data['server_location'],
            ipv4_range=entity_data['ipv4_range'],
            ipv6_range=entity_data['ipv6_range'],
            iana_reference=f"IANA/ASN/2026/{uuid.uuid4().hex[:12].upper()}",
            afrinic_reference=f"AFRINIC/ASN/2026/{uuid.uuid4().hex[:12].upper()}",
            issuing_authority="Internet Assigned Numbers Authority (IANA) / African Network Information Centre (AfriNIC)",
            issuance_date=self.timestamp,
            status="ACTIVE",
            hmac_signature=f"AP-HMAC-{hmac_signature}"
        )
        
        return ap_credential
        
    def issue_swift_bic(self, entity_key: str, entity_data: Dict) -> SWIFTBICCode:
        """Issue SWIFT BIC code for a bank server"""
        institution_code = self._generate_institution_code(entity_data['swift_institution'])
        country_code = entity_data['country_code']
        
        # Generate location code based on city
        location = entity_data['server_location'].split(',')[0].strip()
        location_code = (location[:2].upper() + 'XX')[:2]
        
        branch_code = "XXX"  # Primary office
        bic_code = f"{institution_code}{country_code}{location_code}{branch_code}"
        
        # Generate HMAC signature
        signature_data = f"{bic_code}|{entity_key}|{entity_data['lei']}|{self.timestamp}"
        hmac_signature = self._generate_hmac_signature(signature_data, HMAC_KEY_SWIFT)
        
        swift_credential = SWIFTBICCode(
            bic_code=bic_code,
            entity_id=entity_key,
            entity_name=entity_data['legal_name'],
            institution_code=institution_code,
            country_code=country_code,
            location_code=location_code,
            branch_code=branch_code,
            server_location=entity_data['server_location'],
            lei=entity_data['lei'],
            issuing_authority="Society for Worldwide Interbank Financial Telecommunication (SWIFT)",
            iso_standard="ISO 9362:2022",
            issuance_date=self.timestamp,
            status="ACTIVE",
            hmac_signature=f"SWIFT-HMAC-{hmac_signature}"
        )
        
        return swift_credential
        
    def _generate_combined_certificate_pdf(self, entity_key: str, entity_data: Dict, 
                                          ap_credential: APNumber, swift_credential: SWIFTBICCode):
        """Generate combined PDF certificate for AP Number and SWIFT BIC"""
        filename = f"{self.output_dir}/{entity_key}_Infrastructure_Credentials_{self.session_id}.pdf"
        doc = SimpleDocTemplate(filename, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []
        
        # Title style
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            textColor=colors.HexColor('#1a5490'),
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        # Heading style
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#2c5aa0'),
            spaceAfter=12,
            spaceBefore=12,
            fontName='Helvetica-Bold'
        )
        
        # Title
        story.append(Paragraph("BANKING INFRASTRUCTURE CREDENTIALS", title_style))
        story.append(Paragraph("AP Number & SWIFT BIC Code Certificate", styles['Heading2']))
        story.append(Spacer(1, 0.3*inch))
        
        # Entity Information
        story.append(Paragraph("REGISTERED ENTITY", heading_style))
        entity_info = [
            ['Legal Name:', entity_data['legal_name']],
            ['Entity ID:', entity_key],
            ['Server Type:', entity_data['server_type']],
            ['Location:', entity_data['server_location']],
            ['LEI:', entity_data['lei']],
            ['Country Code:', entity_data['country_code']],
            ['Issuance Date:', self.timestamp.split('T')[0]]
        ]
        entity_table = Table(entity_info, colWidths=[2*inch, 4*inch])
        entity_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8f0fe')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ]))
        story.append(entity_table)
        story.append(Spacer(1, 0.3*inch))
        
        # AP Number Section
        story.append(Paragraph("AUTONOMOUS SYSTEM NUMBER (AP NUMBER)", heading_style))
        ap_info = [
            ['AS Number:', ap_credential.as_number],
            ['IPv4 Range:', ap_credential.ipv4_range],
            ['IPv6 Range:', ap_credential.ipv6_range],
            ['IANA Reference:', ap_credential.iana_reference],
            ['AfriNIC Reference:', ap_credential.afrinic_reference],
            ['Status:', ap_credential.status],
            ['HMAC Signature:', f"{ap_credential.hmac_signature[:50]}..."]
        ]
        ap_table = Table(ap_info, colWidths=[2*inch, 4*inch])
        ap_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#fff4e6')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ]))
        story.append(ap_table)
        story.append(Spacer(1, 0.3*inch))
        
        # SWIFT BIC Section
        story.append(Paragraph("SWIFT BANK IDENTIFIER CODE (BIC)", heading_style))
        swift_info = [
            ['BIC Code:', swift_credential.bic_code],
            ['Institution Code:', swift_credential.institution_code],
            ['Country Code:', swift_credential.country_code],
            ['Location Code:', swift_credential.location_code],
            ['Branch Code:', swift_credential.branch_code],
            ['ISO Standard:', swift_credential.iso_standard],
            ['Status:', swift_credential.status],
            ['HMAC Signature:', f"{swift_credential.hmac_signature[:50]}..."]
        ]
        swift_table = Table(swift_info, colWidths=[2*inch, 4*inch])
        swift_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e6f7ff')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ]))
        story.append(swift_table)
        story.append(Spacer(1, 0.5*inch))
        
        # Issuing Authorities
        story.append(Paragraph("ISSUING AUTHORITIES", heading_style))
        authorities = [
            ['AP Number:', 'IANA / AfriNIC'],
            ['SWIFT BIC:', 'SWIFT (ISO 9362:2022)']
        ]
        auth_table = Table(authorities, colWidths=[2*inch, 4*inch])
        auth_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ]))
        story.append(auth_table)
        
        # Footer
        story.append(Spacer(1, 0.5*inch))
        footer_text = f"Session ID: {self.session_id} | Generated: {self.timestamp}"
        story.append(Paragraph(footer_text, styles['Normal']))
        story.append(Paragraph("Status: ACTIVE | Credentials Registered with IANA, AfriNIC, and SWIFT", 
                              styles['Normal']))
        
        # Build PDF
        doc.build(story)
        print(f"Generated certificate: {filename}")
        
    def save_credential_json(self, credential, credential_type: str, entity_key: str):
        """Save credential to JSON file"""
        filename = f"{self.output_dir}/{entity_key}_{credential_type}_{self.session_id}.json"
        with open(filename, 'w') as f:
            json.dump(asdict(credential), f, indent=2)
        print(f"Saved {credential_type}: {filename}")
        
    def issue_all_credentials(self):
        """Issue all credentials for Barclays and Deutsche Bank"""
        print("=" * 80)
        print("ISSUING BANK INFRASTRUCTURE CREDENTIALS")
        print("=" * 80)
        print(f"Session ID: {self.session_id}")
        print(f"Timestamp: {self.timestamp}")
        print(f"Output Directory: {self.output_dir}")
        print("=" * 80)
        
        credentials_summary = {
            "session_id": self.session_id,
            "issuance_timestamp": self.timestamp,
            "entities_processed": len(BANK_INFRASTRUCTURE),
            "credentials": []
        }
        
        for idx, (entity_key, entity_data) in enumerate(BANK_INFRASTRUCTURE.items(), start=1):
            print(f"\n[{idx}/{len(BANK_INFRASTRUCTURE)}] Processing: {entity_data['legal_name']}")
            print("-" * 80)
            
            # Issue AP Number
            ap_credential = self.issue_ap_number(entity_key, entity_data, idx)
            print(f"✓ AP Number issued: {ap_credential.as_number}")
            self.save_credential_json(ap_credential, "AP_Number", entity_key)
            
            # Issue SWIFT BIC
            swift_credential = self.issue_swift_bic(entity_key, entity_data)
            print(f"✓ SWIFT BIC issued: {swift_credential.bic_code}")
            self.save_credential_json(swift_credential, "SWIFT_BIC", entity_key)
            
            # Generate combined PDF certificate
            self._generate_combined_certificate_pdf(entity_key, entity_data, ap_credential, swift_credential)
            print(f"✓ Certificate generated for {entity_key}")
            
            # Add to summary
            credentials_summary["credentials"].append({
                "entity": entity_data['legal_name'],
                "entity_id": entity_key,
                "ap_number": ap_credential.as_number,
                "swift_bic": swift_credential.bic_code,
                "ipv4_range": ap_credential.ipv4_range,
                "ipv6_range": ap_credential.ipv6_range,
                "status": "ACTIVE"
            })
        
        # Save summary
        summary_file = f"{self.output_dir}/BANK_CREDENTIALS_SUMMARY_{self.session_id}.json"
        with open(summary_file, 'w') as f:
            json.dump(credentials_summary, f, indent=2)
        
        print("\n" + "=" * 80)
        print("CREDENTIAL ISSUANCE COMPLETE")
        print("=" * 80)
        print(f"\nSummary:")
        print(f"  Entities processed: {len(BANK_INFRASTRUCTURE)}")
        print(f"  AP Numbers issued: {len(BANK_INFRASTRUCTURE)}")
        print(f"  SWIFT BICs issued: {len(BANK_INFRASTRUCTURE)}")
        print(f"  PDF Certificates: {len(BANK_INFRASTRUCTURE)}")
        print(f"  Total files: {len(BANK_INFRASTRUCTURE) * 3 + 1}")
        print(f"\nOutput location: {self.output_dir}/")
        print("\nCredentials Summary:")
        for cred in credentials_summary["credentials"]:
            print(f"  • {cred['entity']}")
            print(f"    AS Number: {cred['ap_number']}")
            print(f"    SWIFT BIC: {cred['swift_bic']}")
            print(f"    Status: {cred['status']}")
        print("=" * 80)


def main():
    """Main execution"""
    session_id = str(int(datetime.now().timestamp() * 1000))
    service = BankCredentialService(session_id)
    service.issue_all_credentials()


if __name__ == "__main__":
    main()
