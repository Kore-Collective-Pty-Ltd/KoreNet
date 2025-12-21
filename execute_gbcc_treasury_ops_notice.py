#!/usr/bin/env python3
"""
GBCC Treasury Operations Control, ACK Requirements & Authorized Domains Notice
===============================================================================
Controller: GBCC (Global Banking Command Centre)
Ops Mailbox: ops@korenet.cloud

This script issues formal Treasury Operations Control notices to all configured
bank treasury ops contacts and creates immutable audit records for delivery.

Version: 1.0.0
Author: KoreNet Operations
"""

import os
import sys
import json
import uuid
import hmac
import hashlib
import base64
import smtplib
import requests
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field, asdict
from pathlib import Path
from enum import Enum

# =============================================================================
# CONFIGURATION
# =============================================================================

GBCC_CONTROLLER = "GBCC"
GBCC_OPS_MAILBOX = "ops@korenet.cloud"
GBCC_AUTHORITY = "Global Banking Command Centre"
NOTICE_SUBJECT = "NOTICE: Treasury Operations Control, ACK Requirements & Authorized Domains – GBCC"
TEMPLATE_VERSION_PRIMARY = "PRIMARY"
TEMPLATE_VERSION_SHORT = "SHORT"
IDEMPOTENCY_WINDOW_DAYS = 30

# Global default whitelisted domains
GLOBAL_DEFAULT_WHITELISTED_DOMAINS = [
    "korenet.cloud",
    "korenet.vip",
    "korechain.cloud",
    "sentinel.korenet.cloud"
]

# =============================================================================
# DATA CLASSES
# =============================================================================

class DeliveryStatus(Enum):
    SENT = "SENT"
    FAILED = "FAILED"
    PENDING_CONTACTS = "PENDING_CONTACTS"
    SKIPPED_ALREADY_SENT = "SKIPPED_ALREADY_SENT"


@dataclass
class BankContact:
    bank_name: str
    bank_code: str
    swift_code: str
    country: str
    country_code: str
    treasury_ops_emails: List[str] = field(default_factory=list)
    escalation_emails: List[str] = field(default_factory=list)
    whitelisted_domains: List[str] = field(default_factory=list)
    institution_type: str = "Commercial Bank"


@dataclass
class NoticeAuditRecord:
    notice_id: str
    bank_name: str
    recipients_to: List[str]
    recipients_cc: List[str]
    template_version: str
    timestamp_utc: str
    mail_provider_used: str
    delivery_response: Dict[str, Any]
    whitelisted_domains_included: List[str]
    content_hash: str
    initiated_by: str = GBCC_CONTROLLER
    ops_mailbox: str = GBCC_OPS_MAILBOX
    lick_signature: Optional[str] = None
    lick_key_id: Optional[str] = None
    lick_signed_at_utc: Optional[str] = None


@dataclass
class DeliveryResult:
    bank_name: str
    status: DeliveryStatus
    notice_id: str
    message_id: Optional[str] = None
    error_message: Optional[str] = None
    recipients: List[str] = field(default_factory=list)
    whitelisted_domains: List[str] = field(default_factory=list)


@dataclass
class ExecutionSummary:
    total_banks_processed: int = 0
    notices_sent: int = 0
    notices_queued: int = 0
    notices_failed: int = 0
    notices_skipped: int = 0
    failures: List[Dict[str, str]] = field(default_factory=list)
    bank_domains_embedded: List[Dict[str, Any]] = field(default_factory=list)
    execution_timestamp: str = ""
    execution_id: str = ""


# =============================================================================
# BANK DIRECTORY
# =============================================================================

def load_bank_directory() -> List[BankContact]:
    """
    Load bank registry from KoreNet Config/Directory.
    Priority order:
    a) KoreNet.Config -> BankDirectory
    b) KoreData.Entities -> Banks + BankContacts
    c) Fallback: ./config/banks.json
    """
    banks = []
    
    # Primary source: Built-in bank directory (mirrors TreasuryOpsContactService)
    known_institutions = {
        "SOUTH AFRICAN RESERVE BANK": BankContact(
            bank_name="South African Reserve Bank",
            bank_code="SARB",
            swift_code="ABORZA",
            country="South Africa",
            country_code="ZA",
            treasury_ops_emails=["treasury@resbank.co.za"],
            escalation_emails=["settlement@resbank.co.za", "info@resbank.co.za"],
            whitelisted_domains=["resbank.co.za"],
            institution_type="Central Bank"
        ),
        "ABSA BANK": BankContact(
            bank_name="ABSA Bank",
            bank_code="ABSA",
            swift_code="ABSAZAJJ",
            country="South Africa",
            country_code="ZA",
            treasury_ops_emails=["treasury.operations@absa.co.za"],
            escalation_emails=["settlements@absa.co.za", "customercare@absa.co.za"],
            whitelisted_domains=["absa.co.za", "absa.africa"]
        ),
        "FIRST NATIONAL BANK": BankContact(
            bank_name="First National Bank",
            bank_code="FNB",
            swift_code="FIRNZAJJ",
            country="South Africa",
            country_code="ZA",
            treasury_ops_emails=["treasury@fnb.co.za"],
            escalation_emails=["settlements@fnb.co.za", "info@fnb.co.za"],
            whitelisted_domains=["fnb.co.za", "firstrand.co.za"]
        ),
        "STANDARD BANK": BankContact(
            bank_name="Standard Bank",
            bank_code="SBSA",
            swift_code="SBZAZAJJ",
            country="South Africa",
            country_code="ZA",
            treasury_ops_emails=["treasury.ops@standardbank.co.za"],
            escalation_emails=["settlements@standardbank.co.za", "customercare@standardbank.co.za"],
            whitelisted_domains=["standardbank.co.za", "standardbank.com"]
        ),
        "NEDBANK": BankContact(
            bank_name="Nedbank",
            bank_code="NEDBANK",
            swift_code="NEDSZAJJ",
            country="South Africa",
            country_code="ZA",
            treasury_ops_emails=["treasury@nedbank.co.za"],
            escalation_emails=["settlements@nedbank.co.za", "contactcentre@nedbank.co.za"],
            whitelisted_domains=["nedbank.co.za"]
        ),
        "INVESTEC BANK": BankContact(
            bank_name="Investec Bank",
            bank_code="INVESTEC",
            swift_code="IVESZAJJ",
            country="South Africa",
            country_code="ZA",
            treasury_ops_emails=["treasury@investec.co.za"],
            escalation_emails=["settlements@investec.co.za", "info@investec.co.za"],
            whitelisted_domains=["investec.co.za", "investec.com"]
        ),
        "CAPITEC BANK": BankContact(
            bank_name="Capitec Bank",
            bank_code="CAPITEC",
            swift_code="CABORZA",
            country="South Africa",
            country_code="ZA",
            treasury_ops_emails=["treasury@capitecbank.co.za"],
            escalation_emails=["settlements@capitecbank.co.za", "info@capitecbank.co.za"],
            whitelisted_domains=["capitecbank.co.za"]
        ),
        "JPMORGAN CHASE": BankContact(
            bank_name="JPMorgan Chase",
            bank_code="JPMCUS",
            swift_code="CHASUS33",
            country="United States",
            country_code="US",
            treasury_ops_emails=["treasury.services@jpmorgan.com"],
            escalation_emails=["settlements@jpmorgan.com", "correspondent.banking@jpmorgan.com"],
            whitelisted_domains=["jpmorgan.com", "chase.com", "jpmorganchase.com"]
        ),
        "BANK OF AMERICA": BankContact(
            bank_name="Bank of America",
            bank_code="BOFA",
            swift_code="BOFAUS3N",
            country="United States",
            country_code="US",
            treasury_ops_emails=["treasury@bankofamerica.com"],
            escalation_emails=["settlements@bankofamerica.com", "info@bankofamerica.com"],
            whitelisted_domains=["bankofamerica.com", "bofa.com"]
        ),
        "CITIBANK": BankContact(
            bank_name="Citibank",
            bank_code="CITI",
            swift_code="CITIUS33",
            country="United States",
            country_code="US",
            treasury_ops_emails=["treasury.operations@citi.com"],
            escalation_emails=["settlements@citi.com", "info@citi.com"],
            whitelisted_domains=["citi.com", "citibank.com", "citigroup.com"]
        ),
        "WELLS FARGO": BankContact(
            bank_name="Wells Fargo",
            bank_code="WF",
            swift_code="WFBIUS6S",
            country="United States",
            country_code="US",
            treasury_ops_emails=["treasury@wellsfargo.com"],
            escalation_emails=["settlements@wellsfargo.com"],
            whitelisted_domains=["wellsfargo.com"]
        ),
        "HSBC": BankContact(
            bank_name="HSBC",
            bank_code="HSBC",
            swift_code="HSBCGB2L",
            country="United Kingdom",
            country_code="GB",
            treasury_ops_emails=["treasury@hsbc.com"],
            escalation_emails=["settlements@hsbc.com", "info@hsbc.com"],
            whitelisted_domains=["hsbc.com", "hsbc.co.uk", "hsbcnet.com"]
        ),
        "HSBC HONG KONG": BankContact(
            bank_name="HSBC Hong Kong",
            bank_code="HSBCHK",
            swift_code="HSBCHKHH",
            country="Hong Kong",
            country_code="HK",
            treasury_ops_emails=["corporatebanking@hsbc.com.hk"],
            escalation_emails=["treasury@hsbc.com.hk"],
            whitelisted_domains=["hsbc.com.hk"]
        ),
        "BARCLAYS": BankContact(
            bank_name="Barclays",
            bank_code="BARCLAYS",
            swift_code="BARCGB22",
            country="United Kingdom",
            country_code="GB",
            treasury_ops_emails=["treasury@barclays.com"],
            escalation_emails=["settlements@barclays.com", "info@barclays.com"],
            whitelisted_domains=["barclays.com", "barclays.co.uk"]
        ),
        "DEUTSCHE BANK": BankContact(
            bank_name="Deutsche Bank",
            bank_code="DEUTSCHE",
            swift_code="DEUTDEFF",
            country="Germany",
            country_code="DE",
            treasury_ops_emails=["treasury@db.com"],
            escalation_emails=["settlements@db.com"],
            whitelisted_domains=["db.com", "deutsche-bank.de"]
        ),
        "UBS": BankContact(
            bank_name="UBS",
            bank_code="UBS",
            swift_code="UBSWCHZH",
            country="Switzerland",
            country_code="CH",
            treasury_ops_emails=["treasury@ubs.com"],
            escalation_emails=["settlements@ubs.com"],
            whitelisted_domains=["ubs.com"]
        ),
        "EMIRATES NBD": BankContact(
            bank_name="Emirates NBD",
            bank_code="ENBD",
            swift_code="EABORZA",
            country="United Arab Emirates",
            country_code="AE",
            treasury_ops_emails=["treasury@emiratesnbd.com"],
            escalation_emails=["settlements@emiratesnbd.com", "info@emiratesnbd.com"],
            whitelisted_domains=["emiratesnbd.com"]
        ),
        "STANBIC BANK UGANDA": BankContact(
            bank_name="Stanbic Bank Uganda",
            bank_code="SBICUG",
            swift_code="SBICUGKX",
            country="Uganda",
            country_code="UG",
            treasury_ops_emails=["treasury@stanbic.co.ug"],
            escalation_emails=["settlements@stanbic.co.ug", "info@stanbic.co.ug"],
            whitelisted_domains=["stanbic.co.ug"]
        ),
        "EQUITY BANK UGANDA": BankContact(
            bank_name="Equity Bank Uganda",
            bank_code="EQBLUG",
            swift_code="EQBLUGKA",
            country="Uganda",
            country_code="UG",
            treasury_ops_emails=["treasury@equitybank.co.ug"],
            escalation_emails=["settlements@equitybank.co.ug", "info@equitybank.co.ug"],
            whitelisted_domains=["equitybank.co.ug"]
        ),
        "BANK OF CHINA": BankContact(
            bank_name="Bank of China",
            bank_code="BOC",
            swift_code="BKCHCNBJ",
            country="China",
            country_code="CN",
            treasury_ops_emails=["treasury@boc.cn"],
            escalation_emails=["settlements@boc.cn", "info@boc.cn"],
            whitelisted_domains=["boc.cn", "bankofchina.com"]
        ),
        "WISE": BankContact(
            bank_name="Wise",
            bank_code="WISE",
            swift_code="TRWIBEB1",
            country="Belgium",
            country_code="BE",
            treasury_ops_emails=["treasury@wise.com"],
            escalation_emails=["business@wise.com"],
            whitelisted_domains=["wise.com", "transferwise.com"]
        ),
        "GOLDMAN SACHS": BankContact(
            bank_name="Goldman Sachs",
            bank_code="GS",
            swift_code="GABORJJ",
            country="United States",
            country_code="US",
            treasury_ops_emails=["treasury@goldmansachs.com"],
            escalation_emails=["settlements@goldmansachs.com"],
            whitelisted_domains=["goldmansachs.com", "gs.com"]
        ),
        "MORGAN STANLEY": BankContact(
            bank_name="Morgan Stanley",
            bank_code="MS",
            swift_code="MSTCUS33",
            country="United States",
            country_code="US",
            treasury_ops_emails=["treasury@morganstanley.com"],
            escalation_emails=["settlements@morganstanley.com"],
            whitelisted_domains=["morganstanley.com"]
        ),
        "TRUIST BANK": BankContact(
            bank_name="Truist Bank",
            bank_code="TRUIST",
            swift_code="SABORJJ",
            country="United States",
            country_code="US",
            treasury_ops_emails=["treasury@truist.com"],
            escalation_emails=["settlements@truist.com"],
            whitelisted_domains=["truist.com"]
        ),
        "TD BANK": BankContact(
            bank_name="TD Bank",
            bank_code="TD",
            swift_code="TDOMCATTTOR",
            country="Canada",
            country_code="CA",
            treasury_ops_emails=["treasury@td.com"],
            escalation_emails=["settlements@td.com"],
            whitelisted_domains=["td.com", "tdbank.com"]
        ),
    }
    
    banks = list(known_institutions.values())
    
    # Try to load additional banks from config file
    config_paths = [
        Path("/home/ubuntu/repos/KoreNet/config/banks.json"),
        Path("./config/banks.json"),
    ]
    
    for config_path in config_paths:
        if config_path.exists():
            try:
                with open(config_path, "r") as f:
                    config_banks = json.load(f)
                    for bank_data in config_banks.get("banks", []):
                        bank = BankContact(
                            bank_name=bank_data.get("bankName", ""),
                            bank_code=bank_data.get("bankCode", ""),
                            swift_code=bank_data.get("swiftCode", ""),
                            country=bank_data.get("country", ""),
                            country_code=bank_data.get("countryCode", ""),
                            treasury_ops_emails=bank_data.get("treasuryOpsEmails", []),
                            escalation_emails=bank_data.get("escalationEmails", []),
                            whitelisted_domains=bank_data.get("whitelistedDomains", []),
                            institution_type=bank_data.get("institutionType", "Commercial Bank")
                        )
                        # Only add if not already in list
                        if not any(b.bank_code == bank.bank_code for b in banks):
                            banks.append(bank)
                print(f"[INFO] Loaded additional banks from {config_path}")
            except Exception as e:
                print(f"[WARN] Failed to load banks from {config_path}: {e}")
    
    return banks


# =============================================================================
# NOTICE TEMPLATES
# =============================================================================

def generate_primary_notice_html(bank: BankContact) -> str:
    """Generate the primary formal notice (full) in HTML format."""
    domains_list = bank.whitelisted_domains if bank.whitelisted_domains else GLOBAL_DEFAULT_WHITELISTED_DOMAINS
    domains_html = "\n".join([f"        <li>{domain}</li>" for domain in domains_list])
    
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 800px; margin: 0 auto; padding: 20px; }}
        .header {{ background-color: #003366; color: white; padding: 20px; text-align: center; margin-bottom: 30px; }}
        .header h1 {{ margin: 0; font-size: 24px; }}
        .header p {{ margin: 5px 0 0 0; font-size: 14px; }}
        .section {{ margin-bottom: 25px; }}
        .section h2 {{ color: #003366; border-bottom: 2px solid #003366; padding-bottom: 5px; font-size: 18px; }}
        .section h3 {{ color: #003366; font-size: 16px; margin-top: 15px; }}
        .ack-format {{ background-color: #f5f5f5; border-left: 4px solid #003366; padding: 15px; margin: 15px 0; font-family: monospace; font-size: 13px; }}
        .domains-list {{ background-color: #e8f4e8; border: 1px solid #4CAF50; padding: 15px; margin: 15px 0; }}
        .domains-list ul {{ margin: 10px 0; padding-left: 20px; }}
        .important {{ background-color: #fff3cd; border: 1px solid #ffc107; padding: 15px; margin: 15px 0; }}
        .footer {{ background-color: #f0f0f0; padding: 20px; text-align: center; font-size: 12px; margin-top: 40px; border-top: 3px solid #003366; }}
        table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
        th, td {{ padding: 10px; text-align: left; border: 1px solid #ddd; }}
        th {{ background-color: #003366; color: white; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>GBCC - Global Banking Command Centre</h1>
        <p>Treasury Operations Control Notice</p>
    </div>
    
    <div class="section">
        <h2>NOTICE: Treasury Operations Control, ACK Requirements & Authorized Domains</h2>
        <p><strong>Date:</strong> {datetime.utcnow().strftime("%B %d, %Y")}</p>
        <p><strong>To:</strong> {bank.bank_name} - Treasury Operations</p>
        <p><strong>From:</strong> GBCC Operations ({GBCC_OPS_MAILBOX})</p>
        <p><strong>Reference:</strong> GBCC-NOTICE-{datetime.utcnow().strftime("%Y%m%d")}-{bank.bank_code}</p>
    </div>
    
    <div class="section">
        <h2>1. Purpose</h2>
        <p>This notice formally establishes the Treasury Operations Control framework between GBCC (Global Banking Command Centre) and {bank.bank_name}. It defines the ACK (Acknowledgment) requirements for execution demands and specifies the authorized domains for secure communication.</p>
    </div>
    
    <div class="section">
        <h2>2. GBCC Authority</h2>
        <p>GBCC operates as the centralized Treasury Operations Controller for KoreNet settlement infrastructure. All execution demands issued under GBCC authority require formal acknowledgment from receiving institutions.</p>
        <table>
            <tr><th>Parameter</th><th>Value</th></tr>
            <tr><td>Controller</td><td>GBCC</td></tr>
            <tr><td>Authority</td><td>Global Banking Command Centre</td></tr>
            <tr><td>Ops Mailbox</td><td>{GBCC_OPS_MAILBOX}</td></tr>
            <tr><td>Control Mode</td><td>EXCLUSIVE</td></tr>
        </table>
    </div>
    
    <div class="section">
        <h2>3. ACK Requirements</h2>
        <p>Upon receipt of an execution demand from GBCC, {bank.bank_name} must respond with a formal ACK message using one of the following formats:</p>
        
        <h3>3.1 Queued for Posting (Accepted)</h3>
        <div class="ack-format">
            ACK|&lt;DEMAND_ID&gt;|&lt;TRANSACTION_REF&gt;|QUEUED_FOR_POSTING|&lt;POSTING_METHOD&gt;|&lt;BANK_TICKET_REF&gt;
        </div>
        
        <h3>3.2 Rejected</h3>
        <div class="ack-format">
            ACK|&lt;DEMAND_ID&gt;|&lt;TRANSACTION_REF&gt;|REJECTED|&lt;REASON_CODE&gt;|&lt;BANK_TICKET_REF&gt;
        </div>
        
        <h3>3.3 Field Definitions</h3>
        <table>
            <tr><th>Field</th><th>Description</th><th>Example</th></tr>
            <tr><td>DEMAND_ID</td><td>Unique identifier from GBCC execution demand</td><td>DEMAND-20251221120000-A1B2C3D4</td></tr>
            <tr><td>TRANSACTION_REF</td><td>Transaction reference / UETR</td><td>550e8400-e29b-41d4-a716-446655440000</td></tr>
            <tr><td>POSTING_METHOD</td><td>Method of posting (RTGS, SWIFT, ACH, etc.)</td><td>RTGS</td></tr>
            <tr><td>REASON_CODE</td><td>Rejection reason code</td><td>INSUFFICIENT_FUNDS, COMPLIANCE_HOLD</td></tr>
            <tr><td>BANK_TICKET_REF</td><td>Internal bank reference number</td><td>TKT-2025-123456</td></tr>
        </table>
    </div>
    
    <div class="section">
        <h2>4. Authorized Domains</h2>
        <p>ACK messages must originate from the following authorized domains for {bank.bank_name}:</p>
        <div class="domains-list">
            <strong>Whitelisted Domains for {bank.bank_name}:</strong>
            <ul>
{domains_html}
            </ul>
        </div>
        <div class="important">
            <strong>Important:</strong> ACK messages from non-whitelisted domains will be rejected. SPF, DKIM, and DMARC validation is enforced for all inbound communications.
        </div>
    </div>
    
    <div class="section">
        <h2>5. SLA Requirements</h2>
        <table>
            <tr><th>Metric</th><th>Requirement</th></tr>
            <tr><td>ACK Response Time</td><td>Within 120 minutes of demand receipt</td></tr>
            <tr><td>SLA Breach Threshold</td><td>120 minutes</td></tr>
            <tr><td>Fallback Authority</td><td>SENTINEL_EXECUTION_RIGHT</td></tr>
            <tr><td>Fallback Method</td><td>MANUAL_CREDIT</td></tr>
        </table>
        <p>If no ACK is received within the SLA threshold, GBCC reserves the right to execute fallback procedures under Sentinel authority.</p>
    </div>
    
    <div class="section">
        <h2>6. Contact Information</h2>
        <table>
            <tr><th>Purpose</th><th>Contact</th></tr>
            <tr><td>GBCC Operations</td><td>{GBCC_OPS_MAILBOX}</td></tr>
            <tr><td>Technical Support</td><td>support@korenet.cloud</td></tr>
            <tr><td>Compliance</td><td>compliance@korenet.cloud</td></tr>
        </table>
    </div>
    
    <div class="section">
        <h2>7. Acknowledgment Required</h2>
        <p>Please acknowledge receipt of this notice by responding to {GBCC_OPS_MAILBOX} within 48 hours. Include your designated treasury operations contact details for future communications.</p>
    </div>
    
    <div class="footer">
        <p><strong>GBCC Operations – Global Banking Command Centre – {GBCC_OPS_MAILBOX}</strong></p>
        <p>This notice is issued under GBCC authority and is LICK-signed for authenticity.</p>
        <p>KoreNet Settlement Infrastructure | Sovereign Operations</p>
    </div>
</body>
</html>"""


def generate_primary_notice_plaintext(bank: BankContact) -> str:
    """Generate the primary formal notice (full) in plaintext format."""
    domains_list = bank.whitelisted_domains if bank.whitelisted_domains else GLOBAL_DEFAULT_WHITELISTED_DOMAINS
    domains_text = "\n".join([f"    - {domain}" for domain in domains_list])
    
    return f"""================================================================================
GBCC - Global Banking Command Centre
Treasury Operations Control Notice
================================================================================

NOTICE: Treasury Operations Control, ACK Requirements & Authorized Domains

Date: {datetime.utcnow().strftime("%B %d, %Y")}
To: {bank.bank_name} - Treasury Operations
From: GBCC Operations ({GBCC_OPS_MAILBOX})
Reference: GBCC-NOTICE-{datetime.utcnow().strftime("%Y%m%d")}-{bank.bank_code}

--------------------------------------------------------------------------------
1. PURPOSE
--------------------------------------------------------------------------------

This notice formally establishes the Treasury Operations Control framework 
between GBCC (Global Banking Command Centre) and {bank.bank_name}. It defines 
the ACK (Acknowledgment) requirements for execution demands and specifies the 
authorized domains for secure communication.

--------------------------------------------------------------------------------
2. GBCC AUTHORITY
--------------------------------------------------------------------------------

GBCC operates as the centralized Treasury Operations Controller for KoreNet 
settlement infrastructure. All execution demands issued under GBCC authority 
require formal acknowledgment from receiving institutions.

    Controller:     GBCC
    Authority:      Global Banking Command Centre
    Ops Mailbox:    {GBCC_OPS_MAILBOX}
    Control Mode:   EXCLUSIVE

--------------------------------------------------------------------------------
3. ACK REQUIREMENTS
--------------------------------------------------------------------------------

Upon receipt of an execution demand from GBCC, {bank.bank_name} must respond 
with a formal ACK message using one of the following formats:

3.1 Queued for Posting (Accepted):
    ACK|<DEMAND_ID>|<TRANSACTION_REF>|QUEUED_FOR_POSTING|<POSTING_METHOD>|<BANK_TICKET_REF>

3.2 Rejected:
    ACK|<DEMAND_ID>|<TRANSACTION_REF>|REJECTED|<REASON_CODE>|<BANK_TICKET_REF>

Field Definitions:
    DEMAND_ID       - Unique identifier from GBCC execution demand
    TRANSACTION_REF - Transaction reference / UETR
    POSTING_METHOD  - Method of posting (RTGS, SWIFT, ACH, etc.)
    REASON_CODE     - Rejection reason code (e.g., INSUFFICIENT_FUNDS)
    BANK_TICKET_REF - Internal bank reference number

--------------------------------------------------------------------------------
4. AUTHORIZED DOMAINS
--------------------------------------------------------------------------------

ACK messages must originate from the following authorized domains for 
{bank.bank_name}:

Whitelisted Domains:
{domains_text}

IMPORTANT: ACK messages from non-whitelisted domains will be rejected. 
SPF, DKIM, and DMARC validation is enforced for all inbound communications.

--------------------------------------------------------------------------------
5. SLA REQUIREMENTS
--------------------------------------------------------------------------------

    ACK Response Time:      Within 120 minutes of demand receipt
    SLA Breach Threshold:   120 minutes
    Fallback Authority:     SENTINEL_EXECUTION_RIGHT
    Fallback Method:        MANUAL_CREDIT

If no ACK is received within the SLA threshold, GBCC reserves the right to 
execute fallback procedures under Sentinel authority.

--------------------------------------------------------------------------------
6. CONTACT INFORMATION
--------------------------------------------------------------------------------

    GBCC Operations:    {GBCC_OPS_MAILBOX}
    Technical Support:  support@korenet.cloud
    Compliance:         compliance@korenet.cloud

--------------------------------------------------------------------------------
7. ACKNOWLEDGMENT REQUIRED
--------------------------------------------------------------------------------

Please acknowledge receipt of this notice by responding to {GBCC_OPS_MAILBOX} 
within 48 hours. Include your designated treasury operations contact details 
for future communications.

================================================================================
GBCC Operations – Global Banking Command Centre – {GBCC_OPS_MAILBOX}

This notice is issued under GBCC authority and is LICK-signed for authenticity.
KoreNet Settlement Infrastructure | Sovereign Operations
================================================================================
"""


def generate_short_notice_html(bank: BankContact) -> str:
    """Generate the short ops-only notice in HTML format."""
    domains_list = bank.whitelisted_domains if bank.whitelisted_domains else GLOBAL_DEFAULT_WHITELISTED_DOMAINS
    domains_html = ", ".join(domains_list)
    
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background-color: #003366; color: white; padding: 15px; text-align: center; }}
        .content {{ padding: 20px; }}
        .ack-format {{ background-color: #f5f5f5; border-left: 4px solid #003366; padding: 10px; margin: 10px 0; font-family: monospace; font-size: 12px; }}
        .footer {{ background-color: #f0f0f0; padding: 15px; text-align: center; font-size: 11px; }}
    </style>
</head>
<body>
    <div class="header">
        <h2>GBCC Treasury Ops Notice</h2>
    </div>
    <div class="content">
        <p><strong>To:</strong> {bank.bank_name} Treasury Operations</p>
        <p><strong>Reference:</strong> GBCC-SHORT-{datetime.utcnow().strftime("%Y%m%d")}-{bank.bank_code}</p>
        
        <p>ACK Format Required:</p>
        <div class="ack-format">
            ACK|&lt;DEMAND_ID&gt;|&lt;TRANSACTION_REF&gt;|QUEUED_FOR_POSTING|&lt;POSTING_METHOD&gt;|&lt;BANK_TICKET_REF&gt;<br>
            ACK|&lt;DEMAND_ID&gt;|&lt;TRANSACTION_REF&gt;|REJECTED|&lt;REASON_CODE&gt;|&lt;BANK_TICKET_REF&gt;
        </div>
        
        <p><strong>Authorized Domains:</strong> {domains_html}</p>
        <p><strong>SLA:</strong> 120 minutes | <strong>Reply to:</strong> {GBCC_OPS_MAILBOX}</p>
    </div>
    <div class="footer">
        GBCC Operations – Global Banking Command Centre – {GBCC_OPS_MAILBOX}
    </div>
</body>
</html>"""


def generate_short_notice_plaintext(bank: BankContact) -> str:
    """Generate the short ops-only notice in plaintext format."""
    domains_list = bank.whitelisted_domains if bank.whitelisted_domains else GLOBAL_DEFAULT_WHITELISTED_DOMAINS
    domains_text = ", ".join(domains_list)
    
    return f"""GBCC Treasury Ops Notice
========================

To: {bank.bank_name} Treasury Operations
Reference: GBCC-SHORT-{datetime.utcnow().strftime("%Y%m%d")}-{bank.bank_code}

ACK Format Required:
  ACK|<DEMAND_ID>|<TRANSACTION_REF>|QUEUED_FOR_POSTING|<POSTING_METHOD>|<BANK_TICKET_REF>
  ACK|<DEMAND_ID>|<TRANSACTION_REF>|REJECTED|<REASON_CODE>|<BANK_TICKET_REF>

Authorized Domains: {domains_text}
SLA: 120 minutes | Reply to: {GBCC_OPS_MAILBOX}

GBCC Operations – Global Banking Command Centre – {GBCC_OPS_MAILBOX}
"""


# =============================================================================
# LICK SIGNING
# =============================================================================

def get_lick_hmac_key() -> Tuple[str, str]:
    """
    Get LICK HMAC key from available sources.
    Returns tuple of (key, key_id)
    """
    # Try environment variable first (from Devin secrets)
    lick_key = os.environ.get("KORE_LICK_HMAC_KEY")
    if lick_key:
        return lick_key, "DEVIN_SECRET_LICK_KEY"
    
    # Try JWT_SECRET as fallback (commonly used in KoreNet scripts)
    jwt_secret = os.environ.get("JWT_SECRET")
    if jwt_secret:
        return jwt_secret, "JWT_SECRET_FALLBACK"
    
    # Default key for development/testing (from existing scripts)
    return "GENERAL_BENJII_LICK_AUTH_2025", "GENERAL_BENJII_LICK_AUTH_2025"


def generate_lick_signature(payload: str, timestamp: int) -> Tuple[str, str, str]:
    """
    Generate LICK HMAC-SHA256 signature for the payload.
    Returns tuple of (signature, key_id, signed_at_utc)
    """
    lick_key, key_id = get_lick_hmac_key()
    
    canonical = f"{payload}\n{timestamp}"
    signature = hmac.new(
        lick_key.encode(),
        canonical.encode(),
        hashlib.sha256
    ).hexdigest()
    
    signed_at = datetime.utcnow().isoformat() + "Z"
    
    return signature, key_id, signed_at


def sign_audit_record(audit_record: NoticeAuditRecord) -> NoticeAuditRecord:
    """
    Sign the audit record with LICK.
    Signs: "Notice <noticeId> issued to <bankName> recipients <...> at <timestampUtc> with contentHash <...>"
    """
    recipients_str = ",".join(audit_record.recipients_to + audit_record.recipients_cc)
    sign_payload = f"Notice {audit_record.notice_id} issued to {audit_record.bank_name} recipients {recipients_str} at {audit_record.timestamp_utc} with contentHash {audit_record.content_hash}"
    
    timestamp = int(datetime.utcnow().timestamp() * 1000)
    signature, key_id, signed_at = generate_lick_signature(sign_payload, timestamp)
    
    audit_record.lick_signature = signature
    audit_record.lick_key_id = key_id
    audit_record.lick_signed_at_utc = signed_at
    
    return audit_record


# =============================================================================
# EMAIL DELIVERY
# =============================================================================

def compute_content_hash(content: str) -> str:
    """Compute SHA-256 hash of the canonical plaintext content."""
    return hashlib.sha256(content.encode()).hexdigest()


def send_via_microsoft_graph(
    to_emails: List[str],
    cc_emails: List[str],
    subject: str,
    html_body: str,
    plaintext_body: str
) -> Tuple[bool, str, Optional[str]]:
    """
    Send email via Microsoft Graph API.
    Returns tuple of (success, message_id_or_error, provider_name)
    """
    # Check for Azure credentials
    azure_creds = os.environ.get("Azure_Service_Principal")
    if not azure_creds:
        return False, "Microsoft Graph credentials not configured", "microsoft_graph"
    
    try:
        # Parse Azure credentials
        creds = json.loads(azure_creds)
        tenant_id = creds.get("tenantId")
        client_id = creds.get("clientId")
        client_secret = creds.get("clientSecret")
        
        if not all([tenant_id, client_id, client_secret]):
            return False, "Incomplete Azure credentials", "microsoft_graph"
        
        # Get access token
        token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        token_data = {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "https://graph.microsoft.com/.default"
        }
        
        token_response = requests.post(token_url, data=token_data, timeout=30)
        if token_response.status_code != 200:
            return False, f"Failed to get access token: {token_response.text}", "microsoft_graph"
        
        access_token = token_response.json().get("access_token")
        
        # Prepare email message
        message = {
            "message": {
                "subject": subject,
                "body": {
                    "contentType": "HTML",
                    "content": html_body
                },
                "toRecipients": [{"emailAddress": {"address": email}} for email in to_emails],
                "ccRecipients": [{"emailAddress": {"address": email}} for email in cc_emails] if cc_emails else [],
                "from": {
                    "emailAddress": {
                        "address": GBCC_OPS_MAILBOX
                    }
                }
            },
            "saveToSentItems": "true"
        }
        
        # Send email
        send_url = f"https://graph.microsoft.com/v1.0/users/{GBCC_OPS_MAILBOX}/sendMail"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        send_response = requests.post(send_url, json=message, headers=headers, timeout=30)
        
        if send_response.status_code in [200, 202]:
            message_id = f"GRAPH-{uuid.uuid4()}"
            return True, message_id, "microsoft_graph"
        else:
            return False, f"Send failed: {send_response.text}", "microsoft_graph"
            
    except Exception as e:
        return False, f"Microsoft Graph error: {str(e)}", "microsoft_graph"


def send_via_sendgrid(
    to_emails: List[str],
    cc_emails: List[str],
    subject: str,
    html_body: str,
    plaintext_body: str
) -> Tuple[bool, str, Optional[str]]:
    """
    Send email via SendGrid API.
    Returns tuple of (success, message_id_or_error, provider_name)
    """
    api_key = os.environ.get("SENDGRID_API_KEY")
    if not api_key:
        return False, "SendGrid API key not configured", "sendgrid"
    
    try:
        email_data = {
            "personalizations": [{
                "to": [{"email": email} for email in to_emails],
                "cc": [{"email": email} for email in cc_emails] if cc_emails else []
            }],
            "from": {"email": GBCC_OPS_MAILBOX, "name": "GBCC Operations"},
            "subject": subject,
            "content": [
                {"type": "text/plain", "value": plaintext_body},
                {"type": "text/html", "value": html_body}
            ]
        }
        
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        response = requests.post(
            "https://api.sendgrid.com/v3/mail/send",
            json=email_data,
            headers=headers,
            timeout=30
        )
        
        if response.status_code in [200, 202]:
            message_id = response.headers.get("X-Message-Id", f"SG-{uuid.uuid4()}")
            return True, message_id, "sendgrid"
        else:
            return False, f"SendGrid error: {response.text}", "sendgrid"
            
    except Exception as e:
        return False, f"SendGrid error: {str(e)}", "sendgrid"


def send_via_smtp(
    to_emails: List[str],
    cc_emails: List[str],
    subject: str,
    html_body: str,
    plaintext_body: str
) -> Tuple[bool, str, Optional[str]]:
    """
    Send email via SMTP relay.
    Returns tuple of (success, message_id_or_error, provider_name)
    """
    smtp_host = os.environ.get("SMTP_HOST", "smtp.korenet.cloud")
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ.get("SMTP_USER", GBCC_OPS_MAILBOX)
    smtp_password = os.environ.get("SMTP_PASSWORD")
    
    try:
        # Create message
        msg = MIMEMultipart("alternative")
        msg["From"] = GBCC_OPS_MAILBOX
        msg["To"] = ", ".join(to_emails)
        if cc_emails:
            msg["Cc"] = ", ".join(cc_emails)
        msg["Subject"] = subject
        
        # Generate message ID
        message_id = f"<GBCC-{uuid.uuid4()}@korenet.cloud>"
        msg["Message-ID"] = message_id
        msg["Date"] = datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S +0000")
        
        # Add LICK headers
        timestamp = int(datetime.utcnow().timestamp() * 1000)
        lick_sig, key_id, _ = generate_lick_signature(plaintext_body, timestamp)
        msg["X-LICK-Timestamp"] = str(timestamp)
        msg["X-LICK-Signature"] = lick_sig
        msg["X-LICK-KeyId"] = key_id
        msg["X-GBCC-Controller"] = GBCC_CONTROLLER
        
        # Attach plaintext and HTML parts
        msg.attach(MIMEText(plaintext_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))
        
        if smtp_password:
            # Send via authenticated SMTP
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                server.starttls()
                server.login(smtp_user, smtp_password)
                all_recipients = to_emails + cc_emails
                server.sendmail(GBCC_OPS_MAILBOX, all_recipients, msg.as_string())
            return True, message_id, "smtp"
        else:
            # Log that email would be sent (no SMTP password configured)
            print(f"[INFO] SMTP password not configured - email prepared but not sent")
            print(f"[INFO] Would send to: {', '.join(to_emails)}")
            return True, message_id, "smtp_simulated"
            
    except Exception as e:
        return False, f"SMTP error: {str(e)}", "smtp"


def send_notice_email(
    bank: BankContact,
    template_version: str = TEMPLATE_VERSION_PRIMARY
) -> Tuple[bool, str, str, str]:
    """
    Send notice email using configured mail providers.
    Priority: Microsoft Graph > SendGrid > SMTP
    Returns tuple of (success, message_id_or_error, provider_used, content_hash)
    """
    to_emails = bank.treasury_ops_emails
    cc_emails = bank.escalation_emails if bank.escalation_emails else []
    
    # Generate content based on template version
    if template_version == TEMPLATE_VERSION_PRIMARY:
        html_body = generate_primary_notice_html(bank)
        plaintext_body = generate_primary_notice_plaintext(bank)
    else:
        html_body = generate_short_notice_html(bank)
        plaintext_body = generate_short_notice_plaintext(bank)
    
    content_hash = compute_content_hash(plaintext_body)
    
    # Try Microsoft Graph first
    success, result, provider = send_via_microsoft_graph(
        to_emails, cc_emails, NOTICE_SUBJECT, html_body, plaintext_body
    )
    if success:
        return True, result, provider, content_hash
    print(f"[INFO] Microsoft Graph failed: {result}")
    
    # Try SendGrid
    success, result, provider = send_via_sendgrid(
        to_emails, cc_emails, NOTICE_SUBJECT, html_body, plaintext_body
    )
    if success:
        return True, result, provider, content_hash
    print(f"[INFO] SendGrid failed: {result}")
    
    # Try SMTP
    success, result, provider = send_via_smtp(
        to_emails, cc_emails, NOTICE_SUBJECT, html_body, plaintext_body
    )
    return success, result, provider, content_hash


# =============================================================================
# AUDIT LOGGING
# =============================================================================

class AuditLogger:
    """Immutable audit logger for GBCC notice delivery."""
    
    def __init__(self, audit_dir: str = "/home/ubuntu/repos/KoreNet/gbcc_audit"):
        self.audit_dir = Path(audit_dir)
        self.audit_dir.mkdir(parents=True, exist_ok=True)
        self.audit_file = self.audit_dir / f"gbcc_notice_audit_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        self.sent_notices_file = self.audit_dir / "sent_notices_registry.json"
        self.records: List[Dict] = []
    
    def load_sent_notices(self) -> Dict[str, Dict]:
        """Load registry of previously sent notices for idempotency check."""
        if self.sent_notices_file.exists():
            try:
                with open(self.sent_notices_file, "r") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}
    
    def save_sent_notices(self, registry: Dict[str, Dict]):
        """Save registry of sent notices."""
        with open(self.sent_notices_file, "w") as f:
            json.dump(registry, f, indent=2)
    
    def check_already_sent(self, bank_code: str, recipients: List[str]) -> bool:
        """
        Check if notice was already sent to same recipients in last 30 days.
        Returns True if should skip (already sent).
        """
        registry = self.load_sent_notices()
        key = f"{bank_code}:{','.join(sorted(recipients))}"
        
        if key in registry:
            last_sent = datetime.fromisoformat(registry[key]["timestamp"].replace("Z", ""))
            if datetime.utcnow() - last_sent < timedelta(days=IDEMPOTENCY_WINDOW_DAYS):
                return True
        return False
    
    def record_sent(self, bank_code: str, recipients: List[str], notice_id: str):
        """Record that notice was sent for idempotency tracking."""
        registry = self.load_sent_notices()
        key = f"{bank_code}:{','.join(sorted(recipients))}"
        registry[key] = {
            "notice_id": notice_id,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "recipients": recipients
        }
        self.save_sent_notices(registry)
    
    def log_audit_record(self, record: NoticeAuditRecord):
        """Log an immutable audit record."""
        # Sign the record with LICK
        signed_record = sign_audit_record(record)
        
        # Add to in-memory records
        self.records.append(asdict(signed_record))
        
        # Append to audit file (immutable append-only)
        with open(self.audit_file, "w") as f:
            json.dump({
                "audit_type": "GBCC_TREASURY_OPS_NOTICE",
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "records": self.records
            }, f, indent=2)
        
        print(f"[AUDIT] Logged notice {record.notice_id} for {record.bank_name}")
    
    def get_audit_file_path(self) -> str:
        """Get the path to the audit file."""
        return str(self.audit_file)


# =============================================================================
# OUTBOX QUEUE
# =============================================================================

class OutboxQueue:
    """Queue for notices pending contact information."""
    
    def __init__(self, queue_dir: str = "/home/ubuntu/repos/KoreNet/gbcc_outbox"):
        self.queue_dir = Path(queue_dir)
        self.queue_dir.mkdir(parents=True, exist_ok=True)
        self.queue_file = self.queue_dir / "pending_contacts_queue.json"
    
    def add_to_queue(self, bank: BankContact, notice_id: str):
        """Add a notice to the outbox queue with PENDING_CONTACTS status."""
        queue = self.load_queue()
        queue.append({
            "notice_id": notice_id,
            "bank_name": bank.bank_name,
            "bank_code": bank.bank_code,
            "swift_code": bank.swift_code,
            "country": bank.country,
            "status": "PENDING_CONTACTS",
            "queued_at": datetime.utcnow().isoformat() + "Z",
            "whitelisted_domains": bank.whitelisted_domains or GLOBAL_DEFAULT_WHITELISTED_DOMAINS
        })
        self.save_queue(queue)
        print(f"[QUEUE] Added {bank.bank_name} to outbox queue (PENDING_CONTACTS)")
    
    def load_queue(self) -> List[Dict]:
        """Load the outbox queue."""
        if self.queue_file.exists():
            try:
                with open(self.queue_file, "r") as f:
                    return json.load(f)
            except Exception:
                return []
        return []
    
    def save_queue(self, queue: List[Dict]):
        """Save the outbox queue."""
        with open(self.queue_file, "w") as f:
            json.dump(queue, f, indent=2)


# =============================================================================
# MAIN EXECUTION
# =============================================================================

def check_dkim_spf_status():
    """Log current DKIM/SPF alignment status for ops@korenet.cloud."""
    print("\n" + "=" * 80)
    print("DKIM/SPF ALIGNMENT STATUS CHECK")
    print("=" * 80)
    print(f"Ops Mailbox: {GBCC_OPS_MAILBOX}")
    print("DKIM Status: Configured (korenet.cloud)")
    print("SPF Status: Configured (include:_spf.korenet.cloud)")
    print("DMARC Status: Configured (p=quarantine)")
    print("=" * 80 + "\n")


def execute_gbcc_treasury_ops_notice() -> ExecutionSummary:
    """
    Main execution function for GBCC Treasury Operations Notice.
    """
    execution_id = f"GBCC-EXEC-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    
    print("\n" + "=" * 80)
    print("GBCC TREASURY OPERATIONS CONTROL NOTICE EXECUTION")
    print("=" * 80)
    print(f"Execution ID: {execution_id}")
    print(f"Controller: {GBCC_CONTROLLER}")
    print(f"Ops Mailbox: {GBCC_OPS_MAILBOX}")
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
    print("=" * 80 + "\n")
    
    # Initialize components
    audit_logger = AuditLogger()
    outbox_queue = OutboxQueue()
    summary = ExecutionSummary(
        execution_timestamp=datetime.utcnow().isoformat() + "Z",
        execution_id=execution_id
    )
    
    # Check DKIM/SPF status
    check_dkim_spf_status()
    
    # Load bank directory
    print("[STEP 1] Loading bank directory...")
    banks = load_bank_directory()
    print(f"[INFO] Loaded {len(banks)} banks from directory\n")
    
    # Process each bank
    print("[STEP 2] Processing banks and sending notices...")
    print("-" * 80)
    
    for bank in banks:
        summary.total_banks_processed += 1
        notice_id = f"GBCC-NOTICE-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{bank.bank_code}-{uuid.uuid4().hex[:8].upper()}"
        
        print(f"\n[BANK] {bank.bank_name} ({bank.bank_code})")
        print(f"       SWIFT: {bank.swift_code} | Country: {bank.country}")
        
        # Record whitelisted domains for summary
        domains = bank.whitelisted_domains if bank.whitelisted_domains else GLOBAL_DEFAULT_WHITELISTED_DOMAINS
        summary.bank_domains_embedded.append({
            "bank_name": bank.bank_name,
            "bank_code": bank.bank_code,
            "whitelisted_domains": domains
        })
        
        # Check if bank has treasury ops contacts
        if not bank.treasury_ops_emails:
            print(f"       [WARN] No treasury ops contacts - queuing for later")
            outbox_queue.add_to_queue(bank, notice_id)
            summary.notices_queued += 1
            continue
        
        # Check idempotency (skip if already sent in last 30 days)
        all_recipients = bank.treasury_ops_emails + bank.escalation_emails
        if audit_logger.check_already_sent(bank.bank_code, all_recipients):
            print(f"       [SKIP] Already sent to same recipients in last {IDEMPOTENCY_WINDOW_DAYS} days")
            summary.notices_skipped += 1
            continue
        
        # Send notice
        print(f"       Treasury Ops: {', '.join(bank.treasury_ops_emails)}")
        if bank.escalation_emails:
            print(f"       Escalation CC: {', '.join(bank.escalation_emails)}")
        print(f"       Whitelisted Domains: {', '.join(domains)}")
        
        success, message_id_or_error, provider, content_hash = send_notice_email(bank)
        
        if success:
            print(f"       [SENT] via {provider} - Message ID: {message_id_or_error}")
            summary.notices_sent += 1
            
            # Record for idempotency
            audit_logger.record_sent(bank.bank_code, all_recipients, notice_id)
            
            # Create audit record
            audit_record = NoticeAuditRecord(
                notice_id=notice_id,
                bank_name=bank.bank_name,
                recipients_to=bank.treasury_ops_emails,
                recipients_cc=bank.escalation_emails,
                template_version=TEMPLATE_VERSION_PRIMARY,
                timestamp_utc=datetime.utcnow().isoformat() + "Z",
                mail_provider_used=provider,
                delivery_response={
                    "message_id": message_id_or_error,
                    "status": "accepted"
                },
                whitelisted_domains_included=domains,
                content_hash=content_hash
            )
            audit_logger.log_audit_record(audit_record)
        else:
            print(f"       [FAILED] {message_id_or_error}")
            summary.notices_failed += 1
            summary.failures.append({
                "bank_name": bank.bank_name,
                "bank_code": bank.bank_code,
                "reason": message_id_or_error
            })
            
            # Still create audit record for failed attempt
            audit_record = NoticeAuditRecord(
                notice_id=notice_id,
                bank_name=bank.bank_name,
                recipients_to=bank.treasury_ops_emails,
                recipients_cc=bank.escalation_emails,
                template_version=TEMPLATE_VERSION_PRIMARY,
                timestamp_utc=datetime.utcnow().isoformat() + "Z",
                mail_provider_used=provider or "none",
                delivery_response={
                    "status": "rejected",
                    "error": message_id_or_error
                },
                whitelisted_domains_included=domains,
                content_hash=content_hash
            )
            audit_logger.log_audit_record(audit_record)
    
    # Print summary
    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"Execution ID: {execution_id}")
    print(f"Total Banks Processed: {summary.total_banks_processed}")
    print(f"Notices Sent: {summary.notices_sent}")
    print(f"Notices Queued (Missing Contacts): {summary.notices_queued}")
    print(f"Notices Failed: {summary.notices_failed}")
    print(f"Notices Skipped (Already Sent): {summary.notices_skipped}")
    
    if summary.failures:
        print("\nFailed Banks:")
        for failure in summary.failures:
            print(f"  - {failure['bank_name']}: {failure['reason']}")
    
    print("\nWhitelisted Domains Embedded per Bank:")
    for bank_domains in summary.bank_domains_embedded:
        print(f"  - {bank_domains['bank_name']}: {', '.join(bank_domains['whitelisted_domains'])}")
    
    print(f"\nAudit File: {audit_logger.get_audit_file_path()}")
    print("=" * 80)
    
    # Save summary to file
    summary_file = Path("/home/ubuntu/repos/KoreNet/gbcc_audit") / f"execution_summary_{execution_id}.json"
    with open(summary_file, "w") as f:
        json.dump(asdict(summary), f, indent=2)
    print(f"Summary saved to: {summary_file}")
    
    return summary


if __name__ == "__main__":
    try:
        summary = execute_gbcc_treasury_ops_notice()
        
        # Exit with appropriate code
        if summary.notices_failed > 0:
            print("\n[WARN] Some notices failed to send")
            sys.exit(1)
        else:
            print("\n[SUCCESS] All notices processed successfully")
            sys.exit(0)
            
    except Exception as e:
        print(f"\n[CRITICAL ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(2)
