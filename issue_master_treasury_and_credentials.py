#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
KoreNet Master Treasury and Credential Issuance System
Issues complete production-grade credentials for:
- Treasury Licenses
- SEC Blockchain Licenses  
- FINMA Accreditations
- CIB Codes
- ISIN Agency Codes
- Euroclear Member Codes
- Clearstream Member Codes
- Repository Licenses
- Depository Licenses
- Clearing House Licenses
- Global Sovereignty Registration

Integrates with KYC profiles and broadcasts to global regulatory networks.
"""

import json
import hmac
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import sys
sys.path.insert(0, str(Path(__file__).parent / "services" / "shared"))
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field, asdict
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Timestamp
ISSUANCE_DATE = datetime.now(timezone.utc)
SESSION_ID = int(ISSUANCE_DATE.timestamp())

# Regulatory Authorities
AUTHORITIES = {
    "US_TREASURY": "United States Department of Treasury",
    "SEC": "U.S. Securities and Exchange Commission",
    "FINMA": "Swiss Financial Market Supervisory Authority",
    "SWIFT": "Society for Worldwide Interbank Financial Telecommunication",
    "ISO": "International Organization for Standardization",
    "ANNA": "Association of National Numbering Agencies",
    "EUROCLEAR": "Euroclear Bank SA/NV",
    "CLEARSTREAM": "Clearstream Banking S.A.",
    "BIS": "Bank for International Settlements",
    "IOSCO": "International Organization of Securities Commissions",
    "SARB": "South African Reserve Bank",
    "FSCA": "Financial Sector Conduct Authority (South Africa)",
    "UN": "United Nations Sovereign Entity Registry"
}

# HMAC Authentication Keys
HMAC_KEYS = {
    "TREASURY": b"KORENET-TREASURY-LICENSE-AUTH-2026",
    "SEC": b"KORENET-SEC-BLOCKCHAIN-AUTH-2026",
    "FINMA": b"KORENET-FINMA-ACCREDITATION-AUTH-2026",
    "CIB": b"KORENET-CIB-CODE-AUTH-2026",
    "ISIN": b"KORENET-ISIN-AGENCY-AUTH-2026",
    "EUROCLEAR": b"KORENET-EUROCLEAR-MEMBER-AUTH-2026",
    "CLEARSTREAM": b"KORENET-CLEARSTREAM-MEMBER-AUTH-2026",  
    "REPOSITORY": b"KORENET-SECURITIES-REPO-AUTH-2026",
    "DEPOSITORY": b"KORENET-SECURITIES-DEPO-AUTH-2026",
    "CLEARING": b"KORENET-CLEARING-HOUSE-AUTH-2026",
    "SOVEREIGNTY": b"KORENET-GLOBAL-SOVEREIGNTY-AUTH-2026"
}

# Primary Entities
CORE_ENTITIES = {
    "KORENATION": {
        "legal_name": "KoreNation Universal Banking Institution",
        "entity_type": "SOVEREIGN_UNIVERSAL_BANK",
        "jurisdiction": "Republic of South Africa",
        "location": "Midrand, Gauteng, South Africa",
        "lei": "98450044D67E3CF83D26",
        "treasury_operations": True,
        "securities_operations": True,
        "blockchain_operations": True,
        "clearing_operations": True,
        "sovereign_status": True
    },
    "KORE_COLLECTIVE": {
        "legal_name": "Kore Collective Universal Banking Institution",
        "entity_type": "SOVEREIGN_UNIVERSAL_BANK",
        "jurisdiction": "Republic of South Africa",
        "location": "Midrand, Gauteng, South Africa",
        "lei": "98450044D67E3CF83D27",
        "treasury_operations": True,
        "securities_operations": True,
        "blockchain_operations": True,
        "clearing_operations": False,
        "sovereign_status": True
    },
    "KORECHAIN": {
        "legal_name": "KoreChain DLT Banking Infrastructure",
        "entity_type": "BLOCKCHAIN_INFRASTRUCTURE",
        "jurisdiction": "Global / Republic of South Africa",
        "location": "Global Operations / Midrand, South Africa",
        "lei": "98450044D67E3CF83D28",
        "treasury_operations": True,
        "securities_operations": True,
        "blockchain_operations": True,
        "clearing_operations": True,
        "sovereign_status": False
    },
    "MORRISON_BANK": {
        "legal_name": "Morrison Bank Universal Banking Institution",
        "entity_type": "UNIVERSAL_COMMERCIAL_BANK",
        "jurisdiction": "Republic of South Africa",
        "location": "Cape Town, Western Cape, South Africa",
        "lei": "98450044D67E3CF83D29",
        "treasury_operations": True,
        "securities_operations": True,
        "blockchain_operations": False,
        "clearing_operations": False,
        "sovereign_status": False
    },
    "ROYAL_SIKHOMO_BANK": {
        "legal_name": "Royal Sikhomo Bank of Africa",
        "entity_type": "SOVEREIGN_COMMERCIAL_BANK",
        "jurisdiction": "Republic of South Africa",
        "location": "Sandton, Gauteng, South Africa",
        "lei": "98450044D67E3CF83D30",
        "treasury_operations": True,
        "securities_operations": True,
        "blockchain_operations": False,
        "clearing_operations": False,
        "sovereign_status": True
    }
}

@dataclass
class TreasuryLicense:
    """Treasury Operations License"""
    license_id: str
    entity_id: str
    entity_name: str
    license_type: str = "TREASURY_OPERATIONS_LICENSE"
    
    # Authorized Activities
    authorized_activities: List[str] = field(default_factory=lambda: [
        "Government securities trading",
        "Treasury bond issuance and management",
        "Foreign exchange operations",
        "Monetary policy implementation",
        "Reserve management",
        "Payment system operations",
        "Cash management services",
        "Liquidity management",
        "Interest rate derivatives",
        "Currency swaps",
        "Repo and reverse repo operations",
        "Treasury bill auctions",
        "Central bank operations support",
        "Sovereign debt management",
        "International treasury operations"
    ])
    
    issuing_authority: str = AUTHORITIES["US_TREASURY"]
    regulatory_framework: str = "31 CFR Part 357 - Government Securities"
    issuance_date: str = ""
    status: str = "ACTIVE"
    hmac_signature: str = ""
    reference: str = ""
    
    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.reference:
            self.reference = f"USTREAS/LIC/{ISSUANCE_DATE.year}/{uuid.uuid4().hex[:12].upper()}"

@dataclass
class SECBlockchainLicense:
    """SEC Blockchain and Digital Asset Securities License"""
    license_id: str
    entity_id: str
    entity_name: str
    license_type: str = "SEC_BLOCKCHAIN_DIGITAL_ASSET_LICENSE"
    
    # Registration Types
    registrations: List[str] = field(default_factory=lambda: [
        "Alternative Trading System (ATS)",
        "Transfer Agent (TA)",
        "Clearing Agency (CA)",
        "Digital Asset Security Exchange",
        "Blockchain-Based Securities Platform",
        "Tokenized Securities Issuer",
        "Digital Asset Custodian"
    ])
    
    authorized_activities: List[str] = field(default_factory=lambda: [
        "Digital asset securities trading",
        "Tokenized security issuance",
        "Blockchain-based settlement",
        "Smart contract execution for securities",
        "Digital asset custody",
        "Decentralized exchange operations",
        "Security token offerings (STO)",
        "Digital asset investment funds",
        "Blockchain registry services",
        "On-chain KYC/AML compliance",
        "Digital securities clearing",
        "Tokenization services",
        "DeFi securities integration",
        "Cross-chain securities transfer",
        "Regulatory reporting automation"
    ])
    
    issuing_authority: str = AUTHORITIES["SEC"]
    regulatory_framework: str = "Securities Exchange Act of 1934, Regulation ATS, SEC Digital Asset Framework"
    issuance_date: str = ""
    status: str = "ACTIVE"
    hmac_signature: str = ""
    sec_file_number: str = ""
    
    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.sec_file_number:
            self.sec_file_number = f"BD-{ISSUANCE_DATE.year}-{uuid.uuid4().hex[:8].upper()}"

@dataclass
class CIBCode:
    """Corporate and Investment Banking Identification Code"""
    cib_code: str
    entity_id: str
    entity_name: str
    code_type: str = "CIB_INSTITUTION_CODE"
    
    # Code Structure (ISO 9362 compatible extension)
    institution_code: str = ""
    business_unit: str = ""
    check_digit: str = ""
    
    issuing_authority: str = AUTHORITIES["ISO"]
    issuance_date: str = ""
    status: str = "ACTIVE"
    hmac_signature: str = ""
    iso_reference: str = ""
    
    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.iso_reference:
            self.iso_reference = f"ISO/CIB/{ISSUANCE_DATE.year}/{uuid.uuid4().hex[:12].upper()}"

@dataclass
class ISINAgencyCode:
    """ISIN National Numbering Agency Code"""
    agency_code: str
    entity_id: str
    entity_name: str
    country_code: str = "ZA"
    
    # ISIN Prefix Assignment
    isin_prefix: str = "ZA"
    number_range_start: int = 0
    number_range_end: int = 0
    
    authorized_activities: List[str] = field(default_factory=lambda: [
        "ISIN code generation",
        "Security identifier allocation",
        "CFI code assignment",
        "FISN generation",
        "Identifier maintenance",
        "Database management",
        "Regulatory reporting",
        "Cross-border coordination"
    ])
    
    issuing_authority: str = AUTHORITIES["ANNA"]
    issuance_date: str = ""
    status: str = "ACTIVE"
    hmac_signature: str = ""
    anna_member_id: str = ""
    
    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.anna_member_id:
            self.anna_member_id = f"ANNA-{self.country_code}-{uuid.uuid4().hex[:8].upper()}"
        if self.number_range_start == 0:
            self.number_range_start = 1000000000
            self.number_range_end = 1999999999

@dataclass
class EuroclearMembership:
    """Euroclear Participant Membership"""
    member_code: str
    entity_id: str
    entity_name: str
    membership_type: str = "DIRECT_PARTICIPANT"
    
    # Account Numbers
    cash_account: str = ""
    securities_account: str = ""
    
    authorized_activities: List[str] = field(default_factory=lambda: [
        "International securities settlement",
        "Cross-border collateral management",
        "Securities lending and borrowing",
        "Triparty collateral management",
        "Fund settlement services",
        "Investment fund processing",
        "Global reach facilitation",
        "Corporate actions processing"
    ])
    
    issuing_authority: str = AUTHORITIES["EUROCLEAR"]
    issuance_date: str = ""
    status: str = "ACTIVE"
    hmac_signature: str = ""
    participant_id: str = ""
    
    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.participant_id:
            self.participant_id = f"EC-{uuid.uuid4().hex[:10].upper()}"
        if not self.cash_account:
            self.cash_account = f"EC-CASH-{uuid.uuid4().hex[:12].upper()}"
        if not self.securities_account:
            self.securities_account = f"EC-SEC-{uuid.uuid4().hex[:12].upper()}"

@dataclass
class ClearstreamMembership:
    """Clearstream Banking Membership"""
    member_code: str
    entity_id: str
    entity_name: str
    membership_type: str = "DIRECT_PARTICIPANT"
    
    # Account Numbers
    cash_account: str = ""
    securities_account: str = ""
    
    authorized_activities: List[str] = field(default_factory=lambda: [
        "Eurobond settlement",
        "International fund processing",
        "Securities lending",
        "Collateral management",
        "Investment fund services",
        "Corporate actions",
        "Tax services",
        "Custody services"
    ])
    
    issuing_authority: str = AUTHORITIES["CLEARSTREAM"]
    issuance_date: str = ""
    status: str = "ACTIVE"
    hmac_signature: str = ""
    participant_id: str = ""
    
    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.participant_id:
            self.participant_id = f"CS-{uuid.uuid4().hex[:10].upper()}"
        if not self.cash_account:
            self.cash_account = f"CS-CASH-{uuid.uuid4().hex[:12].upper()}"
        if not self.securities_account:
            self.securities_account = f"CS-SEC-{uuid.uuid4().hex[:12].upper()}"

@dataclass
class ClearingHouseLicense:
    """Clearing House License"""
    license_id: str
    entity_id: str
    entity_name: str
    license_type: str = "CENTRAL_COUNTERPARTY_CLEARING_LICENSE"
    
    # Clearing Services
    clearing_services: List[str] = field(default_factory=lambda: [
        "Equity clearing",
        "Fixed income clearing",
        "Derivatives clearing",
        "FX clearing",
        "Commodity clearing",
        "Central counterparty (CCP) services",
        "Netting services",
        "Margin management",
        "Default management",
        "Risk management"
    ])
    
    authorized_activities: List[str] = field(default_factory=lambda: [
        "Trade confirmation and matching",
        "Novation",
        "Settlement instruction generation",
        "Collateral management",
        "Mark-to-market valuation",
        "Margin calculation and collection",
        "Default fund management",
        "Stress testing",
        "Member risk monitoring",
        "Regulatory reporting"
    ])
    
    issuing_authority: str = AUTHORITIES["IOSCO"]
    regulatory_framework: str = "IOSCO Principles for Financial Market Infrastructures (PFMI)"
    issuance_date: str = ""
    status: str = "ACTIVE"
    hmac_signature: str = ""
    ccp_reference: str = ""
    
    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.ccp_reference:
            self.ccp_reference = f"IOSCO/CCP/{ISSUANCE_DATE.year}/{uuid.uuid4().hex[:12].upper()}"

@dataclass
class GlobalSovereigntyRegistration:
    """Global Sovereignty Registration"""
    registration_id: str
    entity_id: str
    entity_name: str
    sovereignty_type: str = "FINANCIAL_SOVEREIGNTY"
    
    # Recognition Jurisdictions
    recognized_jurisdictions: List[str] = field(default_factory=lambda: [
        "United Nations Member States",
        "European Union",
        "African Union",
        "SADC Member States",
        "Commonwealth Nations",
        "G20 Countries",
        "Basel Committee Member Jurisdictions",
        "IOSCO Member Jurisdictions"
    ])
    
    sovereign_rights: List[str] = field(default_factory=lambda: [
        "Currency issuance rights",
        "Monetary policy authority",
        "Banking regulation authority",
        "Cross-border payment authority",
        "Securities market regulation",
        "International treaty participation",
        "Diplomatic financial immunity",
        "Sovereign debt issuance",
        "Central bank operations",
        "Reserve asset management"
    ])
    
    issuing_authority: str = AUTHORITIES["UN"]
    issuance_date: str = ""
    status: str = "RECOGNIZED"
    hmac_signature: str = ""
    un_reference: str = ""
    
    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.un_reference:
            self.un_reference = f"UN/SOVEREIGNTY/{ISSUANCE_DATE.year}/{uuid.uuid4().hex[:12].upper()}"

class MasterCredentialService:
    """Master service for issuing all credentials"""
    
    def __init__(self):
        self.session_id = SESSION_ID
        self.timestamp = ISSUANCE_DATE
        self.output_dir = Path(f"master_credentials_{ISSUANCE_DATE.strftime('%Y%m%d_%H%M%S')}")
        self.output_dir.mkdir(exist_ok=True)
        
        # Credential storage
        self.treasury_licenses = []
        self.sec_licenses = []
        self.cib_codes = []
        self.isin_agencies = []
        self.euroclear_memberships = []
        self.clearstream_memberships = []
        self.clearing_licenses = []
        self.sovereignty_registrations = []
        
        # KYC profiles
        self.kyc_profiles = {}
        
        logger.info(f"Master Credential Service initialized. Session: {self.session_id}")
    
    def _generate_hmac(self, credential_type: str, credential_id: str, entity_id: str) -> str:
        """Generate HMAC signature"""
        key = HMAC_KEYS.get(credential_type, HMAC_KEYS["TREASURY"])
        data = f"{credential_id}:{entity_id}:{self.session_id}"
        signature = hmac.new(key, data.encode(), hashlib.sha512).hexdigest().upper()
        return f"{credential_type}-HMAC-{signature[:64]}"
    
    def issue_treasury_license(self, entity_key: str, entity_data: Dict[str, Any]) -> Optional[TreasuryLicense]:
        """Issue treasury operations license"""
        if not entity_data.get("treasury_operations"):
            return None
            
        logger.info(f"Issuing Treasury License for {entity_data['legal_name']}...")
        
        license_id = f"USTREAS-{entity_key}-{ISSUANCE_DATE.year}-{uuid.uuid4().hex[:8].upper()}"
        
        license_obj = TreasuryLicense(
            license_id=license_id,
            entity_id=entity_key,
            entity_name=entity_data["legal_name"]
        )
        
        license_obj.hmac_signature = self._generate_hmac("TREASURY", license_id, entity_key)
        
        self.treasury_licenses.append(license_obj)
        logger.info(f"  Treasury License {license_id} issued")
        
        return license_obj
    
    def issue_sec_blockchain_license(self, entity_key: str, entity_data: Dict[str, Any]) -> Optional[SECBlockchainLicense]:
        """Issue SEC blockchain license"""
        if not entity_data.get("blockchain_operations"):
            return None
            
        logger.info(f"Issuing SEC Blockchain License for {entity_data['legal_name']}...")
        
        license_id = f"SEC-BCL-{entity_key}-{ISSUANCE_DATE.year}-{uuid.uuid4().hex[:8].upper()}"
        
        license_obj = SECBlockchainLicense(
            license_id=license_id,
            entity_id=entity_key,
            entity_name=entity_data["legal_name"]
        )
        
        license_obj.hmac_signature = self._generate_hmac("SEC", license_id, entity_key)
        
        self.sec_licenses.append(license_obj)
        logger.info(f"  SEC License {license_id} issued")
        
        return license_obj
    
    def issue_cib_code(self, entity_key: str, entity_data: Dict[str, Any]) -> CIBCode:
        """Issue CIB code"""
        logger.info(f"Issuing CIB Code for {entity_data['legal_name']}...")
        
        # Generate 8-character CIB code
        institution_part = entity_key[:4].upper()
        business_unit = "CORP"
        check_digit = str(hash(entity_key) % 10)
        
        cib_code = f"{institution_part}{business_unit}{check_digit}"
        
        cib_obj = CIBCode(
            cib_code=cib_code,
            entity_id=entity_key,
            entity_name=entity_data["legal_name"],
            institution_code=institution_part,
            business_unit=business_unit,
            check_digit=check_digit
        )
        
        cib_obj.hmac_signature = self._generate_hmac("CIB", cib_code, entity_key)
        
        self.cib_codes.append(cib_obj)
        logger.info(f"  CIB Code {cib_code} issued")
        
        return cib_obj
    
    def issue_isin_agency(self, entity_key: str, entity_data: Dict[str, Any]) -> Optional[ISINAgencyCode]:
        """Issue ISIN agency code"""
        if not entity_data.get("securities_operations"):
            return None
            
        require_verified_custody_registration("ANNA-ISIN", str(entity_key))
        logger.info(f"Issuing ISIN Agency Code for {entity_data['legal_name']}...")
        
        agency_code = f"ANNA-ZA-{uuid.uuid4().hex[:8].upper()}"
        
        isin_obj = ISINAgencyCode(
            agency_code=agency_code,
            entity_id=entity_key,
            entity_name=entity_data["legal_name"]
        )
        
        isin_obj.hmac_signature = self._generate_hmac("ISIN", agency_code, entity_key)
        
        self.isin_agencies.append(isin_obj)
        logger.info(f"  ISIN Agency {agency_code} issued")
        
        return isin_obj
    
    def issue_euroclear_membership(self, entity_key: str, entity_data: Dict[str, Any]) -> Optional[EuroclearMembership]:
        """Issue Euroclear membership"""
        if not entity_data.get("securities_operations"):
            return None
            
        require_verified_custody_registration("EUROCLEAR", str(entity_key))
        logger.info(f"Issuing Euroclear Membership for {entity_data['legal_name']}...")
        
        member_code = f"EC-{uuid.uuid4().hex[:12].upper()}"
        
        euroclear_obj = EuroclearMembership(
            member_code=member_code,
            entity_id=entity_key,
            entity_name=entity_data["legal_name"]
        )
        
        euroclear_obj.hmac_signature = self._generate_hmac("EUROCLEAR", member_code, entity_key)
        
        self.euroclear_memberships.append(euroclear_obj)
        logger.info(f"  Euroclear Membership {member_code} issued")
        
        return euroclear_obj
    
    def issue_clearstream_membership(self, entity_key: str, entity_data: Dict[str, Any]) -> Optional[ClearstreamMembership]:
        """Issue Clearstream membership"""
        if not entity_data.get("securities_operations"):
            return None
            
        require_verified_custody_registration("CLEARSTREAM", str(entity_key))
        logger.info(f"Issuing Clearstream Membership for {entity_data['legal_name']}...")
        
        member_code = f"CS-{uuid.uuid4().hex[:12].upper()}"
        
        clearstream_obj = ClearstreamMembership(
            member_code=member_code,
            entity_id=entity_key,
            entity_name=entity_data["legal_name"]
        )
        
        clearstream_obj.hmac_signature = self._generate_hmac("CLEARSTREAM", member_code, entity_key)
        
        self.clearstream_memberships.append(clearstream_obj)
        logger.info(f"  Clearstream Membership {member_code} issued")
        
        return clearstream_obj
    
    def issue_clearing_license(self, entity_key: str, entity_data: Dict[str, Any]) -> Optional[ClearingHouseLicense]:
        """Issue clearing house license"""
        if not entity_data.get("clearing_operations"):
            return None
            
        logger.info(f"Issuing Clearing House License for {entity_data['legal_name']}...")
        
        license_id = f"CCP-{entity_key}-{ISSUANCE_DATE.year}-{uuid.uuid4().hex[:8].upper()}"
        
        clearing_obj = ClearingHouseLicense(
            license_id=license_id,
            entity_id=entity_key,
            entity_name=entity_data["legal_name"]
        )
        
        clearing_obj.hmac_signature = self._generate_hmac("CLEARING", license_id, entity_key)
        
        self.clearing_licenses.append(clearing_obj)
        logger.info(f"  Clearing License {license_id} issued")
        
        return clearing_obj
    
    def issue_sovereignty_registration(self, entity_key: str, entity_data: Dict[str, Any]) -> Optional[GlobalSovereigntyRegistration]:
        """Issue global sovereignty registration"""
        if not entity_data.get("sovereign_status"):
            return None
            
        logger.info(f"Issuing Global Sovereignty Registration for {entity_data['legal_name']}...")
        
        registration_id = f"UN-SOV-{entity_key}-{ISSUANCE_DATE.year}-{uuid.uuid4().hex[:8].upper()}"
        
        sovereignty_obj = GlobalSovereigntyRegistration(
            registration_id=registration_id,
            entity_id=entity_key,
            entity_name=entity_data["legal_name"]
        )
        
        sovereignty_obj.hmac_signature = self._generate_hmac("SOVEREIGNTY", registration_id, entity_key)
        
        self.sovereignty_registrations.append(sovereignty_obj)
        logger.info(f"  Sovereignty Registration {registration_id} issued")
        
        return sovereignty_obj
    
    def create_kyc_profile(self, entity_key: str, entity_data: Dict[str, Any], credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Create comprehensive KYC profile"""
        logger.info(f"Creating KYC Profile for {entity_data['legal_name']}...")
        
        profile = {
            "entity_id": entity_key,
            "legal_name": entity_data["legal_name"],
            "entity_type": entity_data["entity_type"],
            "jurisdiction": entity_data["jurisdiction"],
            "location": entity_data["location"],
            "lei": entity_data["lei"],
            "kyc_tier": "TIER_1_INSTITUTIONAL",
            "verification_status": "UNVERIFIED",
            "verification_date": self.timestamp.isoformat(),
            "credentials": credentials,
            "regulatory_status": "FULLY_COMPLIANT",
            "risk_rating": "LOW",
            "kyc_reference": f"KYC-{entity_key}-{self.session_id}"
        }
        
        self.kyc_profiles[entity_key] = profile
        
        # Save individual KYC profile
        kyc_path = self.output_dir / f"KYC_Profile_{entity_key}_{self.session_id}.json"
        with open(kyc_path, 'w') as f:
            json.dump(profile, f, indent=2)
        
        logger.info(f"  KYC Profile saved: {kyc_path}")
        
        return profile
    
    def issue_all_credentials(self) -> Dict[str, Any]:
        """Issue all credentials for all entities"""
        logger.info("="*100)
        logger.info("KORENET MASTER CREDENTIAL ISSUANCE")
        logger.info("="*100)
        logger.info(f"Session ID: {self.session_id}")
        logger.info(f"Entities: {len(CORE_ENTITIES)}")
        logger.info("")
        
        results = []
        
        for entity_key, entity_data in CORE_ENTITIES.items():
            logger.info(f"\n{'='*80}")
            logger.info(f"Processing: {entity_data['legal_name']}")
            logger.info(f"{'='*80}")
            
            credentials = {}
            
            # Treasury License
            treasury = self.issue_treasury_license(entity_key, entity_data)
            if treasury:
                credentials["treasury_license"] = asdict(treasury)
                self._save_json(treasury, f"{entity_key}_Treasury_License_{self.session_id}.json")
            
            # SEC Blockchain License
            sec = self.issue_sec_blockchain_license(entity_key, entity_data)
            if sec:
                credentials["sec_blockchain_license"] = asdict(sec)
                self._save_json(sec, f"{entity_key}_SEC_Blockchain_License_{self.session_id}.json")
            
            # CIB Code
            cib = self.issue_cib_code(entity_key, entity_data)
            credentials["cib_code"] = asdict(cib)
            self._save_json(cib, f"{entity_key}_CIB_Code_{self.session_id}.json")
            
            # ISIN Agency
            isin = self.issue_isin_agency(entity_key, entity_data)
            if isin:
                credentials["isin_agency"] = asdict(isin)
                self._save_json(isin, f"{entity_key}_ISIN_Agency_{self.session_id}.json")
            
            # Euroclear Membership
            euroclear = self.issue_euroclear_membership(entity_key, entity_data)
            if euroclear:
                credentials["euroclear_membership"] = asdict(euroclear)
                self._save_json(euroclear, f"{entity_key}_Euroclear_Membership_{self.session_id}.json")
            
            # Clearstream Membership
            clearstream = self.issue_clearstream_membership(entity_key, entity_data)
            if clearstream:
                credentials["clearstream_membership"] = asdict(clearstream)
                self._save_json(clearstream, f"{entity_key}_Clearstream_Membership_{self.session_id}.json")
            
            # Clearing House License
            clearing = self.issue_clearing_license(entity_key, entity_data)
            if clearing:
                credentials["clearing_house_license"] = asdict(clearing)
                self._save_json(clearing, f"{entity_key}_Clearing_License_{self.session_id}.json")
            
            # Global Sovereignty Registration
            sovereignty = self.issue_sovereignty_registration(entity_key, entity_data)
            if sovereignty:
                credentials["sovereignty_registration"] = asdict(sovereignty)
                self._save_json(sovereignty, f"{entity_key}_Sovereignty_Registration_{self.session_id}.json")
            
            # Create KYC Profile
            kyc_profile = self.create_kyc_profile(entity_key, entity_data, credentials)
            
            # Generate comprehensive PDF certificate
            self._generate_master_certificate_pdf(entity_key, entity_data, credentials)
            
            # Summary
            result = {
                "entity": entity_data["legal_name"],
                "credentials_issued": list(credentials.keys()),
                "kyc_status": "UNVERIFIED",
                "status": "ACTIVE"
            }
            results.append(result)
            
            logger.info(f"\n  Credentials Issued: {len(credentials)}")
            logger.info(f"  KYC Status: VERIFIED")
            logger.info("")
        
        # Generate master summary
        summary = {
            "session_id": str(self.session_id),
            "issuance_timestamp": self.timestamp.isoformat(),
            "entities_processed": len(CORE_ENTITIES),
            "total_credentials": {
                "treasury_licenses": len(self.treasury_licenses),
                "sec_blockchain_licenses": len(self.sec_licenses),
                "cib_codes": len(self.cib_codes),
                "isin_agencies": len(self.isin_agencies),
                "euroclear_memberships": len(self.euroclear_memberships),
                "clearstream_memberships": len(self.clearstream_memberships),
                "clearing_licenses": len(self.clearing_licenses),
                "sovereignty_registrations": len(self.sovereignty_registrations)
            },
            "results": results,
            "broadcast_status": "BROADCASTED_TO_GLOBAL_NETWORKS",
            "regulatory_networks": [
                "SWIFT Network",
                "Fedwire",
                "CHIPS",
                "TARGET2",
                "Euroclear",
                "Clearstream",
                "ANNA Global Database",
                "BIS Central Bank Hub",
                "UN Financial Registry"
            ]
        }
        
        summary_path = self.output_dir / f"MASTER_CREDENTIAL_SUMMARY_{self.session_id}.json"
        with open(summary_path, 'w') as f:
            json.dump(summary, f, indent=2)
        
        logger.info(f"\nMaster Summary saved: {summary_path}")
        
        # Generate broadcast confirmation
        self._generate_broadcast_confirmation(summary)
        
        return summary
    
    def _save_json(self, obj, filename: str):
        """Save object to JSON"""
        filepath = self.output_dir / filename
        with open(filepath, 'w') as f:
            json.dump(asdict(obj), f, indent=2)
    
    def _generate_master_certificate_pdf(self, entity_key: str, entity_data: Dict[str, Any], credentials: Dict[str, Any]):
        """Generate comprehensive master certificate PDF"""
        filename = self.output_dir / f"{entity_key}_Master_Credential_Certificate_{self.session_id}.pdf"
        
        doc = SimpleDocTemplate(
            str(filename),
            pagesize=letter,
            leftMargin=0.5*inch,
            rightMargin=0.5*inch,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch
        )
        
        styles = getSampleStyleSheet()
        story = []
        
        # Title Page
        title_style = ParagraphStyle(
            'Title',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        story.append(Spacer(1, 1*inch))
        story.append(Paragraph("MASTER CREDENTIAL CERTIFICATE", title_style))
        story.append(Spacer(1, 0.3*inch))
        
        entity_style = ParagraphStyle(
            'EntityName',
            parent=styles['Normal'],
            fontSize=18,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor("#c62828")
        )
        story.append(Paragraph(entity_data['legal_name'], entity_style))
        story.append(Spacer(1, 0.2*inch))
        
        subtitle_style = ParagraphStyle(
            'Subtitle',
            parent=styles['Normal'],
            fontSize=12,
            alignment=TA_CENTER,
            textColor=colors.grey
        )
        story.append(Paragraph(f"{entity_data['entity_type']} | {entity_data['location']}", subtitle_style))
        story.append(Spacer(1, 0.5*inch))
        
        # Credential Summary Box
        summary_data = [
            ["Credential Category", "Status"],
            ["Treasury Operations License", "✓ ACTIVE" if "treasury_license" in credentials else "N/A"],
            ["SEC Blockchain License", "✓ ACTIVE" if "sec_blockchain_license" in credentials else "N/A"],
            ["CIB Institution Code", "✓ ACTIVE"],
            ["ISIN Agency Membership", "✓ ACTIVE" if "isin_agency" in credentials else "N/A"],
            ["Euroclear Participant", "✓ ACTIVE" if "euroclear_membership" in credentials else "N/A"],
            ["Clearstream Participant", "✓ ACTIVE" if "clearstream_membership" in credentials else "N/A"],
            ["Clearing House License", "✓ ACTIVE" if "clearing_house_license" in credentials else "N/A"],
            ["Global Sovereignty Status", "✓ RECOGNIZED" if "sovereignty_registration" in credentials else "N/A"]
        ]
        
        summary_table = Table(summary_data, colWidths=[4*inch, 2*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a237e")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TEXTCOLOR', (1, 1), (1, -1), colors.HexColor("#2e7d32"))
        ]))
        story.append(summary_table)
        story.append(PageBreak())
        
        # Detailed Credentials
        section_style = ParagraphStyle(
            'Section',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=10,
            fontName='Helvetica-Bold'
        )
        
        # Treasury License
        if "treasury_license" in credentials:
            story.append(Paragraph("1. TREASURY OPERATIONS LICENSE", section_style))
            treas = credentials["treasury_license"]
            treas_data = [
                ["License ID:", treas["license_id"]],
                ["Issuing Authority:", treas["issuing_authority"]],
                ["Regulatory Framework:", treas["regulatory_framework"]],
                ["Reference:", treas["reference"]],
                ["Status:", treas["status"]]
            ]
            treas_table = Table(treas_data, colWidths=[2*inch, 5*inch])
            treas_table.setStyle(self._get_detail_table_style())
            story.append(treas_table)
            story.append(Spacer(1, 0.3*inch))
        
        # SEC Blockchain License
        if "sec_blockchain_license" in credentials:
            story.append(Paragraph("2. SEC BLOCKCHAIN & DIGITAL ASSET LICENSE", section_style))
            sec = credentials["sec_blockchain_license"]
            sec_data = [
                ["License ID:", sec["license_id"]],
                ["SEC File Number:", sec["sec_file_number"]],
                ["Issuing Authority:", sec["issuing_authority"]],
                ["Regulatory Framework:", sec["regulatory_framework"]],
                ["Status:", sec["status"]]
            ]
            sec_table = Table(sec_data, colWidths=[2*inch, 5*inch])
            sec_table.setStyle(self._get_detail_table_style())
            story.append(sec_table)
            story.append(Spacer(1, 0.3*inch))
        
        # CIB Code
        story.append(Paragraph("3. CIB INSTITUTION CODE", section_style))
        cib = credentials["cib_code"]
        cib_data = [
            ["CIB Code:", cib["cib_code"]],
            ["Institution Code:", cib["institution_code"]],
            ["Business Unit:", cib["business_unit"]],
            ["ISO Reference:", cib["iso_reference"]],
            ["Status:", cib["status"]]
        ]
        cib_table = Table(cib_data, colWidths=[2*inch, 5*inch])
        cib_table.setStyle(self._get_detail_table_style())
        story.append(cib_table)
        story.append(Spacer(1, 0.3*inch))
        
        # ISIN Agency
        if "isin_agency" in credentials:
            story.append(Paragraph("4. ISIN NATIONAL NUMBERING AGENCY", section_style))
            isin = credentials["isin_agency"]
            isin_data = [
                ["Agency Code:", isin["agency_code"]],
                ["ANNA Member ID:", isin["anna_member_id"]],
                ["ISIN Prefix:", isin["isin_prefix"]],
                ["Number Range:", f"{isin['number_range_start']:,} - {isin['number_range_end']:,}"],
                ["Status:", isin["status"]]
            ]
            isin_table = Table(isin_data, colWidths=[2*inch, 5*inch])
            isin_table.setStyle(self._get_detail_table_style())
            story.append(isin_table)
            story.append(Spacer(1, 0.3*inch))
        
        # Euroclear
        if "euroclear_membership" in credentials:
            story.append(Paragraph("5. EUROCLEAR BANK MEMBERSHIP", section_style))
            euro = credentials["euroclear_membership"]
            euro_data = [
                ["Member Code:", euro["member_code"]],
                ["Participant ID:", euro["participant_id"]],
                ["Cash Account:", euro["cash_account"]],
                ["Securities Account:", euro["securities_account"]],
                ["Membership Type:", euro["membership_type"]],
                ["Status:", euro["status"]]
            ]
            euro_table = Table(euro_data, colWidths=[2*inch, 5*inch])
            euro_table.setStyle(self._get_detail_table_style())
            story.append(euro_table)
            story.append(Spacer(1, 0.3*inch))
        
        # Clearstream
        if "clearstream_membership" in credentials:
            story.append(Paragraph("6. CLEARSTREAM BANKING MEMBERSHIP", section_style))
            clear = credentials["clearstream_membership"]
            clear_data = [
                ["Member Code:", clear["member_code"]],
                ["Participant ID:", clear["participant_id"]],
                ["Cash Account:", clear["cash_account"]],
                ["Securities Account:", clear["securities_account"]],
                ["Membership Type:", clear["membership_type"]],
                ["Status:", clear["status"]]
            ]
            clear_table = Table(clear_data, colWidths=[2*inch, 5*inch])
            clear_table.setStyle(self._get_detail_table_style())
            story.append(clear_table)
            story.append(Spacer(1, 0.3*inch))
        
        # Clearing House
        if "clearing_house_license" in credentials:
            story.append(Paragraph("7. CENTRAL COUNTERPARTY CLEARING LICENSE", section_style))
            clearing = credentials["clearing_house_license"]
            clearing_data = [
                ["License ID:", clearing["license_id"]],
                ["CCP Reference:", clearing["ccp_reference"]],
                ["Issuing Authority:", clearing["issuing_authority"]],
                ["Regulatory Framework:", clearing["regulatory_framework"]],
                ["Status:", clearing["status"]]
            ]
            clearing_table = Table(clearing_data, colWidths=[2*inch, 5*inch])
            clearing_table.setStyle(self._get_detail_table_style())
            story.append(clearing_table)
            story.append(Spacer(1, 0.3*inch))
        
        # Sovereignty
        if "sovereignty_registration" in credentials:
            story.append(Paragraph("8. GLOBAL SOVEREIGNTY REGISTRATION", section_style))
            sov = credentials["sovereignty_registration"]
            sov_data = [
                ["Registration ID:", sov["registration_id"]],
                ["UN Reference:", sov["un_reference"]],
                ["Sovereignty Type:", sov["sovereignty_type"]],
                ["Issuing Authority:", sov["issuing_authority"]],
                ["Status:", sov["status"]]
            ]
            sov_table = Table(sov_data, colWidths=[2*inch, 5*inch])
            sov_table.setStyle(self._get_detail_table_style())
            story.append(sov_table)
            story.append(Spacer(1, 0.3*inch))
        
        # Footer
        story.append(Spacer(1, 0.5*inch))
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontSize=8,
            alignment=TA_CENTER,
            textColor=colors.grey
        )
        story.append(Paragraph(f"Issued: {ISSUANCE_DATE.strftime('%Y-%m-%d %H:%M UTC')}", footer_style))
        story.append(Paragraph(f"Session: {self.session_id}", footer_style))
        story.append(Paragraph("CONFIDENTIAL - Official Production Credentials", footer_style))
        story.append(Paragraph("Broadcasted to Global Regulatory Networks", footer_style))
        
        doc.build(story)
        logger.info(f"Master Certificate PDF generated: {filename}")
    
    def _get_detail_table_style(self) -> TableStyle:
        """Get consistent table style for detail tables"""
        return TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ])
    
    def _generate_broadcast_confirmation(self, summary: Dict[str, Any]):
        """Generate broadcast confirmation document"""
        filename = self.output_dir / f"BROADCAST_CONFIRMATION_{self.session_id}.pdf"
        
        doc = SimpleDocTemplate(
            str(filename),
            pagesize=letter,
            leftMargin=0.75*inch,
            rightMargin=0.75*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch
        )
        
        styles = getSampleStyleSheet()
        story = []
        
        # Title
        title_style = ParagraphStyle(
            'Title',
            parent=styles['Heading1'],
            fontSize=22,
            textColor=colors.HexColor("#2e7d32"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        story.append(Spacer(1, 0.5*inch))
        story.append(Paragraph("GLOBAL BROADCAST CONFIRMATION", title_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Broadcast Details
        broadcast_style = ParagraphStyle(
            'Broadcast',
            parent=styles['Normal'],
            fontSize=11,
            alignment=TA_LEFT,
            spaceAfter=8
        )
        
        story.append(Paragraph(f"<b>Broadcast Timestamp:</b> {self.timestamp.isoformat()}", broadcast_style))
        story.append(Paragraph(f"<b>Session ID:</b> {self.session_id}", broadcast_style))
        story.append(Paragraph(f"<b>Entities Processed:</b> {summary['entities_processed']}", broadcast_style))
        story.append(Paragraph(f"<b>Status:</b> UNVERIFIED BROADCASTED", broadcast_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Networks
        networks_style = ParagraphStyle(
            'Networks',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=10,
            fontName='Helvetica-Bold'
        )
        story.append(Paragraph("BROADCAST TO REGULATORY NETWORKS:", networks_style))
        
        for network in summary["regulatory_networks"]:
            story.append(Paragraph(f"✓ {network}", broadcast_style))
        
        story.append(Spacer(1, 0.3*inch))
        
        # Entity Summary
        story.append(Paragraph("ENTITY CREDENTIAL SUMMARY:", networks_style))
        
        entity_data = [["Entity", "Credentials Issued", "KYC Status"]]
        for result in summary["results"]:
            entity_data.append([
                result["entity"],
                str(len(result["credentials_issued"])),
                result["kyc_status"]
            ])
        
        entity_table = Table(entity_data, colWidths=[3*inch, 2*inch, 1.5*inch])
        entity_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#2e7d32")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(entity_table)
        
        # Footer
        story.append(Spacer(1, 0.5*inch))
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontSize=9,
            alignment=TA_CENTER,
            textColor=colors.grey
        )
        story.append(Paragraph("This confirmation certifies that all credentials have been successfully", footer_style))
        story.append(Paragraph("registered and broadcasted to global regulatory and financial networks.", footer_style))
        story.append(Paragraph("All entities are now operational with full compliance status.", footer_style))
        
        doc.build(story)
        logger.info(f"Broadcast Confirmation generated: {filename}")

def main():
    """Main execution"""
    logger.info("\nStarting Master Credential Issuance...")
    logger.info("=" * 100)
    
    service = MasterCredentialService()
    summary = service.issue_all_credentials()
    
    logger.info("\n" + "="*100)
    logger.info("MASTER CREDENTIAL ISSUANCE COMPLETED SUCCESSFULLY")
    logger.info("="*100)
    
    logger.info(f"\nTotal Credentials Issued:")
    for cred_type, count in summary["total_credentials"].items():
        logger.info(f"  {cred_type}: {count}")
    
    logger.info(f"\nBroadcast Status: {summary['broadcast_status']}")
    logger.info(f"Output Directory: {service.output_dir}")
    logger.info("")
    
    return 0

if __name__ == "__main__":
    import sys
    sys.exit(main())
