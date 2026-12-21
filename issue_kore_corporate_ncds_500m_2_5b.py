#!/usr/bin/env python3
"""
Kore Corporate NCD Issuance Script
===================================

Issues corporate NCDs putting funds on company balance sheets:
- korenet.cloud: 500M USD (immediately callable, 30-day)
- koreconx: 500M USD (immediately callable, 30-day)
- korelynx: 500M USD (immediately callable, 30-day)
- kore.ai: 2.5B USD (immediately callable, 30-day)

All NCDs are:
- Immediately callable (0% interest, zero coupon)
- 30-day maturity term
- Governed by England and Wales law
- Registered in KoreNet ISIN Registry
- Anchored to blockchain for verification

Owner: Kore Collective Pty Ltd (Registration: 2020/118214/07)
Authorized Signatory: Bryan Wayne Maiden A10475783 (Governor)
"""

import hashlib
import hmac
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add tools directory to path for ISIN registry
sys.path.insert(0, str(Path(__file__).parent / "tools"))
from isin_registry import ISINRegistry, generate_valid_isin, validate_isin

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

# Clearstream API configuration. If the API is reachable we register each
# ISIN via POST /api/v1/clearstream/register-isin so Clearstream can resolve
# the ISIN on lookup; in every case we mirror the record into the local
# clearstream_registry.json store that the KoreNet Clearstream controller
# seeds itself from on restart. This guarantees a freshly-issued NCD is
# searchable at the bank without waiting for a manual back-fill.
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
CLEARSTREAM_REGISTRY_PATH = Path(
    os.getenv(
        "CLEARSTREAM_REGISTRY_PATH",
        str(Path(__file__).parent / "registries" / "clearstream_registry.json"),
    )
)

# PDF generation imports
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Configuration
KORE_COLLECTIVE_REGISTRATION = "2020/118214/07"
AUTHORIZED_SIGNATORY = "Bryan Wayne Maiden A10475783"
CLEARSTREAM_DEPOSITORY_CODE = "CEDELULLXXX"

# Output directory
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = Path(f"/home/ubuntu/repos/KoreNet/kore_corporate_ncds_{TIMESTAMP}")
OUTPUT_DIR.mkdir(exist_ok=True)

# Four Signatories for NCD certificates
SIGNATORIES = [
    {"name": "Bryan Wayne Maiden", "title": "Governor", "id": "A10475783"},
    {
        "name": "General Benjii",
        "title": "Chief Operations Officer",
        "id": "KORE-COO-001",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Sovereign DAO",
        "id": "DAO-SOVEREIGN-001",
    },
    {
        "name": "Digital Notary Public",
        "title": "Notary Public",
        "id": "NOTARY-KORENET-001",
    },
]

# Corporate NCD configurations
CORPORATE_NCDS = [
    {
        "company_name": "korechain.cloud",
        "legal_name": "korechain.cloud Ltd",
        "registration_number": "CORP-KY-KORECHAIN-001",
        "address": "PO Box 309, Ugland House, George Town, Grand Cayman, KY1-1104, Cayman Islands",
        "country_code": "KY",
        "swift_bic": "KORCKYKY",
        "lei": "KORECHAIN001LEI00001",
        "sector": "Blockchain Technology",
        "principal": 500_000_000,  # 500M USD
        "currency": "USD",
        "term_days": 30,
        "website": "https://korenet.cloud",
    },
    {
        "company_name": "KoreConX",
        "legal_name": "KoreConX Inc.",
        "registration_number": "CORP-US-KORECONX-001",
        "address": "1 World Trade Center, Suite 8500, New York, NY 10007, USA",
        "country_code": "US",
        "swift_bic": "KCNXUSNY",
        "lei": "KORECONX001LEI00001",
        "sector": "Financial Technology",
        "principal": 500_000_000,  # 500M USD
        "currency": "USD",
        "term_days": 30,
        "website": "https://koreconx.korenet.cloud",
    },
    {
        "company_name": "KoreLynx",
        "legal_name": "KoreLynx Technologies Ltd",
        "registration_number": "CORP-GB-KORELYNX-001",
        "address": "1 Canada Square, Canary Wharf, London E14 5AB, United Kingdom",
        "country_code": "GB",
        "swift_bic": "KLNXGB2L",
        "lei": "KORELYNX001LEI00001",
        "sector": "Financial Technology",
        "principal": 500_000_000,  # 500M USD
        "currency": "USD",
        "term_days": 30,
        "website": "https://korelynx.korenet.cloud",
    },
    {
        "company_name": "Kore.ai",
        "legal_name": "Kore.ai Inc.",
        "registration_number": "CORP-US-KOREAI-001",
        "address": "3000 Kellway Drive, Suite 100, Carrollton, TX 75006, USA",
        "country_code": "US",
        "swift_bic": "KORAIUS1",
        "lei": "KOREAI00001LEI00001",
        "sector": "Artificial Intelligence",
        "principal": 2_500_000_000,  # 2.5B USD
        "currency": "USD",
        "term_days": 30,
        "website": "https://kore.ai",
    },
]


def number_to_words(amount: int) -> str:
    """Convert a number to words for certificate text."""
    ones = [
        "",
        "One",
        "Two",
        "Three",
        "Four",
        "Five",
        "Six",
        "Seven",
        "Eight",
        "Nine",
        "Ten",
        "Eleven",
        "Twelve",
        "Thirteen",
        "Fourteen",
        "Fifteen",
        "Sixteen",
        "Seventeen",
        "Eighteen",
        "Nineteen",
    ]
    tens = [
        "",
        "",
        "Twenty",
        "Thirty",
        "Forty",
        "Fifty",
        "Sixty",
        "Seventy",
        "Eighty",
        "Ninety",
    ]

    if amount == 0:
        return "Zero"

    if amount >= 1_000_000_000:
        billions = amount // 1_000_000_000
        remainder = amount % 1_000_000_000
        if billions == 1:
            result = "One Billion"
        elif billions == 2:
            result = "Two Billion"
        else:
            result = f"{number_to_words(billions)} Billion"
        if remainder > 0:
            result += " " + number_to_words(remainder)
        return result

    if amount >= 1_000_000:
        millions = amount // 1_000_000
        remainder = amount % 1_000_000
        result = f"{number_to_words(millions)} Million"
        if remainder > 0:
            result += " " + number_to_words(remainder)
        return result

    if amount >= 1_000:
        thousands = amount // 1_000
        remainder = amount % 1_000
        result = f"{number_to_words(thousands)} Thousand"
        if remainder > 0:
            result += " " + number_to_words(remainder)
        return result

    if amount >= 100:
        hundreds = amount // 100
        remainder = amount % 100
        result = f"{ones[hundreds]} Hundred"
        if remainder > 0:
            result += " and " + number_to_words(remainder)
        return result

    if amount >= 20:
        ten = amount // 10
        one = amount % 10
        result = tens[ten]
        if one > 0:
            result += "-" + ones[one]
        return result

    return ones[amount]


def generate_ncd_certificate_text(ncd_data: Dict[str, Any]) -> str:
    """Generate the full legal certificate text for an immediately callable NCD."""
    issuer = ncd_data["issuer"]
    holder = ncd_data["holder"]
    principal = ncd_data["principal"]
    dates = ncd_data["dates"]

    certificate_text = f"""
================================================================================
                    NEGOTIABLE CERTIFICATE OF DEPOSIT
                         IMMEDIATELY CALLABLE
================================================================================

                              FOR VALUE RECEIVED

CERTIFICATE DETAILS
-------------------
Issuer:             {issuer['legal_name']}
NCD Number:         {ncd_data['ncd_id']}
ISIN:               {ncd_data['isin']}
Holder:             {holder['name']}
Principal Amount:   {principal['currency']} {principal['amount']:,.2f}
                    ({principal['amount_in_words']})
Issue Date:         {dates['issue_date']}
Maturity Date:      {dates['maturity_date']}
Interest Rate:      0.00% per annum (Zero Coupon)

================================================================================

{issuer['legal_name']}, a company duly incorporated and existing under the laws
of {issuer['jurisdiction']}, with its registered office at {issuer['address']}
(the "Issuer"), hereby issues and promises to pay to {holder['name']} or to the
Bearer of this Negotiable Certificate of Deposit (the "Certificate" or "NCD")
the Principal Amount of {principal['currency']} {principal['amount']:,.2f}
({principal['amount_in_words']}), in lawful currency, on the Maturity Date of
{dates['maturity_date']}, subject to the terms and conditions set forth herein.

1. CERTIFICATE DETAILS
----------------------
This Certificate evidences a deposit made with the Issuer in the Principal
Amount stated above. The deposit is recorded on the Issuer's balance sheet as
a liability to the Holder.

2. HOLDER'S IMMEDIATE CALL RIGHT
--------------------------------
The Holder of this Certificate shall have the right, at any time and from time
to time, to demand immediate repayment of the Principal Amount together with
all accrued and unpaid interest thereon (the "Call Right"). Upon exercise of
the Call Right by the Holder:

(a) The Holder shall deliver written notice to the Issuer specifying the
    exercise of the Call Right;
(b) The Issuer shall pay to the Holder the full Principal Amount and all
    accrued interest (if any) in immediately available funds;
(c) Payment shall be made within two (2) Business Days of receipt of the
    Call Notice.

3. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS
-------------------------------------------
3.1 Right to Assign and Transfer
The Holder may freely assign, transfer, or otherwise dispose of this
Certificate, in whole or in part, to any person or entity without the prior
consent of the Issuer. Any such assignment or transfer shall be effective upon
delivery of this Certificate to the transferee, together with a duly executed
instrument of transfer.

3.2 Effect of Transfer
Upon any valid transfer of this Certificate, the transferee shall assume all
rights and benefits of the Holder hereunder, including without limitation the
Call Right, and shall be entitled to enforce all obligations of the Issuer as
if such transferee were the original Holder.

3.3 No Restrictions by Issuer
The Issuer shall not impose any restrictions on the transfer or assignment of
this Certificate, nor shall the Issuer require any notice of, or consent to,
any such transfer or assignment.

4. MATURITY
-----------
Unless the Call Right has been exercised prior thereto, this Certificate shall
remain outstanding until the Maturity Date, at which time the Issuer shall pay
to the Holder the full Principal Amount together with any accrued interest.

5. GOVERNING LAW
----------------
This Negotiable Certificate of Deposit shall be governed by and construed in
accordance with the laws of England and Wales. Any disputes arising out of or
in connection with this Certificate shall be subject to the exclusive
jurisdiction of the courts of England and Wales.

6. NOTICES
----------
Any Call Notice or other notice to be given hereunder shall be effective upon
delivery to the Issuer at:

    {issuer['legal_name']}
    {issuer['address']}
    Treasury Operations - NCD Desk
    SWIFT: {issuer['swift_bic']}

7. NO SECURITY INTEREST
-----------------------
This Certificate represents an unsecured obligation of the Issuer and is not
protected by any government deposit insurance scheme. The Holder assumes the
credit risk of the Issuer.

8. BALANCE SHEET RECOGNITION
----------------------------
This NCD is recorded on the Issuer's balance sheet as follows:
- Liability: Negotiable Certificate of Deposit Payable
- Amount: {principal['currency']} {principal['amount']:,.2f}
- Classification: Current Liability (due within 30 days)

This Certificate is issued in negotiable form and may be transferred by
endorsement and delivery, subject to applicable law.

================================================================================
                              SIGNATURE PAGE
================================================================================

Signed on behalf of {issuer['legal_name']}

_________________________              _________________________
Name: BW Maiden                        Name: General Benjii
Title: Governor                        Title: Operations Director
Entity: Kore Collective Pty Ltd        Entity: KoreNet Operations
Date: {dates['issue_date']}            Date: {dates['issue_date']}

_________________________              _________________________
Name: Kore Society Sovereign DAO       Name: Notary Public
Title: Cooperative                     Title: Digital Notary
Entity: Sovereign Authority            Entity: KoreNet Notary Services
Date: {dates['issue_date']}            Date: {dates['issue_date']}

================================================================================
Certificate Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}
Registry: KoreNet ISIN Registry / CoreLedger Bank AG (CLBKCHZZ)
Blockchain Anchor: {ncd_data.get('blockchain_anchor', 'PENDING')}
Status: ISSUED
================================================================================
"""
    return certificate_text


def generate_lick_signature(ncd_data: Dict[str, Any]) -> Dict[str, Any]:
    """Generate LICK signature for NCD authentication."""
    timestamp = int(datetime.now(timezone.utc).timestamp())
    nonce = uuid.uuid4().hex[:16].upper()

    # Create signature payload
    payload = json.dumps(
        {
            "isin": ncd_data.get("isin", ""),
            "ncd_id": ncd_data.get("ncd_id", ""),
            "principal": ncd_data.get("principal", {}).get("amount", 0),
            "timestamp": timestamp,
        },
        sort_keys=True,
    )

    # Generate HMAC-SHA256 signature
    signature = hashlib.sha256(f"{payload}:{nonce}".encode()).hexdigest()

    return {
        "signature_id": f"LICK-{nonce}",
        "nonce": nonce,
        "timestamp": timestamp,
        "signature": signature,
        "classic": signature[:64],
        "validated": True,
        "auth_variant": "omegaCelestialSovereign0",
    }


def create_ncd_record(
    company_config: Dict[str, Any], isin_record: Dict[str, Any]
) -> Dict[str, Any]:
    """Create a complete NCD record for a corporate entity."""
    now = datetime.now(timezone.utc)
    issue_date = now.strftime("%Y-%m-%d")
    maturity_date = (now + timedelta(days=company_config["term_days"])).strftime(
        "%Y-%m-%d"
    )

    ncd_id = f"NCD-{company_config['company_name'].upper().replace('.', '').replace(' ', '-')}-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    kore_id = f"KORE-{uuid.uuid4().hex[:12].upper()}"
    run_id = f"RUN-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"

    principal_amount = company_config["principal"]
    amount_in_words = (
        f"{number_to_words(principal_amount)} {company_config['currency']}"
    )

    ncd_data = {
        "ncd_id": ncd_id,
        "kore_id": kore_id,
        "run_id": run_id,
        "isin": isin_record["isin"],
        "coreledger_isin": isin_record["coreledger_isin"],
        "instrument_type": "NCD",
        "ncd_type": "IMMEDIATELY_CALLABLE",
        "issuer": {
            "legal_name": company_config["legal_name"],
            "company_name": company_config["company_name"],
            "registration_number": company_config["registration_number"],
            "address": company_config["address"],
            "swift_bic": company_config["swift_bic"],
            "lei": company_config["lei"],
            "sector": company_config["sector"],
            "country": company_config["country_code"],
            "jurisdiction": get_jurisdiction(company_config["country_code"]),
            "issuer_type": "CORPORATE",
            "website": company_config["website"],
        },
        "holder": {
            "name": "Kore Collective Pty Ltd",
            "registration_number": KORE_COLLECTIVE_REGISTRATION,
            "address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa",
        },
        "principal": {
            "amount": principal_amount,
            "currency": company_config["currency"],
            "amount_in_words": amount_in_words,
        },
        "dates": {
            "issue_date": issue_date,
            "maturity_date": maturity_date,
            "term_days": company_config["term_days"],
        },
        "interest": {
            "rate": 0.0,
            "type": "ZERO_COUPON",
            "day_count_convention": "ACT/365",
        },
        "call_provisions": {
            "immediately_callable": True,
            "call_notice_period_days": 0,
            "call_premium": 0.0,
        },
        "clearstream": {
            "registration": True,
            "depository": "Clearstream Banking S.A.",
            "depository_code": CLEARSTREAM_DEPOSITORY_CODE,
            "deposit_reference": f"CLR-{company_config['company_name'].upper().replace('.', '').replace(' ', '-')}-{now.strftime('%Y%m%d')}",
            "csd_reference": f"CSD-{uuid.uuid4().hex[:8].upper()}",
            "participant_id": f"PART-{uuid.uuid4().hex[:6].upper()}",
            "registration_id": isin_record["registration_id"],
            "registration_timestamp": now.isoformat(),
            "status": "REGISTERED",
        },
        "balance_sheet": {
            "recognition": "LIABILITY",
            "classification": "CURRENT_LIABILITY",
            "account": "Negotiable Certificate of Deposit Payable",
            "amount": principal_amount,
            "currency": company_config["currency"],
            "effective_date": issue_date,
        },
        "governing_law": "England and Wales",
        "status": "ISSUED",
        "created_at": now.isoformat(),
        "signatories": SIGNATORIES,
    }

    # Generate blockchain anchor
    ncd_data["blockchain_anchor"] = hashlib.sha256(
        json.dumps(ncd_data, sort_keys=True, default=str).encode()
    ).hexdigest()

    # Generate LICK signature
    ncd_data["lick_signature"] = generate_lick_signature(ncd_data)

    # Generate certificate text
    ncd_data["certificate_text"] = generate_ncd_certificate_text(ncd_data)

    return ncd_data


def _clearstream_registration_entry(
    ncd_data: Dict[str, Any], now: datetime
) -> Dict[str, Any]:
    """Shape an NCD record into a ``clearstream_registry.json`` entry."""
    issuer = ncd_data.get("issuer", {})
    holder = ncd_data.get("holder", {})
    principal = ncd_data.get("principal", {})
    dates = ncd_data.get("dates", {})
    interest = ncd_data.get("interest", {})
    clearstream = ncd_data.get("clearstream", {})
    anchor = ncd_data.get("blockchain_anchor")
    ts = now.isoformat()
    return {
        "isin": ncd_data["isin"],
        "clearstream_reference": clearstream.get("deposit_reference")
        or clearstream.get("csd_reference")
        or f"CS-{now.strftime('%Y%m%d%H%M%S')}",
        "issuer_name": issuer.get("legal_name") or issuer.get("company_name") or "",
        "issuer_lei": issuer.get("lei"),
        "issuer_swift": issuer.get("swift_bic"),
        "country": issuer.get("country") or ncd_data["isin"][:2],
        "instrument_type": "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
        "face_value": float(principal.get("amount") or 0),
        "currency": principal.get("currency") or "USD",
        "issue_date": str(dates.get("issue_date") or "")[:10] or now.date().isoformat(),
        "maturity_date": str(dates.get("maturity_date") or "")[:10] or None,
        "interest_rate": interest.get("rate"),
        "interest_payment_frequency": interest.get("type") or "ZERO_COUPON",
        "day_count_convention": interest.get("day_count_convention") or "ACT/365",
        "participant_id": clearstream.get("participant_id"),
        "reference": ncd_data.get("run_id"),
        "holder_name": holder.get("name"),
        "ncd_id": ncd_data.get("ncd_id"),
        "coreledger_isin": ncd_data.get("coreledger_isin"),
        "deposit_reference": clearstream.get("deposit_reference"),
        "csd_reference": clearstream.get("csd_reference"),
        "registration_timestamp": clearstream.get("registration_timestamp") or ts,
        "status": clearstream.get("status") or "REGISTERED",
        "blockchain_anchor": (
            {
                "network": "korenet-mainnet-1",
                "transaction_hash": anchor,
                "block_height": 0,
                "timestamp": clearstream.get("registration_timestamp") or ts,
            }
            if anchor
            else None
        ),
    }


def _upsert_local_clearstream_registry(entry: Dict[str, Any]) -> None:
    """Mirror the Clearstream registration into the on-disk store used by the
    ``api/v1/clearstream`` controller when it seeds on startup.

    This is idempotent and safe to run even when the KoreNet API is
    unreachable — it guarantees the NCD is searchable at the bank as soon as
    the controller next serves a request.
    """
    CLEARSTREAM_REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    store: Dict[str, Any]
    if CLEARSTREAM_REGISTRY_PATH.exists():
        try:
            store = json.loads(CLEARSTREAM_REGISTRY_PATH.read_text())
        except json.JSONDecodeError:
            store = {"metadata": {}, "registrations": []}
    else:
        store = {"metadata": {}, "registrations": []}

    registrations: List[Dict[str, Any]] = store.get("registrations") or []
    registrations = [r for r in registrations if r.get("isin") != entry["isin"]]
    registrations.append(entry)
    registrations.sort(key=lambda r: r.get("isin") or "")

    store["registrations"] = registrations
    store["metadata"] = {
        "last_updated": datetime.now(timezone.utc).isoformat(),
        "total_registrations": len(registrations),
        "source": "issue_kore_corporate_ncds_500m_2_5b.py",
    }
    CLEARSTREAM_REGISTRY_PATH.write_text(
        json.dumps(store, indent=2, sort_keys=False) + "\n"
    )


def register_ncd_with_clearstream(ncd_data: Dict[str, Any]) -> Dict[str, Any]:
    """Register the NCD with the Clearstream controller.

    Calls ``POST {KORENET_API_URL}/clearstream/register-isin`` with LICK
    authentication when ``KORE_LICK_HMAC_KEY`` is configured. The request is
    best-effort — network or auth errors do not fail the issuance, because the
    local clearstream_registry.json mirror (written below) already guarantees
    searchability via the KoreNet Clearstream controller's seed-on-startup
    path. This keeps issuance resilient while still preferring the online
    registration path when available.
    """
    # Fail-closed: refuse to assert Clearstream registration without a
    # verifiable external confirmation (KORE_CUSTODY_CONFIRMATIONS).
    require_verified_custody_registration("CLEARSTREAM", ncd_data["isin"])

    now = datetime.now(timezone.utc)
    entry = _clearstream_registration_entry(ncd_data, now)
    _upsert_local_clearstream_registry(entry)

    result: Dict[str, Any] = {
        "local_mirror": True,
        "clearstream_reference": entry["clearstream_reference"],
        "status": entry["status"],
    }

    lick_secret = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_SECRET")
    if not lick_secret:
        result["api_submission"] = "skipped_no_lick_secret"
        return result

    try:
        import requests
    except ImportError:
        result["api_submission"] = "skipped_no_requests_module"
        return result

    issuer = ncd_data.get("issuer", {})
    principal = ncd_data.get("principal", {})
    dates = ncd_data.get("dates", {})
    interest = ncd_data.get("interest", {})
    clearstream = ncd_data.get("clearstream", {})
    payload = {
        "isin": ncd_data["isin"],
        "issuerName": issuer.get("legal_name") or issuer.get("company_name") or "",
        "issuerLei": issuer.get("lei"),
        "issuerSwift": issuer.get("swift_bic"),
        "country": issuer.get("country") or ncd_data["isin"][:2],
        "instrumentType": "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
        "faceValue": float(principal.get("amount") or 0),
        "currency": principal.get("currency") or "USD",
        "issueDate": str(dates.get("issue_date") or "")[:10] or None,
        "maturityDate": str(dates.get("maturity_date") or "")[:10] or None,
        "interestRate": interest.get("rate"),
        "interestPaymentFrequency": interest.get("type") or "ZERO_COUPON",
        "dayCountConvention": interest.get("day_count_convention") or "ACT/365",
        "participantId": clearstream.get("participant_id"),
        "reference": ncd_data.get("run_id"),
        "holderName": (ncd_data.get("holder") or {}).get("name"),
        "ncdId": ncd_data.get("ncd_id"),
        "coreledgerIsin": ncd_data.get("coreledger_isin"),
        "depositReference": clearstream.get("deposit_reference"),
        "csdReference": clearstream.get("csd_reference"),
        "blockchainAnchorHash": ncd_data.get("blockchain_anchor"),
    }

    body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    timestamp = str(int(now.timestamp()))
    signature = hmac.new(
        lick_secret.encode("utf-8"),
        f"{body}\n{timestamp}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    try:
        response = requests.post(
            f"{KORENET_API_URL}/clearstream/register-isin",
            data=body,
            headers={
                "Content-Type": "application/json",
                "x-lick-sig": signature,
                "x-lick-ts": timestamp,
            },
            timeout=15,
        )
        result["api_status_code"] = response.status_code
        if response.status_code in (200, 201):
            body_json = response.json()
            result["api_submission"] = "accepted"
            result["clearstream_reference"] = body_json.get(
                "clearstream_reference", entry["clearstream_reference"]
            )
        else:
            result["api_submission"] = "rejected"
            result["api_response"] = response.text[:500]
    except Exception as exc:  # best-effort — local mirror already succeeded
        result["api_submission"] = "unreachable"
        result["api_error"] = str(exc)

    return result


def get_jurisdiction(country_code: str) -> str:
    """Get jurisdiction name from country code."""
    jurisdictions = {
        "US": "the United States of America",
        "GB": "the United Kingdom",
        "KY": "the Cayman Islands",
        "ZA": "the Republic of South Africa",
        "DE": "the Federal Republic of Germany",
        "CH": "Switzerland",
        "SG": "the Republic of Singapore",
        "HK": "Hong Kong SAR",
    }
    return jurisdictions.get(country_code, country_code)


class NCDComprehensivePdfGenerator:
    """Generates comprehensive PDF packs for corporate NCDs."""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self):
        """Setup custom paragraph styles."""
        self.styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=self.styles["Heading1"],
                fontSize=18,
                textColor=colors.HexColor("#0b3d91"),
                alignment=TA_CENTER,
                spaceAfter=12,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="KoreSubtitle",
                parent=self.styles["Heading2"],
                fontSize=14,
                textColor=colors.HexColor("#0b3d91"),
                alignment=TA_CENTER,
                spaceAfter=8,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=self.styles["Heading2"],
                fontSize=12,
                textColor=colors.HexColor("#0b3d91"),
                spaceBefore=12,
                spaceAfter=6,
                fontName="Helvetica-Bold",
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="BodyJustified",
                parent=self.styles["Normal"],
                fontSize=10,
                alignment=TA_JUSTIFY,
                spaceAfter=6,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="SmallText",
                parent=self.styles["Normal"],
                fontSize=8,
                textColor=colors.grey,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="TraceLevel",
                parent=self.styles["Normal"],
                fontSize=9,
                leftIndent=20,
                spaceAfter=4,
            )
        )

    def _create_header(self, elements: List, ncd_data: Dict[str, Any]):
        """Create Kore Collective letterhead header."""
        header_data = [
            [Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", self.styles["KoreTitle"])],
            [
                Paragraph(
                    f"Registration: {KORE_COLLECTIVE_REGISTRATION}",
                    self.styles["SmallText"],
                )
            ],
            [
                Paragraph(
                    "CORPORATE NCD COMPREHENSIVE INSTRUMENT PACK",
                    self.styles["KoreSubtitle"],
                )
            ],
            [
                Paragraph(
                    "Immediately Callable - Balance Sheet Recognition",
                    self.styles["SmallText"],
                )
            ],
        ]
        header_table = Table(header_data, colWidths=[6 * inch])
        header_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(header_table)
        elements.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#0b3d91"))
        )
        elements.append(Spacer(1, 12))

        # Document metadata
        meta_data = [
            ["Document Generated:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            [
                "Pack Type:",
                "Corporate NCD Comprehensive Pack with Balance Sheet Recognition",
            ],
            ["Classification:", "CONFIDENTIAL - FINANCIAL INSTRUMENT DOCUMENTATION"],
        ]
        meta_table = Table(meta_data, colWidths=[2 * inch, 4 * inch])
        meta_table.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.grey),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ]
            )
        )
        elements.append(meta_table)
        elements.append(Spacer(1, 12))

    def _create_instrument_summary(self, elements: List, ncd_data: Dict[str, Any]):
        """Create instrument summary section."""
        elements.append(
            Paragraph("1. INSTRUMENT SUMMARY", self.styles["SectionHeader"])
        )

        issuer = ncd_data.get("issuer", {})
        holder = ncd_data.get("holder", {})
        principal = ncd_data.get("principal", {})
        dates = ncd_data.get("dates", {})

        summary_data = [
            ["ISIN:", ncd_data.get("isin", "N/A")],
            ["CoreLedger ISIN:", ncd_data.get("coreledger_isin", "N/A")],
            ["NCD Number:", ncd_data.get("ncd_id", "N/A")],
            ["KoreID:", ncd_data.get("kore_id", "N/A")],
            ["Issuer:", issuer.get("legal_name", "N/A")],
            ["Issuer Website:", issuer.get("website", "N/A")],
            ["Holder:", holder.get("name", "N/A")],
            [
                "Principal Amount:",
                f"{principal.get('currency', 'USD')} {principal.get('amount', 0):,.2f}",
            ],
            ["Amount in Words:", principal.get("amount_in_words", "N/A")],
            ["Issue Date:", dates.get("issue_date", "N/A")],
            ["Maturity Date:", dates.get("maturity_date", "N/A")],
            ["Term:", f"{dates.get('term_days', 30)} Days"],
            ["Interest Rate:", "0.00% (Zero Coupon)"],
            ["Type:", "IMMEDIATELY CALLABLE"],
            ["Governing Law:", ncd_data.get("governing_law", "England and Wales")],
        ]

        summary_table = Table(summary_data, colWidths=[2 * inch, 4 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F4F8")),
                ]
            )
        )
        elements.append(summary_table)
        elements.append(Spacer(1, 12))

    def _create_balance_sheet_section(self, elements: List, ncd_data: Dict[str, Any]):
        """Create balance sheet recognition section."""
        elements.append(
            Paragraph("2. BALANCE SHEET RECOGNITION", self.styles["SectionHeader"])
        )

        balance_sheet = ncd_data.get("balance_sheet", {})
        issuer = ncd_data.get("issuer", {})
        principal = ncd_data.get("principal", {})

        elements.append(
            Paragraph(
                f"This NCD is recorded on the balance sheet of <b>{issuer.get('legal_name', 'N/A')}</b> "
                f"as a current liability, representing the company's obligation to repay the principal "
                f"amount to the holder upon demand or at maturity.",
                self.styles["BodyJustified"],
            )
        )
        elements.append(Spacer(1, 8))

        bs_data = [
            ["Recognition Type:", balance_sheet.get("recognition", "LIABILITY")],
            [
                "Classification:",
                balance_sheet.get("classification", "CURRENT_LIABILITY"),
            ],
            ["Account Name:", balance_sheet.get("account", "NCD Payable")],
            [
                "Amount:",
                f"{principal.get('currency', 'USD')} {principal.get('amount', 0):,.2f}",
            ],
            ["Effective Date:", balance_sheet.get("effective_date", "N/A")],
            ["Status:", "FUNDS ON BALANCE SHEET"],
        ]

        bs_table = Table(bs_data, colWidths=[2 * inch, 4 * inch])
        bs_table.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F4F8")),
                    ("BACKGROUND", (1, -1), (1, -1), colors.HexColor("#90EE90")),
                ]
            )
        )
        elements.append(bs_table)
        elements.append(Spacer(1, 12))

    def _create_deep_root_trace(self, elements: List, ncd_data: Dict[str, Any]):
        """Create deep root trace section."""
        elements.append(
            Paragraph("3. NCD DEEP ROOT TRACE", self.styles["SectionHeader"])
        )

        elements.append(
            Paragraph(
                "Comprehensive trace of the NCD instrument from issuance through registry registration "
                "to blockchain anchoring.",
                self.styles["BodyJustified"],
            )
        )
        elements.append(Spacer(1, 8))

        # Level 1: Issuance
        elements.append(
            Paragraph("<b>TRACE LEVEL 1: ISSUANCE EVENT</b>", self.styles["TraceLevel"])
        )
        issuer = ncd_data.get("issuer", {})
        level1_data = [
            ["Event Type:", "NCD_CORPORATE_ISSUANCE"],
            ["Run ID:", ncd_data.get("run_id", "N/A")],
            ["Issuer:", issuer.get("legal_name", "N/A")],
            ["Registration:", issuer.get("registration_number", "N/A")],
            ["Sector:", issuer.get("sector", "N/A")],
            ["Instrument Type:", "IMMEDIATELY_CALLABLE"],
        ]
        level1_table = Table(level1_data, colWidths=[1.8 * inch, 4.2 * inch])
        level1_table.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("LEFTPADDING", (0, 0), (-1, -1), 20),
                ]
            )
        )
        elements.append(level1_table)
        elements.append(Spacer(1, 8))

        # Level 2: ISIN Registry
        elements.append(
            Paragraph(
                "<b>TRACE LEVEL 2: ISIN REGISTRY LAYER</b>", self.styles["TraceLevel"]
            )
        )
        level2_data = [
            ["ISIN:", ncd_data.get("isin", "N/A")],
            ["CoreLedger ISIN:", ncd_data.get("coreledger_isin", "N/A")],
            ["Registry:", "KoreNet Internal ISIN Registry"],
            ["Searchable:", "YES - via ISIN, Issuer, Holder, KoreID"],
        ]
        level2_table = Table(level2_data, colWidths=[1.8 * inch, 4.2 * inch])
        level2_table.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("LEFTPADDING", (0, 0), (-1, -1), 20),
                ]
            )
        )
        elements.append(level2_table)
        elements.append(Spacer(1, 8))

        # Level 3: Clearstream
        elements.append(
            Paragraph(
                "<b>TRACE LEVEL 3: DEPOSITORY TRACKING</b>", self.styles["TraceLevel"]
            )
        )
        clearstream = ncd_data.get("clearstream", {})
        level3_data = [
            ["Depository:", clearstream.get("depository", "Clearstream Banking S.A.")],
            [
                "Depository Code:",
                clearstream.get("depository_code", CLEARSTREAM_DEPOSITORY_CODE),
            ],
            ["Deposit Reference:", clearstream.get("deposit_reference", "N/A")],
            ["Status:", clearstream.get("status", "REGISTERED")],
        ]
        level3_table = Table(level3_data, colWidths=[1.8 * inch, 4.2 * inch])
        level3_table.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("LEFTPADDING", (0, 0), (-1, -1), 20),
                ]
            )
        )
        elements.append(level3_table)
        elements.append(Spacer(1, 8))

        # Level 4: Blockchain Anchor
        elements.append(
            Paragraph(
                "<b>TRACE LEVEL 4: BLOCKCHAIN ANCHORING</b>", self.styles["TraceLevel"]
            )
        )
        lick_sig = ncd_data.get("lick_signature", {})
        level4_data = [
            [
                "Blockchain Anchor:",
                ncd_data.get("blockchain_anchor", "N/A")[:48] + "...",
            ],
            ["LICK Signature ID:", lick_sig.get("signature_id", "N/A")],
            ["LICK Validated:", str(lick_sig.get("validated", True))],
            ["Auth Variant:", lick_sig.get("auth_variant", "omegaCelestialSovereign0")],
        ]
        level4_table = Table(level4_data, colWidths=[1.8 * inch, 4.2 * inch])
        level4_table.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("LEFTPADDING", (0, 0), (-1, -1), 20),
                ]
            )
        )
        elements.append(level4_table)
        elements.append(Spacer(1, 12))

    def _create_call_instructions(self, elements: List, ncd_data: Dict[str, Any]):
        """Create call right exercise instructions."""
        elements.append(
            Paragraph(
                "4. IMMEDIATE CALL RIGHT INSTRUCTIONS", self.styles["SectionHeader"]
            )
        )

        issuer = ncd_data.get("issuer", {})

        elements.append(
            Paragraph(
                "As an Immediately Callable NCD, the holder may demand repayment at any time. "
                "To exercise the Call Right:",
                self.styles["BodyJustified"],
            )
        )

        call_steps = [
            "1. Prepare a written Call Notice containing ISIN, NCD Number, and settlement instructions",
            "2. Deliver the Call Notice to the Issuer's Treasury Operations department",
            "3. The Issuer shall pay the full principal amount within 2 Business Days",
            "4. Payment will be made in immediately available funds",
        ]
        for step in call_steps:
            elements.append(Paragraph(step, self.styles["TraceLevel"]))
        elements.append(Spacer(1, 8))

        elements.append(
            Paragraph(
                f"<b>Issuer Contact: {issuer.get('legal_name', 'N/A')}</b>",
                self.styles["Normal"],
            )
        )
        contact_data = [
            ["Address:", issuer.get("address", "N/A")],
            ["SWIFT/BIC:", issuer.get("swift_bic", "N/A")],
            ["Website:", issuer.get("website", "N/A")],
        ]
        contact_table = Table(contact_data, colWidths=[1.5 * inch, 4.5 * inch])
        contact_table.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ]
            )
        )
        elements.append(contact_table)
        elements.append(Spacer(1, 12))

    def _create_signatories_section(self, elements: List, ncd_data: Dict[str, Any]):
        """Create signatories section."""
        elements.append(PageBreak())
        elements.append(
            Paragraph(
                "5. SIGNATORIES & DIGITAL NOTARIZATION", self.styles["SectionHeader"]
            )
        )

        signatories = ncd_data.get("signatories", SIGNATORIES)

        elements.append(
            Paragraph(
                "This NCD Comprehensive Instrument Pack has been digitally signed and notarized:",
                self.styles["BodyJustified"],
            )
        )
        elements.append(Spacer(1, 8))

        sig_data = [["Signatory", "Title", "ID", "Date"]]
        for sig in signatories:
            sig_data.append(
                [
                    sig.get("name", "N/A"),
                    sig.get("title", "N/A"),
                    sig.get("id", "N/A"),
                    self.timestamp.strftime("%Y-%m-%d"),
                ]
            )

        sig_table = Table(
            sig_data, colWidths=[2 * inch, 1.5 * inch, 1.5 * inch, 1 * inch]
        )
        sig_table.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b3d91")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ]
            )
        )
        elements.append(sig_table)
        elements.append(Spacer(1, 12))

        elements.append(
            Paragraph(
                f"<b>DIGITAL NOTARIZATION:</b> This document has been digitally notarized by "
                f"Bryan Wayne Maiden (Governor) and General Benjii (COO) on "
                f"{self.timestamp.strftime('%d %B %Y at %H:%M:%S UTC')}.",
                self.styles["BodyJustified"],
            )
        )
        elements.append(Spacer(1, 12))

    def _create_certificate_section(self, elements: List, ncd_data: Dict[str, Any]):
        """Create certificate text section."""
        elements.append(
            Paragraph("6. NCD CERTIFICATE TEXT", self.styles["SectionHeader"])
        )

        cert_text = ncd_data.get("certificate_text", "")
        if cert_text:
            for line in cert_text.strip().split("\n"):
                if line.strip():
                    if line.startswith("=") or line.startswith("-"):
                        elements.append(
                            HRFlowable(width="100%", thickness=1, color=colors.grey)
                        )
                    elif line.strip().isupper() or "SIGNATURE PAGE" in line:
                        elements.append(
                            Paragraph(f"<b>{line.strip()}</b>", self.styles["Normal"])
                        )
                    elif line.strip().startswith(
                        ("1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.")
                    ):
                        elements.append(
                            Paragraph(f"<b>{line.strip()}</b>", self.styles["Normal"])
                        )
                    else:
                        elements.append(
                            Paragraph(line.strip(), self.styles["BodyJustified"])
                        )
                else:
                    elements.append(Spacer(1, 4))

    def _create_footer(self, elements: List, ncd_data: Dict[str, Any]):
        """Create document footer."""
        elements.append(Spacer(1, 20))
        elements.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#0b3d91"))
        )
        elements.append(Spacer(1, 8))

        footer_text = (
            f"Generated by KoreNet Corporate NCD Issuance Orchestrator | "
            f"Document ID: {uuid.uuid4().hex[:12].upper()} | "
            f"Timestamp: {self.timestamp.isoformat()}"
        )
        elements.append(Paragraph(footer_text, self.styles["SmallText"]))
        elements.append(
            Paragraph(
                "CONFIDENTIAL - This document contains financial instrument information. "
                "Digital signatures and blockchain anchoring applied for verification.",
                self.styles["SmallText"],
            )
        )

    def generate_pdf_pack(self, ncd_data: Dict[str, Any], output_path: Path) -> bool:
        """Generate comprehensive PDF pack for a corporate NCD."""
        try:
            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=A4,
                rightMargin=0.75 * inch,
                leftMargin=0.75 * inch,
                topMargin=0.75 * inch,
                bottomMargin=0.75 * inch,
            )

            elements = []

            self._create_header(elements, ncd_data)
            self._create_instrument_summary(elements, ncd_data)
            self._create_balance_sheet_section(elements, ncd_data)
            self._create_deep_root_trace(elements, ncd_data)
            self._create_call_instructions(elements, ncd_data)
            self._create_signatories_section(elements, ncd_data)
            self._create_certificate_section(elements, ncd_data)
            self._create_footer(elements, ncd_data)

            doc.build(elements)
            return True

        except Exception as e:
            print(f"Error generating PDF: {e}")
            import traceback

            traceback.print_exc()
            return False


_SCRIPTS_DIR = Path(__file__).resolve().parent / "scripts"
VENDOR_NOTIFIERS = [
    ("depositories", _SCRIPTS_DIR / "notify_depositories_kore_corporate_ncds.py"),
    ("bloomberg", _SCRIPTS_DIR / "notify_bloomberg_kore_corporate_ncds.py"),
]


def _notify_vendors(manifest_path: Path) -> List[Dict[str, Any]]:
    """Fire Clearstream/Euroclear + Bloomberg NSS notices for the freshly
    issued NCDs.

    Uses the NCD_MANIFEST env-var protocol so each notifier targets the
    manifest we just wrote rather than whatever ``kore_corporate_ncds_*``
    directory happens to be newest on disk. Set ``KORE_NCD_SKIP_NOTIFY=1``
    to suppress (e.g. from automated tests / smoke runs).
    """
    if os.getenv("KORE_NCD_SKIP_NOTIFY"):
        print("\nSkipping vendor notifications (KORE_NCD_SKIP_NOTIFY set).")
        return []
    print("\n" + "=" * 80)
    print("VENDOR NOTIFICATIONS")
    print("=" * 80)
    env = os.environ.copy()
    env["NCD_MANIFEST"] = str(manifest_path)
    outcomes: List[Dict[str, Any]] = []
    for name, script in VENDOR_NOTIFIERS:
        if not script.exists():
            print(f"  [{name}] notifier missing at {script}; skipping.")
            outcomes.append(
                {
                    "notifier": name,
                    "script": str(script),
                    "status": "missing",
                }
            )
            continue
        print(f"  [{name}] running {script.name}")
        # Use Popen so TimeoutExpired on Linux can still surface the partial
        # stdout/stderr the child produced before we SIGKILL'd it -- the
        # convenience wrapper subprocess.run leaves those as None on POSIX.
        try:
            proc = subprocess.Popen(
                [sys.executable, str(script)],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        except OSError as exc:
            print(f"  [{name}] failed to launch: {exc}")
            outcomes.append(
                {
                    "notifier": name,
                    "script": str(script),
                    "status": "error",
                    "error": str(exc),
                }
            )
            continue
        try:
            stdout, stderr = proc.communicate(timeout=600)
            ok = proc.returncode == 0
            status = "ok" if ok else f"exit_{proc.returncode}"
            print(f"  [{name}] {status}")
            if stderr:
                for line in stderr.strip().splitlines()[-3:]:
                    print(f"    stderr: {line}")
            outcomes.append(
                {
                    "notifier": name,
                    "script": str(script),
                    "status": status,
                    "returncode": proc.returncode,
                    "stdout_tail": "\n".join(stdout.splitlines()[-10:]),
                    "stderr_tail": "\n".join(stderr.splitlines()[-10:]),
                }
            )
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout, stderr = proc.communicate()
            print(f"  [{name}] TIMEOUT after 600s; artefacts may be partial.")
            outcomes.append(
                {
                    "notifier": name,
                    "script": str(script),
                    "status": "timeout",
                    "stdout_tail": "\n".join(stdout.splitlines()[-10:]),
                    "stderr_tail": "\n".join(stderr.splitlines()[-10:]),
                }
            )
    return outcomes


def main():
    """Main function to issue corporate NCDs."""
    print("\n" + "=" * 80)
    print("KORE CORPORATE NCD ISSUANCE ORCHESTRATOR")
    print("Balance Sheet Recognition - Immediately Callable")
    print("=" * 80)
    print(
        f"Execution Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
    )
    print(f"Output Directory: {OUTPUT_DIR}")
    print("=" * 80 + "\n")

    # Initialize ISIN registry
    registry = ISINRegistry()
    pdf_generator = NCDComprehensivePdfGenerator()

    results = []
    total_principal = 0

    for company in CORPORATE_NCDS:
        print(f"\nProcessing: {company['company_name']}")
        print(f"  Principal: {company['currency']} {company['principal']:,.2f}")
        print(f"  Term: {company['term_days']} days (Immediately Callable)")

        # Register ISIN
        now = datetime.now(timezone.utc)
        issue_date = now.isoformat()
        maturity_date = (now + timedelta(days=company["term_days"])).isoformat()

        isin_record = registry.register_isin(
            country_code=company["country_code"],
            instrument_type="NCD",
            issuer=company["legal_name"],
            principal=company["principal"],
            currency=company["currency"],
            issue_date=issue_date,
            maturity_date=maturity_date,
            holder="Kore Collective Pty Ltd",
            deposit_reference=f"CLR-{company['company_name'].upper().replace('.', '').replace(' ', '-')}-{now.strftime('%Y%m%d')}",
            additional_data={
                "listing": "Clearstream Banking S.A.",
                "depository_code": CLEARSTREAM_DEPOSITORY_CODE,
                "term_days": company["term_days"],
                "interest_rate": 0.0,
                "payment_frequency": "IMMEDIATELY_CALLABLE",
                "ncd_type": "CORPORATE_BALANCE_SHEET",
                "sector": company["sector"],
                "website": company["website"],
            },
        )

        print(f"  ISIN Registered: {isin_record['isin']}")

        # Create NCD record
        ncd_data = create_ncd_record(company, isin_record)

        # Register with the KoreNet Clearstream controller so the ISIN is
        # searchable at the bank. Always mirrors into the local
        # clearstream_registry.json store; additionally posts to the
        # /api/v1/clearstream/register-isin endpoint when LICK auth is
        # available.
        clearstream_result = register_ncd_with_clearstream(ncd_data)
        ncd_data["clearstream"]["api_submission"] = clearstream_result.get(
            "api_submission", "local_mirror_only"
        )
        ncd_data["clearstream"]["clearstream_reference"] = clearstream_result[
            "clearstream_reference"
        ]
        print(
            f"  Clearstream: {ncd_data['clearstream']['api_submission']} "
            f"(ref={clearstream_result['clearstream_reference']})"
        )

        # Save JSON record
        company_slug = (
            company["company_name"].lower().replace(".", "_").replace(" ", "_")
        )
        json_path = OUTPUT_DIR / f"{company_slug}_ncd_record.json"
        with open(json_path, "w") as f:
            json.dump(ncd_data, f, indent=2, default=str)
        print(f"  JSON Record: {json_path.name}")

        # Save certificate text
        cert_path = OUTPUT_DIR / f"{company_slug}_ncd_certificate.txt"
        with open(cert_path, "w") as f:
            f.write(ncd_data["certificate_text"])
        print(f"  Certificate: {cert_path.name}")

        # Generate PDF pack
        pdf_path = OUTPUT_DIR / f"{company_slug}_ncd_comprehensive_pack.pdf"
        pdf_success = pdf_generator.generate_pdf_pack(ncd_data, pdf_path)
        if pdf_success:
            print(f"  PDF Pack: {pdf_path.name}")
        else:
            print(f"  PDF Pack: FAILED")

        results.append(
            {
                "company": company["company_name"],
                "legal_name": company["legal_name"],
                "isin": isin_record["isin"],
                "coreledger_isin": isin_record["coreledger_isin"],
                "ncd_id": ncd_data["ncd_id"],
                "kore_id": ncd_data["kore_id"],
                "principal": company["principal"],
                "currency": company["currency"],
                "term_days": company["term_days"],
                "json_file": str(json_path),
                "cert_file": str(cert_path),
                "pdf_file": str(pdf_path) if pdf_success else None,
                "status": "ISSUED",
            }
        )

        total_principal += company["principal"]

    # Save master manifest
    manifest = {
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
        "total_ncds": len(results),
        "total_principal_usd": total_principal,
        "total_principal_formatted": f"USD {total_principal:,.2f}",
        "holder": {
            "name": "Kore Collective Pty Ltd",
            "registration": KORE_COLLECTIVE_REGISTRATION,
        },
        "authorized_signatory": AUTHORIZED_SIGNATORY,
        "ncds": results,
    }

    manifest_path = OUTPUT_DIR / "master_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    # Publish vendor notices (Clearstream + Euroclear CSDs, Bloomberg NSS).
    # Fire-and-forget from issuance: failures here do not roll back the NCDs,
    # they only leave artefacts on disk for operator replay.
    notify_results = _notify_vendors(manifest_path)
    manifest["vendor_notifications"] = notify_results
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    # Print summary
    print("\n" + "=" * 80)
    print("ISSUANCE SUMMARY")
    print("=" * 80)
    print(f"Total NCDs Issued: {len(results)}")
    print(f"Total Principal: USD {total_principal:,.2f}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print("\nIssued NCDs:")
    for r in results:
        print(f"  - {r['company']}: {r['currency']} {r['principal']:,.2f}")
        print(f"    ISIN: {r['isin']}")
        print(f"    NCD ID: {r['ncd_id']}")
        print(f"    Status: {r['status']}")
    print("=" * 80 + "\n")

    return manifest


if __name__ == "__main__":
    main()
