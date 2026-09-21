#!/usr/bin/env python3
"""Render the KoreNation investor plan and deck to branded PDFs."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import generate_uganda_grant_docs_korenation_branding as branding
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
PACK_DIR = REPO_ROOT / "deliverables" / "investor" / "2026-09-03"
CREST_PATH = REPO_ROOT / ".artifacts" / "afra-site" / "wwwroot" / "images" / "korenation-crest.png"

DOCUMENTS = [
    (
        "KORENATION_INVESTOR_BUSINESS_PLAN_20260903.md",
        "Investor Business Plan",
        "INVESTOR BUSINESS PLAN \u2014 CONFIDENTIAL DRAFT",
    ),
    (
        "KORENATION_INVESTOR_DECK_20260903.md",
        "Investor Deck",
        "INVESTOR DECK \u2014 CONFIDENTIAL DRAFT",
    ),
]


def _prepare_crest(temp_dir: str) -> Path:
    prepared = Path(temp_dir) / "korenation-crest-square.png"
    with Image.open(CREST_PATH).convert("RGBA") as crest:
        crest = crest.crop((20, 145, 490, 715))
        crest.putdata(
            [
                (r, g, b, 0) if r > 248 and g > 248 and b > 248 else (r, g, b, a)
                for r, g, b, a in crest.get_flattened_data()
            ]
        )
        square = Image.new("RGBA", (640, 640), (0, 0, 0, 0))
        crest.thumbnail((580, 580), Image.Resampling.LANCZOS)
        square.alpha_composite(crest, ((640 - crest.width) // 2, (640 - crest.height) // 2))
        square.save(prepared)
    return prepared


def render(pack_dir: Path) -> list[Path]:
    branding.CONFIDENTIAL_NOTE = (
        "CONFIDENTIAL \u2014 Illustrative draft. Not an offer of securities."
    )
    written: list[Path] = []
    with tempfile.TemporaryDirectory(prefix="korenation-crest-") as temp_dir:
        branding.CREST_PATH = _prepare_crest(temp_dir)
        branding.CREST_SIZE_MM = 48
        for filename, header, cover_kind in DOCUMENTS:
            source = pack_dir / filename
            blocks = branding.parse_markdown(source)
            if not blocks or blocks[0].kind != "h" or blocks[0].level != 1:
                raise ValueError(f"{source.name} must begin with one level-one title")
            output = source.with_suffix(".pdf")
            branding.render_pdf(blocks[1:], output, blocks[0].text, header, cover_kind=cover_kind)
            written.append(output)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack-dir", type=Path, default=PACK_DIR)
    args = parser.parse_args()
    for path in render(args.pack_dir):
        print(f"{path}  ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
