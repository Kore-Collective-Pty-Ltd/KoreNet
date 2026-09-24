#!/usr/bin/env python3
"""Generate a local payment instruction (JSON + simple ISO20022 pain.001 XML) for review.

This tool validates basic IBAN and BIC formats and writes files to disk.
"""
import argparse
import json
import os
import re
from datetime import datetime, timezone


def validate_iban(iban: str) -> bool:
    if not isinstance(iban, str):
        return False
    iban = iban.replace(" ", "")
    return bool(re.match(r"^[A-Z]{2}[0-9A-Z]{13,32}$", iban))


def validate_bic(bic: str) -> bool:
    if not isinstance(bic, str):
        return False
    bic = bic.strip()
    return bool(re.match(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$", bic))


def build_pain001(payment: dict) -> str:
    now = datetime.now(timezone.utc).isoformat()
    xml = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03">',
        "  <CstmrCdtTrfInitn>",
        "    <GrpHdr>",
        f'      <MsgId>{payment["id"]}</MsgId>',
        f"      <CreDtTm>{now}</CreDtTm>",
        "      <NbOfTxs>1</NbOfTxs>",
        f'      <CtrlSum>{payment["amount"]:.2f}</CtrlSum>',
        "    </GrpHdr>",
        "    <PmtInf>",
        f'      <PmtInfId>{payment["id"]}-1</PmtInfId>',
        "      <PmtMtd>TRF</PmtMtd>",
        "      <BtchBookg>false</BtchBookg>",
        "      <NbOfTxs>1</NbOfTxs>",
        f'      <CtrlSum>{payment["amount"]:.2f}</CtrlSum>',
        "      <PmtTpInf>",
        "        <SvcLvl><Cd>SEPA</Cd></SvcLvl>",
        "      </PmtTpInf>",
        "      <ReqdExctnDt>" + datetime.now(timezone.utc).date().isoformat() + "</ReqdExctnDt>",
        "      <Dbtr>",
        f'        <Nm>{payment["debtor_name"]}</Nm>',
        "      </Dbtr>",
        "      <DbtrAcct>",
        f'        <Id><IBAN>{payment["debtor_iban"]}</IBAN></Id>',
        "      </DbtrAcct>",
        "      <DrctDbtTxInf/>",
        "      <CdtTrfTxInf>",
        "        <PmtId>",
        f'          <EndToEndId>{payment["reference"]}</EndToEndId>',
        "        </PmtId>",
        "        <Amt>",
        f'          <InstdAmt Ccy="{payment["currency"]}">{payment["amount"]:.2f}</InstdAmt>',
        "        </Amt>",
        "        <CdtrAgt>",
        f'          <FinInstnId><BIC>{payment["bic"]}</BIC></FinInstnId>',
        "        </CdtrAgt>",
        "        <Cdtr>",
        f'          <Nm>{payment["beneficiary_name"]}</Nm>',
        "        </Cdtr>",
        "        <CdtrAcct>",
        f'          <Id><IBAN>{payment["beneficiary_iban"]}</IBAN></Id>',
        "        </CdtrAcct>",
        "        <RmtInf>",
        f'          <Ustrd>{payment["reference"]}</Ustrd>',
        "        </RmtInf>",
        "      </CdtTrfTxInf>",
        "    </PmtInf>",
        "  </CstmrCdtTrfInitn>",
        "</Document>",
    ]
    return "\n".join(xml)


def generate_instruction(output_dir: str, payment: dict) -> dict:
    os.makedirs(output_dir, exist_ok=True)
    instruction = {
        "id": payment["id"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "debtor_name": payment["debtor_name"],
        "debtor_iban": payment["debtor_iban"],
        "beneficiary_name": payment["beneficiary_name"],
        "beneficiary_iban": payment["beneficiary_iban"],
        "bic": payment["bic"],
        "beneficiary_address": payment.get("beneficiary_address", ""),
        "reference": payment.get("reference", ""),
        "notes": payment.get("notes", ""),
    }

    json_path = os.path.join(output_dir, f'{instruction["id"]}.json')
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(instruction, f, indent=2)

    xml = build_pain001(payment=instruction)
    xml_path = os.path.join(output_dir, f'{instruction["id"]}.pain001.xml')
    with open(xml_path, "w", encoding="utf-8") as f:
        f.write(xml)

    return {"json": json_path, "xml": xml_path}


def parse_args():
    p = argparse.ArgumentParser(
        description="Generate a local payment instruction (JSON + simple pain.001)"
    )
    p.add_argument("--amount", type=float, required=True)
    p.add_argument("--currency", type=str, required=True)
    p.add_argument("--iban", type=str, required=True, help="Beneficiary IBAN")
    p.add_argument("--account-name", type=str, required=True)
    p.add_argument("--bic", type=str, required=True)
    p.add_argument("--beneficiary-address", type=str, default="")
    p.add_argument("--reference", type=str, default="")
    p.add_argument("--outdir", type=str, default="out")
    p.add_argument("--debtor-name", type=str, default="PAYER NAME")
    p.add_argument("--debtor-iban", type=str, default="")
    return p.parse_args()


def main():
    args = parse_args()
    bic_ok = validate_bic(args.bic)
    iban_ok = validate_iban(args.iban)
    if not bic_ok:
        raise SystemExit("BIC appears invalid")
    if not iban_ok:
        raise SystemExit("IBAN appears invalid")

    instr = {
        "id": f"PI-{int(datetime.now(timezone.utc).timestamp())}",
        "amount": args.amount,
        "currency": args.currency,
        "debtor_name": args.debtor_name,
        "debtor_iban": args.debtor_iban,
        "beneficiary_name": args.account_name,
        "beneficiary_iban": args.iban,
        "bic": args.bic,
        "beneficiary_address": args.beneficiary_address,
        "reference": args.reference,
    }

    out = generate_instruction(args.outdir, instr)
    print("Generated files:")
    print("  ", out["json"])
    print("  ", out["xml"])


if __name__ == "__main__":
    main()
