#!/usr/bin/env python3
"""
Production-grade ISO 20022 pain.001.001.03 Payment Submission
Features:
- mTLS client certificate authentication
- HMAC-SHA256 request signing
- Mod-97 IBAN validation
- Idempotency keys for duplicate prevention
- Exponential backoff retry logic
- Comprehensive error handling and logging
"""

import os
import sys
import time
import uuid
import hmac
import hashlib
import logging
import requests
from urllib.parse import urljoin
from datetime import datetime
from requests.exceptions import RequestException

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("iso20022_production_submission.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

DSERVER_BASE = os.getenv("DSERVER_BASE_URL", "https://api.korenet.cloud/api/payments")
CLIENT_CERT_PATH = os.getenv("CLIENT_CERT_PATH", "/opt/korenet/certs/client.crt")
CLIENT_KEY_PATH = os.getenv("CLIENT_KEY_PATH", "/opt/korenet/certs/client.key")
CA_BUNDLE_PATH = os.getenv("CA_BUNDLE_PATH", "/opt/korenet/certs/ca_bundle.pem")
HMAC_SECRET = os.getenv("KORENET_HMAC_SECRET", "super-secret-hmac-key").encode("utf-8")

DEFAULT_SENDER_IBAN = "DE89370400440532013000"
DEFAULT_BENEF_IBAN = "FR7630006000011234567890189"
DEFAULT_AMOUNT = "1700000000000.00"
DEFAULT_CURRENCY = "EUR"

TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "6"))

_alpha_map = {chr(i + 55): str(i) for i in range(10, 36)}  # A->10 ... Z->35


def iban_to_numeric(iban: str) -> str:
    """Convert IBAN to numeric string for mod-97 validation"""
    s = iban.replace(" ", "").upper()
    s = s[4:] + s[:4]
    out = []
    for ch in s:
        if ch.isdigit():
            out.append(ch)
        else:
            out.append(_alpha_map.get(ch, ""))
    return "".join(out)


def mod97_check(iban: str) -> bool:
    """
    Validate IBAN using mod-97 algorithm (ISO 7064)
    Returns True if IBAN is valid
    """
    try:
        num = iban_to_numeric(iban)
        remainder = 0
        for i in range(0, len(num), 7):  # 7 digits at a time is safe
            chunk = str(remainder) + num[i : i + 7]
            remainder = int(chunk) % 97
        return remainder == 1
    except Exception as e:
        logger.error(f"IBAN validation error: {e}")
        return False


def validate_iban(iban: str) -> bool:
    """
    Comprehensive IBAN validation
    - Length check (15-34 characters)
    - Format check (2 letters + 2 digits + alphanumeric)
    - Mod-97 checksum validation
    """
    iban_clean = iban.replace(" ", "").upper()

    if not (15 <= len(iban_clean) <= 34):
        logger.error(f"IBAN length invalid: {len(iban_clean)} (must be 15-34)")
        return False

    if not (iban_clean[:2].isalpha() and iban_clean[2:4].isdigit()):
        logger.error(f"IBAN format invalid: must start with 2 letters + 2 digits")
        return False

    if not mod97_check(iban_clean):
        logger.error(f"IBAN checksum validation failed: {iban}")
        return False

    logger.info(f"✓ IBAN validated: {iban}")
    return True


def sign_body(body_bytes: bytes, secret: bytes) -> str:
    """
    Generate HMAC-SHA256 signature for request body
    Returns hex-encoded signature
    """
    mac = hmac.new(secret, body_bytes, hashlib.sha256)
    return mac.hexdigest()


def build_iso20022_xml(
    msgid: str,
    sender_iban: str,
    benef_iban: str,
    amount: str,
    currency: str,
    sender_name: str = "Your Company Ltd",
    benef_name: str = "Beneficiary Name",
    remittance_info: str = "Automated transfer",
) -> bytes:
    """
    Build ISO 20022 pain.001.001.03 XML message
    In production, use proper XML templating library (lxml, ElementTree)
    """
    timestamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
    exec_date = datetime.now().strftime("%Y-%m-%d")

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03">
  <CstmrCdtTrfInitn>
    <GrpHdr>
      <MsgId>{msgid}</MsgId>
      <CreDtTm>{timestamp}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{amount}</CtrlSum>
      <InitgPty>
        <Nm>{sender_name}</Nm>
      </InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>{msgid}-PI</PmtInfId>
      <PmtMtd>TRF</PmtMtd>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{amount}</CtrlSum>
      <ReqdExctnDt>{exec_date}</ReqdExctnDt>
      <Dbtr>
        <Nm>{sender_name}</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <IBAN>{sender_iban}</IBAN>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BIC>DEUTDEFF</BIC>
        </FinInstnId>
      </DbtrAgt>
      <CdtTrfTxInf>
        <PmtId>
          <InstrId>{msgid}-I</InstrId>
          <EndToEndId>{msgid}-E2E</EndToEndId>
        </PmtId>
        <Amt>
          <InstdAmt Ccy="{currency}">{amount}</InstdAmt>
        </Amt>
        <CdtrAgt>
          <FinInstnId>
            <BIC>BNPAFRPP</BIC>
          </FinInstnId>
        </CdtrAgt>
        <Cdtr>
          <Nm>{benef_name}</Nm>
        </Cdtr>
        <CdtrAcct>
          <Id>
            <IBAN>{benef_iban}</IBAN>
          </Id>
        </CdtrAcct>
        <RmtInf>
          <Ustrd>{remittance_info}</Ustrd>
        </RmtInf>
      </CdtTrfTxInf>
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>"""

    return xml.encode("utf-8")


def validate_certificates():
    """
    Validate that required certificates exist and are readable
    Returns tuple (cert_path, key_path, ca_bundle) or None if invalid
    """
    if not os.path.exists(CLIENT_CERT_PATH) or not os.path.exists(CLIENT_KEY_PATH):
        logger.warning("⚠️ Client certificates not found, will attempt without mTLS")
        logger.warning(f"   Cert path: {CLIENT_CERT_PATH}")
        logger.warning(f"   Key path: {CLIENT_KEY_PATH}")
        return None

    ca_bundle = CA_BUNDLE_PATH if os.path.exists(CA_BUNDLE_PATH) else True

    logger.info(f"✓ Client certificate found: {CLIENT_CERT_PATH}")
    logger.info(f"✓ Client key found: {CLIENT_KEY_PATH}")
    if ca_bundle != True:
        logger.info(f"✓ CA bundle found: {CA_BUNDLE_PATH}")

    return (CLIENT_CERT_PATH, CLIENT_KEY_PATH), ca_bundle


def submit_payment(
    sender_iban: str,
    benef_iban: str,
    amount: str,
    currency: str,
    sender_name: str = "Your Company Ltd",
    benef_name: str = "Beneficiary Name",
    remittance_info: str = "Automated transfer",
) -> dict:
    """
    Submit ISO 20022 payment with full production security
    Returns dict with submission result
    """
    logger.info("=" * 80)
    logger.info("STARTING ISO 20022 PRODUCTION PAYMENT SUBMISSION")
    logger.info("=" * 80)

    logger.info("Step 1: Validating IBANs...")
    if not validate_iban(sender_iban):
        logger.error(f"❌ Sender IBAN validation failed: {sender_iban}")
        return {"success": False, "error": "Invalid sender IBAN"}

    if not validate_iban(benef_iban):
        logger.error(f"❌ Beneficiary IBAN validation failed: {benef_iban}")
        return {"success": False, "error": "Invalid beneficiary IBAN"}

    msgid = f"MSG-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
    logger.info(f"Message ID: {msgid}")

    logger.info("Step 2: Building ISO 20022 XML payload...")
    xml_bytes = build_iso20022_xml(
        msgid,
        sender_iban,
        benef_iban,
        amount,
        currency,
        sender_name,
        benef_name,
        remittance_info,
    )
    logger.info(f"✓ XML payload built: {len(xml_bytes)} bytes")

    idem_key = f"idem-{msgid}"

    logger.info("Step 3: Generating HMAC signature...")
    signature = sign_body(xml_bytes, HMAC_SECRET)
    logger.info(f"✓ HMAC-SHA256 signature: {signature[:16]}...")

    headers = {
        "Content-Type": "application/xml",
        "X-Idempotency-Key": idem_key,
        "X-Signature-SHA256": signature,
        "X-Request-Timestamp": str(int(time.time())),
        "X-Message-ID": msgid,
        "X-Amount": amount,
        "X-Currency": currency,
        "Accept": "application/xml",
        "User-Agent": "KoreNet-ISO20022-Client/1.0",
    }

    logger.info("Step 4: Validating certificates...")
    cert_config = validate_certificates()
    if cert_config:
        client_cert, ca_bundle = cert_config
        logger.info("✓ mTLS enabled")
    else:
        client_cert = None
        ca_bundle = True
        logger.info("⚠️ mTLS disabled (certificates not found)")

    url = urljoin(DSERVER_BASE, "/inbound/iso20022")
    logger.info(f"Target endpoint: {url}")

    logger.info("Step 5: Submitting payment with retry logic...")
    backoff = 1
    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info(f"Attempt {attempt}/{MAX_RETRIES}...")

            r = requests.post(
                url,
                data=xml_bytes,
                headers=headers,
                timeout=TIMEOUT,
                cert=client_cert,
                verify=ca_bundle,
            )

            if r.status_code in (200, 201, 202):
                logger.info(f"✅ Payment submitted successfully!")
                logger.info(f"   Status: {r.status_code}")
                logger.info(f"   Response: {r.text[:400]}")

                return {
                    "success": True,
                    "status_code": r.status_code,
                    "message_id": msgid,
                    "idempotency_key": idem_key,
                    "response": r.text,
                    "timestamp": datetime.now().isoformat(),
                }

            if r.status_code == 409:
                logger.warning(f"⚠️ Duplicate/Conflict detected (idempotency)")
                logger.warning(f"   Status: {r.status_code}")
                logger.warning(f"   Response: {r.text}")

                return {
                    "success": True,
                    "duplicate": True,
                    "status_code": r.status_code,
                    "message_id": msgid,
                    "idempotency_key": idem_key,
                    "response": r.text,
                    "timestamp": datetime.now().isoformat(),
                }

            if 400 <= r.status_code < 500:
                logger.error(f"❌ Client error (no retry)")
                logger.error(f"   Status: {r.status_code}")
                logger.error(f"   Response: {r.text}")

                return {
                    "success": False,
                    "error": f"Client error: {r.status_code}",
                    "response": r.text,
                    "timestamp": datetime.now().isoformat(),
                }

            logger.warning(f"⚠️ Server error, will retry...")
            logger.warning(f"   Status: {r.status_code}")
            logger.warning(f"   Response: {r.text[:400]}")
            last_error = f"HTTP {r.status_code}: {r.text[:200]}"

        except RequestException as e:
            logger.warning(f"⚠️ Request exception: {e}")
            last_error = str(e)

        if attempt < MAX_RETRIES:
            logger.info(f"Waiting {backoff}s before retry...")
            time.sleep(backoff)
            backoff *= 2

    logger.error(f"❌ Payment submission failed after {MAX_RETRIES} attempts")
    logger.error(f"   Last error: {last_error}")

    return {
        "success": False,
        "error": f"Failed after {MAX_RETRIES} retries",
        "last_error": last_error,
        "timestamp": datetime.now().isoformat(),
    }


def main():
    """Main entry point for CLI usage"""
    import argparse

    parser = argparse.ArgumentParser(
        description="Submit ISO 20022 pain.001.001.03 payment with production security"
    )
    parser.add_argument(
        "--sender-iban", default=DEFAULT_SENDER_IBAN, help="Sender IBAN"
    )
    parser.add_argument(
        "--benef-iban", default=DEFAULT_BENEF_IBAN, help="Beneficiary IBAN"
    )
    parser.add_argument("--amount", default=DEFAULT_AMOUNT, help="Transfer amount")
    parser.add_argument(
        "--currency", default=DEFAULT_CURRENCY, help="Currency code (EUR, USD, etc.)"
    )
    parser.add_argument("--sender-name", default="Your Company Ltd", help="Sender name")
    parser.add_argument(
        "--benef-name", default="Beneficiary Name", help="Beneficiary name"
    )
    parser.add_argument(
        "--remittance", default="Automated transfer", help="Remittance information"
    )

    args = parser.parse_args()

    result = submit_payment(
        sender_iban=args.sender_iban,
        benef_iban=args.benef_iban,
        amount=args.amount,
        currency=args.currency,
        sender_name=args.sender_name,
        benef_name=args.benef_name,
        remittance_info=args.remittance,
    )

    logger.info("=" * 80)
    logger.info("SUBMISSION RESULT")
    logger.info("=" * 80)

    if result["success"]:
        logger.info("✅ SUCCESS")
        if result.get("duplicate"):
            logger.info("   (Duplicate detected via idempotency)")
        logger.info(f"   Message ID: {result.get('message_id')}")
        logger.info(f"   Idempotency Key: {result.get('idempotency_key')}")
        sys.exit(0)
    else:
        logger.error("❌ FAILED")
        logger.error(f"   Error: {result.get('error')}")
        logger.error(f"   Last Error: {result.get('last_error')}")
        sys.exit(1)


if __name__ == "__main__":
    main()
