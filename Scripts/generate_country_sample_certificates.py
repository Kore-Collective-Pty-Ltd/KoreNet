#!/usr/bin/env python3
"""Generate a representative country-sample of integration certificates.

Picks one welcome-pack per country (preferring the human-curated entries over
auto-generated BIC-directory entries when both exist for the same country),
then renders the certificate PDFs into a fresh output directory and zips
them.

This is intended as a chat-deliverable preview of the full 32K+ bank roster
post-#4830; rendering all certificates would produce ~48 GB of output, so we
sample one per country (~230 PDFs / ~350 MB).
"""

from __future__ import annotations

import sys
import time
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

import generate_bank_integration_certificates as gen  # noqa: E402


def main() -> int:
    print("Loading all bank records...")
    t0 = time.time()
    records = gen.load_bank_records()
    print(f"Loaded {len(records)} records in {time.time() - t0:.1f}s")

    curated_slugs: set[str] = set()
    by_country: dict[str, gen.BankRecord] = {}
    for r in records:
        cc = (r.country or "").upper()
        if not cc:
            continue
        is_curated = r.slug != r.swift_code.lower()
        if cc not in by_country:
            by_country[cc] = r
            if is_curated:
                curated_slugs.add(r.slug)
        elif is_curated and by_country[cc].slug == by_country[cc].swift_code.lower():
            by_country[cc] = r
            curated_slugs.add(r.slug)

    sample = sorted(by_country.values(), key=lambda r: r.country)
    print(
        f"Sampling {len(sample)} banks across {len(by_country)} countries "
        f"({len(curated_slugs)} human-curated picks)."
    )

    ts = time.strftime("%Y%m%d_%H%M%S")
    out_dir = REPO_ROOT / f"country_sample_certificates_{ts}"
    out_dir.mkdir(parents=True, exist_ok=True)

    for i, bank in enumerate(sample, 1):
        path = gen.render_certificate(bank, str(out_dir))
        if i % 25 == 0 or i == len(sample):
            print(
                f"  [{i}/{len(sample)}] {bank.country}  {bank.slug}  {bank.swift_code}"
            )

    zip_path = REPO_ROOT / f"country_sample_certificates_{ts}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out_dir.glob("*.pdf")):
            z.write(p, p.name)
    size_mb = zip_path.stat().st_size / (1024 * 1024)
    print(f"\nWrote {zip_path} ({size_mb:.1f} MB, {len(sample)} PDFs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
