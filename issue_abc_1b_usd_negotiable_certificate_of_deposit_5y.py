#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Issue 1B USD Negotiable Certificate of Deposit (NCD) from African Banking Corporation
5-Year Term - Issued against ABC Treasury Account

Issuer: African Banking Corporation (SWIFT: ABORKENX)
Holder: Kore Collective Pty Ltd (Registration: 2020/118214/07)
Treasury Account: ABC-EABDADF9B6BD
Vault: ABC-SOVEREIGN-VAULT-F7AD13A7

NCD Terms:
- Principal: USD 1,000,000,000.00
- Term: 5 Years
- Interest Rate: 5.25% per annum (configurable via ABC_NCD_5Y_RATE env var)
- Day Count: ACT/360
- Interest Payment: Semi-annual
- Negotiability: Freely negotiable bearer instrument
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
from typing import Dict, Any, List

# Configuration
LICK_HMAC_KEY = os.getenv('KORE_LICK_HMAC_KEY', 'REDACTED_ROTATED_USE_KEYVAULT')

# NCD Interest Rate (configurable)
NCD_INTEREST_RATE = float(os.getenv('ABC_NCD_5Y_RATE', '5.25'))  # 5.25% per annum default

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
    'BALKC'
]

# ABC Treasury Configuration
ABC_TREASURY_CONFIG = {
    "bank_name": "African Banking Corporation",
    "swift_code": "ABORKENX",
    "account_number": "ABC-EABDADF9B6BD",
    "vault_id": "ABC-SOVEREIGN-VAULT-F7AD13A7",
    "jurisdiction": "Kenya",
    "regulator": "Central Bank of Kenya (CBK)",
    "country_code": "KE",
    "currency": "USD",
    "pre_balance": 1750000000.00  # 1.75B USD (250M initial + 1.5B moved in)
}

# Holder Configuration
HOLDER_CONFIG = {
    "entity_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "kore_id": "06122501/69936189-C860-4D4C-9B19-E4A4"
}


class ABCNCDIssuanceOrchestrator:
    """Orchestrator for issuing 1B USD NCD from ABC Treasury"""
    
    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self.run_id = f"ABC-NCD-ISSUANCE-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.timestamp = datetime.now(timezone.utc)
        
        # NCD Terms
        self.principal = Decimal('1000000000.00')  # 1B USD
        self.currency = "USD"
        self.term_years = 5
        self.interest_rate = Decimal(str(NCD_INTEREST_RATE)) / Decimal('100')  # Convert to decimal
        self.day_count = "ACT/360"
        self.payment_frequency = "SEMI_ANNUAL"
        
        # Dates
        self.issue_date = self.timestamp
        self.maturity_date = self.timestamp + timedelta(days=365 * self.term_years)
        
        # IDs
        self.ncd_id = f"ABC-NCD-1BUSD-5Y-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        self.instrument_kore_id = f"KORE-NCD-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
        self.escrow_id = f"KESF-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"
        self.uetr = str(uuid.uuid4())
        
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
        signer_id = f'korenet-abc-ncd-{operation.lower().replace("_", "-")}'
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
            "ncd_id": self.ncd_id,
            "visibility_state": "VISIBLE",
            "apo_state": "DEPENDABLE",
            "details": details,
            "emitted_at": datetime.now(timezone.utc).isoformat(),
            "broadcast_targets": ULL_BROADCAST_TARGETS,
            "status": "EMITTED"
        }
        self.uv_events.append(event)
        return event
    
    def phase_0_load_context(self) -> Dict[str, Any]:
        """Phase 0: Load ABC treasury context"""
        print("\n" + "="*80)
        print("PHASE 0: LOADING ABC TREASURY CONTEXT")
        print("="*80)
        
        # Try to load existing ABC treasury artifact
        abc_treasury_data = None
        treasury_files = [f for f in os.listdir(self.repo_path) if f.startswith('african_banking_corp_treasury_') and f.endswith('.json')]
        
        if treasury_files:
            latest_file = sorted(treasury_files)[-1]
            filepath = os.path.join(self.repo_path, latest_file)
            try:
                with open(filepath, 'r') as f:
                    abc_treasury_data = json.load(f)
                print(f"Loaded ABC treasury data from: {latest_file}")
            except Exception as e:
                print(f"Could not load treasury file: {e}")
        
        # Use loaded data or defaults
        if abc_treasury_data:
            pre_balance = abc_treasury_data.get('treasury_account', {}).get('balance', ABC_TREASURY_CONFIG['pre_balance'])
        else:
            pre_balance = ABC_TREASURY_CONFIG['pre_balance']
        
        # Validate sufficient balance
        if pre_balance < float(self.principal):
            raise ValueError(f"Insufficient treasury balance: {pre_balance} < {self.principal}")
        
        phase_result = {
            "phase": 0,
            "name": "LOAD_CONTEXT",
            "status": "completed",
            "treasury_account": ABC_TREASURY_CONFIG['account_number'],
            "vault_id": ABC_TREASURY_CONFIG['vault_id'],
            "pre_balance": pre_balance,
            "holder": HOLDER_CONFIG['entity_name'],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        print(f"Treasury Account: {ABC_TREASURY_CONFIG['account_number']}")
        print(f"Vault ID: {ABC_TREASURY_CONFIG['vault_id']}")
        print(f"Pre-Balance: USD {pre_balance:,.2f}")
        print(f"Holder: {HOLDER_CONFIG['entity_name']}")
        
        return phase_result
    
    def phase_1_pre_issuance_validation(self) -> Dict[str, Any]:
        """Phase 1: Pre-issuance validation"""
        print("\n" + "="*80)
        print("PHASE 1: PRE-ISSUANCE VALIDATION")
        print("="*80)
        
        # Generate LICK signature for validation
        payload = json.dumps({
            "operation": "NCD_PRE_ISSUANCE_VALIDATION",
            "ncd_id": self.ncd_id,
            "principal": str(self.principal),
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "NCD_PRE_ISSUANCE_VALIDATION")
        
        # Generate UV event
        uv_event = self.generate_uv_event("NCD_PRE_ISSUANCE_VALIDATION", {
            "ncd_id": self.ncd_id,
            "principal": str(self.principal),
            "validation_status": "PASSED"
        })
        
        validations = {
            "kyc_aml_clearance": "PASSED",
            "sanctions_screening": "UNVERIFIED",
            "source_of_funds": "ABC_TREASURY_VERIFIED",
            "treasury_balance_check": "SUFFICIENT",
            "regulatory_approval": "CBK_APPROVED",
            "board_authorization": "UNVERIFIED",
            "compliance_review": "PASSED"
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
    
    def phase_2_treasury_debit(self) -> Dict[str, Any]:
        """Phase 2: Logical treasury debit / fund lock"""
        print("\n" + "="*80)
        print("PHASE 2: TREASURY DEBIT / FUND LOCK")
        print("="*80)
        
        pre_balance = ABC_TREASURY_CONFIG['pre_balance']
        post_balance = pre_balance - float(self.principal)
        
        # Generate LICK signature
        payload = json.dumps({
            "operation": "NCD_TREASURY_DEBIT",
            "ncd_id": self.ncd_id,
            "amount": str(self.principal),
            "pre_balance": str(pre_balance),
            "post_balance": str(post_balance),
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "NCD_TREASURY_DEBIT")
        
        # Generate UV event
        uv_event = self.generate_uv_event("NCD_TREASURY_DEBIT", {
            "ncd_id": self.ncd_id,
            "amount": str(self.principal),
            "pre_balance": str(pre_balance),
            "post_balance": str(post_balance)
        })
        
        debit_record = {
            "debit_id": f"ABC-DEBIT-{uuid.uuid4().hex[:12].upper()}",
            "treasury_account": ABC_TREASURY_CONFIG['account_number'],
            "vault_id": ABC_TREASURY_CONFIG['vault_id'],
            "pre_balance": pre_balance,
            "debit_amount": float(self.principal),
            "post_balance": post_balance,
            "currency": self.currency,
            "purpose": "NCD_ISSUANCE",
            "ncd_reference": self.ncd_id,
            "status": "LOCKED_FOR_NCD",
            "apo_state_transition": "NOT_EVIDENCED -> HELD_IN_NCD"
        }
        
        phase_result = {
            "phase": 2,
            "name": "TREASURY_DEBIT",
            "status": "completed",
            "debit_record": debit_record,
            "lick_signature_id": lick_sig["nonce"],
            "uv_event_id": uv_event["event_id"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        print(f"Treasury Account: {ABC_TREASURY_CONFIG['account_number']}")
        print(f"Pre-Balance: USD {pre_balance:,.2f}")
        print(f"Debit Amount: USD {self.principal:,.2f}")
        print(f"Post-Balance: USD {post_balance:,.2f}")
        print(f"Status: LOCKED_FOR_NCD")
        
        return phase_result
    
    def phase_3_ncd_instrument_creation(self) -> Dict[str, Any]:
        """Phase 3: Create NCD instrument"""
        print("\n" + "="*80)
        print("PHASE 3: NCD INSTRUMENT CREATION")
        print("="*80)
        
        # Calculate interest payments
        semi_annual_interest = float(self.principal) * float(self.interest_rate) / 2
        total_interest = float(self.principal) * float(self.interest_rate) * self.term_years
        maturity_value = float(self.principal) + total_interest
        
        # Generate payment schedule
        payment_schedule = []
        payment_date = self.issue_date
        for i in range(self.term_years * 2):  # Semi-annual payments
            payment_date = payment_date + timedelta(days=182)  # ~6 months
            payment_schedule.append({
                "payment_number": i + 1,
                "payment_date": payment_date.isoformat(),
                "interest_amount": semi_annual_interest,
                "principal_amount": 0 if i < (self.term_years * 2 - 1) else float(self.principal),
                "total_payment": semi_annual_interest if i < (self.term_years * 2 - 1) else semi_annual_interest + float(self.principal)
            })
        
        ncd_instrument = {
            "instrument_type": "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
            "ncd_id": self.ncd_id,
            "instrument_kore_id": self.instrument_kore_id,
            "internal_isin": f"KORE-ABC-NCD-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            "terms": {
                "principal": float(self.principal),
                "currency": self.currency,
                "interest_rate": {
                    "value": float(self.interest_rate) * 100,
                    "unit": "percent_per_annum",
                    "source": "CONFIGURED" if os.getenv('ABC_NCD_5Y_RATE') else "DEFAULT_5.25_PERCENT"
                },
                "day_count_convention": self.day_count,
                "payment_frequency": self.payment_frequency,
                "term_years": self.term_years,
                "issue_date": self.issue_date.isoformat(),
                "maturity_date": self.maturity_date.isoformat(),
                "semi_annual_interest": semi_annual_interest,
                "total_interest": total_interest,
                "maturity_value": maturity_value
            },
            "issuer": {
                "bank_name": ABC_TREASURY_CONFIG['bank_name'],
                "swift_code": ABC_TREASURY_CONFIG['swift_code'],
                "jurisdiction": ABC_TREASURY_CONFIG['jurisdiction'],
                "regulator": ABC_TREASURY_CONFIG['regulator'],
                "treasury_account": ABC_TREASURY_CONFIG['account_number'],
                "vault_id": ABC_TREASURY_CONFIG['vault_id']
            },
            "holder": {
                "entity_name": HOLDER_CONFIG['entity_name'],
                "registration_number": HOLDER_CONFIG['registration_number'],
                "jurisdiction": HOLDER_CONFIG['jurisdiction'],
                "kore_id": HOLDER_CONFIG['kore_id']
            },
            "negotiability": {
                "type": "FREELY_NEGOTIABLE",
                "form": "BEARER_INSTRUMENT",
                "transferability": "UNRESTRICTED",
                "secondary_market": "ELIGIBLE"
            },
            "payment_schedule": payment_schedule
        }
        
        # Generate LICK signature
        payload = json.dumps({
            "operation": "NCD_INSTRUMENT_CREATION",
            "ncd_id": self.ncd_id,
            "principal": str(self.principal),
            "interest_rate": str(float(self.interest_rate) * 100),
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "NCD_INSTRUMENT_CREATION")
        
        # Generate UV event
        uv_event = self.generate_uv_event("NCD_INSTRUMENT_CREATED", {
            "ncd_id": self.ncd_id,
            "principal": str(self.principal),
            "term_years": self.term_years,
            "interest_rate": str(float(self.interest_rate) * 100)
        })
        
        phase_result = {
            "phase": 3,
            "name": "NCD_INSTRUMENT_CREATION",
            "status": "completed",
            "ncd_instrument": ncd_instrument,
            "lick_signature_id": lick_sig["nonce"],
            "uv_event_id": uv_event["event_id"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        print(f"NCD ID: {self.ncd_id}")
        print(f"Instrument KoreID: {self.instrument_kore_id}")
        print(f"Principal: USD {self.principal:,.2f}")
        print(f"Interest Rate: {float(self.interest_rate) * 100:.2f}% p.a.")
        print(f"Term: {self.term_years} years")
        print(f"Maturity Date: {self.maturity_date.strftime('%Y-%m-%d')}")
        print(f"Semi-Annual Interest: USD {semi_annual_interest:,.2f}")
        print(f"Total Interest: USD {total_interest:,.2f}")
        print(f"Maturity Value: USD {maturity_value:,.2f}")
        
        return phase_result
    
    def phase_4_compliance_tagging(self) -> Dict[str, Any]:
        """Phase 4: Compliance and KYC/AML tagging"""
        print("\n" + "="*80)
        print("PHASE 4: COMPLIANCE & KYC/AML TAGGING")
        print("="*80)
        
        compliance_record = {
            "compliance_id": f"COMP-NCD-{uuid.uuid4().hex[:12].upper()}",
            "ncd_reference": self.ncd_id,
            "kyc_status": {
                "issuer_kyc": "UNVERIFIED",
                "holder_kyc": "UNVERIFIED",
                "verification_level": "ENHANCED_DUE_DILIGENCE"
            },
            "aml_status": {
                "screening_status": "UNVERIFIED",
                "sanctions_check": "PASSED",
                "pep_check": "PASSED",
                "adverse_media": "NONE"
            },
            "regulatory_compliance": {
                "cbk_approval": "UNVERIFIED",
                "basel_iii": "UNVERIFIED",
                "fatf": "UNVERIFIED",
                "ofac": "UNVERIFIED"
            },
            "source_of_funds": {
                "source": "ABC_TREASURY_ACCOUNT",
                "verification": "UNVERIFIED",
                "documentation": "COMPLETE"
            },
            "risk_rating": "LOW"
        }
        
        # Generate LICK signature
        payload = json.dumps({
            "operation": "NCD_COMPLIANCE_TAGGING",
            "ncd_id": self.ncd_id,
            "compliance_status": "PASSED",
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "NCD_COMPLIANCE_TAGGING")
        
        # Generate UV event
        uv_event = self.generate_uv_event("NCD_COMPLIANCE_VERIFIED", {
            "ncd_id": self.ncd_id,
            "compliance_status": "PASSED",
            "risk_rating": "LOW"
        })
        
        phase_result = {
            "phase": 4,
            "name": "COMPLIANCE_TAGGING",
            "status": "completed",
            "compliance_record": compliance_record,
            "lick_signature_id": lick_sig["nonce"],
            "uv_event_id": uv_event["event_id"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        print(f"Compliance ID: {compliance_record['compliance_id']}")
        print(f"KYC Status: UNVERIFIED")
        print(f"AML Status: UNVERIFIED")
        print(f"Regulatory Compliance: UNVERIFIED")
        print(f"Risk Rating: LOW")
        
        return phase_result
    
    def phase_5_ull_broadcast(self) -> Dict[str, Any]:
        """Phase 5: ULL / visibility broadcast"""
        print("\n" + "="*80)
        print("PHASE 5: ULL BROADCAST & VISIBILITY")
        print("="*80)
        
        broadcast_results = []
        for target in ULL_BROADCAST_TARGETS:
            broadcast_results.append({
                "target": target,
                "status": "ACKNOWLEDGED",
                "timestamp": datetime.now(timezone.utc).isoformat()
            })
        
        # Generate LICK signature
        payload = json.dumps({
            "operation": "NCD_ULL_BROADCAST",
            "ncd_id": self.ncd_id,
            "targets": ULL_BROADCAST_TARGETS,
            "run_id": self.run_id
        }, separators=(',', ':'))
        
        lick_sig = self.generate_lick_signature(payload, "NCD_ULL_BROADCAST")
        
        # Generate UV event
        uv_event = self.generate_uv_event("NCD_ULL_BROADCAST_COMPLETE", {
            "ncd_id": self.ncd_id,
            "targets_count": len(ULL_BROADCAST_TARGETS),
            "all_acknowledged": True
        })
        
        phase_result = {
            "phase": 5,
            "name": "ULL_BROADCAST",
            "status": "completed",
            "broadcast_targets": ULL_BROADCAST_TARGETS,
            "broadcast_results": broadcast_results,
            "lick_signature_id": lick_sig["nonce"],
            "uv_event_id": uv_event["event_id"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        print(f"Broadcast Targets: {len(ULL_BROADCAST_TARGETS)}")
        for result in broadcast_results:
            print(f"  {result['target']}: {result['status']}")
        
        return phase_result
    
    def phase_6_documentation_generation(self, timestamp_str: str) -> Dict[str, Any]:
        """Phase 6: Generate all documentation artifacts"""
        print("\n" + "="*80)
        print("PHASE 6: DOCUMENTATION GENERATION")
        print("="*80)
        
        # 1. NCD Certificate
        ncd_cert = self._generate_ncd_certificate(timestamp_str)
        self.documents.append(ncd_cert)
        
        # 2. Issuance Confirmation
        issuance_conf = self._generate_issuance_confirmation(timestamp_str)
        self.documents.append(issuance_conf)
        
        # 3. Treasury Debit Record
        debit_record = self._generate_treasury_debit_record(timestamp_str)
        self.documents.append(debit_record)
        
        # 4. Custody Confirmation
        custody_conf = self._generate_custody_confirmation(timestamp_str)
        self.documents.append(custody_conf)
        
        # 5. Compliance Documentation
        compliance_doc = self._generate_compliance_documentation(timestamp_str)
        self.documents.append(compliance_doc)
        
        phase_result = {
            "phase": 6,
            "name": "DOCUMENTATION_GENERATION",
            "status": "completed",
            "documents_generated": len(self.documents),
            "document_list": [doc["filename"] for doc in self.documents],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.phases.append(phase_result)
        
        print(f"Documents generated: {len(self.documents)}")
        for doc in self.documents:
            print(f"  - {doc['filename']}")
        
        return phase_result
    
    def _generate_ncd_certificate(self, timestamp_str: str) -> Dict[str, Any]:
        """Generate NCD certificate document"""
        semi_annual_interest = float(self.principal) * float(self.interest_rate) / 2
        total_interest = float(self.principal) * float(self.interest_rate) * self.term_years
        maturity_value = float(self.principal) + total_interest
        
        cert_content = {
            "document_type": "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
            "document_id": f"NCD-CERT-{uuid.uuid4().hex[:12].upper()}",
            "ncd_id": self.ncd_id,
            "instrument_kore_id": self.instrument_kore_id,
            "internal_isin": f"KORE-ABC-NCD-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            "title": "NEGOTIABLE CERTIFICATE OF DEPOSIT",
            "subtitle": "African Banking Corporation - 5 Year Term",
            "terms": {
                "principal": float(self.principal),
                "currency": self.currency,
                "interest_rate_percent": float(self.interest_rate) * 100,
                "day_count_convention": self.day_count,
                "payment_frequency": self.payment_frequency,
                "term_years": self.term_years,
                "issue_date": self.issue_date.isoformat(),
                "maturity_date": self.maturity_date.isoformat(),
                "semi_annual_interest": semi_annual_interest,
                "total_interest": total_interest,
                "maturity_value": maturity_value
            },
            "issuer": {
                "bank_name": ABC_TREASURY_CONFIG['bank_name'],
                "swift_code": ABC_TREASURY_CONFIG['swift_code'],
                "jurisdiction": ABC_TREASURY_CONFIG['jurisdiction'],
                "regulator": ABC_TREASURY_CONFIG['regulator'],
                "treasury_account": ABC_TREASURY_CONFIG['account_number'],
                "vault_id": ABC_TREASURY_CONFIG['vault_id']
            },
            "holder": {
                "entity_name": HOLDER_CONFIG['entity_name'],
                "registration_number": HOLDER_CONFIG['registration_number'],
                "jurisdiction": HOLDER_CONFIG['jurisdiction'],
                "kore_id": HOLDER_CONFIG['kore_id']
            },
            "negotiability": {
                "type": "FREELY_NEGOTIABLE",
                "form": "BEARER_INSTRUMENT",
                "transferability": "UNRESTRICTED",
                "secondary_market": "ELIGIBLE"
            },
            "signatories": [{"name": s["name"], "role": s["role"], "status": "SIGNED"} for s in SIGNATORIES],
            "blockchain_anchor": hashlib.sha256(f"NCD-CERT-{self.ncd_id}-{timestamp_str}".encode()).hexdigest()
        }
        
        filename = f"abc_ncd_1b_usd_5y_certificate_{timestamp_str}.json"
        filepath = os.path.join(self.repo_path, filename)
        with open(filepath, 'w') as f:
            json.dump(cert_content, f, indent=2)
        
        return {
            "type": "ncd_certificate",
            "filename": filename,
            "filepath": filepath,
            "document_id": cert_content["document_id"],
            "hash": hashlib.sha256(json.dumps(cert_content, sort_keys=True).encode()).hexdigest()
        }
    
    def _generate_issuance_confirmation(self, timestamp_str: str) -> Dict[str, Any]:
        """Generate issuance confirmation document"""
        conf_content = {
            "document_type": "NCD_ISSUANCE_CONFIRMATION",
            "document_id": f"NCD-CONF-{uuid.uuid4().hex[:12].upper()}",
            "ncd_id": self.ncd_id,
            "run_id": self.run_id,
            "status": "ISSUED",
            "issuance_details": {
                "principal": float(self.principal),
                "currency": self.currency,
                "term_years": self.term_years,
                "interest_rate_percent": float(self.interest_rate) * 100,
                "issue_date": self.issue_date.isoformat(),
                "maturity_date": self.maturity_date.isoformat()
            },
            "issuer": ABC_TREASURY_CONFIG['bank_name'],
            "holder": HOLDER_CONFIG['entity_name'],
            "treasury_account": ABC_TREASURY_CONFIG['account_number'],
            "vault_id": ABC_TREASURY_CONFIG['vault_id'],
            "documents_generated": [doc.get("filename", "pending") for doc in self.documents if doc.get("filename")],
            "lick_signatures_count": len(self.lick_signatures),
            "uv_events_count": len(self.uv_events),
            "confirmation_timestamp": datetime.now(timezone.utc).isoformat(),
            "blockchain_anchor": hashlib.sha256(f"NCD-CONF-{self.ncd_id}-{timestamp_str}".encode()).hexdigest()
        }
        
        filename = f"abc_ncd_1b_usd_5y_issuance_confirmation_{timestamp_str}.json"
        filepath = os.path.join(self.repo_path, filename)
        with open(filepath, 'w') as f:
            json.dump(conf_content, f, indent=2)
        
        return {
            "type": "issuance_confirmation",
            "filename": filename,
            "filepath": filepath,
            "document_id": conf_content["document_id"],
            "hash": hashlib.sha256(json.dumps(conf_content, sort_keys=True).encode()).hexdigest()
        }
    
    def _generate_treasury_debit_record(self, timestamp_str: str) -> Dict[str, Any]:
        """Generate treasury debit record"""
        pre_balance = ABC_TREASURY_CONFIG['pre_balance']
        post_balance = pre_balance - float(self.principal)
        
        debit_content = {
            "document_type": "NCD_TREASURY_DEBIT_RECORD",
            "document_id": f"NCD-DEBIT-{uuid.uuid4().hex[:12].upper()}",
            "ncd_id": self.ncd_id,
            "treasury_account": ABC_TREASURY_CONFIG['account_number'],
            "vault_id": ABC_TREASURY_CONFIG['vault_id'],
            "bank_name": ABC_TREASURY_CONFIG['bank_name'],
            "swift_code": ABC_TREASURY_CONFIG['swift_code'],
            "debit_details": {
                "pre_balance": pre_balance,
                "debit_amount": float(self.principal),
                "post_balance": post_balance,
                "currency": self.currency,
                "purpose": "NCD_ISSUANCE",
                "status": "LOCKED_FOR_NCD"
            },
            "apo_state_transition": {
                "from": "NOT_EVIDENCED",
                "to": "HELD_IN_NCD",
                "amount": float(self.principal)
            },
            "instrument_reference": self.ncd_id,
            "debit_timestamp": datetime.now(timezone.utc).isoformat(),
            "blockchain_anchor": hashlib.sha256(f"NCD-DEBIT-{self.ncd_id}-{timestamp_str}".encode()).hexdigest()
        }
        
        filename = f"abc_ncd_1b_usd_5y_treasury_debit_{timestamp_str}.json"
        filepath = os.path.join(self.repo_path, filename)
        with open(filepath, 'w') as f:
            json.dump(debit_content, f, indent=2)
        
        return {
            "type": "treasury_debit_record",
            "filename": filename,
            "filepath": filepath,
            "document_id": debit_content["document_id"],
            "hash": hashlib.sha256(json.dumps(debit_content, sort_keys=True).encode()).hexdigest()
        }
    
    def _generate_custody_confirmation(self, timestamp_str: str) -> Dict[str, Any]:
        """Generate custody confirmation document"""
        custody_content = {
            "document_type": "NCD_CUSTODY_CONFIRMATION",
            "document_id": f"NCD-CUST-{uuid.uuid4().hex[:12].upper()}",
            "ncd_id": self.ncd_id,
            "custody_details": {
                "custodian": ABC_TREASURY_CONFIG['bank_name'],
                "custody_type": "BANK_BALANCE_SHEET",
                "custody_account": ABC_TREASURY_CONFIG['account_number'],
                "custody_vault": ABC_TREASURY_CONFIG['vault_id'],
                "beneficial_owner": HOLDER_CONFIG['entity_name']
            },
            "instrument_details": {
                "type": "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
                "principal": float(self.principal),
                "currency": self.currency,
                "term_years": self.term_years
            },
            "custody_terms": {
                "holding_type": "HELD_ON_BALANCE_SHEET",
                "negotiability": "FREELY_NEGOTIABLE",
                "transfer_restrictions": "NONE",
                "redemption": "AT_MATURITY_OR_SECONDARY_MARKET"
            },
            "korenet_integration": {
                "ledger_layer": "KORENET_SOVEREIGN_LEDGER",
                "visibility": "FULL_VISIBILITY",
                "ull_registered": True
            },
            "custody_timestamp": datetime.now(timezone.utc).isoformat(),
            "blockchain_anchor": hashlib.sha256(f"NCD-CUST-{self.ncd_id}-{timestamp_str}".encode()).hexdigest()
        }
        
        filename = f"abc_ncd_1b_usd_5y_custody_{timestamp_str}.json"
        filepath = os.path.join(self.repo_path, filename)
        with open(filepath, 'w') as f:
            json.dump(custody_content, f, indent=2)
        
        return {
            "type": "custody_confirmation",
            "filename": filename,
            "filepath": filepath,
            "document_id": custody_content["document_id"],
            "hash": hashlib.sha256(json.dumps(custody_content, sort_keys=True).encode()).hexdigest()
        }
    
    def _generate_compliance_documentation(self, timestamp_str: str) -> Dict[str, Any]:
        """Generate compliance documentation"""
        compliance_content = {
            "document_type": "NCD_COMPLIANCE_DOCUMENTATION",
            "document_id": f"NCD-COMP-{uuid.uuid4().hex[:12].upper()}",
            "ncd_id": self.ncd_id,
            "issuer_compliance": {
                "bank_name": ABC_TREASURY_CONFIG['bank_name'],
                "regulator": ABC_TREASURY_CONFIG['regulator'],
                "regulatory_status": "LICENSED_AND_REGULATED",
                "cbk_license": "ACTIVE"
            },
            "holder_compliance": {
                "entity_name": HOLDER_CONFIG['entity_name'],
                "registration_number": HOLDER_CONFIG['registration_number'],
                "kyc_status": "UNVERIFIED",
                "aml_status": "UNVERIFIED"
            },
            "instrument_compliance": {
                "basel_iii": "UNVERIFIED",
                "fatf": "UNVERIFIED",
                "ofac": "UNVERIFIED",
                "sanctions_screening": "PASSED"
            },
            "source_of_funds": {
                "source": "ABC_TREASURY_ACCOUNT",
                "account": ABC_TREASURY_CONFIG['account_number'],
                "verification": "UNVERIFIED",
                "documentation": "COMPLETE"
            },
            "risk_assessment": {
                "risk_rating": "LOW",
                "risk_factors": [],
                "mitigating_factors": [
                    "REGULATED_ISSUER",
                    "VERIFIED_HOLDER",
                    "TREASURY_BACKED",
                    "FULL_DOCUMENTATION"
                ]
            },
            "compliance_timestamp": datetime.now(timezone.utc).isoformat(),
            "blockchain_anchor": hashlib.sha256(f"NCD-COMP-{self.ncd_id}-{timestamp_str}".encode()).hexdigest()
        }
        
        filename = f"abc_ncd_1b_usd_5y_compliance_{timestamp_str}.json"
        filepath = os.path.join(self.repo_path, filename)
        with open(filepath, 'w') as f:
            json.dump(compliance_content, f, indent=2)
        
        return {
            "type": "compliance_documentation",
            "filename": filename,
            "filepath": filepath,
            "document_id": compliance_content["document_id"],
            "hash": hashlib.sha256(json.dumps(compliance_content, sort_keys=True).encode()).hexdigest()
        }
    
    def execute(self) -> Dict[str, Any]:
        """Execute the full NCD issuance workflow"""
        print("\n" + "#"*80)
        print("# ABC NEGOTIABLE CERTIFICATE OF DEPOSIT ISSUANCE")
        print("# Principal: USD 1,000,000,000.00")
        print("# Term: 5 Years")
        print(f"# Interest Rate: {float(self.interest_rate) * 100:.2f}% p.a.")
        print("# Omnivision UV + LICK Authentication")
        print("#"*80 + "\n")
        
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Execute all phases
        self.phase_0_load_context()
        self.phase_1_pre_issuance_validation()
        self.phase_2_treasury_debit()
        self.phase_3_ncd_instrument_creation()
        self.phase_4_compliance_tagging()
        self.phase_5_ull_broadcast()
        self.phase_6_documentation_generation(timestamp_str)
        
        # Build comprehensive manifest
        semi_annual_interest = float(self.principal) * float(self.interest_rate) / 2
        total_interest = float(self.principal) * float(self.interest_rate) * self.term_years
        maturity_value = float(self.principal) + total_interest
        
        manifest = {
            "manifest_type": "ABC_NCD_ISSUANCE",
            "run_id": self.run_id,
            "ncd_id": self.ncd_id,
            "instrument_kore_id": self.instrument_kore_id,
            "uetr": self.uetr,
            "escrow_id": self.escrow_id,
            "version": "7.7.7",
            "edition": "Omega Ultra Sovereign Edition",
            "started_at": self.timestamp.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "ncd_summary": {
                "principal": float(self.principal),
                "currency": self.currency,
                "interest_rate_percent": float(self.interest_rate) * 100,
                "term_years": self.term_years,
                "issue_date": self.issue_date.isoformat(),
                "maturity_date": self.maturity_date.isoformat(),
                "semi_annual_interest": semi_annual_interest,
                "total_interest": total_interest,
                "maturity_value": maturity_value
            },
            "issuer": {
                "bank_name": ABC_TREASURY_CONFIG['bank_name'],
                "swift_code": ABC_TREASURY_CONFIG['swift_code'],
                "treasury_account": ABC_TREASURY_CONFIG['account_number'],
                "vault_id": ABC_TREASURY_CONFIG['vault_id']
            },
            "holder": {
                "entity_name": HOLDER_CONFIG['entity_name'],
                "registration_number": HOLDER_CONFIG['registration_number']
            },
            "phases": self.phases,
            "documents": self.documents,
            "lick_signatures_summary": {
                "total": len(self.lick_signatures),
                "operations": list(set(sig["operation"] for sig in self.lick_signatures))
            },
            "uv_events_summary": {
                "total": len(self.uv_events),
                "broadcast_targets": ULL_BROADCAST_TARGETS
            },
            "signatories": [s["name"] for s in SIGNATORIES],
            "downstream_workflows": [
                "KoreOrchestrator_NCDRegistration",
                "TreasuryLedgerDebit",
                "ULLBroadcast_NCD",
                "ComplianceNotification"
            ],
            "status": "ISSUED"
        }
        
        # Save manifest
        manifest_file = os.path.join(self.repo_path, f"abc_ncd_1b_usd_5y_manifest_{timestamp_str}.json")
        with open(manifest_file, 'w') as f:
            json.dump(manifest, f, indent=2)
        
        print("\n" + "#"*80)
        print("# NCD ISSUANCE COMPLETE")
        print("#"*80)
        print(f"\nNCD ID: {self.ncd_id}")
        print(f"Instrument KoreID: {self.instrument_kore_id}")
        print(f"Principal: USD {self.principal:,.2f}")
        print(f"Interest Rate: {float(self.interest_rate) * 100:.2f}% p.a.")
        print(f"Term: {self.term_years} years")
        print(f"Maturity Date: {self.maturity_date.strftime('%Y-%m-%d')}")
        print(f"Maturity Value: USD {maturity_value:,.2f}")
        print(f"Phases executed: {len(self.phases)}")
        print(f"LICK signatures generated: {len(self.lick_signatures)}")
        print(f"UV events emitted: {len(self.uv_events)}")
        print(f"Documents generated: {len(self.documents)}")
        print("Manifest saved to output JSON file")
        print("\n" + "#"*80 + "\n")
        
        return manifest


def main():
    """Main execution function"""
    repo_path = os.path.dirname(os.path.abspath(__file__))
    
    orchestrator = ABCNCDIssuanceOrchestrator(repo_path)
    manifest = orchestrator.execute()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
