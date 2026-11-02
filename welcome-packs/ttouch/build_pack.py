"""Build the T Touch Telecoms welcome pack PDFs and ZIP.

Usage: python welcome-packs/ttouch/build_pack.py
Requires: markdown (pip) and google-chrome on PATH.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACK_MD = ROOT / "docs/partners/t-touch-telecoms/ONBOARDING_PACK_T_TOUCH_TELECOMS.md"
OUT = ROOT / "deliverables/ttouch"
ZIP_NAME = "T_Touch_Telecoms_KoreNet_Welcome_Pack.zip"

CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: Helvetica, Arial, sans-serif; font-size: 10.5pt; color: #1a1a1a; line-height: 1.45; }
h1 { color: #003366; font-size: 20pt; border-bottom: 3px solid #00876B; padding-bottom: 4px; }
h2 { color: #003366; font-size: 14pt; margin-top: 18px; page-break-after: avoid; }
h3 { color: #00876B; font-size: 11.5pt; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9.5pt; page-break-inside: avoid; }
th, td { border: 1px solid #c8d0d8; padding: 4px 6px; text-align: left; vertical-align: top; }
th { background: #eef3f7; }
code { font-family: Menlo, Consolas, monospace; font-size: 9pt; background: #f3f5f7; padding: 0 2px; }
pre { background: #f3f5f7; border: 1px solid #dde3e8; padding: 8px; font-size: 8.5pt; white-space: pre-wrap; page-break-inside: avoid; }
blockquote { border-left: 4px solid #B58C23; background: #fbf6ea; margin: 8px 0; padding: 6px 10px; }
.footer { margin-top: 24px; font-size: 8pt; color: #666; border-top: 1px solid #ccc; padding-top: 4px; }
"""


def payment_guide() -> str:
    text = PACK_MD.read_text(encoding="utf-8")
    part = text[text.index("## Part 10") :]
    body = part.split("\n", 1)[1]
    return "# Payment API Guide — T Touch Telecoms\n" + body


def render(md_text: str, pdf_path: Path, title: str) -> None:
    html = markdown.markdown(md_text, extensions=["tables", "fenced_code"])
    doc = (
        f"<!doctype html><html><head><meta charset='utf-8'><title>{title}</title>"
        f"<style>{CSS}</style></head><body>{html}"
        "<div class='footer'>Kore Collective Pty Ltd / KoreNet — tenant TENANT-TTOUCH. "
        "Contains no secrets, payment instructions or proof of funds.</div></body></html>"
    )
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "doc.html"
        src.write_text(doc, encoding="utf-8")
        subprocess.run(
            [
                "google-chrome",
                "--headless=new",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_path}",
                src.as_uri(),
            ],
            check=True,
            capture_output=True,
        )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    letter = (HERE / "WELCOME_LETTER.md").read_text(encoding="utf-8")
    creds = (HERE / "CREDENTIALS.md").read_text(encoding="utf-8")
    pdfs = {
        "01_Welcome_Letter_and_Payment_API_Guide.pdf": (
            letter
            + "\n\n<div style='page-break-before: always'></div>\n\n"
            + payment_guide(),
            "Welcome Letter and Payment API Guide",
        ),
        "02_Credentials_Sheet.pdf": (creds, "Credentials Sheet"),
        "03_Onboarding_Pack.pdf": (
            PACK_MD.read_text(encoding="utf-8"),
            "Onboarding Pack",
        ),
    }
    for name, (md_text, title) in pdfs.items():
        render(md_text, OUT / name, title)
    shutil.copyfile(OUT / "03_Onboarding_Pack.pdf", PACK_MD.with_suffix(".pdf"))

    extras = {
        "config/client_config.yaml": HERE / "client_config.yaml",
        "config/CREDENTIALS.template.txt": HERE / "CREDENTIALS.template.txt",
        "README.md": HERE / "README.md",
    }
    with zipfile.ZipFile(OUT / ZIP_NAME, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in pdfs:
            zf.write(OUT / name, name)
        for arc, src in extras.items():
            zf.write(src, arc)
    print(OUT / ZIP_NAME)


if __name__ == "__main__":
    main()
