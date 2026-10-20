#!/usr/bin/env python3
"""
Shadow-mode preparation for USD 10,000,000.00 -> BHIVARE DIPAK JAYSING at
EFG Bank (Luxembourg) S.A. (RB-EFG-LU-SWIFT-SUBMIT-001).

Owner instruction 2026-10-09: "pay 10m usd to the attached using ledger mesh
sync with !GM and RTN and universal settlement and deploy bank and edge nodes
as needed".

This script PREPARES REVIEWABLE ARTIFACTS ONLY. It:

  - assigns a UETR and Kore ID for the prospective instruction
  - drafts a pacs.008.001.08 and an MT103 text equivalent, both stamped
    SHADOW and both PROVABLY incomplete (required fields missing -> the
    message cannot validate, let alone transmit)
  - computes the instruction fingerprint over the canonical field set
  - drafts the unsigned approval-envelope skeleton a human operator would
    complete and sign out-of-band
  - drafts the vault-reservation proposal (a hold proposal, not a hold)
  - writes a precise missing-inputs report

It makes NO network calls, touches NO Key Vault, signs NOTHING, opens NO
escrow and records NO ledger entry. Any execution claim would be false, so
--execute is refused outright. Live submission is defined by
config/runbooks/RB-EFG-LU-SWIFT-SUBMIT-001.yaml and remains gated behind a
signed approval envelope, the exact confirmation phrase, a passing PNR
preflight and a clear kill-switch.

No stubs. No fallback. Fail-gate enforced.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional

RUNBOOK_ID = "RB-EFG-LU-SWIFT-SUBMIT-001"
BENEFICIARY_CONFIG = (
    "config/accounts/beneficiaries/efg-902441002004-bhivare-dipak-jaysing.yaml"
)

# ---------------------------------------------------------------------------
# Instruction — every fact here comes from the supplied statement image and is
# recorded AS SUPPLIED. None of it is verified. Missing fields stay None and
# drive both the missing-inputs report and the non-submittable markers.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Instruction:
    amount: Decimal = Decimal("10000000.00")
    currency: str = "USD"
    debtor_name: Optional[str] = None          # REQUIRED — owner to specify
    debtor_account: Optional[str] = None       # REQUIRED — owner to specify
    debtor_bic: Optional[str] = None           # REQUIRED — owner to specify
    debtor_vault_id: Optional[str] = None      # REQUIRED — owner to specify
    creditor_name: str = "BHIVARE DIPAK JAYSING"
    creditor_account: str = "902441002004"     # domestic format as supplied
    creditor_iban: Optional[str] = None        # REQUIRED — LU IBAN outstanding
    creditor_bic: str = "EFGBLULL"             # published, unverified
    creditor_bank_name: str = "EFG Bank (Luxembourg) S.A."
    creditor_bank_address: str = "56, Grand-Rue, L-2013 Luxembourg"
    creditor_agent_bic: str = "EFGBLULL"
    remittance_information: Optional[str] = None
    purpose_code: Optional[str] = None
    # The account is EUR-denominated per the document; the instruction is USD.
    fx_handling: Optional[str] = None          # REQUIRED — see runbook


REQUIRED_FIELD_LABELS = {
    "debtor_name": "debtor account holder name (funding side, owner to specify)",
    "debtor_account": "debtor account / nostro number (funding side)",
    "debtor_bic": "debtor bank BIC (funding side)",
    "debtor_vault_id": "KoreNet funding vault ID",
    "creditor_iban": "beneficiary LU IBAN (from bank-issued confirmation)",
    "remittance_information": "remittance reference",
    "fx_handling": "USD->EUR handling (EFG USD account or agreed conversion)",
}


def missing_inputs(ins: Instruction) -> List[str]:
    out = []
    for attr, label in REQUIRED_FIELD_LABELS.items():
        if getattr(ins, attr) is None:
            out.append(f"{attr}: {label}")
    return out


def canonical_instruction_fields(ins: Instruction, uetr: str, kore_id: str) -> Dict:
    """Canonical field set the fingerprint binds. Missing fields serialise as
    null — a fingerprint over an incomplete instruction fingerprints exactly
    that: an incomplete instruction."""
    return {
        "runbookId": RUNBOOK_ID,
        "uetr": uetr,
        "koreId": kore_id,
        "amount": str(ins.amount),
        "currency": ins.currency,
        "debtorName": ins.debtor_name,
        "debtorAccount": ins.debtor_account,
        "debtorBic": ins.debtor_bic,
        "debtorVaultId": ins.debtor_vault_id,
        "creditorName": ins.creditor_name,
        "creditorAccount": ins.creditor_account,
        "creditorIban": ins.creditor_iban,
        "creditorBic": ins.creditor_bic,
        "creditorBankName": ins.creditor_bank_name,
        "remittanceInformation": ins.remittance_information,
        "purposeCode": ins.purpose_code,
        "fxHandling": ins.fx_handling,
    }


def instruction_fingerprint(fields: Dict) -> str:
    body = json.dumps(fields, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return "sha256:" + hashlib.sha256(body).hexdigest()


# ---------------------------------------------------------------------------
# Draft message artifacts — structurally real, deliberately non-submittable:
# missing debtor/creditor identifiers render as <MISSING …/> elements and the
# header carries a SHADOW marker any downstream must refuse.
# ---------------------------------------------------------------------------

MISSING = "MISSING-REQUIRED-FIELD"


def _v(value: Optional[str]) -> str:
    return value if value else MISSING


def draft_pacs008(ins: Instruction, uetr: str, kore_id: str, ts: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- SHADOW DRAFT — NOT SUBMITTABLE.
     Runbook {RUNBOOK_ID} is PENDING_IMPLEMENTATION. Required fields are
     missing and appear as {MISSING} markers; any validator must reject
     this document and any transport must refuse it. correlationId={kore_id} -->
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>SHADOW-{kore_id}</MsgId>
      <CreDtTm>{ts}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>
      <InstgAgt><FinInstnId><BICFI>{_v(ins.debtor_bic)}</BICFI></FinInstnId></InstgAgt>
      <InstdAgt><FinInstnId><BICFI>{ins.creditor_agent_bic}</BICFI></FinInstnId></InstdAgt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>SHADOW-{kore_id}</InstrId>
        <EndToEndId>{kore_id}</EndToEndId>
        <UETR>{uetr}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="{ins.currency}">{ins.amount}</IntrBkSttlmAmt>
      <ChrgBr>DEBT</ChrgBr>
      <Dbtr>
        <Nm>{_v(ins.debtor_name)}</Nm>
      </Dbtr>
      <DbtrAcct><Id><Othr><Id>{_v(ins.debtor_account)}</Id></Othr></Id></DbtrAcct>
      <DbtrAgt><FinInstnId><BICFI>{_v(ins.debtor_bic)}</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{ins.creditor_agent_bic}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr>
        <Nm>{ins.creditor_name}</Nm>
      </Cdtr>
      <CdtrAcct><Id><Othr><Id>{_v(ins.creditor_iban or ins.creditor_account)}</Id></Othr></Id></CdtrAcct>
      <RmtInf><Ustrd>{_v(ins.remittance_information)}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>
"""


def draft_mt103(ins: Instruction, uetr: str, kore_id: str, ts: str) -> str:
    date = ts[2:4] + ts[5:7] + ts[8:10]
    return f"""{{1:F01{_v(ins.debtor_bic)}XXXX0000000000}}
{{2:I103{ins.creditor_agent_bic}XXXXN}}
{{4:
:20:SHADOW-{kore_id[:16].upper()}
:23B:CRED
:32A:{date}{ins.currency}{str(ins.amount).replace('.', ',')}
:50K:{_v(ins.debtor_name)}
/{_v(ins.debtor_account)}
:57A:{ins.creditor_agent_bic}
:59:/{_v(ins.creditor_iban or ins.creditor_account)}
{ins.creditor_name}
:70:{_v(ins.remittance_information)}
:71A:OUR
:121:{uetr}
-}}
*** SHADOW DRAFT — NOT SUBMITTABLE ***
Runbook {RUNBOOK_ID} is PENDING_IMPLEMENTATION; required fields carry
{MISSING} markers. No SWIFT session, transport or intermediary may
accept this message. correlationId={kore_id}
"""


def draft_approval_envelope(ins: Instruction, fields: Dict, fingerprint: str) -> Dict:
    return {
        "envelopeType": "RUNBOOK_APPROVAL_ENVELOPE",
        "status": "DRAFT_UNSIGNED",
        "runbookId": RUNBOOK_ID,
        "instructionFingerprint": fingerprint,
        "instruction": fields,
        "approvals": {
            "maker": {"signer": None, "signedAtUtc": None, "signature": None},
            "checker": {"signer": None, "signedAtUtc": None, "signature": None},
        },
        "pnrPreflight": {"required": True, "result": None},
        "killSwitch": {"mustBeClear": True, "observedState": None},
        "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}",
        "note": (
            "Unsigned by construction. An agent cannot sign this envelope; "
            "it is completed and signed by authorised human operators "
            "out-of-band, then verified by the runbook executor."
        ),
    }


def draft_reservation_proposal(ins: Instruction, kore_id: str, uetr: str) -> Dict:
    return {
        "recordType": "VAULT_RESERVATION_PROPOSAL",
        "status": "PROPOSED_NOT_COMMITTED",
        "koreId": kore_id,
        "uetr": uetr,
        "vaultId": ins.debtor_vault_id or MISSING,
        "amount": str(ins.amount),
        "currency": ins.currency,
        "holds": False,
        "note": (
            "A proposal for review only. No ledger entry was written and no "
            "funds are held. A reservation commits only inside the gated "
            "runbook after PNR preflight."
        ),
    }


def write(out: Path, name: str, content: str) -> Path:
    p = out / name
    p.write_text(content, encoding="utf-8")
    return p


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Shadow-mode prep for RB-EFG-LU-SWIFT-SUBMIT-001 (no dispatch)."
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="artifact directory (default: efg_lu_10m_usd_shadow_<timestamp>)",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="REFUSED. Shadow preparation cannot dispatch a payment.",
    )
    args = parser.parse_args()

    if args.execute:
        print(
            "FAIL-GATE: --execute refused. This script prepares shadow "
            "artifacts only. Execution is defined by "
            f"{RUNBOOK_ID} on the runbook executor behind a signed approval "
            "envelope, the exact confirmation phrase, a passing PNR preflight "
            "and a clear kill-switch.",
            file=sys.stderr,
        )
        return 2

    ts = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    stamp = ts.replace("-", "").replace(":", "")[:15]
    out_dir = Path(args.out_dir or f"efg_lu_10m_usd_shadow_{stamp}")
    out_dir.mkdir(parents=True, exist_ok=True)

    ins = Instruction()
    uetr = str(uuid.uuid4())
    kore_id = f"KID-EFG-LU-{stamp}-SHADOW"

    fields = canonical_instruction_fields(ins, uetr, kore_id)
    fingerprint = instruction_fingerprint(fields)
    missing = missing_inputs(ins)

    artifacts: Dict[str, str] = {}
    artifacts["pacs008"] = str(
        write(out_dir, "pacs008_draft_SHADOW.xml",
              draft_pacs008(ins, uetr, kore_id, ts))
    )
    artifacts["mt103"] = str(
        write(out_dir, "mt103_draft_SHADOW.txt",
              draft_mt103(ins, uetr, kore_id, ts))
    )
    artifacts["approval_envelope"] = str(
        write(out_dir, "approval_envelope_DRAFT_UNSIGNED.json",
              json.dumps(draft_approval_envelope(ins, fields, fingerprint),
                         indent=2))
    )
    artifacts["reservation_proposal"] = str(
        write(out_dir, "vault_reservation_PROPOSAL.json",
              json.dumps(draft_reservation_proposal(ins, kore_id, uetr),
                         indent=2))
    )
    artifacts["missing_inputs"] = str(
        write(out_dir, "missing_inputs_report.json",
              json.dumps({
                  "runbookId": RUNBOOK_ID,
                  "submittable": False,
                  "blockingReasons": [
                      "RUNBOOK_STATUS_PENDING_IMPLEMENTATION",
                      "BENEFICIARY_INDEPENDENTLY_VERIFIED unmet",
                      "SOURCE_DOCUMENT_AUTHENTICITY unmet — supplied "
                      "statement image is internally inconsistent",
                      "DEBTOR_ACCOUNT_DEFINED unmet — no funding account named",
                      *[f"MISSING_INPUT {m}" for m in missing],
                  ],
                  "missingInputs": missing,
              }, indent=2))
    )

    summary = {
        "shadow": True,
        "runbookId": RUNBOOK_ID,
        "correlationId": kore_id,
        "causationId": kore_id,
        "timestampUtc": ts,
        "eventType": "shadow.preparation.completed",
        "uetr": uetr,
        "koreId": kore_id,
        "instructionFingerprint": fingerprint,
        "amount": {"value": str(ins.amount), "currency": ins.currency},
        "beneficiary": {
            "name": ins.creditor_name,
            "account": "***" + ins.creditor_account[-4:],
            "bank": ins.creditor_bank_name,
            "bic": ins.creditor_bic,
            "verified": False,
        },
        "settlementStack": {
            "ledgerSync": {"recordedState": "INSTRUCTION_RECORDED",
                           "syncTargets": ["ULL", "UBL", "CoreLedger",
                                           "KoreLedger", "BeneficiaryLedger",
                                           "ComplianceLedger"]},
            "universalSettlement": {"engine": "USETLE",
                                    "postingOn": "instruction_recorded",
                                    "finalityOn": "credit_evidence"},
            "rtn": {"railTerminationNode": "efg-agent-node",
                    "edgeNode": "edge-efg",
                    "namespace": "bank-efgblull",
                    "currentState": "AWAITING_BANK_ISSUED_CREDENTIALS"},
            "qgmAnchor": {"chain": "KoreChain",
                          "sealOn": "INSTRUCTION_RECORDED",
                          "finaliseOn": "CONFIRMED_BANK_CREDIT"},
        },
        "dispatched": False,
        "ledgerEntriesWritten": 0,
        "signaturesProduced": 0,
        "submittable": False,
        "missingInputs": missing,
        "artifacts": artifacts,
        "beneficiaryConfigRef": BENEFICIARY_CONFIG,
    }
    write(out_dir, "execution_summary_SHADOW.json",
          json.dumps(summary, indent=2))

    print(f"Shadow artifacts written to {out_dir}/")
    print(f"  UETR:                {uetr}")
    print(f"  Kore ID:             {kore_id}")
    print(f"  Fingerprint:         {fingerprint}")
    print(f"  Missing inputs:      {len(missing)}")
    print("  Dispatched:          false (shadow mode)")
    print("  Ledger entries:      0")
    print("No stubs. No fallback. Fail-gate enforced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
