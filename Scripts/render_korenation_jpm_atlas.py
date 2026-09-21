#!/usr/bin/env python3
"""Render the evidence-qualified JPM account and integration atlas."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import generate_uganda_grant_docs_korenation_branding as branding
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = (
    REPO_ROOT
    / "deliverables"
    / "jpmorgan"
    / "2026-08-26"
    / "KORENATION_JPMORGAN_ACCOUNT_INTEGRATION_TOPOLOGY_ATLAS_20260826.md"
)
DEFAULT_OUTPUT = DEFAULT_SOURCE.with_suffix(".pdf")
CREST_PATH = REPO_ROOT / ".artifacts" / "afra-site" / "wwwroot" / "images" / "korenation-crest.png"


def _prepared_crest(destination: Path) -> None:
    with Image.open(CREST_PATH).convert("RGBA") as crest:
        crest = crest.crop((20, 145, 490, 715))
        pixels = [
            (red, green, blue, 0)
            if red > 248 and green > 248 and blue > 248
            else (red, green, blue, alpha)
            for red, green, blue, alpha in crest.get_flattened_data()
        ]
        crest.putdata(pixels)
        square = Image.new("RGBA", (640, 640), (0, 0, 0, 0))
        crest.thumbnail((580, 580), Image.Resampling.LANCZOS)
        square.alpha_composite(
            crest,
            ((640 - crest.width) // 2, (640 - crest.height) // 2),
        )
        square.save(destination)


def render(source: Path, output: Path) -> None:
    blocks = branding.parse_markdown(source)
    if not blocks or blocks[0].kind != "h" or blocks[0].level != 1:
        raise ValueError("Source must begin with one level-one title")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="korenation-jpm-crest-") as temp_dir:
        crest = Path(temp_dir) / "crest.png"
        _prepared_crest(crest)
        branding.CREST_PATH = crest
        branding.CREST_SIZE_MM = 46
        branding.CONFIDENTIAL_NOTE = (
            "CONFIDENTIAL — Internal evidence atlas — Not issued or verified by JPMorgan."
        )
        branding.render_pdf(
            blocks[1:],
            output,
            blocks[0].text,
            "JPMorgan Evidence Atlas",
            cover_kind="ACCOUNTS • INTEGRATION • TOPOLOGY • CERTIFICATE",
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    render(args.source, args.output)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())