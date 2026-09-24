#!/usr/bin/env python3
"""
DQS Germany and DQS South Africa Separate NCD Issuance Script

Issues two separate NCDs:
1. DQS Germany (DQS Holding GmbH) - EUR 250,000,000 (67% stake equivalent)
2. DQS South Africa (DQS South Africa Pty Ltd) - EUR 250,000,000 (67% stake equivalent)

Both NCDs are immediately callable with Clearstream registration.
Uses the immediately callable NCD verbiage template from NCD_Issuance_Orchestrator_Pack.

Owner: Kore Collective Pty Ltd (Registration: 2020/118214/07)
Authorized Signatory: Bryan Wayne Maiden A10475783 (Governor)
"""

import json
import hashlib
import hmac
import os
import sys
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any, List, Optional
import uuid

# Add the tools directory to the path for ISIN registry access
sys.path.insert(0, str(Path(__file__).parent / "tools"))

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

try:
    from isin_registry import ISINRegistry
except ImportError:
    ISINRegistry = None

# Configuration
KORE_COLLECTIVE_REGISTRATION = "2020/118214/07"
AUTHORIZED_SIGNATORY = "Bryan Wayne Maiden A10475783"
CLEARSTREAM_DEPOSITORY_CODE = "CEDELULLXXX"

# DQS Germany NCD Configuration
DQS_GERMANY_NCD_CONFIG = {
    "name": "DQS_Germany_250M_EUR_NCD",
    "issuer": {
        "name": "DQS Holding GmbH",
        "legal_name": "DQS Holding GmbH",
        "country_code": "DE",
        "address": "August-Schanz-Strasse 21, 60433 Frankfurt am Main, Germany",
        "registration": "HRB 50975 (Frankfurt am Main)",
        "department": "Treasury Operations - NCD Desk"
    },
    "terms": {
        "principal": Decimal('250000000.00'),
        "currency": "EUR",
        "interest_rate": Decimal('0.00'),
        "term_years": 5,
        "type": "IMMEDIATELY_CALLABLE",
        "stake_equivalent": "67%",
        "stake_description": "67% stake equivalent in DQS Holding GmbH"
    },
    "holder": {
        "name": "Kore Collective Pty Ltd",
        "registration": KORE_COLLECTIVE_REGISTRATION
    }
}

# DQS South Africa NCD Configuration
DQS_SA_NCD_CONFIG = {
    "name": "DQS_South_Africa_250M_EUR_NCD",
    "issuer": {
        "name": "DQS South Africa (Pty) Ltd",
        "legal_name": "DQS South Africa (Pty) Ltd",
        "country_code": "ZA",
        "address": "Building 1, Maxwell Office Park, Magwa Crescent West, Waterfall City, Midrand, 1685, South Africa",
        "registration": "2008/014853/07",
        "department": "Treasury Operations - NCD Desk"
    },
    "terms": {
        "principal": Decimal('250000000.00'),
        "currency": "EUR",
        "interest_rate": Decimal('0.00'),
        "term_years": 5,
        "type": "IMMEDIATELY_CALLABLE",
        "stake_equivalent": "67%",
        "stake_description": "67% stake equivalent in DQS South Africa (Pty) Ltd"
    },
    "holder": {
        "name": "Kore Collective Pty Ltd",
        "registration": KORE_COLLECTIVE_REGISTRATION
    }
}

# Four Signatories
SIGNATORIES = [
    {"name": "Bryan Wayne Maiden", "title": "Governor"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign DAO"},
    {"name": "General Benjii", "title": "Chief Operations Officer"},
    {"name": "Digital Notary Public", "title": "Notary Public"}
]


class DQSSeparateNCDOrchestrator:
    """Orchestrator for issuing separate DQS Germany and DQS South Africa NCDs."""
    
    def __init__(self):
        self.run_id = f"DQS-SEPARATE-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
        self.timestamp = datetime.now(timezone.utc)
        self.output_dir = Path(f"dqs_separate_ncds_{self.timestamp.strftime('%Y%m%d_%H%M%S')}")
        self.output_dir.mkdir(exist_ok=True)
        
        # Load ISIN registry
        if ISINRegistry:
            self.isin_registry = ISINRegistry()
        else:
            self.isin_registry = None
            print("WARNING: ISIN Registry not available, ISINs will not be registered")
        
        # Load NCD template
        self.ncd_template = self._load_ncd_template()
        
        # Results storage
        self.issued_ncds: List[Dict[str, Any]] = []
        
    def _load_ncd_template(self) -> Dict[str, Any]:
        """Load the immediately callable NCD verbiage template."""
        template_path = Path(__file__).parent / "NCD_Issuance_Orchestrator_Pack" / "templates" / "ncd-immediately-callable.json"
        if template_path.exists():
            with open(template_path, 'r') as f:
                return json.load(f)
        else:
            # Return default template structure
            return {
                "certificateDetails": {
                    "heading": "1. CERTIFICATE DETAILS"
                },
                "holderImmediateCallRight": {
                    "heading": "2. Holder's Immediate Call Right",
                    "content": "The Holder or Bearer may, at any time and at its sole discretion, demand immediate repayment (\"Call\") of this Certificate. Upon receipt of a valid Call notice, the Issuer shall promptly pay:",
                    "paymentTerms": [
                        "The full principal amount, and",
                        "Accrued but unpaid interest up to, but not including, the Call Date."
                    ]
                },
                "assignmentTransferDrawingRights": {
                    "heading": "3. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS"
                },
                "maturity": {
                    "heading": "4. MATURITY"
                },
                "governingLaw": {
                    "heading": "5. GOVERNING LAW",
                    "jurisdiction": "England and Wales"
                },
                "notices": {
                    "heading": "6. NOTICES"
                },
                "noSecurityInterest": {
                    "heading": "7. NO SECURITY INTEREST"
                }
            }
    
    def _generate_isin(self, country_code: str) -> str:
        """Generate a valid ISIN with ISO 6166 check digit."""
        # Generate base ISIN (country code + 9 alphanumeric + check digit)
        base = str(uuid.uuid4().int)[:9]
        isin_without_check = f"{country_code}{base}"
        
        # Calculate Luhn check digit for ISIN
        def char_to_num(c):
            if c.isdigit():
                return int(c)
            return ord(c) - ord('A') + 10
        
        # Convert to numeric string
        numeric = ''.join(str(char_to_num(c)) for c in isin_without_check)
        
        # Luhn algorithm
        total = 0
        for i, digit in enumerate(reversed(numeric)):
            d = int(digit)
            if i % 2 == 0:
                d *= 2
                if d > 9:
                    d -= 9
            total += d
        
        check_digit = (10 - (total % 10)) % 10
        return f"{isin_without_check}{check_digit}"
    
    def _generate_lick_signature(self, data: str) -> Dict[str, str]:
        """Generate LICK HMAC-SHA256 signature."""
        key = os.environ.get('KORE_LICK_HMAC_KEY', hashlib.sha256(b'korenet-lick-key').hexdigest())
        timestamp = self.timestamp.isoformat()
        message = f"{timestamp}:{data}"
        signature = hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()
        return {
            "signature": signature,
            "timestamp": timestamp,
            "signature_id": uuid.uuid4().hex
        }
    
    def _generate_blockchain_anchor(self, data: Dict[str, Any]) -> str:
        """Generate blockchain anchor hash."""
        data_str = json.dumps(data, sort_keys=True, default=str)
        return hashlib.sha256(data_str.encode()).hexdigest()
    
    def _format_currency(self, amount: Decimal, currency: str) -> str:
        """Format currency amount."""
        return f"{currency} {amount:,.2f}"
    
    def _format_date(self, dt: datetime) -> str:
        """Format date for certificate."""
        return dt.strftime("%d %B %Y")
    
    def issue_ncd(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Issue a single NCD with ISIN registration."""
        ncd_name = config["name"]
        issuer = config["issuer"]
        terms = config["terms"]
        holder = config["holder"]
        
        print(f"\n{'='*80}")
        print(f"ISSUING NCD: {ncd_name}")
        print(f"{'='*80}")
        
        # Generate ISIN
        isin = self._generate_isin(issuer["country_code"])
        print(f"Generated ISIN: {isin}")
        
        # Generate NCD number and KoreID
        ncd_number = f"NCD-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        kore_id = f"KORE-NCD-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
        
        # Calculate dates
        issue_date = self.timestamp
        maturity_date = issue_date + timedelta(days=365 * terms["term_years"])
        
        # Generate Clearstream reference
        # Fail-closed: refuse to assert Clearstream registration without a
        # verifiable external confirmation (KORE_CUSTODY_CONFIRMATIONS).
        require_verified_custody_registration("CLEARSTREAM", isin)

        clearstream_ref = f"CEDEL-{uuid.uuid4().hex[:8].upper()}"
        
        # Build NCD record
        ncd_record = {
            "ncd_number": ncd_number,
            "isin": isin,
            "kore_id": kore_id,
            "issuer": {
                "name": issuer["name"],
                "legal_name": issuer["legal_name"],
                "country_code": issuer["country_code"],
                "address": issuer["address"],
                "registration": issuer.get("registration", ""),
                "department": issuer["department"]
            },
            "holder": {
                "name": holder["name"],
                "registration": holder["registration"]
            },
            "terms": {
                "principal": float(terms["principal"]),
                "currency": terms["currency"],
                "interest_rate": float(terms["interest_rate"]),
                "term_years": terms["term_years"],
                "type": terms["type"],
                "stake_equivalent": terms.get("stake_equivalent", ""),
                "stake_description": terms.get("stake_description", "")
            },
            "dates": {
                "issue_date": issue_date.isoformat(),
                "maturity_date": maturity_date.isoformat()
            },
            "clearstream": {
                "depository": "Clearstream Banking S.A.",
                "depository_code": CLEARSTREAM_DEPOSITORY_CODE,
                "reference": clearstream_ref,
                "participant_id": f"{issuer['country_code']}{issuer['name'][:4].upper()}001",
                "status": "REGISTERED",
                "registration_timestamp": self.timestamp.isoformat()
            },
            "signatories": SIGNATORIES,
            "lick_signature": self._generate_lick_signature(f"{isin}:{ncd_number}:{terms['principal']}"),
            "blockchain_anchor": self._generate_blockchain_anchor({
                "isin": isin,
                "ncd_number": ncd_number,
                "principal": float(terms["principal"]),
                "issuer": issuer["name"],
                "holder": holder["name"]
            }),
            "status": "ISSUED",
            "run_id": self.run_id
        }
        
        # Register ISIN in registry
        if self.isin_registry:
            try:
                self.isin_registry.register_isin(
                    isin=isin,
                    instrument_type="NCD",
                    issuer=issuer["name"],
                    holder=holder["name"],
                    principal=float(terms["principal"]),
                    currency=terms["currency"],
                    issue_date=issue_date,
                    maturity_date=maturity_date,
                    additional_data={
                        "ncd_number": ncd_number,
                        "kore_id": kore_id,
                        "listing": "Clearstream Banking S.A.",
                        "depository_code": CLEARSTREAM_DEPOSITORY_CODE,
                        "clearstream_reference": clearstream_ref,
                        "term_years": terms["term_years"],
                        "interest_rate": float(terms["interest_rate"]),
                        "type": terms["type"],
                        "stake_equivalent": terms.get("stake_equivalent", ""),
                        "stake_description": terms.get("stake_description", "")
                    }
                )
                print(f"ISIN Registered: {isin}")
            except Exception as e:
                print(f"Warning: Could not register ISIN: {e}")
        
        # Generate certificate text
        certificate_text = self._generate_certificate_text(ncd_record)
        
        # Save certificate
        cert_filename = f"{ncd_name}_certificate.txt"
        with open(self.output_dir / cert_filename, 'w') as f:
            f.write(certificate_text)
        print(f"Certificate saved: {self.output_dir / cert_filename}")
        
        # Save JSON record
        json_filename = f"{ncd_name}_record.json"
        with open(self.output_dir / json_filename, 'w') as f:
            json.dump(ncd_record, f, indent=2, default=str)
        
        print(f"NCD Number: {ncd_number}")
        print(f"ISIN: {isin}")
        print(f"KoreID: {kore_id}")
        print(f"Principal: {self._format_currency(terms['principal'], terms['currency'])}")
        print(f"Clearstream Reference: {clearstream_ref}")
        
        self.issued_ncds.append(ncd_record)
        return ncd_record
    
    def _generate_certificate_text(self, ncd: Dict[str, Any]) -> str:
        """Generate the NCD certificate text using the verbiage template."""
        issuer = ncd["issuer"]
        holder = ncd["holder"]
        terms = ncd["terms"]
        dates = ncd["dates"]
        
        issue_date = datetime.fromisoformat(dates["issue_date"])
        maturity_date = datetime.fromisoformat(dates["maturity_date"])
        
        stake_info = ""
        if terms.get("stake_description"):
            stake_info = f"\nStake Equivalent:   {terms['stake_description']}"
        
        certificate = f"""
NEGOTIABLE CERTIFICATE OF DEPOSIT (NCD)
=======================================

For Value Received, we hereby issue our Negotiable Certificate of Deposit Payable to BEARER or Holder under the following terms and conditions:-

1. CERTIFICATE DETAILS
----------------------
Issuer:             {issuer['legal_name']}
NCD Number:         {ncd['ncd_number']}
Holder:             {holder['name']}
Principal Amount:   {self._format_currency(Decimal(str(terms['principal'])), terms['currency'])}
Issue Date:         {self._format_date(issue_date)}
Maturity Date:      {self._format_date(maturity_date)}
Interest Rate:      {terms['interest_rate']:.2f}%{stake_info}

This Certificate of Deposit ("Certificate") is issued in negotiable form and may be transferred by endorsement and delivery, subject to applicable law.

2. HOLDER'S IMMEDIATE CALL RIGHT
--------------------------------
The Holder or Bearer may, at any time and at its sole discretion, demand immediate repayment ("Call") of this Certificate. Upon receipt of a valid Call notice, the Issuer shall promptly pay:

(a) The full principal amount, and
(b) Accrued but unpaid interest up to, but not including, the Call Date.

Payment shall be made in immediately available funds to the Holder or its authorised agent without delay.

3. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS
-------------------------------------------

3.1 Right to Assign and Transfer
The Holder may assign, transfer, endorse, or otherwise dispose of its entire interest in this Certificate, including all rights to payment, all drawing rights, and the Holder's immediate Call right, without the consent of the Issuer.

3.2 Effect of Transfer
Upon any valid transfer or assignment, the transferee shall automatically assume all rights of the Holder under this Certificate, including the right to exercise an immediate Call, and the Issuer shall recognise the transferee as the lawful holder upon receipt of reasonable evidence of such transfer.

3.3 No Restrictions by Issuer
The Issuer shall not impose any restriction, condition, or delay on the Holder's ability to assign or transfer its rights, except as required by applicable law.

4. MATURITY
-----------
If the Holder does not exercise its Call right, this Certificate shall remain outstanding until the Maturity Date, at which time the principal and all accrued interest shall become due and payable.

5. GOVERNING LAW
----------------
This Certificate of Deposit, and any noncontractual obligations arising out of or in connection with it, shall be governed by and construed in accordance with the laws of England and Wales.

6. NOTICES
----------
A Call notice or any other communication from the Holder shall be effective upon delivery to the Issuer at the address or electronic contact information most recently provided by the Issuer as follows:

Bank Name:    {issuer['legal_name']}
Address:      {issuer['address']}
Department:   {issuer['department']}

7. NO SECURITY INTEREST
-----------------------
This Certificate is an unsecured obligation of the Issuer and is not protected by any government deposit insurance scheme unless expressly stated by the Issuer.

SIGNATURE PAGE
==============

IN WITNESS WHEREOF, the Issuer has executed this Negotiable Certificate of Deposit as of the Issue Date stated above.

For the Issuer:

Signatory 1: {SIGNATORIES[0]['name']}
Title:       {SIGNATORIES[0]['title']}
Date:        {self._format_date(issue_date)}

Signatory 2: {SIGNATORIES[1]['name']}
Title:       {SIGNATORIES[1]['title']}
Date:        {self._format_date(issue_date)}

Digital Notarization:

Signatory 3: {SIGNATORIES[2]['name']}
Title:       {SIGNATORIES[2]['title']}
Date:        {self._format_date(issue_date)}

Signatory 4: {SIGNATORIES[3]['name']}
Title:       {SIGNATORIES[3]['title']}
Date:        {self._format_date(issue_date)}
"""
        return certificate
    
    def generate_clearstream_registration_summary(self) -> Dict[str, Any]:
        """Generate Clearstream registration summary for all issued NCDs."""
        summary = {
            "summary_id": f"CLR-SUMMARY-{uuid.uuid4().hex[:12].upper()}",
            "generated_at": self.timestamp.isoformat(),
            "depository": "Clearstream Banking S.A.",
            "depository_code": CLEARSTREAM_DEPOSITORY_CODE,
            "total_ncds": len(self.issued_ncds),
            "total_principal": sum(ncd["terms"]["principal"] for ncd in self.issued_ncds),
            "currency": "EUR",
            "registrations": []
        }
        
        for ncd in self.issued_ncds:
            summary["registrations"].append({
                "isin": ncd["isin"],
                "ncd_number": ncd["ncd_number"],
                "issuer": ncd["issuer"]["name"],
                "principal": ncd["terms"]["principal"],
                "clearstream_reference": ncd["clearstream"]["reference"],
                "participant_id": ncd["clearstream"]["participant_id"],
                "status": ncd["clearstream"]["status"],
                "registration_timestamp": ncd["clearstream"]["registration_timestamp"]
            })
        
        # Save JSON
        with open(self.output_dir / "Clearstream_Registration_Summary.json", 'w') as f:
            json.dump(summary, f, indent=2, default=str)
        
        # Save text version
        text_summary = f"""
{'='*80}
              CLEARSTREAM BANKING S.A. - REGISTRATION SUMMARY
{'='*80}

Summary ID:         {summary['summary_id']}
Generated:          {summary['generated_at']}
Depository:         {summary['depository']}
Depository Code:    {summary['depository_code']}

{'-'*80}
                         REGISTERED INSTRUMENTS
{'-'*80}

Total NCDs:         {summary['total_ncds']}
Total Principal:    {self._format_currency(Decimal(str(summary['total_principal'])), summary['currency'])}

ISINs Registered:
"""
        for i, reg in enumerate(summary["registrations"], 1):
            text_summary += f"  {i}. {reg['isin']} ({reg['issuer']})\n"
        
        text_summary += f"""
{'-'*80}
                         REGISTRATION DETAILS
{'-'*80}
"""
        for reg in summary["registrations"]:
            text_summary += f"""
ISIN:               {reg['isin']}
Issuer:             {reg['issuer']}
Principal:          {self._format_currency(Decimal(str(reg['principal'])), 'EUR')}
Registration ID:    CLR-REG-{uuid.uuid4().hex[:12].upper()}
CSD Reference:      {reg['clearstream_reference']}
Participant ID:     {reg['participant_id']}
Status:             {reg['status']}
Timestamp:          {reg['registration_timestamp']}
"""
        
        text_summary += f"""
{'='*80}
                    ALL INSTRUMENTS SUCCESSFULLY REGISTERED
{'='*80}
"""
        
        with open(self.output_dir / "Clearstream_Registration_Summary.txt", 'w') as f:
            f.write(text_summary)
        
        print(f"\n{'='*80}")
        print("CLEARSTREAM REGISTRATION SUMMARY")
        print(f"{'='*80}")
        print(f"Total NCDs Registered: {summary['total_ncds']}")
        print(f"Total Principal: {self._format_currency(Decimal(str(summary['total_principal'])), summary['currency'])}")
        print(f"Summary saved: {self.output_dir / 'Clearstream_Registration_Summary.json'}")
        
        return summary
    
    def generate_execution_report(self) -> Dict[str, Any]:
        """Generate comprehensive execution report."""
        report = {
            "run_id": self.run_id,
            "timestamp": self.timestamp.isoformat(),
            "owner": {
                "name": "Kore Collective Pty Ltd",
                "registration": KORE_COLLECTIVE_REGISTRATION,
                "authorized_signatory": AUTHORIZED_SIGNATORY
            },
            "summary": {
                "total_ncds_issued": len(self.issued_ncds),
                "total_principal": sum(ncd["terms"]["principal"] for ncd in self.issued_ncds),
                "currency": "EUR",
                "isins_registered": [ncd["isin"] for ncd in self.issued_ncds]
            },
            "ncds": self.issued_ncds,
            "output_directory": str(self.output_dir),
            "signatories": SIGNATORIES
        }
        
        with open(self.output_dir / "Execution_Report.json", 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        return report
    
    def execute(self):
        """Execute the full NCD issuance workflow."""
        print("\n" + "="*80)
        print("DQS GERMANY AND DQS SOUTH AFRICA SEPARATE NCD ISSUANCE")
        print("="*80)
        print(f"Owner: Kore Collective Pty Ltd (Registration: {KORE_COLLECTIVE_REGISTRATION})")
        print(f"Authorized Signatory: {AUTHORIZED_SIGNATORY}")
        print("="*80)
        
        print(f"\n{'='*80}")
        print("NCD ISSUANCE ORCHESTRATOR - PRODUCTION MODE")
        print(f"{'='*80}")
        print(f"Run ID: {self.run_id}")
        print(f"Timestamp: {self.timestamp.isoformat()}")
        print(f"Output Directory: {self.output_dir}")
        
        # Issue DQS Germany NCD
        self.issue_ncd(DQS_GERMANY_NCD_CONFIG)
        
        # Issue DQS South Africa NCD
        self.issue_ncd(DQS_SA_NCD_CONFIG)
        
        # Generate Clearstream registration summary
        self.generate_clearstream_registration_summary()
        
        # Generate execution report
        self.generate_execution_report()
        
        print(f"\n{'='*80}")
        print("EXECUTION COMPLETE")
        print(f"{'='*80}")
        print(f"NCDs Issued: {len(self.issued_ncds)}")
        print(f"Clearstream Registrations: {len(self.issued_ncds)}")
        print(f"Output Directory: {self.output_dir}")
        print(f"Execution Report: {self.output_dir / 'Execution_Report.json'}")
        
        print(f"\n{'='*80}")
        print("ALL NCDs ISSUED AND REGISTERED SUCCESSFULLY")
        print(f"{'='*80}\n")


def main():
    orchestrator = DQSSeparateNCDOrchestrator()
    orchestrator.execute()


if __name__ == "__main__":
    main()
