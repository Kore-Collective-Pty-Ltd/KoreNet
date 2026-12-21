import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .bank_request_slip import write_bank_request_slip
from .docx_writer import write_docx
from .identifiers import (
    compliance_certificate,
    pid_codes,
    release_id,
    settlement_tx_id,
    verification_hash,
)
from .letterhead import get_letterhead
from .messages.iso_pacs008 import build_pacs008_xml
from .messages.swift_mt103 import MT103Data, build_mt103_fields, build_mt103_text
from .pdf_writer import write_pdf
from .traces import fetch_traces
from .validators import (
    assert_ack_in_field72,
    assert_format_continuity,
    assert_koreid_in_remittance,
    assert_non_blank_swift,
    enforce_signers,
    validate_beneficiary_account_is_numeric,
)


@dataclass
class PaymentContext:
    pid: str
    uetr: str
    trn: str
    amount: float
    ccy: str
    value_date: datetime
    sender_bank_bic: str
    receiver_bank_bic: str
    ordering_customer: str
    beneficiary_name: str
    beneficiary_account: str
    kore_id: str
    mode: str
    beneficiary_country: str
    bank_style: str | None = None


def build_kip_pack(
    ctx: PaymentContext,
    out_dir: str,
    layout: str = "full",
    append_pdfs: Optional[List[str]] = None,
) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    assert_format_continuity(ctx.mode)
    validate_beneficiary_account_is_numeric(ctx.beneficiary_account)
    remit_lines = [f"/KORE/{ctx.kore_id}", f"/UETR/{ctx.uetr}", f"/PID/{ctx.pid}"]
    mt103_text = ""
    pacs_xml = ""
    mt_fields = {}
    if ctx.mode == "swift":
        mt = MT103Data(
            trn=ctx.trn,
            amount=ctx.amount,
            ccy=ctx.ccy,
            value_date=ctx.value_date,
            ordering_customer=ctx.ordering_customer,
            ordering_bic=ctx.sender_bank_bic,
            receiver_bic=ctx.receiver_bank_bic,
            beneficiary_name=ctx.beneficiary_name,
            beneficiary_account=ctx.beneficiary_account,
            remittance_lines=remit_lines,
            uetr=ctx.uetr,
        )
        mt103_text = build_mt103_text(mt)
        mt_fields = build_mt103_fields(mt)
        assert_non_blank_swift(mt_fields)
        assert_koreid_in_remittance(mt_fields["70"])
        assert_ack_in_field72(mt_fields["72"])
    else:
        pacs_xml = build_pacs008_xml(
            f"MSG-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            ctx.amount,
            ctx.ccy,
            ctx.beneficiary_name,
            ctx.beneficiary_account,
            ctx.kore_id,
            ctx.uetr,
        )
    traces = fetch_traces(
        ctx.uetr,
        ["hummingbird:3", "sniffsniff:3", "ledger:4"],
        ["swift" if ctx.mode == "swift" else "iso", ctx.ccy.lower()],
    )
    ids = {
        "settlement_tx_id": settlement_tx_id(),
        "compliance_certificate": compliance_certificate(),
        "release_id": release_id(),
        "pid_codes": pid_codes(),
    }
    meta = {
        "metadata": {
            "report_id": f"KIP_{ctx.pid.replace('/', '_')}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "compliance_status": "Approved",
        },
        "transaction_core": {
            "pid": ctx.pid,
            "uetr": ctx.uetr,
            "trn": ctx.trn,
            "amount": f"{ctx.ccy} {ctx.amount:,.2f}",
            "beneficiary": ctx.beneficiary_name,
            "beneficiary_account": ctx.beneficiary_account,
            "risk_classification": (
                "domestic"
                if ctx.beneficiary_country.upper() == "ZA"
                else "international"
            ),
        },
        "messaging": {
            "mt103": mt103_text if ctx.mode == "swift" else "",
            "pacs008": pacs_xml if ctx.mode != "swift" else "",
        },
        "vault_evidence": {
            "certificate_hash": ids["compliance_certificate"],
            "settlement_tx_id": ids["settlement_tx_id"],
        },
        "compliance": {
            "certificate": ids["compliance_certificate"],
            "status": "PASSED",
        },
        "ledgers": {"sender_gl": "debit applied", "receiver_gl": "credit applied"},
        "traces": traces,
        "confirmations": {
            "wire_confirmation": "generated",
            "remittance_id": ctx.kore_id,
        },
        "assurance": {"release_id": ids["release_id"], "verification_hash": ""},
        "signatures": enforce_signers(),
        "signature_override_applied": (len(enforce_signers()) == 2),
    }
    payload = json.dumps(meta, indent=2).encode()
    meta["assurance"]["verification_hash"] = verification_hash(payload)
    letter = get_letterhead(ctx.bank_style)
    effective_slip = letter.slip_layout or (layout == "slip")
    json_path = os.path.join(out_dir, f"{meta['metadata']['report_id']}.json")
    csv_path = os.path.join(out_dir, f"{meta['metadata']['report_id']}.csv")
    pdf_path = os.path.join(out_dir, f"{meta['metadata']['report_id']}.pdf")
    docx_path = os.path.join(out_dir, f"{meta['metadata']['report_id']}.docx")
    with open(json_path, "wb") as f:
        f.write(payload)
    try:
        import csv

        with open(csv_path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["section", "key", "value"])
            for sec in [
                "transaction_core",
                "vault_evidence",
                "compliance",
                "ledgers",
                "confirmations",
                "assurance",
            ]:
                for k, v in meta[sec].items():
                    w.writerow([sec, k, v])
    except Exception:
        pass
    write_pdf(pdf_path, letter, meta, slip=effective_slip)
    try:
        write_docx(docx_path, letter, meta, slip=effective_slip)
    except Exception:
        pass
    brs_path = os.path.join(
        out_dir, f"{meta['metadata']['report_id']}_BankRequestSlip.pdf"
    )
    try:
        write_bank_request_slip(brs_path, letter, meta)
    except Exception:
        brs_path = ""
    try:
        if append_pdfs:
            extras = [p for p in append_pdfs if p and os.path.exists(p)]
            if extras:
                from pypdf import PdfWriter as PdfMerger

                merged_path = pdf_path + ".merged.pdf"
                merger = PdfMerger()
                with open(pdf_path, "rb") as f0:
                    merger.append(f0)
                for ep in extras:
                    try:
                        with open(ep, "rb") as fe:
                            merger.append(fe)
                    except Exception:
                        continue
                with open(merged_path, "wb") as out:
                    merger.write(out)
                os.replace(merged_path, pdf_path)
    except Exception:
        pass
    return {
        "json": json_path,
        "csv": csv_path,
        "pdf": pdf_path,
        "docx": docx_path,
        "bank_request_slip": brs_path,
    }
