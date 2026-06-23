#!/usr/bin/env python3
"""Assemble a consolidated ``Delivery_Pack`` folder for each country and key
institution under the global sovereign binder output tree.

For every entity it produces, under that entity's folder, a ``Delivery_Pack/``
containing the four deliverables requested by the desk:

  - ``<entity>_Welcome_Pack.zip``        the bank zip (welcome / institutional pack)
  - ``00_Grant_Cover_Letter.pdf``        grant pack — cover letter
  - ``01_Sovereign_Binder.pdf``          grant pack — main binder
  - ``credentials.json``                 credentials extracted from the welcome pack
  - ``bank_manuals/<Bank>_..._Manual.pdf`` bank manual(s) for banks in that country

Sources
-------
  - Grant / welcome packs : ``GlobalSovereignBinderGenerator`` (197 countries +
                            25 key institutions)
  - Bank manuals          : ``docs/standard_bank/bank_manuals/*.pdf``
  - Bank -> country map    : ``config/banks/*.yaml`` (``jurisdiction.country`` ISO2)

Usage
-----
  python assemble_delivery_packs.py --only "Netherlands,South Africa"
  python assemble_delivery_packs.py --scope manual-countries
  python assemble_delivery_packs.py --scope institutions
  python assemble_delivery_packs.py --scope countries
  python assemble_delivery_packs.py --scope all

By default an entity whose ``Delivery_Pack`` already exists is skipped; pass
``--regenerate`` to rebuild it.
"""

from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import os
import re
import shutil
import zipfile

try:
    import yaml
except ImportError:  # pragma: no cover - yaml is a hard dependency here
    yaml = None

ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(ROOT, "global_sovereign_binder_output")
BANK_MANUALS_DIR = os.path.join(ROOT, "docs", "standard_bank", "bank_manuals")
BANK_CONFIG_DIR = os.path.join(ROOT, "config", "banks")

# Generic tokens stripped before fuzzy-matching a manual filename to a bank
# profile so that words like "bank" do not create spurious matches.
_GENERIC_TOKENS = {
    "bank", "of", "the", "and", "group", "limited", "ltd", "plc", "inc",
    "nv", "n", "v", "sa", "ag", "co", "corporation", "corp", "company",
    "holdings", "international", "integration", "ops", "technicians", "manual",
}


def _load_binder():
    spec = importlib.util.spec_from_file_location(
        "global_sovereign_binder",
        os.path.join(
            ROOT, "korenet_infrastructure", "sovereign", "global_sovereign_binder.py"
        ),
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _norm_tokens(s: str) -> set:
    toks = re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).split()
    return {t for t in toks if t not in _GENERIC_TOKENS}


def _load_bank_configs() -> list:
    """Return [{name, country, slug}] for every committed bank profile."""
    banks = []
    if yaml is None or not os.path.isdir(BANK_CONFIG_DIR):
        return banks
    for fp in sorted(glob.glob(os.path.join(BANK_CONFIG_DIR, "*.yaml"))):
        if os.path.basename(fp).startswith("_"):
            continue
        try:
            with open(fp, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
        except Exception:
            continue
        name = cfg.get("bankName") or cfg.get("name")
        juris = cfg.get("jurisdiction") or {}
        country = (juris.get("country") or cfg.get("country") or "").upper()
        if name and country:
            banks.append(
                {"name": name, "country": country,
                 "slug": os.path.splitext(os.path.basename(fp))[0]}
            )
    return banks


def _manuals_by_country(banks: list) -> tuple:
    """Map ISO2 -> [manual paths]. Returns (mapping, unmatched_paths)."""
    mapping: dict = {}
    unmatched: list = []
    if not os.path.isdir(BANK_MANUALS_DIR):
        return mapping, unmatched
    # Lightweight ISO2 hint from country words that appear in a manual name
    # (covers provisioning-template manuals with no committed bank profile).
    name_hint = {"uganda": "UG", "kenya": "KE", "tanzania": "TZ",
                 "nigeria": "NG", "ghana": "GH"}
    # Explicit overrides for provisioning-template banks that have no
    # config/banks profile (matched by a substring in the manual filename).
    filename_overrides = {
        "nederlandsche": "NL",      # De Nederlandsche Bank (Dutch central bank)
        "rand_merchant": "ZA", "rmb": "ZA",  # Rand Merchant Bank
        "bidvest": "ZA",            # Bidvest Bank
        "access_bank_sa": "ZA",     # Access Bank SA
    }
    for mp in sorted(glob.glob(os.path.join(BANK_MANUALS_DIR, "*.pdf"))):
        fname = os.path.basename(mp)
        mtoks = _norm_tokens(fname)
        best, best_score = None, 0
        for b in banks:
            score = len(mtoks & _norm_tokens(b["name"]))
            if score > best_score:
                best_score, best = score, b
        country = None
        if best and best_score >= 1:
            country = best["country"]
        # A country word in the filename overrides (e.g. "..._Uganda_...").
        for word, iso in name_hint.items():
            if word in fname.lower():
                country = iso
                break
        # Explicit per-bank overrides take highest priority.
        for sub, iso in filename_overrides.items():
            if sub in fname.lower():
                country = iso
                break
        if country:
            mapping.setdefault(country, []).append(mp)
        else:
            unmatched.append(mp)
    return mapping, unmatched


def _extract_credentials(zip_path: str, dest: str) -> bool:
    try:
        with zipfile.ZipFile(zip_path) as zf:
            for n in zf.namelist():
                if os.path.basename(n) == "credentials.json":
                    with zf.open(n) as src, open(dest, "wb") as dst:
                        dst.write(src.read())
                    return True
    except Exception:
        return False
    return False


def _assemble(entity_dir: str, result: dict, manuals: list) -> dict:
    dp = os.path.join(entity_dir, "Delivery_Pack")
    os.makedirs(dp, exist_ok=True)
    assembled = {"dir": dp, "zip": False, "cover_letter": False,
                 "binder": False, "credentials": False, "manuals": 0}

    zip_path = result.get("welcome_pack_zip")
    if zip_path and os.path.exists(zip_path):
        shutil.copy2(zip_path, os.path.join(dp, os.path.basename(zip_path)))
        assembled["zip"] = True
        assembled["credentials"] = _extract_credentials(
            zip_path, os.path.join(dp, "credentials.json")
        )

    cover = result.get("cover_letter")
    if cover and os.path.exists(cover):
        shutil.copy2(cover, os.path.join(dp, "00_Grant_Cover_Letter.pdf"))
        assembled["cover_letter"] = True

    binder = result.get("binder_copy")
    if binder and os.path.exists(binder):
        shutil.copy2(binder, os.path.join(dp, "01_Sovereign_Binder.pdf"))
        assembled["binder"] = True

    if manuals:
        md = os.path.join(dp, "bank_manuals")
        os.makedirs(md, exist_ok=True)
        for mp in manuals:
            shutil.copy2(mp, os.path.join(md, os.path.basename(mp)))
        assembled["manuals"] = len(manuals)

    return assembled


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--scope", choices=["manual-countries", "countries",
                                        "institutions", "all"], default=None)
    ap.add_argument("--only", default="",
                    help="comma-separated country/institution names to target")
    ap.add_argument("--limit", type=int, default=0,
                    help="cap the number of entities processed (0 = no cap)")
    ap.add_argument("--regenerate", action="store_true",
                    help="rebuild even if Delivery_Pack already exists")
    args = ap.parse_args()

    only = {s.strip().lower() for s in args.only.split(",") if s.strip()}
    if not args.scope and not only:
        ap.error("provide --scope or --only")

    binder = _load_binder()
    gen = binder.GlobalSovereignBinderGenerator(output_dir=OUTPUT_DIR)
    nations_by_region = binder.get_nations_by_region()
    institutions = list(binder.KEY_INSTITUTIONS)

    banks = _load_bank_configs()
    manuals_map, unmatched_manuals = _manuals_by_country(banks)

    # Build the working set of (kind, entity, iso2) tuples.
    nations = [n for region in nations_by_region.values() for n in region]
    manual_iso2 = set(manuals_map.keys())

    targets = []  # (kind, entity)
    want_countries = args.scope in ("countries", "all", "manual-countries")
    want_insts = args.scope in ("institutions", "all")

    for n in nations:
        nm = (n.get("name") or "").lower()
        iso2 = (n.get("iso2") or "").upper()
        if only:
            if nm in only or any(o in nm for o in only):
                targets.append(("country", n))
        elif want_countries:
            if args.scope == "manual-countries" and iso2 not in manual_iso2:
                continue
            targets.append(("country", n))

    for inst in institutions:
        nm = (inst.get("name") or "").lower()
        if only:
            if nm in only or any(o in nm for o in only):
                targets.append(("institution", inst))
        elif want_insts:
            targets.append(("institution", inst))

    if args.limit:
        targets = targets[: args.limit]

    print(f"Assembling Delivery_Pack for {len(targets)} entit"
          f"{'y' if len(targets) == 1 else 'ies'}...")
    summary = []
    for kind, entity in targets:
        name = entity.get("name", "?")
        safe = gen._safe_name(name)
        if kind == "country":
            iso2 = (entity.get("iso2") or "").upper()
            region_dir = os.path.join(OUTPUT_DIR, gen._safe_name(entity["region"]))
            entity_dir = os.path.join(region_dir, safe)
        else:
            iso2 = (entity.get("abbr", "INT") or "INT")[:2].upper()
            entity_dir = os.path.join(OUTPUT_DIR, "Key_Institutions", safe)

        dp = os.path.join(entity_dir, "Delivery_Pack")
        if os.path.isdir(dp) and not args.regenerate:
            print(f"  = skip (exists): {name}")
            continue

        try:
            if kind == "country":
                result = gen.generate_country_pack(entity)
                manuals = manuals_map.get(iso2, [])
            else:
                result = gen.generate_institution_pack(entity)
                # Match a manual to a multilateral institution by name overlap.
                itoks = _norm_tokens(name)
                manuals = [
                    mp for mp in glob.glob(os.path.join(BANK_MANUALS_DIR, "*.pdf"))
                    if len(_norm_tokens(os.path.basename(mp)) & itoks) >= 2
                ]
            real_dir = os.path.dirname(result.get("welcome_pack_zip") or entity_dir)
            asm = _assemble(real_dir, result, manuals)
            summary.append({"entity": name, "kind": kind, **asm})
            print(f"  + {name}: zip={asm['zip']} cover={asm['cover_letter']} "
                  f"binder={asm['binder']} creds={asm['credentials']} "
                  f"manuals={asm['manuals']}")
        except Exception as e:  # keep going across the batch
            print(f"  ! {name}: ERROR {e}")
            summary.append({"entity": name, "kind": kind, "error": str(e)})

    # Park manuals that could not be mapped to a processed country.
    if unmatched_manuals and (args.scope in ("manual-countries", "countries", "all")):
        un_dir = os.path.join(OUTPUT_DIR, "_Unassigned_Bank_Manuals")
        os.makedirs(un_dir, exist_ok=True)
        for mp in unmatched_manuals:
            shutil.copy2(mp, os.path.join(un_dir, os.path.basename(mp)))
        print(f"  ~ {len(unmatched_manuals)} unmatched manual(s) -> {un_dir}")

    manifest_path = os.path.join(OUTPUT_DIR, "DELIVERY_PACK_MANIFEST.json")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    existing = []
    if os.path.exists(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                existing = json.load(f).get("entities", [])
        except Exception:
            existing = []
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({"entities": existing + summary}, f, indent=2)
    print(f"Manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
