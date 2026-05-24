#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Morgan Stanley (MSNYUS33) final instrument pack orchestrator."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
CORRELATION_ID = os.environ.get(
    "CORRELATION_ID", "SOV-MS-FINAL-INSTRUMENTS-20260521"
)
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = REPO_ROOT / f"morgan_stanley_final_instruments_{TIMESTAMP}"


def _run_script(script: Path) -> int:
    cmd = [sys.executable, str(script)]
    print(f"\n>>> {' '.join(cmd)}")
    env = {**os.environ, "CORRELATION_ID": CORRELATION_ID, "NCD_REPO_ROOT": str(REPO_ROOT)}
    return subprocess.call(cmd, cwd=str(REPO_ROOT), env=env)


def _latest_dir(pattern: str) -> Path | None:
    matches = sorted(
        REPO_ROOT.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True
    )
    return matches[0] if matches else None


def _copy_file(
    src: Path,
    dest_name: str,
    instrument: str,
    generator: str,
    manifest: list,
) -> None:
    if not src.is_file():
        return
    target = OUTPUT_DIR / dest_name
    shutil.copy2(src, target)
    manifest.append(
        {
            "instrument": instrument,
            "pdf": str(target.resolve()),
            "source": str(src.resolve()),
            "generator": generator,
        }
    )


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    os.makedirs("C:/data/packs", exist_ok=True)
    manifest: list[dict] = []
    errors: list[str] = []

    steps = [
        (REPO_ROOT / "generate_morgan_stanley_comprehensive_kyc_pack.py", "kyc"),
        (
            REPO_ROOT / "generate_morgan_stanley_account_confirmations_sovereign.py",
            "confirmations",
        ),
        (
            REPO_ROOT / "Scripts" / "generate_morgan_stanley_instruments_dryrun.py",
            "ncd_bond",
        ),
    ]
    if os.environ.get("MS_FINAL_INSTRUMENTS_ONLY", "").strip().lower() in (
        "1",
        "true",
        "yes",
    ):
        steps = [s for s in steps if s[1] == "ncd_bond"]

    for script, label in steps:
        if not script.is_file():
            errors.append(f"Missing generator: {script}")
            continue
        rc = _run_script(script)
        if rc != 0:
            errors.append(f"{label} generator exit {rc}: {script.name}")

    kyc_dir = _latest_dir("morgan_stanley_comprehensive_kyc_*")
    kyc_gen = "python generate_morgan_stanley_comprehensive_kyc_pack.py"
    if kyc_dir:
        for pdf in kyc_dir.glob("*.pdf"):
            _copy_file(
                pdf,
                f"01_KYC_{pdf.name}",
                "Morgan Stanley comprehensive KYC",
                kyc_gen,
                manifest,
            )

    conf_dir = _latest_dir("morgan_stanley_account_confirmations_sovereign_*")
    conf_gen = "python generate_morgan_stanley_account_confirmations_sovereign.py"
    if conf_dir:
        for pdf in sorted(conf_dir.glob("Morgan_Stanley_*_sovereign_confirmation_*.pdf")):
            tag = pdf.stem.replace("Morgan_Stanley_", "").replace(
                "_sovereign_confirmation", ""
            )
            _copy_file(
                pdf,
                f"02_ACCT_{tag}_{pdf.name}",
                f"Account confirmation - {tag}",
                conf_gen,
                manifest,
            )

    ncd_gen = "python Scripts/generate_morgan_stanley_instruments_dryrun.py"
    packs_root = Path("C:/data/packs")
    pack_map = {
        "MSNY-NCD-USD": (
            "NCD",
            "50B NCD (5Y 5% MS NAM)",
        ),
        "MSNY-PROM-USD": (
            "BOND",
            "1B Promissory bond (callable, Lloyds 200% wrap)",
        ),
        "MSNY-TREA-USD": (
            "TBILL",
            "10B Treasury Bill (1Y 4.25% MS NAM)",
        ),
        "MSNY-TBIL-USD": (
            "TBILL",
            "10B Treasury Bill (1Y 4.25% MS NAM)",
        ),
        "MSNY-SOVE-USD": (
            "SURETY",
            "2B Sovereign surety (callable, Lloyds 200% wrap)",
        ),
        "MSNY-SSUR-USD": (
            "SURETY",
            "2B Sovereign surety (callable, Lloyds 200% wrap)",
        ),
    }
    if packs_root.is_dir():
        for pack_dir in packs_root.iterdir():
            if not pack_dir.is_dir() or not pack_dir.name.startswith("ncd_pack_"):
                continue
            full = next(pack_dir.glob("Kore_Nation_Final_NCD_Pack_*_Full_Pack.pdf"), None)
            if not full:
                continue
            tag, label = None, None
            for key, pair in sorted(
                pack_map.items(), key=lambda item: len(item[0]), reverse=True
            ):
                if key in full.name:
                    tag, label = pair
                    break
            if not tag:
                continue
            _copy_file(full, f"03_{tag}_{full.name}", f"{label} - Final Pack", ncd_gen, manifest)
            for reg in (
                "Clearstream",
                "Euroclear",
                "Bloomberg",
                "Binance",
                "OKX",
                "Tokenisation",
            ):
                for pdf in pack_dir.glob(f"*{reg}*.pdf"):
                    _copy_file(
                        pdf,
                        f"03_{tag}_{reg}_{pdf.name}",
                        f"{label} - {reg}",
                        ncd_gen,
                        manifest,
                    )

    summary = {
        "correlationId": CORRELATION_ID,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "output_dir": str(OUTPUT_DIR.resolve()),
        "letterhead": str(
            (
                REPO_ROOT / "templates" / "letterheads" / "morgan_stanley_letterhead.html"
            ).resolve()
        ),
        "instruments": manifest,
        "errors": errors,
        "pdf_count": len(manifest),
    }
    summary_path = OUTPUT_DIR / f"manifest_{TIMESTAMP}.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n" + "=" * 72)
    print(f"Output folder: {OUTPUT_DIR}")
    print(f"PDF count: {len(manifest)}")
    if errors:
        print("Errors:")
        for e in errors:
            print(f"  - {e}")
    print("=" * 72)
    print(f"\nManifest: {summary_path}")
    return 1 if errors and not manifest else (1 if errors else 0)


if __name__ == "__main__":
    raise SystemExit(main())
