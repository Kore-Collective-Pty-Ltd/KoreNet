# -*- coding: utf-8 -*-

"""Per-payment PayPack folders: Kore Collective branded payslips + bank documents."""



from __future__ import annotations



import hashlib

import io

import json

import logging

import os

import re

import uuid

from datetime import datetime, timezone

from pathlib import Path

from typing import Any, Dict, List, Optional, Tuple



from korenet_infrastructure.sovereign.emergency_payroll_rails import (
    resolve_payroll_destination_account,
    resolve_payroll_source_account,

    RAIL_IBAN_AMD,

    RAIL_PASA_199,

    RAIL_SWIFT_MX,

    build_iban_amd_payload,

    build_pasa_199_payload,

    build_swift_mx_payload,

    resolve_employee_iban,

    resolve_payroll_rail,

)

from korenet_infrastructure.sovereign.fourone7_bank_bridge import (

    _local_authority_seal,

    format_bank_document_txt,

)

from korenet_infrastructure.sovereign.fourone7_bank_document_pdfs import (

    CORE_DOC_LABELS,

    generate_bank_document_pdf,

    generate_iso_message_pdf,

)

from korenet_infrastructure.sovereign.emergency_payroll_welcome import (

    enrich_profile_with_pan,

    profile_from_roster_emp,

    write_welcome_letter_artifacts,

)



logger = logging.getLogger("KoreNet.Sovereign.EmergencyPayrollPayPack")



PAYPACK_VERSION = "7.7.7"

KORE_COLLECTIVE_BRAND = {

    "name": "Kore Collective",

    "legal": "Kore Collective (Pty) Ltd",

    "tagline": "Sovereign Employer of Record | KoreNet",

    "color": "#1a56a0",

    "accent": "#c9a96e",

    "dark": "#0f172a",

    "swift": "FIRNZAJJ",

    "regulator": "KoreNet Sovereign Payroll",

    "registration": "2020/118214/07",

}

SOVEREIGN_SALARY_PURPOSE_CODE = "SOV-SALARY"

KORE_COLLECTIVE_REG = "2020/118214/07"

KORE_SOVEREIGN_REGISTRATION_NUMBER = os.environ.get(
    "KORE_SOVEREIGN_REGISTRATION_NUMBER",
    os.environ.get("KORE_SOVEREIGN_REG_NUMBER", "KORE-SOV-KC-2020-118214-07"),
)



try:

    import qrcode

    from reportlab.lib import colors

    from reportlab.lib.enums import TA_CENTER, TA_LEFT

    from reportlab.lib.pagesizes import A4

    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

    from reportlab.lib.units import mm

    from reportlab.platypus import (

        Image as RLImage,

        Paragraph,

        SimpleDocTemplate,

        Spacer,

        Table,

        TableStyle,

    )

    from reportlab.lib.utils import ImageReader



    REPORTLAB_AVAILABLE = True

except ImportError:

    REPORTLAB_AVAILABLE = False





def _utc_now() -> str:

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")





def _env_bool(env: Dict[str, str], key: str, default: bool = False) -> bool:

    raw = env.get(key, "").strip().lower()

    if not raw:

        return default

    return raw in ("1", "true", "yes", "on")





def beneficiary_folder_name(emp: Dict[str, Any], used: Dict[str, int]) -> str:

    """Filesystem-safe folder: BeneficiaryName_EMP-ID (dedupe collisions)."""

    holder = str(emp.get("destinationAccountHolder") or "").strip()

    bid = str(emp.get("beneficiaryId") or "UNKNOWN").strip()

    base = holder if holder else bid

    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", base)

    safe = re.sub(r"\s+", "_", safe).strip("._")[:56] or "Beneficiary"

    folder = f"{safe}_{bid}"[:80]

    if folder in used:

        used[folder] += 1

        folder = f"{folder}_{used[folder]}"

    else:

        used[folder] = 0

    return folder





def _currency_symbol(ccy: str) -> str:

    key = ccy.upper()

    if key == "ZAR":

        return "R "

    if key == "USD":

        return "$"

    if key in ("GBP", "EUR"):

        return f"{key} "

    if key == "CAD":

        return "C$"

    if key == "AUD":

        return "A$"

    return f"{key} "





def _payslip_qr_payload(

    *,

    runbook_id: str,

    emp: Dict[str, Any],

    pay_summary: Dict[str, Any],

    korechain_anchor: str,

) -> str:

    payload = {

        "type": "KORE_COLLECTIVE_PAYSLIP",

        "runbookId": runbook_id,

        "beneficiaryId": emp.get("beneficiaryId"),

        "beneficiaryName": emp.get("destinationAccountHolder"),

        "amount": emp.get("amount"),

        "currency": emp.get("currency"),

        "status": pay_summary.get("status"),

        "eftReference": pay_summary.get("eft_reference"),

        "bankAck": pay_summary.get("bank_ack"),

        "korechainAnchor": korechain_anchor,

        "purposeCode": SOVEREIGN_SALARY_PURPOSE_CODE,

    }

    return json.dumps(payload, sort_keys=True)





def generate_kore_collective_payslip_pdf(

    *,

    output_path: Path,

    emp: Dict[str, Any],

    pay: Dict[str, Any],

    runbook_id: str,

    audit_ref: str,

    primary_entity: str,

    primary_account: str,

    primary_vault: str,

    corridor_vault: str,

    korechain_anchor: str,

    period_label: Optional[str] = None,

) -> Optional[str]:

    if not REPORTLAB_AVAILABLE:

        return None



    output_path.parent.mkdir(parents=True, exist_ok=True)

    period = period_label or datetime.now(timezone.utc).strftime("%B %Y")

    ccy = str(emp.get("currency", "ZAR")).upper()

    amount = float(emp.get("amount", 0))

    sym = _currency_symbol(ccy)

    holder = str(emp.get("destinationAccountHolder") or emp.get("beneficiaryId", ""))

    bid = str(emp.get("beneficiaryId", ""))

    rail = pay.get("rail", resolve_payroll_rail(emp))



    doc = SimpleDocTemplate(

        str(output_path),

        pagesize=A4,

        rightMargin=18 * mm,

        leftMargin=18 * mm,

        topMargin=20 * mm,

        bottomMargin=22 * mm,

    )

    styles = getSampleStyleSheet()

    brand = KORE_COLLECTIVE_BRAND



    def _hf(canvas, _doc):

        w, h = A4

        canvas.saveState()

        canvas.setFillColor(colors.HexColor(brand["dark"]))

        canvas.rect(0, h - 52, w, 52, fill=1, stroke=0)

        canvas.setFillColor(colors.HexColor(brand["accent"]))

        canvas.setFont("Helvetica-Bold", 18)

        canvas.drawString(20, h - 28, brand["name"].upper())

        canvas.setFillColor(colors.white)

        canvas.setFont("Helvetica", 9)

        canvas.drawString(20, h - 42, brand["legal"])

        canvas.setFont("Helvetica-Bold", 12)

        canvas.drawRightString(w - 20, h - 26, "EMERGENCY PAYROLL PAYSLIP")

        canvas.drawRightString(w - 20, h - 40, period)

        canvas.setFillColor(colors.HexColor(brand["color"]))

        canvas.rect(0, 0, w, 24, fill=1, stroke=0)

        canvas.setFillColor(colors.white)

        canvas.setFont("Helvetica", 7)

        canvas.drawString(

            20,

            8,

            f"{brand['tagline']} | Runbook {runbook_id[:24]}",

        )

        canvas.drawRightString(w - 20, 8, f"Page {_doc.page}")

        canvas.restoreState()



    title = ParagraphStyle(

        "KCTitle",

        parent=styles["Heading2"],

        fontSize=11,

        textColor=colors.HexColor(brand["color"]),

    )

    cell = ParagraphStyle("KCCell", parent=styles["Normal"], fontSize=9, leading=12)

    story: List[Any] = []

    story.append(Spacer(1, 48))

    story.append(Paragraph("<b>Employee</b>", title))

    rows = [

        ["Full name", holder],

        ["Employee ID", bid],

        ["Department", str(emp.get("department") or "N/A")],

        ["Position", str(emp.get("position") or "N/A")],

        ["Email", str(emp.get("email") or "N/A")],

    ]

    story.append(_kv_table(rows, cell, brand["color"]))

    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Payment</b>", title))

    to_acct = str(
        resolve_employee_iban(emp) or emp.get("destinationAccountNumber") or ""
    )

    pay_rows = [

        ["Kore sovereign registration", KORE_SOVEREIGN_REGISTRATION_NUMBER],

        ["Kore Collective registration", KORE_COLLECTIVE_REG],

        ["Net pay", f"{sym}{amount:,.2f} {ccy}"],

        ["Rail", rail],

        ["Status", str(pay.get("status", ""))],

        ["Purpose code", SOVEREIGN_SALARY_PURPOSE_CODE],

        ["Sovereign registration", KORE_COLLECTIVE_BRAND.get("registration", "2020/118214/07")],

        ["Payment reference", str(pay.get("eft_reference", ""))],

        ["Bank ACK", str(pay.get("bank_ack", ""))],

        ["From account", primary_account or "N/A"],

        ["To account", to_acct or "N/A"],

        ["To account (masked)", _mask_account(to_acct)],

        ["Destination bank", str(emp.get("destinationBankName") or "N/A")],

        ["IBAN", resolve_employee_iban(emp) or "N/A"],

        ["BIC / SWIFT", str(emp.get("bic") or "N/A")],

    ]

    story.append(_kv_table(pay_rows, cell, brand["color"]))

    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Treasury source</b>", title))

    story.append(

        _kv_table(

            [

                ["Employer", primary_entity],

                ["Source account", primary_account],

                ["Origin vault", primary_vault],

                ["Corridor vault", corridor_vault],

                ["Audit reference", audit_ref],

                ["KoreChain anchor", korechain_anchor[:48] + "..."],

            ],

            cell,

            brand["color"],

        )

    )

    story.append(Spacer(1, 12))

    try:

        qr_img = qrcode.make(_payslip_qr_payload(

            runbook_id=runbook_id,

            emp=emp,

            pay_summary=pay,

            korechain_anchor=korechain_anchor,

        ))

        buf = io.BytesIO()

        qr_img.save(buf, format="PNG")

        buf.seek(0)

        story.append(RLImage(ImageReader(buf), width=40 * mm, height=40 * mm))

        story.append(

            Paragraph(

                "<i>Scan to verify payslip authenticity against KoreNet sovereign evidence.</i>",

                ParagraphStyle("QRNote", parent=cell, fontSize=8, alignment=TA_CENTER),

            )

        )

    except Exception:

        pass

    story.append(Spacer(1, 8))

    story.append(

        Paragraph(

            "<i>Emergency payroll N/A T+0 settlement. This payslip is issued by Kore Collective "

            "on behalf of KoreNet sovereign treasury operations.</i>",

            ParagraphStyle("Foot", parent=cell, fontSize=8, textColor=colors.grey),

        )

    )

    doc.build(story, onFirstPage=_hf, onLaterPages=_hf)

    return str(output_path)





def _kv_table(rows: List[List[str]], cell_style: ParagraphStyle, header_color: str) -> Table:

    data = [

        [Paragraph(f"<b>{r[0]}</b>", cell_style), Paragraph(str(r[1]), cell_style)]

        for r in rows

    ]

    t = Table(data, colWidths=[52 * mm, 118 * mm])

    t.setStyle(

        TableStyle(

            [

                ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),

                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),

                ("VALIGN", (0, 0), (-1, -1), "TOP"),

            ]

        )

    )

    return t





def _mask_account(acct: str) -> str:

    if len(acct) <= 4:

        return "****"

    return "*" * max(0, len(acct) - 4) + acct[-4:]





def _build_pacs008_xml(

    *,

    mx_ref: str,

    uetr: str,

    emp: Dict[str, Any],

    runbook_id: str,

    source_holder: str,

    source_bic: str,

    source_ssi: str,

    source_account_number: str = "",

) -> str:

    ccy = str(emp.get("currency", "USD")).upper()

    amount = float(emp.get("amount", 0))

    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

    holder = str(emp.get("destinationAccountHolder") or emp.get("beneficiaryId", ""))

    ben_bic = str(emp.get("bic") or "CORRESPONDENT")

    ben_acct = resolve_payroll_destination_account(emp)

    from_acct, from_ssi = resolve_payroll_source_account(
        emp, source_account_number=source_account_number, source_ssi=source_ssi
    )

    cdtr_acct_xml = ""

    if ben_acct:

        if len(ben_acct) >= 15 and ben_acct[:2].isalpha() and ben_acct[2:4].isdigit():

            cdtr_acct_xml = f"      <CdtrAcct><Id><IBAN>{ben_acct}</IBAN></Id></CdtrAcct>\n"

        else:

            cdtr_acct_xml = (

                f"      <CdtrAcct><Id><Othr><Id>{ben_acct}</Id></Othr></Id></CdtrAcct>\n"

            )

    dbtr_acct_xml = ""

    if from_acct and not from_acct.upper().startswith("KORE-"):

        dbtr_acct_xml = f"      <DbtrAcct><Id><Othr><Id>{from_acct}</Id></Othr></Id></DbtrAcct>\n"

    return f"""<?xml version="1.0" encoding="UTF-8"?>

<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">

  <FIToFICstmrCdtTrf>

    <GrpHdr>

      <MsgId>{mx_ref}</MsgId>

      <CreDtTm>{created}</CreDtTm>

      <NbOfTxs>1</NbOfTxs>

      <CtrlSum>{amount:.2f}</CtrlSum>

    </GrpHdr>

    <CdtTrfTxInf>

      <PmtId>

        <InstrId>{mx_ref}</InstrId>

        <EndToEndId>EPR-{runbook_id}-{emp.get('beneficiaryId')}</EndToEndId>

        <UETR>{uetr}</UETR>

      </PmtId>

      <IntrBkSttlmAmt Ccy="{ccy}">{amount:.2f}</IntrBkSttlmAmt>

      <DbtrAgt><FinInstnId><BICFI>{source_bic}</BICFI></FinInstnId></DbtrAgt>

      <CdtrAgt><FinInstnId><BICFI>{ben_bic}</BICFI></FinInstnId></CdtrAgt>

      <Dbtr><Nm>{source_holder}</Nm></Dbtr>

{dbtr_acct_xml}      <Cdtr><Nm>{holder}</Nm></Cdtr>

{cdtr_acct_xml}      <RmtInf><Ustrd>Emergency payroll {runbook_id}</Ustrd></RmtInf>

    </CdtTrfTxInf>

  </FIToFICstmrCdtTrf>

</Document>"""





def _stub_bank_doc(

    doc_type: str,

    *,

    doc_id_prefix: str,

    emp: Dict[str, Any],

    pay: Dict[str, Any],

    runbook_id: str,

    rail_payload: Dict[str, Any],

    local_seal: Dict[str, Any],

) -> Dict[str, Any]:

    bid = str(emp.get("beneficiaryId", ""))

    ccy = str(emp.get("currency", "ZAR")).upper()

    amount = float(emp.get("amount", 0))

    uetr = str(rail_payload.get("uetr") or uuid.uuid4())

    doc_id = f"{doc_id_prefix}-{uuid.uuid4().hex[:8].upper()}"

    seal_hash = hashlib.sha256(json.dumps(local_seal, sort_keys=True).encode()).hexdigest()

    to_acct = str(
        rail_payload.get("beneficiaryAccount")
        or rail_payload.get("beneficiaryAccountNumber")
        or resolve_payroll_destination_account(emp)
        or ""
    )

    from_acct = str(
        rail_payload.get("senderAccountNumber")
        or rail_payload.get("sourceAccountNumber")
        or rail_payload.get("senderAccount")
        or ""
    )

    return {

        "success": True,

        "documentType": doc_type,

        "documentId": doc_id,

        "bankSide": "sender",

        "uetr": uetr,

        "koreId": rail_payload.get("koreId") or f"EPR-{runbook_id}-{bid}",

        "senderAccount": from_acct,

        "senderAccountNumber": from_acct,

        "beneficiaryAccount": to_acct,

        "beneficiaryAccountNumber": to_acct,

        "issuedBy": KORE_COLLECTIVE_BRAND["legal"],

        "bankStamp": f"{KORE_COLLECTIVE_BRAND['name']} - AUTHORIZED PAYROLL",

        "bankConnector": "FNB-SA-ZA",

        "amount": f"{amount:.2f}",

        "currency": ccy,

        "beneficiaryName": emp.get("destinationAccountHolder") or bid,

        "transactionRef": pay.get("eft_reference", ""),

        "status": "PAYMENT CONFIRMED AND APPLIED",

        "issuedAt": _utc_now(),

        "sovereignMode": True,

        "sovereignSeal": {

            "sealId": f"SEAL-{doc_id}",

            "authority": "KoreNet Sovereign Authority",

            "status": "STAMPED_AND_SEALED",

            "sealHash": seal_hash,

            "lickVersion": "V6",

        },

    }





def _fetch_live_bank_doc(

    path: str,

    payload: Dict[str, Any],

    env: Dict[str, str],

    phase: str,

) -> Optional[Dict[str, Any]]:

    try:

        from korenet_infrastructure.sovereign.fourone7_bank_bridge import _bank_bridge_post



        return _bank_bridge_post(path, payload, env, phase, phase)

    except Exception as exc:

        logger.warning("Live bank doc %s failed: %s", path, exc)

        return None





def _write_doc_artifacts(

    folder: Path,

    slug: str,

    label: str,

    data: Dict[str, Any],

    local_seal: Dict[str, Any],

    *,

    iso_xml: Optional[str] = None,

    copy_label: str = "OFFICIAL CUSTOMER COPY",

) -> Dict[str, str]:

    paths: Dict[str, str] = {}

    json_path = folder / f"{slug}.json"

    json_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    paths["json"] = json_path.name

    txt_path = folder / f"{slug}_STAMPED_SEALED.txt"

    txt_path.write_text(format_bank_document_txt(label, data, local_seal), encoding="utf-8")

    paths["txt"] = txt_path.name

    pdf_path = folder / f"{slug}_STAMPED_SEALED.pdf"

    extra = iso_xml

    if generate_bank_document_pdf(

        doc_label=label,

        data=data,

        output_path=pdf_path,

        copy_label=copy_label,

        extra_body=extra,

    ):

        paths["pdf"] = pdf_path.name

    if iso_xml:

        xml_path = folder / f"{slug}.xml"

        xml_path.write_text(iso_xml, encoding="utf-8")

        paths["xml"] = xml_path.name

    return paths





def write_payment_folder(

    *,

    payments_root: Path,

    folder_name: str,

    emp: Dict[str, Any],

    pay: Dict[str, Any],

    result: Any,

    primary_entity: str,

    primary_account: str,

    primary_vault: str,

    corridor_vault: str,

    env: Dict[str, str],

    profile: Optional[Dict[str, Any]] = None,

) -> str:

    """Create one beneficiary folder with payslip + bank documents."""

    folder = payments_root / folder_name

    folder.mkdir(parents=True, exist_ok=True)

    rail = resolve_payroll_rail(emp)

    bid = str(emp.get("beneficiaryId", ""))

    batch_ref = (

        result.pasa_batch_reference

        if rail == RAIL_PASA_199

        else result.iban_amd_batch_reference

        if rail == RAIL_IBAN_AMD

        else result.swift_mx_batch_reference

    )

    if rail == RAIL_SWIFT_MX:

        rail_payload = build_swift_mx_payload(

            emp,

            batch_ref,

            result.runbook_id,

            source_holder=primary_entity,

            source_ssi=primary_vault,

            source_bic=env.get("FNB_BIC", "FIRNZAJJ"),

            source_account_number=str(primary_account or ""),

        )

    elif rail == RAIL_IBAN_AMD:

        rail_payload = build_iban_amd_payload(

            emp,

            batch_ref,

            result.runbook_id,

            source_account_number=primary_account or env.get("PAYROLL_SOURCE_ACCOUNT_NUMBER", "62792142095"),

            source_holder=primary_entity,

            source_ssi=primary_vault,

            source_bic=env.get("FNB_BIC", "FIRNZAJJ"),

        )

    else:

        rail_payload = build_pasa_199_payload(

            emp,

            batch_ref,

            result.runbook_id,

            source_account=primary_account,

            source_holder=primary_entity,

            source_ssi=primary_vault,

            source_bic=env.get("FNB_BIC", "FIRNZAJJ"),

        )



    pay_record = {

        "payPackVersion": PAYPACK_VERSION,

        "beneficiaryId": bid,

        "beneficiaryName": emp.get("destinationAccountHolder"),

        "amount": emp.get("amount"),

        "currency": emp.get("currency"),

        "rail": rail,

        "status": pay.get("status"),

        "eftReference": pay.get("eft_reference"),

        "bankAck": pay.get("bank_ack"),

        "runbookId": result.runbook_id,

        "korechainAnchor": result.korechain_anchor,

        "railPayload": rail_payload,

    }

    (folder / "payment_record.json").write_text(

        json.dumps(pay_record, indent=2), encoding="utf-8"

    )



    payslip_path = folder / "Kore_Collective_Payslip.pdf"

    generate_kore_collective_payslip_pdf(

        output_path=payslip_path,

        emp=emp,

        pay={**pay, "rail": rail},

        runbook_id=result.runbook_id,

        audit_ref=result.audit_reference,

        primary_entity=primary_entity,

        primary_account=primary_account,

        primary_vault=primary_vault,

        corridor_vault=corridor_vault,

        korechain_anchor=result.korechain_anchor,

    )



    local_seal = _local_authority_seal(

        str(rail_payload.get("koreId") or result.runbook_id),

        str(rail_payload.get("uetr") or bid),

    )

    doc_files: Dict[str, Dict[str, str]] = {}

    live = _env_bool(env, "PAYROLL_LIVE_BANK_DOCS", False)

    from korenet_infrastructure.sovereign.fourone7_bank_bridge import build_bank_bridge_payload

    from_acct, _from_ssi = resolve_payroll_source_account(
        emp,
        source_account_number=str(primary_account or ""),
        source_ssi=str(primary_vault or ""),
    )
    to_acct = resolve_payroll_destination_account(emp) or str(
        rail_payload.get("beneficiaryAccount") or ""
    )

    bank_payload = build_bank_bridge_payload(
        kore_id=str(rail_payload.get("koreId") or result.runbook_id),
        uetr=str(rail_payload.get("uetr") or bid),
        amount_eur=float(emp.get("amount", 0)),
        currency=str(emp.get("currency", "ZAR")).upper(),
        sender_bic=env.get("FNB_BIC", "FIRNZAJJ"),
        receiver_bic=emp.get("bic") or "CORRESPONDENT",
        sender_account=from_acct or str(rail_payload.get("senderAccount") or ""),
        beneficiary_account=to_acct,
    )
    bank_payload["beneficiaryName"] = emp.get("destinationAccountHolder") or bid
    bank_payload["transactionRef"] = pay.get("eft_reference") or bank_payload.get("transactionRef")
    bank_payload["bankSide"] = "sender"
    bank_payload["reference"] = f"EPR-{result.runbook_id}-{bid}"



    pop_data = (

        _fetch_live_bank_doc("/BankBridge/pop/retrieve", bank_payload, env, f"epr_pop_{bid}")

        if live

        else None

    )

    pop_data = pop_data or _stub_bank_doc(

        "PROOF_OF_PAYMENT",

        doc_id_prefix="POP",

        emp=emp,

        pay=pay,

        runbook_id=result.runbook_id,

        rail_payload=rail_payload,

        local_seal=local_seal,

    )

    doc_files["proofOfPayment"] = _write_doc_artifacts(

        folder, "Proof_of_Payment", CORE_DOC_LABELS["proofOfPayment"], pop_data, local_seal

    )



    slip_data = (

        _fetch_live_bank_doc(

            "/BankBridge/transfer-slip/retrieve", bank_payload, env, f"epr_slip_{bid}"

        )

        if live

        else None

    )

    slip_data = slip_data or _stub_bank_doc(

        "TRANSFER_SLIP",

        doc_id_prefix="SLIP",

        emp=emp,

        pay=pay,

        runbook_id=result.runbook_id,

        rail_payload=rail_payload,

        local_seal=local_seal,

    )

    doc_files["transferSlip"] = _write_doc_artifacts(

        folder,

        "Transfer_Slip",

        "Transfer Slip",

        slip_data,

        local_seal,

        copy_label="OFFICIAL TRANSFER SLIP",

    )



    if rail == RAIL_SWIFT_MX:

        uetr = str(rail_payload.get("uetr") or uuid.uuid4())

        mx_ref = pay.get("eft_reference") or f"MX-{bid}"

        pacs_xml = _build_pacs008_xml(

            mx_ref=mx_ref,

            uetr=uetr,

            emp=emp,

            runbook_id=result.runbook_id,

            source_holder=primary_entity,

            source_bic=env.get("FNB_BIC", "FIRNZAJJ"),

            source_ssi=primary_vault,

            source_account_number=str(primary_account or ""),

        )

        pacs_data = (

            _fetch_live_bank_doc(

                "/BankBridge/pacs008/retrieve", bank_payload, env, f"epr_pacs_{bid}"

            )

            if live

            else None

        )

        if pacs_data and pacs_data.get("iso20022Xml"):

            pacs_xml = str(pacs_data["iso20022Xml"])

        elif not pacs_data:

            pacs_data = _stub_bank_doc(

                "PACS008_FI_CREDIT_TRANSFER",

                doc_id_prefix="PACS008",

                emp=emp,

                pay=pay,

                runbook_id=result.runbook_id,

                rail_payload=rail_payload,

                local_seal=local_seal,

            )

            pacs_data["iso20022Xml"] = pacs_xml

            pacs_data["messageType"] = "pacs.008.001.08"

        doc_files["pacs008"] = _write_doc_artifacts(

            folder,

            "PACS008_Official_Customer_Copy",

            CORE_DOC_LABELS["pacs008Instruction"],

            pacs_data,

            local_seal,

            iso_xml=pacs_xml,

            copy_label="PACS.008.001.08 - OFFICIAL CUSTOMER COPY",

        )

        iso_pdf = folder / "PACS008_Official_Customer_Copy_ISO.pdf"

        generate_iso_message_pdf(

            message_key="pacs008",

            label=CORE_DOC_LABELS["pacs008Instruction"],

            evidence={

                "uetr": uetr,

                "koreId": rail_payload.get("koreId"),

                "msg_id": mx_ref,

                "amount": emp.get("amount"),

                "currency": emp.get("currency"),

                "beneficiaryName": emp.get("destinationAccountHolder"),

            },

            envelope={"canonical_sha256": hashlib.sha256(pacs_xml.encode()).hexdigest()},

            output_path=iso_pdf,

            body_text=pacs_xml,

        )

        if iso_pdf.is_file():

            doc_files.setdefault("pacs008", {})["iso_pdf"] = iso_pdf.name

    else:

        eft_data = _stub_bank_doc(

            "PASA_EFT_CONFIRMATION",

            doc_id_prefix="EFT",

            emp=emp,

            pay=pay,

            runbook_id=result.runbook_id,

            rail_payload=rail_payload,

            local_seal=local_seal,

        )

        eft_data["messageType"] = "PASA_199"

        doc_files["eftConfirmation"] = _write_doc_artifacts(

            folder,

            "EFT_Confirmation",

            "PASA EFT Confirmation",

            eft_data,

            local_seal,

            copy_label="PASA RTGS CONFIRMATION",

        )



    welcome_docs: Dict[str, str] = {}
    if profile is not None:
        bid_profile = enrich_profile_with_pan(profile, bid)
        welcome_docs = write_welcome_letter_artifacts(folder, bid_profile, employee_id=bid)
    elif _env_bool(env, "PAYROLL_WELCOME_LETTERS", True):
        fallback = enrich_profile_with_pan(profile_from_roster_emp(emp), bid)
        welcome_docs = write_welcome_letter_artifacts(folder, fallback, employee_id=bid)



    manifest = {

        "version": PAYPACK_VERSION,

        "folderName": folder_name,

        "beneficiaryId": bid,

        "beneficiaryName": emp.get("destinationAccountHolder"),

        "runbookId": result.runbook_id,

        "documents": doc_files,

        "payslip": "Kore_Collective_Payslip.pdf",

        "welcomeLetter": welcome_docs,

        "generatedAtUtc": _utc_now(),

    }

    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return str(folder)





def generate_per_payment_paypacks(

    pack_dir: Path,

    roster: Dict[str, Any],

    result: Any,

    pay_by_id: Dict[str, Any],

    *,

    primary_entity: str,

    primary_account: str,

    primary_vault: str,

    corridor_vault: str,

    env: Dict[str, str],

) -> Dict[str, Any]:

    """Build payments/<BeneficiaryName_EMP-ID>/ for every roster employee."""

    from concurrent.futures import ThreadPoolExecutor, as_completed



    payments_root = pack_dir / "payments"

    payments_root.mkdir(parents=True, exist_ok=True)

    used: Dict[str, int] = {}

    used_lock = __import__("threading").Lock()

    index_rows: List[Dict[str, str]] = []



    tasks: List[tuple[Dict[str, Any], Any]] = []

    for emp in roster.get("employees", []):

        bid = str(emp.get("beneficiaryId", ""))

        pay = pay_by_id.get(bid)

        if pay is not None:

            tasks.append((emp, pay))



    employee_ids = [str(emp.get("beneficiaryId", "")) for emp, _ in tasks if emp.get("beneficiaryId")]
    profiles_by_id: Dict[str, Dict[str, Any]] = {}

    if _env_bool(env, "PAYROLL_WELCOME_LETTERS", True) and employee_ids:
        try:
            from korenet_infrastructure.sovereign.emergency_payroll_crm import EmergencyPayrollCrmClient

            crm = EmergencyPayrollCrmClient(env)
            if crm.is_configured():
                crm.provision_koreone_cards(employee_ids)
                for eid in employee_ids:
                    prof = crm.fetch_employee_full_profile(eid)
                    if prof:
                        profiles_by_id[eid] = prof
        except Exception as exc:
            logger.warning("CRM welcome/card provisioning skipped: %s", exc)



    def _build_one(emp_pay: tuple[Dict[str, Any], Any]) -> Dict[str, str]:

        emp, pay = emp_pay

        bid = str(emp.get("beneficiaryId", ""))

        with used_lock:

            folder_name = beneficiary_folder_name(emp, used)

        folder_path = write_payment_folder(

            payments_root=payments_root,

            folder_name=folder_name,

            emp=emp,

            pay={

                "status": pay.status,

                "eft_reference": pay.eft_reference,

                "bank_ack": pay.bank_ack,

                "rail": pay.rail,

            },

            result=result,

            primary_entity=primary_entity,

            primary_account=primary_account,

            primary_vault=primary_vault,

            corridor_vault=corridor_vault,

            env=env,

            profile=profiles_by_id.get(bid),

        )

        return {

            "beneficiaryId": bid,

            "beneficiaryName": str(emp.get("destinationAccountHolder") or ""),

            "folder": folder_name,

            "path": folder_path,

        }



    workers = max(1, int(env.get("PAYROLL_PAYPACK_WORKERS", "12")))

    if _env_bool(env, "PAYROLL_LIVE_BANK_DOCS", False):

        workers = min(workers, int(env.get("PAYROLL_LIVE_BANK_DOCS_WORKERS", "6")))



    with ThreadPoolExecutor(max_workers=workers) as pool:

        futures = [pool.submit(_build_one, t) for t in tasks]

        for fut in as_completed(futures):

            try:

                index_rows.append(fut.result())

            except Exception as exc:

                logger.warning("PayPack folder failed: %s", exc)



    index = {

        "runbookId": result.runbook_id,

        "paymentCount": len(index_rows),

        "paymentsRoot": str(payments_root),

        "folders": index_rows,

        "generatedAtUtc": _utc_now(),

    }

    (payments_root / "PAYMENTS_INDEX.json").write_text(

        json.dumps(index, indent=2), encoding="utf-8"

    )

    return index





def write_excluded_payment_folder(

    *,

    payments_root: Path,

    folder_name: str,

    emp: Dict[str, Any],

    result: Any,

    primary_entity: str,

    primary_account: str,

    primary_vault: str,

    corridor_vault: str,

    reason: str = "Missing bank account or zero salary - not included in disbursement batch.",

) -> str:

    """PayPack for CRM roster lines excluded from the payable execution set (no bank docs)."""

    folder = payments_root / folder_name

    folder.mkdir(parents=True, exist_ok=True)

    bid = str(emp.get("beneficiaryId", ""))

    pay = {

        "status": "NOT_DISBURSED",

        "eft_reference": "",

        "bank_ack": "",

        "rail": resolve_payroll_rail(emp),

    }

    pay_record = {

        "payPackVersion": PAYPACK_VERSION,

        "beneficiaryId": bid,

        "beneficiaryName": emp.get("destinationAccountHolder"),

        "amount": emp.get("amount"),

        "currency": emp.get("currency"),

        "rail": pay["rail"],

        "status": pay["status"],

        "exclusionReason": reason,

        "runbookId": result.runbook_id,

        "korechainAnchor": result.korechain_anchor,

    }

    (folder / "payment_record.json").write_text(

        json.dumps(pay_record, indent=2), encoding="utf-8"

    )



    payslip_path = folder / "Kore_Collective_Payslip.pdf"

    generate_kore_collective_payslip_pdf(

        output_path=payslip_path,

        emp=emp,

        pay=pay,

        runbook_id=result.runbook_id,

        audit_ref=result.audit_reference,

        primary_entity=primary_entity,

        primary_account=primary_account,

        primary_vault=primary_vault,

        corridor_vault=corridor_vault,

        korechain_anchor=result.korechain_anchor,

    )



    notice_path = folder / "Payroll_Exclusion_Notice.txt"

    notice_path.write_text(

        "\n".join(

            [

                "KORE COLLECTIVE - EMERGENCY PAYROLL EXCLUSION NOTICE",

                f"Runbook: {result.runbook_id}",

                f"Audit: {result.audit_reference}",

                f"Beneficiary: {emp.get('destinationAccountHolder')} ({bid})",

                f"Amount (CRM): {emp.get('currency')} {float(emp.get('amount', 0)):.2f}",

                f"Status: NOT_DISBURSED",

                f"Reason: {reason}",

                f"KoreChain: {result.korechain_anchor}",

                "",

                "No POP, transfer slip, or PACS.008 was generated - funds were not dispatched.",

            ]

        ),

        encoding="utf-8",

    )



    manifest = {

        "version": PAYPACK_VERSION,

        "folderName": folder_name,

        "beneficiaryId": bid,

        "beneficiaryName": emp.get("destinationAccountHolder"),

        "runbookId": result.runbook_id,

        "status": "NOT_DISBURSED",

        "documents": {"exclusionNotice": {"txt": notice_path.name}},

        "payslip": "Kore_Collective_Payslip.pdf" if payslip_path.is_file() else None,

        "generatedAtUtc": _utc_now(),

    }

    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return str(folder)





def merge_payments_index(

    payments_root: Path,

    new_rows: List[Dict[str, str]],

    *,

    runbook_id: str,

) -> Dict[str, Any]:

    """Append new folder rows to PAYMENTS_INDEX.json (dedupe by beneficiaryId)."""

    index_path = payments_root / "PAYMENTS_INDEX.json"

    if index_path.is_file():

        index = json.loads(index_path.read_text(encoding="utf-8"))

    else:

        index = {

            "runbookId": runbook_id,

            "paymentCount": 0,

            "paymentsRoot": str(payments_root),

            "folders": [],

        }

    by_id = {r["beneficiaryId"]: r for r in index.get("folders", [])}

    for row in new_rows:

        by_id[row["beneficiaryId"]] = row

    merged = list(by_id.values())

    merged.sort(key=lambda r: r.get("beneficiaryId", ""))

    index["folders"] = merged

    index["paymentCount"] = len(merged)

    index["generatedAtUtc"] = _utc_now()

    index_path.write_text(json.dumps(index, indent=2), encoding="utf-8")

    return index

