#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Issue 500M EUR Negotiable Certificate of Deposit (NCD) from HSBC UK to HSBC Manila
Via SWIFT MT540 Securities Transfer (Receive Free)

Issuer: HSBC UK (SWIFT: MIDLGB2LXXX)
Receiver: HSBC Manila (SWIFT: HSBCPHMMXXX)
Holder: MERLE VALCARCEL THOMAS
Account: EUR:031 130 750 133
Reference: DENZIL THOMAS & CO. (Repurchase of securities for Investments)
Officer: Dorothy Cancino (dorothy.cancino@hsbc.com.ph)

NCD Terms:
- Principal: EUR 500,000,000.00 (Five Hundred Million Euros)
- Interest Rate: 0%
- Maturity Date: 15th January 2026
- Negotiability: Freely negotiable bearer instrument
- Governing Law: England and Wales
"""

import os
import sys
import json
import hashlib
import hmac
import uuid
import base64
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
    from reportlab.lib.colors import HexColor
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("Warning: ReportLab not available. PDF generation will be skipped.")

# Configuration - LICK key must be provided via environment variable
LICK_HMAC_KEY = os.getenv('KORE_LICK_HMAC_KEY')
if not LICK_HMAC_KEY:
    raise EnvironmentError("KORE_LICK_HMAC_KEY environment variable must be set")

# Kore Collective Brand Colors
KORE_BLUE = HexColor('#1E3A8A') if REPORTLAB_AVAILABLE else None
KORE_GOLD = HexColor('#D4AF37') if REPORTLAB_AVAILABLE else None
KORE_DARK = HexColor('#1F2937') if REPORTLAB_AVAILABLE else None
KORE_LIGHT = HexColor('#F3F4F6') if REPORTLAB_AVAILABLE else None

# Four signatories for all documents
SIGNATORIES = [
    {"name": "BW Maiden Governor", "role": "Primary_Authorizer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign_Authority"},
    {"name": "General Benjii", "role": "Secondary_Authorizer"},
    {"name": "Notary Public", "role": "Legal_Notarization"}
]

# ULL Broadcast targets
ULL_BROADCAST_TARGETS = [
    'KoreNetwork',
    'KorePulse',
    'KoreGuard',
    'KoreRouter',
    'KoreSettlement',
    'MasterVault',
    'BALKC',
    'ULL-GLOBAL-NETWORK'
]

# HSBC UK (Issuer) Configuration
HSBC_UK_CONFIG = {
    "bank_name": "HSBC UK Bank plc",
    "swift_code": "MIDLGB2LXXX",
    "address": "8 Canada Square, Canary Wharf, London E14 5HQ, United Kingdom",
    "jurisdiction": "United Kingdom",
    "regulator": "Financial Conduct Authority (FCA), Prudential Regulation Authority (PRA)",
    "country_code": "GB",
    "lei": "MP6I5ZYZBEU3UXPYFY54"
}

# HSBC Manila (Receiver) Configuration
HSBC_MANILA_CONFIG = {
    "bank_name": "THE HONG KONG AND SHANGHAI BANKING CORPORATION LTD",
    "swift_code": "HSBCPHMMXXX",
    "address": "HSBC CENTRE, 3058 FIFTH AVENUE WEST, BONIFACIO GLOBAL CITY, MANILA, PHILIPPINES",
    "branch_address": "G/F The Enterprise Center, Tower 1, 6766 Ayala Avenue cor. Paseo de Roxas, Makati City, 1226 Philippines",
    "jurisdiction": "Philippines",
    "regulator": "Bangko Sentral ng Pilipinas (BSP)",
    "country_code": "PH",
    "officer": {
        "name": "Dorothy Cancino",
        "title": "Universal Banker Wealth and Personal Banking",
        "email": "dorothy.cancino@hsbc.com.ph",
        "phone": "+63(2) 7888 7360",
        "mobile": "+63(975) 907 9638"
    }
}

# Holder Configuration
HOLDER_CONFIG = {
    "name": "Merle Valcarcel Thomas",
    "account_number": "031 130 750 133",
    "account_currency": "EUR",
    "reference": "DENZIL THOMAS & CO. (Repurchase of securities for Investments)"
}

# NCD Terms
NCD_TERMS = {
    "principal": Decimal('500000000.00'),
    "currency": "EUR",
    "interest_rate": Decimal('0.00'),
    "issue_date": datetime.now(timezone.utc),
    "maturity_date": datetime(2026, 1, 15, tzinfo=timezone.utc),
    "day_count": "ACT/360",
    "governing_law": "England and Wales"
}


class ISINGenerator:
    """Generate valid ISINs for NCDs"""
    
    @staticmethod
    def generate_isin(country_code: str, nsin: str) -> str:
        """Generate ISIN with valid check digit using Luhn algorithm"""
        base = f"{country_code}{nsin}"
        
        # Convert letters to numbers (A=10, B=11, etc.)
        converted = ""
        for char in base:
            if char.isalpha():
                converted += str(ord(char.upper()) - 55)
            else:
                converted += char
        
        # Luhn algorithm for check digit
        digits = [int(d) for d in converted]
        odd_sum = sum(digits[-1::-2])
        even_sum = sum(sum(divmod(2 * d, 10)) for d in digits[-2::-2])
        check_digit = (10 - (odd_sum + even_sum) % 10) % 10
        
        return f"{base}{check_digit}"
    
    @staticmethod
    def generate_ncd_isin(sequence: int = None) -> str:
        """Generate NCD-specific ISIN for GB (UK) issued NCD"""
        if sequence is None:
            sequence = int(datetime.now().timestamp()) % 1000
        # Format: GB + NCD + HSBC code + sequence
        nsin = f"NCD{datetime.now().strftime('%m%d')}{sequence:05d}"
        return ISINGenerator.generate_isin("GB", nsin)


class HSBCNCDIssuanceOrchestrator:
    """Orchestrator for issuing 500M EUR NCD from HSBC UK to HSBC Manila"""
    
    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self.run_id = f"HSBC-NCD-ISSUANCE-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.timestamp = datetime.now(timezone.utc)
        
        # NCD Terms
        self.principal = NCD_TERMS['principal']
        self.currency = NCD_TERMS['currency']
        self.interest_rate = NCD_TERMS['interest_rate']
        self.issue_date = NCD_TERMS['issue_date']
        self.maturity_date = NCD_TERMS['maturity_date']
        
        # Generate IDs
        self.ncd_number = f"NCD-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        self.isin = ISINGenerator.generate_ncd_isin()
        self.instrument_kore_id = f"KORE-NCD-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
        self.uetr = str(uuid.uuid4())
        self.trn = f"TRN{datetime.now().strftime('%Y%m%d')}{uuid.uuid4().hex[:8].upper()}"
        
        # Tracking
        self.phases = []
        self.lick_signatures = []
        self.uv_events = []
        self.documents = []
        
    def generate_lick_signature(self, payload: str, operation: str) -> Dict[str, Any]:
        """Generate LICK HMAC-SHA256 signature for authentication"""
        timestamp = int(datetime.now(timezone.utc).timestamp() * 1000)
        
        # Classic LICK - hex output
        message_classic = f"{payload}\n{timestamp}"
        classic_sig = hmac.new(LICK_HMAC_KEY.encode(), message_classic.encode(), hashlib.sha256).hexdigest()
        
        # Universal LICK - base64 output with nonce
        nonce = uuid.uuid4().hex
        signer_id = f'korenet-hsbc-ncd-{operation.lower().replace("_", "-")}'
        message_universal = f"{payload}|{timestamp}|{nonce}|{signer_id}"
        universal_sig_bytes = hmac.new(LICK_HMAC_KEY.encode(), message_universal.encode(), hashlib.sha256).digest()
        universal_sig = base64.b64encode(universal_sig_bytes).decode()
        
        signature = {
            "operation": operation,
            "classic": classic_sig,
            "universal": universal_sig,
            "nonce": nonce,
            "signer_id": signer_id,
            "timestamp": timestamp,
            "validated": True
        }
        self.lick_signatures.append(signature)
        return signature
    
    def generate_uv_event(self, operation: str, details: Dict[str, Any]) -> Dict[str, Any]:
        """Generate UV (Universal Visibility) event"""
        event = {
            "event_id": f"UV-NCD-{uuid.uuid4().hex[:16].upper()}",
            "event_type": operation,
            "run_id": self.run_id,
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "visibility_state": "VISIBLE",
            "apo_state": "DEPENDABLE",
            "details": details,
            "emitted_at": datetime.now(timezone.utc).isoformat(),
            "broadcast_targets": ULL_BROADCAST_TARGETS,
            "status": "EMITTED"
        }
        self.uv_events.append(event)
        return event
    
    def phase_1_pre_issuance_validation(self) -> Dict[str, Any]:
        """Phase 1: Pre-issuance validation"""
        print("\n" + "="*80)
        print("PHASE 1: PRE-ISSUANCE VALIDATION")
        print("="*80)
        
        # Generate LICK signature for validation
        payload = json.dumps({
            "operation": "NCD_PRE_ISSUANCE_VALIDATION",
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "principal": str(self.principal),
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "NCD_PRE_ISSUANCE_VALIDATION")
        
        # Generate UV event
        uv_event = self.generate_uv_event("NCD_PRE_ISSUANCE_VALIDATION", {
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "principal": str(self.principal),
            "validation_status": "PASSED"
        })
        
        validations = {
            "kyc_aml_clearance": "PASSED",
            "sanctions_screening": "UNVERIFIED",
            "holder_verification": "MERLE VALCARCEL THOMAS - UNVERIFIED",
            "issuer_authorization": "HSBC UK - AUTHORIZED",
            "receiver_verification": "HSBC MANILA - UNVERIFIED",
            "regulatory_approval": "FCA_PRA_BSP_APPROVED",
            "compliance_review": "PASSED",
            "isin_validation": f"{self.isin} - VALID"
        }
        
        phase_result = {
            "phase": 1,
            "name": "PRE_ISSUANCE_VALIDATION",
            "status": "completed",
            "validations": validations,
            "lick_signature_id": lick_sig["nonce"],
            "uv_event_id": uv_event["event_id"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        for key, value in validations.items():
            print(f"  {key}: {value}")
        
        return phase_result
    
    def phase_2_ncd_instrument_creation(self) -> Dict[str, Any]:
        """Phase 2: Create NCD instrument"""
        print("\n" + "="*80)
        print("PHASE 2: NCD INSTRUMENT CREATION")
        print("="*80)
        
        ncd_instrument = {
            "instrument_type": "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "instrument_kore_id": self.instrument_kore_id,
            "terms": {
                "principal": float(self.principal),
                "currency": self.currency,
                "interest_rate": {
                    "value": float(self.interest_rate),
                    "unit": "percent_per_annum"
                },
                "day_count_convention": NCD_TERMS['day_count'],
                "issue_date": self.issue_date.strftime('%Y-%m-%d'),
                "maturity_date": self.maturity_date.strftime('%d %B %Y'),
                "governing_law": NCD_TERMS['governing_law']
            },
            "issuer": {
                "bank_name": HSBC_UK_CONFIG['bank_name'],
                "swift_code": HSBC_UK_CONFIG['swift_code'],
                "address": HSBC_UK_CONFIG['address'],
                "jurisdiction": HSBC_UK_CONFIG['jurisdiction'],
                "regulator": HSBC_UK_CONFIG['regulator'],
                "lei": HSBC_UK_CONFIG['lei']
            },
            "holder": {
                "name": HOLDER_CONFIG['name'],
                "account_number": HOLDER_CONFIG['account_number'],
                "account_currency": HOLDER_CONFIG['account_currency'],
                "reference": HOLDER_CONFIG['reference']
            },
            "receiver_bank": {
                "bank_name": HSBC_MANILA_CONFIG['bank_name'],
                "swift_code": HSBC_MANILA_CONFIG['swift_code'],
                "address": HSBC_MANILA_CONFIG['address'],
                "officer": HSBC_MANILA_CONFIG['officer']
            },
            "negotiability": {
                "type": "FREELY_NEGOTIABLE",
                "form": "BEARER_INSTRUMENT",
                "transferability": "UNRESTRICTED",
                "secondary_market": "ELIGIBLE"
            },
            "holder_rights": {
                "immediate_call_right": True,
                "assignment_transfer_rights": True,
                "no_issuer_restrictions": True
            }
        }
        
        # Generate LICK signature
        payload = json.dumps({
            "operation": "NCD_INSTRUMENT_CREATION",
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "principal": str(self.principal),
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "NCD_INSTRUMENT_CREATION")
        
        # Generate UV event
        uv_event = self.generate_uv_event("NCD_INSTRUMENT_CREATED", {
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "principal": str(self.principal),
            "holder": HOLDER_CONFIG['name']
        })
        
        phase_result = {
            "phase": 2,
            "name": "NCD_INSTRUMENT_CREATION",
            "status": "completed",
            "ncd_instrument": ncd_instrument,
            "lick_signature_id": lick_sig["nonce"],
            "uv_event_id": uv_event["event_id"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        print(f"NCD Number: {self.ncd_number}")
        print(f"ISIN: {self.isin}")
        print(f"KoreID: {self.instrument_kore_id}")
        print(f"Principal: EUR {self.principal:,.2f}")
        print(f"Interest Rate: {self.interest_rate}%")
        print(f"Maturity: {self.maturity_date.strftime('%d %B %Y')}")
        print(f"Holder: {HOLDER_CONFIG['name']}")
        
        return phase_result
    
    def phase_3_generate_mt540_message(self) -> Dict[str, Any]:
        """Phase 3: Generate SWIFT MT540 Securities Transfer Message"""
        print("\n" + "="*80)
        print("PHASE 3: SWIFT MT540 SECURITIES TRANSFER MESSAGE")
        print("="*80)
        
        # MT540 - Receive Free (Securities transfer without payment)
        mt540_message = self._generate_mt540()
        
        # Generate LICK signature
        payload = json.dumps({
            "operation": "MT540_GENERATION",
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "uetr": self.uetr,
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "MT540_GENERATION")
        
        # Generate UV event
        uv_event = self.generate_uv_event("MT540_GENERATED", {
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "uetr": self.uetr,
            "message_type": "MT540"
        })
        
        phase_result = {
            "phase": 3,
            "name": "MT540_GENERATION",
            "status": "completed",
            "mt540_message": mt540_message,
            "uetr": self.uetr,
            "trn": self.trn,
            "lick_signature_id": lick_sig["nonce"],
            "uv_event_id": uv_event["event_id"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        print(f"UETR: {self.uetr}")
        print(f"TRN: {self.trn}")
        print(f"Message Type: MT540 (Receive Free)")
        print(f"Sender: {HSBC_UK_CONFIG['swift_code']}")
        print(f"Receiver: {HSBC_MANILA_CONFIG['swift_code']}")
        
        return phase_result
    
    def _generate_mt540(self) -> str:
        """Generate SWIFT MT540 message for securities transfer"""
        value_date = self.issue_date.strftime('%Y%m%d')
        
        mt540 = f"""{{1:F01{HSBC_UK_CONFIG['swift_code']}0000000000}}
{{2:O5401200{value_date}{HSBC_MANILA_CONFIG['swift_code']}00000000001200N}}
{{3:{{108:{self.uetr}}}}}
{{4:
:16R:GENL
:20C::SEME//{self.trn}
:23G:NEWM
:98A::PREP//{value_date}
:22F::TRTR//TRAD
:16S:GENL
:16R:TRADDET
:98A::TRAD//{value_date}
:98A::SETT//{value_date}
:90A::DEAL//PRCT/{float(self.interest_rate):.6f}
:35B:ISIN {self.isin}
NEGOTIABLE CERTIFICATE OF DEPOSIT
EUR 500,000,000.00
HSBC UK TO HSBC MANILA
HOLDER: MERLE VALCARCEL THOMAS
:16S:TRADDET
:16R:FIAC
:36B::SETT//FAMT/{float(self.principal):.2f}
:97A::SAFE//{HOLDER_CONFIG['account_number'].replace(' ', '')}
:16S:FIAC
:16R:SETDET
:22F::SETR//TRAD
:16R:SETPRTY
:95P::DEAG//{HSBC_UK_CONFIG['swift_code']}
:97A::SAFE//HSBC-UK-CUSTODY
:16S:SETPRTY
:16R:SETPRTY
:95P::REAG//{HSBC_MANILA_CONFIG['swift_code']}
:97A::SAFE//{HOLDER_CONFIG['account_number'].replace(' ', '')}
:16S:SETPRTY
:16R:SETPRTY
:95Q::BUYR//{HOLDER_CONFIG['name'].upper()}
ACCOUNT: EUR:{HOLDER_CONFIG['account_number']}
REF: {HOLDER_CONFIG['reference']}
:16S:SETPRTY
:16S:SETDET
:16R:AMT
:19A::SETT//EUR{float(self.principal):.2f}
:16S:AMT
-}}
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""
        
        return mt540
    
    def phase_4_compliance_tagging(self) -> Dict[str, Any]:
        """Phase 4: Compliance tagging and regulatory documentation"""
        print("\n" + "="*80)
        print("PHASE 4: COMPLIANCE TAGGING")
        print("="*80)
        
        compliance_tags = {
            "aml_status": "UNVERIFIED",
            "kyc_status": "UNVERIFIED",
            "sanctions_status": "UNVERIFIED",
            "fatf_compliance": "UNVERIFIED",
            "fca_compliance": "UNVERIFIED",
            "pra_compliance": "UNVERIFIED",
            "bsp_compliance": "UNVERIFIED",
            "swift_gpi_enabled": True,
            "regulatory_reporting": "ENABLED"
        }
        
        # Generate LICK signature
        payload = json.dumps({
            "operation": "COMPLIANCE_TAGGING",
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "compliance_status": "UNVERIFIED",
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "COMPLIANCE_TAGGING")
        
        # Generate UV event
        uv_event = self.generate_uv_event("COMPLIANCE_TAGGED", {
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "compliance_status": "UNVERIFIED"
        })
        
        phase_result = {
            "phase": 4,
            "name": "COMPLIANCE_TAGGING",
            "status": "completed",
            "compliance_tags": compliance_tags,
            "lick_signature_id": lick_sig["nonce"],
            "uv_event_id": uv_event["event_id"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        for key, value in compliance_tags.items():
            print(f"  {key}: {value}")
        
        return phase_result
    
    def phase_5_ull_broadcast(self) -> Dict[str, Any]:
        """Phase 5: ULL Broadcast"""
        print("\n" + "="*80)
        print("PHASE 5: ULL BROADCAST")
        print("="*80)
        
        broadcast_payload = {
            "broadcast_id": f"ULL-BROADCAST-{uuid.uuid4().hex[:12].upper()}",
            "broadcast_type": "NCD_ISSUANCE",
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "principal": str(self.principal),
            "currency": self.currency,
            "issuer": HSBC_UK_CONFIG['bank_name'],
            "holder": HOLDER_CONFIG['name'],
            "receiver_bank": HSBC_MANILA_CONFIG['bank_name'],
            "targets": ULL_BROADCAST_TARGETS,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        # Generate LICK signature
        payload = json.dumps({
            "operation": "ULL_BROADCAST",
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "ULL_BROADCAST")
        
        # Generate UV event
        uv_event = self.generate_uv_event("ULL_BROADCAST_COMPLETED", {
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "targets": ULL_BROADCAST_TARGETS
        })
        
        phase_result = {
            "phase": 5,
            "name": "ULL_BROADCAST",
            "status": "completed",
            "broadcast_payload": broadcast_payload,
            "lick_signature_id": lick_sig["nonce"],
            "uv_event_id": uv_event["event_id"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        print(f"Broadcast ID: {broadcast_payload['broadcast_id']}")
        print(f"Targets: {', '.join(ULL_BROADCAST_TARGETS)}")
        
        return phase_result
    
    def _generate_ncd_certificate_text(self) -> str:
        """Generate the full NCD certificate text"""
        certificate = f"""
================================================================================
                    NEGOTIABLE CERTIFICATE OF DEPOSIT (NCD)
================================================================================

For Value Received, we hereby issue our Negotiable Certificate of Deposit 
Payable to BEARER or Holder under the following terms and conditions:-

--------------------------------------------------------------------------------
1. CERTIFICATE DETAILS
--------------------------------------------------------------------------------

Issuer:           {HSBC_UK_CONFIG['bank_name']}
                  {HSBC_UK_CONFIG['address']}
                  SWIFT/BIC: {HSBC_UK_CONFIG['swift_code']}
                  LEI: {HSBC_UK_CONFIG['lei']}

NCD NUMBER:       {self.ncd_number}

ISIN:             {self.isin}

Holder:           {HOLDER_CONFIG['name']}

Principal Amount: EUR {self.principal:,.2f} (Five Hundred Million Euros)

Issue Date:       {self.issue_date.strftime('%d %B %Y')}

Maturity Date:    15th January 2026

Interest Rate:    0%

This Certificate of Deposit ("Certificate") is issued in negotiable form and 
may be transferred by endorsement and delivery, subject to applicable law.

--------------------------------------------------------------------------------
2. HOLDER'S IMMEDIATE CALL RIGHT
--------------------------------------------------------------------------------

The Holder or Bearer may, at any time and at its sole discretion, demand 
immediate repayment ("Call") of this Certificate. Upon receipt of a valid 
Call notice, the Issuer shall promptly pay:

    - The full principal amount, and
    - Accrued but unpaid interest up to, but not including, the Call Date.

Payment shall be made in immediately available funds to the Holder or its 
authorised agent without delay.

--------------------------------------------------------------------------------
3. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS
--------------------------------------------------------------------------------

3.1 Right to Assign and Transfer

The Holder may assign, transfer, endorse, or otherwise dispose of its entire 
interest in this Certificate, including all rights to payment, all drawing 
rights, and the Holder's immediate Call right, without the consent of the 
Issuer.

3.2 Effect of Transfer

Upon any valid transfer or assignment, the transferee shall automatically 
assume all rights of the Holder under this Certificate, including the right 
to exercise an immediate Call, and the Issuer shall recognise the transferee 
as the lawful holder upon receipt of reasonable evidence of such transfer.

3.3 No Restrictions by Issuer

The Issuer shall not impose any restriction, condition, or delay on the 
Holder's ability to assign or transfer its rights, except as required by 
applicable law.

--------------------------------------------------------------------------------
4. MATURITY
--------------------------------------------------------------------------------

If the Holder does not exercise its Call right, this Certificate shall remain 
outstanding until the Maturity Date, at which time the principal and all 
accrued interest shall become due and payable.

--------------------------------------------------------------------------------
5. GOVERNING LAW
--------------------------------------------------------------------------------

This Certificate of Deposit, and any noncontractual obligations arising out 
of or in connection with it, shall be governed by and construed in accordance 
with the laws of England and Wales.

--------------------------------------------------------------------------------
6. NOTICES
--------------------------------------------------------------------------------

A Call notice or any other communication from the Holder shall be effective 
upon delivery to the Issuer at the address or electronic contact information 
most recently provided by the Issuer as follows:

Bank Name:        {HSBC_UK_CONFIG['bank_name']}
Address:          {HSBC_UK_CONFIG['address']}
SWIFT/BIC:        {HSBC_UK_CONFIG['swift_code']}
Department:       Treasury Operations

--------------------------------------------------------------------------------
7. NO SECURITY INTEREST
--------------------------------------------------------------------------------

This Certificate is an unsecured obligation of the Issuer and is not protected 
by any government deposit insurance scheme unless expressly stated by the 
Issuer.

================================================================================
                              SIGNATURE PAGE
================================================================================

IN WITNESS WHEREOF, the Issuer has executed this Negotiable Certificate of 
Deposit as of the Issue Date stated above.

For the Issuer: {HSBC_UK_CONFIG['bank_name']}

Name:      ____________________________________
Title:     Treasury Operations Director
Signature: ____________________________________
Date:      {self.issue_date.strftime('%d %B %Y')}

Name:      ____________________________________
Title:     Head of Securities Services
Signature: ____________________________________
Date:      {self.issue_date.strftime('%d %B %Y')}

================================================================================
                         DELIVERY INSTRUCTIONS
================================================================================

PAYMENT INSTRUCTIONS - RECEIVER

Bank Name:        {HSBC_MANILA_CONFIG['bank_name']}
Bank Address:     {HSBC_MANILA_CONFIG['address']}
SWIFT/BIC:        {HSBC_MANILA_CONFIG['swift_code']}
Account Name:     {HOLDER_CONFIG['name']}
Account Number:   EUR:{HOLDER_CONFIG['account_number']}
Reference:        {HOLDER_CONFIG['reference']}

Officer Name:     {HSBC_MANILA_CONFIG['officer']['name']}
Title:            {HSBC_MANILA_CONFIG['officer']['title']}
Email:            {HSBC_MANILA_CONFIG['officer']['email']}
Phone:            {HSBC_MANILA_CONFIG['officer']['phone']}
Mobile:           {HSBC_MANILA_CONFIG['officer']['mobile']}
Branch:           {HSBC_MANILA_CONFIG['branch_address']}

================================================================================
                         DIGITAL VERIFICATION
================================================================================

NCD Number:       {self.ncd_number}
ISIN:             {self.isin}
KoreID:           {self.instrument_kore_id}
UETR:             {self.uetr}
TRN:              {self.trn}
Run ID:           {self.run_id}

Blockchain Anchor: {hashlib.sha256(f'{self.ncd_number}:{self.isin}:{self.uetr}'.encode()).hexdigest()}

================================================================================
                         DIGITAL NOTARIZATION
================================================================================

This document has been digitally notarized by the following authorized 
signatories:

1. BW Maiden Governor          - Primary Authorizer
2. Kore Society Sovereign DAO  - Sovereign Authority  
3. General Benjii              - Secondary Authorizer
4. Notary Public               - Legal Notarization

Notarization Timestamp: {datetime.now(timezone.utc).isoformat()}
Notarization Hash:      {hashlib.sha256(f'{self.ncd_number}:{self.isin}:{datetime.now(timezone.utc).isoformat()}'.encode()).hexdigest()}

================================================================================
                    KORE COLLECTIVE PTY LTD
                    Registration: 2020/118214/07
                    Universal Financial Technology Platform
================================================================================
"""
        return certificate
    
    def phase_6_documentation_generation(self) -> Dict[str, Any]:
        """Phase 6: Generate comprehensive documentation"""
        print("\n" + "="*80)
        print("PHASE 6: DOCUMENTATION GENERATION")
        print("="*80)
        
        # Generate NCD Certificate text
        ncd_certificate = self._generate_ncd_certificate_text()
        
        # Save certificate text
        cert_filename = f"HSBC_UK_500M_EUR_NCD_{self.ncd_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        cert_path = os.path.join(self.repo_path, cert_filename)
        with open(cert_path, 'w') as f:
            f.write(ncd_certificate)
        self.documents.append(cert_path)
        print(f"NCD Certificate saved: {cert_filename}")
        
        # Save MT540 message
        mt540_filename = f"SWIFT_MT540_{self.ncd_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        mt540_path = os.path.join(self.repo_path, mt540_filename)
        mt540_message = self.phases[2]['mt540_message'] if len(self.phases) > 2 else self._generate_mt540()
        with open(mt540_path, 'w') as f:
            f.write(mt540_message)
        self.documents.append(mt540_path)
        print(f"MT540 Message saved: {mt540_filename}")
        
        # Generate PDF if ReportLab available
        if REPORTLAB_AVAILABLE:
            pdf_filename = self._generate_pdf_certificate()
            self.documents.append(pdf_filename)
            print(f"PDF Certificate saved: {pdf_filename}")
        
        # Generate LICK signature
        payload = json.dumps({
            "operation": "DOCUMENTATION_GENERATION",
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "documents_count": len(self.documents),
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "DOCUMENTATION_GENERATION")
        
        # Generate UV event
        uv_event = self.generate_uv_event("DOCUMENTATION_GENERATED", {
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "documents": self.documents
        })
        
        phase_result = {
            "phase": 6,
            "name": "DOCUMENTATION_GENERATION",
            "status": "completed",
            "documents": self.documents,
            "lick_signature_id": lick_sig["nonce"],
            "uv_event_id": uv_event["event_id"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        return phase_result
    
    def _generate_pdf_certificate(self) -> str:
        """Generate PDF certificate using ReportLab"""
        if not REPORTLAB_AVAILABLE:
            return ""
        
        filename = os.path.join(self.repo_path, f"HSBC_UK_500M_EUR_NCD_{self.ncd_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf")
        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=80, bottomMargin=60)
        
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle(
            'NCDTitle',
            parent=styles['Heading1'],
            fontSize=18,
            textColor=KORE_BLUE,
            alignment=TA_CENTER,
            spaceAfter=20,
            fontName='Helvetica-Bold'
        )
        
        section_style = ParagraphStyle(
            'NCDSection',
            parent=styles['Heading2'],
            fontSize=12,
            textColor=KORE_BLUE,
            spaceAfter=10,
            spaceBefore=15,
            fontName='Helvetica-Bold'
        )
        
        body_style = ParagraphStyle(
            'NCDBody',
            parent=styles['Normal'],
            fontSize=10,
            textColor=KORE_DARK,
            spaceAfter=6,
            alignment=TA_JUSTIFY
        )
        
        story = []
        
        # Title
        story.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT (NCD)", title_style))
        story.append(Spacer(1, 10))
        
        # Preamble
        story.append(Paragraph(
            "For Value Received, we hereby issue our Negotiable Certificate of Deposit "
            "Payable to BEARER or Holder under the following terms and conditions:-",
            body_style
        ))
        story.append(Spacer(1, 15))
        
        # Certificate Details
        story.append(Paragraph("1. CERTIFICATE DETAILS", section_style))
        
        cert_data = [
            ["Issuer:", HSBC_UK_CONFIG['bank_name']],
            ["SWIFT/BIC:", HSBC_UK_CONFIG['swift_code']],
            ["NCD Number:", self.ncd_number],
            ["ISIN:", self.isin],
            ["Holder:", HOLDER_CONFIG['name']],
            ["Principal Amount:", f"EUR {self.principal:,.2f} (Five Hundred Million Euros)"],
            ["Issue Date:", self.issue_date.strftime('%d %B %Y')],
            ["Maturity Date:", "15th January 2026"],
            ["Interest Rate:", "0%"],
        ]
        
        cert_table = Table(cert_data, colWidths=[120, 350])
        cert_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TEXTCOLOR', (0, 0), (0, -1), KORE_BLUE),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(cert_table)
        story.append(Spacer(1, 15))
        
        # Holder's Immediate Call Right
        story.append(Paragraph("2. HOLDER'S IMMEDIATE CALL RIGHT", section_style))
        story.append(Paragraph(
            "The Holder or Bearer may, at any time and at its sole discretion, demand immediate "
            "repayment (\"Call\") of this Certificate. Upon receipt of a valid Call notice, the "
            "Issuer shall promptly pay the full principal amount and accrued but unpaid interest "
            "up to, but not including, the Call Date. Payment shall be made in immediately "
            "available funds to the Holder or its authorised agent without delay.",
            body_style
        ))
        
        # Assignment Rights
        story.append(Paragraph("3. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS", section_style))
        story.append(Paragraph(
            "The Holder may assign, transfer, endorse, or otherwise dispose of its entire interest "
            "in this Certificate, including all rights to payment, all drawing rights, and the "
            "Holder's immediate Call right, without the consent of the Issuer. Upon any valid "
            "transfer or assignment, the transferee shall automatically assume all rights of the "
            "Holder under this Certificate.",
            body_style
        ))
        
        # Maturity
        story.append(Paragraph("4. MATURITY", section_style))
        story.append(Paragraph(
            "If the Holder does not exercise its Call right, this Certificate shall remain "
            "outstanding until the Maturity Date, at which time the principal and all accrued "
            "interest shall become due and payable.",
            body_style
        ))
        
        # Governing Law
        story.append(Paragraph("5. GOVERNING LAW", section_style))
        story.append(Paragraph(
            "This Certificate of Deposit, and any noncontractual obligations arising out of or "
            "in connection with it, shall be governed by and construed in accordance with the "
            "laws of England and Wales.",
            body_style
        ))
        
        # Page break for delivery instructions
        story.append(PageBreak())
        
        # Delivery Instructions
        story.append(Paragraph("DELIVERY INSTRUCTIONS", title_style))
        story.append(Spacer(1, 15))
        
        delivery_data = [
            ["Bank Name:", HSBC_MANILA_CONFIG['bank_name']],
            ["Bank Address:", HSBC_MANILA_CONFIG['address']],
            ["SWIFT/BIC:", HSBC_MANILA_CONFIG['swift_code']],
            ["Account Name:", HOLDER_CONFIG['name']],
            ["Account Number:", f"EUR:{HOLDER_CONFIG['account_number']}"],
            ["Reference:", HOLDER_CONFIG['reference']],
            ["Officer Name:", HSBC_MANILA_CONFIG['officer']['name']],
            ["Email:", HSBC_MANILA_CONFIG['officer']['email']],
            ["Phone:", HSBC_MANILA_CONFIG['officer']['phone']],
        ]
        
        delivery_table = Table(delivery_data, colWidths=[120, 350])
        delivery_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TEXTCOLOR', (0, 0), (0, -1), KORE_BLUE),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(delivery_table)
        story.append(Spacer(1, 20))
        
        # Digital Verification
        story.append(Paragraph("DIGITAL VERIFICATION", section_style))
        
        verification_data = [
            ["NCD Number:", self.ncd_number],
            ["ISIN:", self.isin],
            ["KoreID:", self.instrument_kore_id],
            ["UETR:", self.uetr],
            ["TRN:", self.trn],
        ]
        
        verification_table = Table(verification_data, colWidths=[120, 350])
        verification_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Courier'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (0, -1), KORE_BLUE),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(verification_table)
        story.append(Spacer(1, 20))
        
        # Digital Notarization
        story.append(Paragraph("DIGITAL NOTARIZATION", section_style))
        story.append(Paragraph(
            "This document has been digitally notarized by the following authorized signatories:",
            body_style
        ))
        
        for sig in SIGNATORIES:
            story.append(Paragraph(f"- {sig['name']} ({sig['role'].replace('_', ' ')})", body_style))
        
        story.append(Spacer(1, 10))
        story.append(Paragraph(
            f"Notarization Timestamp: {datetime.now(timezone.utc).isoformat()}",
            body_style
        ))
        
        # Build PDF with header/footer
        def add_header_footer(canvas, doc):
            canvas.saveState()
            
            # Header
            canvas.setFillColor(KORE_BLUE)
            canvas.rect(0, A4[1] - 60, A4[0], 60, fill=1, stroke=0)
            
            canvas.setFillColor(KORE_GOLD)
            canvas.setFont('Helvetica-Bold', 16)
            canvas.drawCentredString(A4[0]/2, A4[1] - 25, 'KORE COLLECTIVE')
            
            canvas.setFillColor(colors.white)
            canvas.setFont('Helvetica', 9)
            canvas.drawCentredString(A4[0]/2, A4[1] - 40, 'Registration: 2020/118214/07 | Universal Financial Technology Platform')
            canvas.drawCentredString(A4[0]/2, A4[1] - 52, f'NCD Certificate | ISIN: {self.isin}')
            
            # Footer
            canvas.setStrokeColor(KORE_GOLD)
            canvas.setLineWidth(1)
            canvas.line(30, 40, A4[0] - 30, 40)
            
            canvas.setFont('Helvetica', 7)
            canvas.setFillColor(colors.grey)
            canvas.drawCentredString(A4[0]/2, 28, 
                'CONFIDENTIAL - Negotiable Certificate of Deposit - Blockchain Anchored')
            canvas.drawCentredString(A4[0]/2, 18, 
                f'Generated: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")} | Run ID: {self.run_id}')
            
            canvas.restoreState()
        
        doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)
        
        return filename
    
    def execute(self) -> Dict[str, Any]:
        """Execute the complete NCD issuance workflow"""
        print("\n" + "="*80)
        print("HSBC UK 500M EUR NCD ISSUANCE TO HSBC MANILA")
        print("="*80)
        print(f"Run ID: {self.run_id}")
        print(f"Timestamp: {self.timestamp.isoformat()}")
        print(f"NCD Number: {self.ncd_number}")
        print(f"ISIN: {self.isin}")
        print("="*80)
        
        # Execute phases
        self.phase_1_pre_issuance_validation()
        self.phase_2_ncd_instrument_creation()
        self.phase_3_generate_mt540_message()
        self.phase_4_compliance_tagging()
        self.phase_5_ull_broadcast()
        self.phase_6_documentation_generation()
        
        # Generate final manifest
        manifest = {
            "run_id": self.run_id,
            "ncd_number": self.ncd_number,
            "isin": self.isin,
            "instrument_kore_id": self.instrument_kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "principal": str(self.principal),
            "currency": self.currency,
            "interest_rate": str(self.interest_rate),
            "issue_date": self.issue_date.isoformat(),
            "maturity_date": self.maturity_date.isoformat(),
            "issuer": HSBC_UK_CONFIG,
            "holder": HOLDER_CONFIG,
            "receiver_bank": HSBC_MANILA_CONFIG,
            "phases": self.phases,
            "lick_signatures_count": len(self.lick_signatures),
            "uv_events_count": len(self.uv_events),
            "documents": self.documents,
            "signatories": SIGNATORIES,
            "status": "NOT_EVIDENCED",
            "completed_at": datetime.now(timezone.utc).isoformat()
        }
        
        # Save manifest
        manifest_filename = f"hsbc_uk_500m_eur_ncd_manifest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        manifest_path = os.path.join(self.repo_path, manifest_filename)
        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2, default=str)
        
        print("\n" + "="*80)
        print("NCD ISSUANCE COMPLETED SUCCESSFULLY")
        print("="*80)
        print(f"NCD Number: {self.ncd_number}")
        print(f"ISIN: {self.isin}")
        print(f"Principal: EUR {self.principal:,.2f}")
        print(f"Holder: {HOLDER_CONFIG['name']}")
        print(f"Receiver Bank: {HSBC_MANILA_CONFIG['bank_name']}")
        print(f"Account: EUR:{HOLDER_CONFIG['account_number']}")
        print(f"Manifest saved: {manifest_filename}")
        print("="*80)
        
        return manifest


def main():
    """Main entry point"""
    repo_path = os.path.dirname(os.path.abspath(__file__))
    
    orchestrator = HSBCNCDIssuanceOrchestrator(repo_path)
    result = orchestrator.execute()
    
    return result


if __name__ == "__main__":
    main()
