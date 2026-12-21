#!/usr/bin/env python3
"""Generate DRAFT bank-instruction messages for the ZAR 7,777,777.77 batch.

These are operator-placement drafts ONLY. They are not transmitted, carry no
bank signature, and are not proof of payment. The authorised human places the
instruction at Investec; the bank's own systems produce the real pacs.008 /
MT103. ZA domestic accounts are emitted as <Othr><Id> (South Africa does not
use IBAN).
"""

raise RuntimeError(
    "RETIRED: debtor treasury account removed; draft instructions cannot be regenerated until a replacement account is re-onboarded and a new reviewed binding is approved."
)

import json
from datetime import datetime, timezone
from pathlib import Path

PACK_DIR = Path(__file__).resolve().parents[1] / "deployments" / "sovereign_evidence" / "paypacks" / "ZAR-7777777-77-BATCH-20261006"
OUT = PACK_DIR / "instruction_drafts"
NOW = datetime.now(timezone.utc).isoformat(timespec="seconds")
TODAY = datetime.now(timezone.utc).date().isoformat()

DEBTOR_NAME = "STANDARD BANK OF SOUTH AFRICA LIMITED"
DEBTOR_BICFI = "SBZAZAJJ"
DEBTOR_ACCT = "REMOVED_SOURCE_ACCOUNT"
DEBTOR_BIC = "SBZAZAJJ"  # nostro held at Standard Bank (SOV-SBZAZAJJ-NOSTRO-ZAR)
AMOUNT = "7777777.77"

ZA_LEGS = [
    ("BW_MAIDEN", "a18be9e7-8d07-4fc3-8776-0b4b6d6c6542", "6f382472-a59b-4f0a-8f7d-7a51fced4620",
     "BRYAN WAYNE MAIDEN", "63143136273", "FIRNZAJJ"),
    ("KORE_CHAIN", "0bd6dc27-03b4-45f0-8236-e55757a8a5f8", "b2c4d6e8-1a3b-4c5d-9e7f-0a1b2c3d4e5f",
     "KORE CHAIN (PTY) LTD", "63193784006", "FIRNZAJJ"),
    ("BHAVIR_RANA", "204a1716-673e-4c64-aaa8-41053560e4f8", "c5d7e9f1-2a4b-4c6d-8e0f-1b2c3d4e5f6a",
     "BHAVIR RANA", "62517810546", "FIRNZAJJ"),
]


def pacs008_draft(msg_id: str, uetr: str, creditor_name: str, creditor_acct: str, creditor_bic: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- DRAFT FOR OPERATOR PLACEMENT - NOT TRANSMITTED - NOT A BANK MESSAGE
     Generated {NOW} for runbook batch ZAR-7777777-77-BATCH-20261006.
     Settlement per owner directive 2026-10-07: SAMOS credit to FNB
     settlement account at SARB (SARBZAJP) for further credit to the
     creditor account below. -->
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{msg_id}</MsgId>
      <CreDtTm>{NOW}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
        <SttlmAcct><Id><Othr><Id>OMEGA777-NOSTRO-SARBZAJP-ZAR</Id><Issr>SARBZAJP</Issr></Othr></Id></SttlmAcct>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{msg_id}</InstrId>
        <EndToEndId>{msg_id}</EndToEndId>
        <UETR>{uetr}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="ZAR">{AMOUNT}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{TODAY}</IntrBkSttlmDt>
      <Dbtr><Nm>{DEBTOR_NAME}</Nm><Id><OrgId><AnyBIC>{DEBTOR_BICFI}</AnyBIC></OrgId></Id></Dbtr>
      <DbtrAcct><Id><Othr><Id>{DEBTOR_ACCT}</Id></Othr></Id></DbtrAcct>
      <DbtrAgt><FinInstnId><BICFI>{DEBTOR_BIC}</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{creditor_bic}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr><Nm>{creditor_name}</Nm></Cdtr>
      <CdtrAcct><Id><Othr><Id>{creditor_acct}</Id></Othr></Id></CdtrAcct>
      <RmtInf><Ustrd>FFC {creditor_acct} VIA FNB SETTLEMENT ACCT AT SARB</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>
"""


MT103_DELTA = f"""{{1:F21{DEBTOR_BIC}XXXX0000000000}}{{4:{{177:{datetime.now(timezone.utc).strftime('%y%m%d%H%M')}}}{{451:0}}}}
-- DRAFT FOR OPERATOR PLACEMENT - NOT TRANSMITTED - NOT A SWIFT MESSAGE --
-- Generated {NOW} for batch ZAR-7777777-77-BATCH-20261006 --
:20:DRAFT-DELTA-9F1E7C3A
:23B:CRED
:32A:{datetime.now(timezone.utc).strftime('%y%m%d')}ZAR7777777,77
:33B:ZAR7777777,77
:50K:/{DEBTOR_ACCT}
{DEBTOR_NAME} - NOSTRO
:52A:{DEBTOR_BICFI}
:57A:BCEYMVMV
:59:/6320339633
DELTA RESORTS (PVT) LTD
MALE, MALDIVES
:70:FFC 6320339633 - USD ACCOUNT - BANK-SIDE ZAR/USD CONVERSION
:71A:SHA
:72:/ACC/COVER VIA MT202COV BKTRUS33 HANYUS33
/INS/SBZAZAJJ
"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    written = []
    for name, canonical, uetr, creditor, acct, bic in ZA_LEGS:
        msg_id = f"DRAFT-{name}-{uetr[:8].upper()}"
        p = OUT / f"DRAFT_pacs008_{name}_ZAR7777777_{uetr[:8]}.xml"
        p.write_text(pacs008_draft(msg_id, uetr, creditor, acct, bic))
        written.append(p.name)
    p = OUT / "DRAFT_MT103_DELTA_RESORTS_ZAR7777777_9f1e7c3a.fin.txt"
    p.write_text(MT103_DELTA)
    written.append(p.name)

    manifest = json.loads((PACK_DIR / "manifest.json").read_text())
    manifest["instructionDrafts"] = {
        "type": "DRAFT_OPERATOR_PLACEMENT",
        "note": "Draft messages for human placement at Investec. NOT transmitted; the bank's own systems produce the real pacs.008/MT103. ZA accounts use Othr/Id (no IBAN in ZA).",
        "files": written,
    }
    (PACK_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2))
    for f in written:
        print("wrote", f)


if __name__ == "__main__":
    main()
