"""Re-issue the ALLOC-033 (National Treasury via SARB) grant letter +
certificate with the EUR amount, under sealed amendment v1.7.

Writes to deliverables/csrb-allocations/2026-09-28-v1.7/ so the issued
v1.4 set stays intact.
"""
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "AFRA_GLOBAL" / "_tooling"))

spec = importlib.util.spec_from_file_location(
    "csrb_letters", REPO / "AFRA_GLOBAL" / "_tooling" / "build_csrb_disbursement_letters.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
mod.brand.register_fonts()

mod.OUT = REPO / "deliverables" / "csrb-allocations" / "2026-09-28-v1.7"
mod.DOC_DATE = "28 SEP 2026"
(mod.OUT / "grant-letters").mkdir(parents=True, exist_ok=True)
(mod.OUT / "certificates").mkdir(parents=True, exist_ok=True)

reg1 = mod.load_register()["register"]
reg11 = mod.load_register_v11()
layers = mod.load_amendment_layers((reg1.get("seal") or {}).get("sha256"))
import re
allocs = mod.effective_allocations(reg1, reg11, layers)
register = dict(reg1)
register["allocations"] = allocs
layer_tags = [
    "v" + ".".join(re.findall(r"\d+", l["_layerName"])[:2]) for l in layers
]
register["amendLayers"] = ["v1.1"] + [t for t in layer_tags if t != "v1.1"]

alloc033 = next(a for a in allocs if a["id"] == "ALLOC-033")
print("effective ALLOC-033:", alloc033["amount"], alloc033["currency"],
      "| amendedBy:", alloc033.get("amendedBy"))
assert alloc033["currency"] == "EUR", "v1.7 amendment not applied"

grant = next(g for g in mod.GRANTS if g.get("alloc_id") == "ALLOC-033")
letter = mod.build_grant_letter(register, grant)
print("letter:", letter)

# Standalone certificate PDF (same cert page, own file)
cert_path = mod.OUT / "certificates" / "CERTIFICATE_OF_GRANT_NATIONAL_TREASURY_SARB.pdf"
doc = mod.LetterBinder(cert_path)
doc.canvas.setTitle("KoreNation | Certificate of Grant CERT-ALLOC-033 | National Treasury via SARB")
mod.certificate_page(doc, [alloc033], "ALLOC-033", register=register)
doc.canvas.save()
print("certificate:", cert_path)
