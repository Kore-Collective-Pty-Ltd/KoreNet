"""Grant award letters + certificates for the v1.10 register additions.

ALLOC-198  Quyen Huynh    USD 500,000,000
ALLOC-199  VX Financial   USD 20,000,000,000

Reuses the seal-verified register loader, letterhead binder and certificate
page from build_csrb_disbursement_letters.py — every layer must verify
against the base register seal or nothing renders.

Outputs to deliverables/csrb-allocations/2026-09-30-v1.10/:
  grant-letters/GRANT_AWARD_LETTER_<ID>_<NAME>.pdf   (letter + certificate page)
  certificates/CERTIFICATE_OF_GRANT_<ID>_<NAME>.pdf  (standalone certificate)

Award notifications only — they declare the provisioned award; no payment
is made or represented.
"""

from pathlib import Path

import brand
import build_csrb_disbursement_letters as b

OUT = b.REPO / "deliverables/csrb-allocations/2026-09-30-v1.10"
b.OUT = OUT
b.DOC_DATE = "30 SEP 2026"

GRANTS = [
    {
        "alloc_id": "ALLOC-198",
        "file": "grant-letters/GRANT_AWARD_LETTER_ALLOC-198_QUYEN_HUYNH.pdf",
        "title": "Grant award notification -\nQuyen Huynh",
        "recipient": "Quyen Huynh, beneficiary of record",
        "subject": "sovereign allocation per owner directive",
        "conditions": [
            "Recorded under sealed amendment v1.10 (owner directive 2026-09-29). EMP-311256 on the "
            "payroll roster is a separate salary record and is unaffected by this allocation.",
        ],
    },
    {
        "alloc_id": "ALLOC-199",
        "file": "grant-letters/GRANT_AWARD_LETTER_ALLOC-199_VX_FINANCIAL.pdf",
        "title": "Grant award notification -\nVX Financial",
        "recipient": "VX Financial LLC, institutional counterparty of record",
        "subject": "institutional counterparty allocation",
        "conditions": [
            "Recorded under sealed amendment v1.10 (owner directive 2026-09-29) as an institutional "
            "counterparty allocation to VX Financial LLC.",
        ],
    },
]


def standalone_certificate(register: dict, alloc: dict, path: Path) -> Path:
    doc = b.LetterBinder(path)
    doc.canvas.setTitle(
        f"KoreNation | Certificate of Grant {alloc['id']} | {alloc['beneficiary']}"
    )
    doc.canvas.setAuthor(
        "KoreNation / Commonwealth Sovereign Reserve Bank - certificate of grant"
    )
    doc.certificate_page = b.certificate_page  # bound fn
    b.certificate_page(doc, [alloc], alloc["id"], str(alloc["beneficiary"]), register)
    doc.canvas.save()
    return path


def build() -> None:
    brand.register_fonts()
    (OUT / "grant-letters").mkdir(parents=True, exist_ok=True)
    (OUT / "certificates").mkdir(parents=True, exist_ok=True)

    loaded = b.load_register()
    reg_v11 = b.load_register_v11()
    reg_v1 = loaded["register"]
    amend_layers = b.load_amendment_layers(reg_v1["seal"]["sha256"])
    eff = b.effective_allocations(reg_v1, reg_v11, amend_layers)

    register = dict(reg_v1)
    register["allocations"] = eff
    register["unresolved"] = reg_v1.get("unresolved", []) + reg_v11.get(
        "unresolved", []
    )
    register["amendLayers"] = [
        l.get("amendmentVersion", l["_layerName"]) for l in amend_layers
    ]
    register["seal"] = {
        "sha256": f"v1.0 {reg_v1['seal']['sha256'][:16]}… + "
        f"{len(amend_layers)} amendment layers",
        "status": "SEALED chain verified",
    }

    by_id = {a["id"]: a for a in eff}
    for grant in GRANTS:
        alloc = by_id[grant["alloc_id"]]
        grant["conditions"] += b.auto_conditions(alloc, register["unresolved"])
        letter = b.build_grant_letter(register, grant)
        cert = standalone_certificate(
            register,
            alloc,
            OUT
            / "certificates"
            / f"CERTIFICATE_OF_GRANT_{alloc['id']}_{b._slug(alloc['beneficiary'])}.pdf",
        )
        print(f"letter:      {letter}")
        print(f"certificate: {cert}")

    print("register seal verified:", loaded["seal_ok"])


if __name__ == "__main__":
    build()
