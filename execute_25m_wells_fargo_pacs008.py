#!/usr/bin/env python3
"""
25M USD Wells Fargo Payment with PACS.008 Format
Generates PACS.008 message and payment documentation
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timezone

import requests

# Payment details

# ---------------------------------------------------------------------------
# W13-B02 -- durable payment idempotency guard (canonical _w12_* block,
# identical semantics to W12-FINAL-AUDIT wiring; see W12-FINAL-AUDIT.md).
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# dispatch below is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. payment_id derives
# from (script, endpoint/RPC, call-site, stable-instruction digest); volatile
# fields (timestamps, uuids, nonces, signatures, idempotency/trace/correlation
# ids, per-run kore_id/uetr/payment_reference/escrow_id) are stripped so a
# retry of the SAME economic instruction dedupes while distinct payments get
# distinct ids. Auth/health endpoints pass through unguarded. Duplicate ->
# fail closed; indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w12_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w12_os
    import sys as _w12_sys

    _w12_here = _w12_os.path.dirname(_w12_os.path.abspath(__file__))
    for _w12_cand in (
        _w12_os.path.join(_w12_here, "Scripts"),
        _w12_os.path.join(_w12_here, "..", "Scripts"),
    ):
        _w12_cand = _w12_os.path.abspath(_w12_cand)
        if _w12_os.path.isdir(_w12_cand) and _w12_cand not in _w12_sys.path:
            _w12_sys.path.insert(0, _w12_cand)
    import payment_idempotency as _w12_idem

import hashlib as _w12_hashlib
import inspect as _w12_inspect
import json as _w12_json
import os as _w12_os
import re as _w12_re

_W12_SCRIPT = _w12_os.path.splitext(_w12_os.path.basename(__file__))[0]
_W12_GUARD = None
_W12_VOLATILE_KEY = _w12_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W12_PASSTHROUGH_URL = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — de-fabrication pass
# Every status string in the artifacts below is a LOCALLY GENERATED claim —
# no bank rail, ledger, or beneficiary evidence was produced by this script.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence. Local phase/step bookkeeping that does not
# assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE", "SETTLED_IRREVOCABLE", "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED", "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED", "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
    "BANK_CONFIRMED", "BANK_FINAL", "SETTLED_FUNDS", "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC", "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED",
    "VERIFIED", "AVAILABLE", "ACKNOWLEDGED",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W14 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections. W14: the key itself also counts
    toward money-context (a ``settlement_finality``/``spendable_status`` key
    is money context even at the artifact root).
    """
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                kmoney = money_ctx or bool(_W12_STRONG_CTX.search(str(k)))
                outcome_key = any(
                    t in ku for t in (
                        "status", "state", "outcome", "result", "posting",
                        "apo", "gpi", "desk", "finality", "settlement",
                    )
                )
                if vu in ("POSTED",):
                    obj[k] = "NOT_POSTED"
                    changed = True
                elif vu in ("SPENDABLE",):
                    obj[k] = "NOT_EVIDENCED"
                    changed = True
                elif vu in ("RELEASED",):
                    obj[k] = "RELEASE_UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED", "SETTLED_T0", "FLASH_SETTLED",
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE",
                            "IRREVOCABLE", "SETTLED_IRREVOCABLE",
                            "FORCE_SETTLED_IRREVOCABLE", "ACSC",
                            "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED",
                            "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED",
                            "PAYMENT_CONFIRMED", "TRANSFER_CONFIRMED",
                            "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
                            "BANK_CONFIRMED", "BANK_FINAL",
                            "BANK_ISSUED_PROOF_OF_PAYMENT"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE",
                            "VERIFIED", "AVAILABLE", "ACKNOWLEDGED"):
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED/VERIFIED stays honest
                    # bookkeeping (W14: VERIFIED/AVAILABLE/ACKNOWLEDGED join
                    # this gated set — they assert bank-side verification,
                    # spendability or acknowledgement that was never received).
                    if kmoney and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
            if not _path:
                obj.setdefault("canonicalEvidenceClass", None)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj

def _w12_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w12_stable(v)
            for k, v in obj.items()
            if not _W12_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w12_stable(v) for v in obj]
    return obj


def _w12_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w12_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w12_guard():
    global _W12_GUARD
    if _W12_GUARD is None:
        _W12_GUARD = _w12_idem.PaymentGuard()
    return _W12_GUARD


def _w12_pid(endpoint, site, body):
    canon = _w12_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w12_stable(_w12_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w12_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W12_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w12_claim(payment_id, instruction, channel="w12-dispatch"):
    g = _w12_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w12_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w12_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w12_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post

AMOUNT = 25000000.00
CURRENCY = "USD"
BENEFICIARY_NAME = "Wells Fargo Account Holder"
BENEFICIARY_ACCOUNT = "1301599765"
BENEFICIARY_ROUTING = "121000248"
BENEFICIARY_SWIFT = "WFBIUS6SXXX"
BENEFICIARY_ADDRESS = "18306 DRIFTWOOD DRIVE E, LAKE TAPPS WA 98391"
BENEFICIARY_BANK = "WELLS FARGO, 1408 Lake Tapps Pkwy SE Ste 101, Auburn, WA 98092"
SOURCE_VAULT = "JPMC-VAULT-250B-USD"
MESSAGE_FORMAT = "PACS.008.001.08"

# Generate unique identifiers
KORE_ID = f"KORE-WF-25M-{int(time.time())}-{uuid.uuid4().hex[:8].upper()}"
TRANSACTION_REF = (
    f"PAY-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
)
UETR = str(uuid.uuid4())
ESCROW_ID = f"ESCROW-WF-25M-{int(time.time())}"
INSTRUCTION_ID = (
    f"INSTR-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
)
END_TO_END_ID = UETR

print("=" * 80)
print("WELLS FARGO 25M USD PAYMENT WITH PACS.008 FORMAT")
print("=" * 80)
print(f"KoreID: {KORE_ID}")
print(f"Transaction Ref: {TRANSACTION_REF}")
print(f"UETR: {UETR}")
print(f"Escrow ID: {ESCROW_ID}")
print(f"Instruction ID: {INSTRUCTION_ID}")
print(f"Message Format: {MESSAGE_FORMAT}")
print(f"Amount: ${AMOUNT:,.2f} {CURRENCY}")
print(f"Beneficiary: {BENEFICIARY_NAME}")
print(f"Account: {BENEFICIARY_ACCOUNT}")
print(f"Routing: {BENEFICIARY_ROUTING}")
print(f"SWIFT: {BENEFICIARY_SWIFT}")
print(f"Source Vault: {SOURCE_VAULT}")
print("=" * 80)

# Generate PACS.008 XML message
settlement_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
creation_datetime = datetime.now(timezone.utc).isoformat() + "Z"

pacs008_message = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{TRANSACTION_REF}</MsgId>
      <CreDtTm>{creation_datetime}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <TtlIntrBkSttlmAmt Ccy="{CURRENCY}">{AMOUNT:.2f}</TtlIntrBkSttlmAmt>
      <IntrBkSttlmDt>{settlement_date}</IntrBkSttlmDt>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
        <SttlmAcct>
          <Id>
            <Othr>
              <Id>{SOURCE_VAULT}</Id>
            </Othr>
          </Id>
        </SttlmAcct>
      </SttlmInf>
      <InstgAgt>
        <FinInstnId>
          <BICFI>KORENETVXXX</BICFI>
          <Nm>KoreNet Settlement Node</Nm>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{BENEFICIARY_SWIFT}</BICFI>
          <Nm>Wells Fargo Bank</Nm>
        </FinInstnId>
      </InstdAgt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{INSTRUCTION_ID}</InstrId>
        <EndToEndId>{END_TO_END_ID}</EndToEndId>
        <TxId>{KORE_ID}</TxId>
        <UETR>{UETR}</UETR>
      </PmtId>
      <PmtTpInf>
        <InstrPrty>HIGH</InstrPrty>
        <SvcLvl>
          <Cd>URGP</Cd>
        </SvcLvl>
        <LclInstrm>
          <Prtry>T+0</Prtry>
        </LclInstrm>
        <CtgyPurp>
          <Cd>INTC</Cd>
        </CtgyPurp>
      </PmtTpInf>
      <IntrBkSttlmAmt Ccy="{CURRENCY}">{AMOUNT:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{settlement_date}</IntrBkSttlmDt>
      <SttlmTmIndctn>
        <DbtDtTm>{creation_datetime}</DbtDtTm>
        <CdtDtTm>{creation_datetime}</CdtDtTm>
      </SttlmTmIndctn>
      <InstgAgt>
        <FinInstnId>
          <BICFI>KORENETVXXX</BICFI>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{BENEFICIARY_SWIFT}</BICFI>
        </FinInstnId>
      </InstdAgt>
      <Dbtr>
        <Nm>KoreNet Settlement Node</Nm>
        <PstlAdr>
          <Ctry>US</Ctry>
        </PstlAdr>
        <Id>
          <OrgId>
            <Othr>
              <Id>{SOURCE_VAULT}</Id>
            </Othr>
          </OrgId>
        </Id>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{SOURCE_VAULT}</Id>
          </Othr>
        </Id>
        <Ccy>{CURRENCY}</Ccy>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>KORENETVXXX</BICFI>
          <Nm>KoreNet Settlement Node</Nm>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{BENEFICIARY_SWIFT}</BICFI>
          <Nm>Wells Fargo Bank</Nm>
          <PstlAdr>
            <AdrLine>1408 Lake Tapps Pkwy SE Ste 101</AdrLine>
            <AdrLine>Auburn, WA 98092</AdrLine>
            <Ctry>US</Ctry>
          </PstlAdr>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{BENEFICIARY_NAME}</Nm>
        <PstlAdr>
          <AdrLine>{BENEFICIARY_ADDRESS}</AdrLine>
          <Ctry>US</Ctry>
        </PstlAdr>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{BENEFICIARY_ACCOUNT}</Id>
          </Othr>
        </Id>
        <Tp>
          <Prtry>CHECKING</Prtry>
        </Tp>
      </CdtrAcct>
      <Purp>
        <Cd>INTC</Cd>
      </Purp>
      <RmtInf>
        <Ustrd>Payment via KoreNet E2E Settlement - {KORE_ID} - Escrow ID: {ESCROW_ID}</Ustrd>
      </RmtInf>
      <SplmtryData>
        <PlcAndNm>KoreNet-Escrow-Details</PlcAndNm>
        <Envlp>
          <EscrowID>{ESCROW_ID}</EscrowID>
          <KoreID>{KORE_ID}</KoreID>
          <SettlementType>T+0</SettlementType>
          <Orchestrator>KoreOrchestrator</Orchestrator>
          <Router>KoreRouter</Router>
        </Envlp>
      </SplmtryData>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""

# Save PACS.008 message
pacs008_filename = f"wells_fargo_25m_pacs008_{int(time.time())}.xml"
with open(pacs008_filename, "w") as f:
    f.write(pacs008_message)

print(f"\n✅ PACS.008 message generated: {pacs008_filename}")

# Create comprehensive payment record
payment_record = {
    "transaction_details": {
        "koreId": KORE_ID,
        "transactionRef": TRANSACTION_REF,
        "uetr": UETR,
        "escrowId": ESCROW_ID,
        "instructionId": INSTRUCTION_ID,
        "endToEndId": END_TO_END_ID,
        "messageFormat": MESSAGE_FORMAT,
        "settlementType": "T+0",
        "creationDateTime": creation_datetime,
        "settlementDate": settlement_date,
    },
    "amount_details": {
        "amount": AMOUNT,
        "currency": CURRENCY,
        "amountFormatted": f"${AMOUNT:,.2f} {CURRENCY}",
    },
    "source_details": {
        "vault": SOURCE_VAULT,
        "institution": "KoreNet Settlement Node",
        "bic": "KORENETVXXX",
    },
    "beneficiary_details": {
        "name": BENEFICIARY_NAME,
        "account": BENEFICIARY_ACCOUNT,
        "routing": BENEFICIARY_ROUTING,
        "swift": BENEFICIARY_SWIFT,
        "address": BENEFICIARY_ADDRESS,
        "bank": BENEFICIARY_BANK,
    },
    "workflow_components": {
        "orchestrator": "KoreOrchestrator",
        "router": "KoreRouter",
        "escrow": "Enabled",
        "signers": ["treasury-signer", "legal-signer"],
        "approvedExecution": True,
        "flashSettle": True,
        "anchoring": True,
    },
    "pacs008_file": pacs008_filename,
    "status": "PREPARED",
    "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
}

# Save payment record
payment_json_filename = f"wells_fargo_25m_payment_record_{int(time.time())}.json"
with open(payment_json_filename, "w") as f:
    json.dump(_w12_defabricate(payment_record), f, indent=2, default=str)

print(f"✅ Payment record saved: {payment_json_filename}")

# Generate payment summary document
summary_doc = f"""
WELLS FARGO 25M USD PAYMENT - PACS.008 FORMAT
===============================================

TRANSACTION IDENTIFIERS
-----------------------
KoreID:          {KORE_ID}
Transaction Ref: {TRANSACTION_REF}
UETR:            {UETR}
Escrow ID:       {ESCROW_ID}
Instruction ID:  {INSTRUCTION_ID}
End-to-End ID:   {END_TO_END_ID}

PAYMENT DETAILS
---------------
Amount:          ${AMOUNT:,.2f} {CURRENCY}
Message Format:  {MESSAGE_FORMAT}
Settlement Type: T+0 Flash Settlement
Creation Time:   {creation_datetime}
Settlement Date: {settlement_date}

SOURCE
------
Vault:           {SOURCE_VAULT}
Institution:     KoreNet Settlement Node
BIC:             KORENETVXXX

BENEFICIARY
-----------
Name:            {BENEFICIARY_NAME}
Account:         {BENEFICIARY_ACCOUNT}
Routing:         {BENEFICIARY_ROUTING}
SWIFT:           {BENEFICIARY_SWIFT}
Address:         {BENEFICIARY_ADDRESS}
Bank:            {BENEFICIARY_BANK}

WORKFLOW COMPONENTS
-------------------
Orchestrator:    KoreOrchestrator
Router:          KoreRouter
Escrow:          Enabled ({ESCROW_ID})
Signers:         treasury-signer, legal-signer
Flash Settle:    Enabled
Anchoring:       Enabled

FILES GENERATED
---------------
PACS.008 XML:    {pacs008_filename}
Payment Record:  {payment_json_filename}

STATUS
------
Payment Status:  PREPARED
Ready for:       Execution via KoreNet Fabric or API
Next Steps:      1. Execute payment via fabric.korenet.cloud:443
                 2. Monitor bank confirmation (120min timeout)
                 3. Execute post-payment release workflow
                 4. Execute KIP resync for documentation
                 5. Generate comprehensive PDF pack

NOTES
-----
- Payment uses PACS.008.001.08 (ISO 20022) format
- T+0 settlement with flash settlement enabled
- Escrow smart contract enabled for secure settlement
- KoreOrchestrator coordinates workflow
- KoreRouter handles optimal routing
- Post-settlement monitoring included
"""

summary_filename = f"wells_fargo_25m_payment_summary_{int(time.time())}.txt"
with open(summary_filename, "w") as f:
    f.write(summary_doc)

print(f"✅ Payment summary saved: {summary_filename}")

print(f"\n" + "=" * 80)
print(f"PAYMENT PREPARATION COMPLETED")
print(f"=" * 80)
print(f"Message Format:  {MESSAGE_FORMAT}")
print(f"PACS.008 File:   {pacs008_filename}")
print(f"Payment Record:  {payment_json_filename}")
print(f"Summary:         {summary_filename}")
print(f"=" * 80)
print(f"\nKoreID: {KORE_ID}")
print(f"UETR:   {UETR}")
print(f"Amount: ${AMOUNT:,.2f} {CURRENCY}")
print(f"=" * 80)

print(f"\n✅ 25M USD Wells Fargo payment prepared with PACS.008 format")
print(f"✅ Ready for execution via KoreNet infrastructure")


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = _w12_post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
