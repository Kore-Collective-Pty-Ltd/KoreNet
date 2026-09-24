#!/usr/bin/env python3
import hashlib
import hmac
import sys
import time
import uuid
from urllib.parse import urljoin

import requests
from lxml import etree

# CONFIG - edit these (or set via env)
DSERVER_BASE = "https://dserver.internal/api/payments"  # target dserver endpoint
CLIENT_CERT = ("/path/to/client.crt", "/path/to/client.key")  # mTLS cert + key
CA_BUNDLE = "/path/to/ca_bundle.pem"  # optional
HMAC_SECRET = b"super-secret-hmac-key"  # rotate regularly
SENDER_IBAN = "DE89370400440532013000"  # replace
BENEF_IBAN = "FR7630006000011234567890189"  # replace
AMOUNT = "1700000000000.00"  # 1.7T
CURRENCY = "EUR"
TIMEOUT = 30

_alpha_map = {chr(i + 55): str(i) for i in range(10, 36)}  # A->10 ... Z->35


def iban_to_numeric(iban: str) -> str:
    s = iban.replace(" ", "").upper()
    s = s[4:] + s[:4]
    out = []
    for ch in s:
        if ch.isdigit():
            out.append(ch)
        else:
            out.append(_alpha_map[ch])
    return "".join(out)


def mod97_check(iban: str) -> bool:
    num = iban_to_numeric(iban)
    remainder = 0
    for i in range(0, len(num), 7):
        chunk = str(remainder) + num[i : i + 7]
        remainder = int(chunk) % 97
    return remainder == 1


def sign_body(body_bytes: bytes, secret: bytes) -> str:
    mac = hmac.new(secret, body_bytes, hashlib.sha256)
    return mac.hexdigest()


def build_iso20022_xml(msgid, sender_iban, benef_iban, amount, currency):
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03">
  <CstmrCdtTrfInitn>
    <GrpHdr><MsgId>{msgid}</MsgId><CreDtTm>{time.strftime("%Y-%m-%dT%H:%M:%SZ")}</CreDtTm><NbOfTxs>1</NbOfTxs><CtrlSum>{amount}</CtrlSum><InitgPty><Nm>Your Company Ltd</Nm></InitgPty></GrpHdr>
    <PmtInf><PmtInfId>{msgid}-PI</PmtInfId><PmtMtd>TRF</PmtMtd><NbOfTxs>1</NbOfTxs><CtrlSum>{amount}</CtrlSum><ReqdExctnDt>{time.strftime("%Y-%m-%d")}</ReqdExctnDt>
    <Dbtr><Nm>Your Company Ltd</Nm></Dbtr><DbtrAcct><Id><IBAN>{sender_iban}</IBAN></Id></DbtrAcct>
    <CdtTrfTxInf><PmtId><InstrId>{msgid}-I</InstrId><EndToEndId>{msgid}-E2E</EndToEndId></PmtId>
    <Amt><InstdAmt Ccy="{currency}">{amount}</InstdAmt></Amt>
    <Cdtr><Nm>Beneficiary Name</Nm></Cdtr><CdtrAcct><Id><IBAN>{benef_iban}</IBAN></Id></CdtrAcct>
    <RmtInf><Ustrd>Automated transfer</Ustrd></RmtInf>
    </CdtTrfTxInf></PmtInf></CstmrCdtTrfInitn></Document>"""
    return xml.encode("utf-8")


def transform_pain_to_pacs(pain_xml_bytes: bytes, xslt_path: str) -> bytes:
    xml_doc = etree.fromstring(pain_xml_bytes)
    xslt_doc = etree.parse(xslt_path)
    transform = etree.XSLT(xslt_doc)
    result_tree = transform(xml_doc)
    return etree.tostring(result_tree, pretty_print=True, encoding="utf-8")


def main():
    # Validate IBANs
    for i in (SENDER_IBAN, BENEF_IBAN):
        if not mod97_check(i):
            print(f"IBAN validation failed: {i}", file=sys.stderr)
            sys.exit(2)

    msgid = f"MSG-{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
    pain_bytes = build_iso20022_xml(msgid, SENDER_IBAN, BENEF_IBAN, AMOUNT, CURRENCY)

    # Transform to pacs.008 using XSLT if available
    xslt_path = "pain001-to-pacs008.xslt"
    pacs_bytes = None
    if Path(xslt_path).exists():
        try:
            pacs_bytes = transform_pain_to_pacs(pain_bytes, xslt_path)
        except Exception as e:
            print("XSLT transform failed:", e, file=sys.stderr)
            pacs_bytes = pain_bytes
    else:
        pacs_bytes = pain_bytes

    idem = f"idem-{msgid}"
    signature = sign_body(pacs_bytes, HMAC_SECRET)

    headers = {
        "Content-Type": "application/xml",
        "X-Idempotency-Key": idem,
        "X-Signature-SHA256": signature,
        "X-Request-Timestamp": str(int(time.time())),
        "Accept": "application/xml",
    }

    url = urljoin(DSERVER_BASE, "/inbound/iso20022")
    backoff = 1
    for attempt in range(6):
        try:
            r = requests.post(
                url,
                data=pacs_bytes,
                headers=headers,
                timeout=TIMEOUT,
                cert=CLIENT_CERT,
                verify=CA_BUNDLE,
            )
            if r.status_code in (200, 201, 202):
                print("Sent OK:", r.status_code)
                return
            if r.status_code == 409:
                print("Duplicate/Conflict (idempotency?)", r.status_code, r.text)
                return
            print("HTTP", r.status_code, r.text[:400])
        except requests.RequestException as e:
            print("Request exception:", e)
        time.sleep(backoff)
        backoff *= 2
    print("Failed after retries", file=sys.stderr)
    sys.exit(3)


if __name__ == "__main__":
    main()
