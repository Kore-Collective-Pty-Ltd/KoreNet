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

try:
    import pypdf
except ImportError:  # pragma: no cover - pypdf is required for the combined doc
    pypdf = None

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
        ledger = cfg.get("ledgerModel") or {}
        if name and country:
            banks.append({
                "name": name, "country": country,
                "slug": os.path.splitext(os.path.basename(fp))[0],
                "swift": cfg.get("swiftCode") or cfg.get("swift") or "",
                "regulator": juris.get("regulator", ""),
                "region": juris.get("region", ""),
                "base_currency": ledger.get("baseCurrency", ""),
                "currencies": ledger.get("supportedCurrencies") or [],
                "ledger_model": ledger.get("type", ""),
                "reconciliation": ledger.get("reconciliationMode", ""),
                "frameworks": juris.get("complianceFrameworks") or [],
            })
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


# Credential documents (kept OUT of the technical document and placed in a
# separate Credentials pack, including the mTLS certificate).
_CRED_MARKERS = ("05_mtls", "06_credentials")
# Letter / front-matter documents (presented individually, not merged into the
# technical PDF).
_LETTER_MARKERS = ("00_introductory", "00_certificate", "00_welcome",
                   "00_grant", "00_afra", "00_infinity")
_LETTER_RENAME = {
    "00_introductory": "00_Introductory_Letter",
    "00_certificate": "01_Certificate_of_Sovereign_Grant",
    "00_welcome": "02_Welcome_Letter",
    "00_grant": "03_Grant_Cover_Letter",
    "00_afra": "04_AFRA_Aid_Letter",
    "00_infinity": "05_Infinity_Foundation_Letter",
}


def _zip_pdf_order_key(name: str):
    low = os.path.basename(name).lower()
    order = ["00_introductory", "00_certificate", "00_welcome",
             "00_grant", "00_afra", "00_infinity"]
    for i, m in enumerate(order):
        if low.startswith(m):
            return (i, low)
    return (len(order), low)


def combine_from_zip(zip_path: str, dp: str, base: str) -> dict:
    """From a welcome-pack ZIP build, inside ``dp``:

      - the letters extracted individually (``00_Introductory_Letter.pdf``,
        ``01_Welcome_Letter.pdf``, ``02_Grant_Cover_Letter.pdf``)
      - ``03_Technical_Documents_<base>.pdf`` : the technical documents merged
        into a single consolidated PDF (EXCLUDING letters and credentials)
      - ``Credentials_Pack/`` : separate pack with the mTLS cert, credentials &
        portal access doc, merged ``Credentials_<base>.pdf``, ``credentials.json``
        and the vault QR code.
    """
    import io

    result = {"technical": None, "credentials_pack": None,
              "technical_pages": 0, "letters": 0}
    if not (zip_path and os.path.exists(zip_path)):
        return result

    # Remove prior generated artifacts so renames across layout versions never
    # leave stale duplicates (all top-level PDFs here are regenerated below;
    # bank_manuals/ and the .zip are preserved).
    for f in glob.glob(os.path.join(dp, "*.pdf")):
        try:
            os.remove(f)
        except OSError:
            pass
    for f in (os.path.join(dp, "credentials.json"),
              os.path.join(dp, "00_Complete_Document_" + base + ".pdf")):
        if os.path.exists(f):
            try:
                os.remove(f)
            except OSError:
                pass
    _old_cred = os.path.join(dp, "Credentials_Pack")
    if os.path.isdir(_old_cred):
        shutil.rmtree(_old_cred, ignore_errors=True)

    def _is(markers, name):
        low = os.path.basename(name).lower()
        return any(m in low for m in markers)

    with zipfile.ZipFile(zip_path) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith(".pdf")]
        names.sort(key=_zip_pdf_order_key)

        # Letters — written out individually with clean names.
        letters = 0
        for n in names:
            low = os.path.basename(n).lower()
            for marker, clean in _LETTER_RENAME.items():
                if low.startswith(marker):
                    with open(os.path.join(dp, f"{clean}.pdf"), "wb") as f:
                        f.write(zf.read(n))
                    letters += 1
                    break
        result["letters"] = letters

        # Technical documents — merged single consolidated PDF.
        tech_pdfs = [
            n for n in names
            if not _is(_LETTER_MARKERS, n) and not _is(_CRED_MARKERS, n)
        ]
        writer = pypdf.PdfWriter()
        for n in tech_pdfs:
            try:
                writer.append(io.BytesIO(zf.read(n)))
            except Exception:
                continue
        tech_path = os.path.join(dp, f"06_Technical_Documents_{base}.pdf")
        with open(tech_path, "wb") as f:
            writer.write(f)
        result["technical_pages"] = len(writer.pages)
        writer.close()
        result["technical"] = tech_path

        # Separate Credentials pack (includes the cert).
        cred_pdfs = [n for n in names if _is(_CRED_MARKERS, n)]
        cred_dir = os.path.join(dp, "Credentials_Pack")
        os.makedirs(cred_dir, exist_ok=True)
        cwriter = pypdf.PdfWriter()
        for n in cred_pdfs:
            data = zf.read(n)
            with open(os.path.join(cred_dir, os.path.basename(n)), "wb") as f:
                f.write(data)
            try:
                cwriter.append(io.BytesIO(data))
            except Exception:
                continue
        if cred_pdfs:
            with open(os.path.join(cred_dir, f"Credentials_{base}.pdf"), "wb") as f:
                cwriter.write(f)
        cwriter.close()
        for extra in ("credentials.json", "vault_qr_code.png"):
            for n in zf.namelist():
                if os.path.basename(n) == extra:
                    with open(os.path.join(cred_dir, extra), "wb") as f:
                        f.write(zf.read(n))
                    break
        # mTLS client bundle(s) — PKCS#12 .pfx belongs with the credentials.
        for n in zf.namelist():
            if n.lower().endswith(".pfx") or n.lower().endswith(".pfx.txt"):
                with open(os.path.join(cred_dir, os.path.basename(n)), "wb") as f:
                    f.write(zf.read(n))
        result["credentials_pack"] = cred_dir

    # Drop any stale combined document from the previous layout.
    stale = os.path.join(dp, f"00_Complete_Document_{base}.pdf")
    if os.path.exists(stale):
        try:
            os.remove(stale)
        except OSError:
            pass

    return result


def _assemble(entity_dir: str, result: dict, manuals: list) -> dict:
    dp = os.path.join(entity_dir, "Delivery_Pack")
    os.makedirs(dp, exist_ok=True)
    assembled = {"dir": dp, "zip": False, "cover_letter": False,
                 "binder": False, "credentials": False, "manuals": 0,
                 "technical": False, "credentials_pack": False}

    zip_path = result.get("welcome_pack_zip")
    if zip_path and os.path.exists(zip_path):
        shutil.copy2(zip_path, os.path.join(dp, os.path.basename(zip_path)))
        assembled["zip"] = True
        base = os.path.splitext(os.path.basename(zip_path))[0].replace(
            "KoreNation_Welcome_Pack_", "").replace(
            "KoreNation_Institutional_Pack_", "")
        combo = combine_from_zip(zip_path, dp, base)
        assembled["technical"] = bool(combo.get("technical"))
        assembled["credentials_pack"] = bool(combo.get("credentials_pack"))
        # credentials live ONLY in the separate Credentials_Pack
        assembled["credentials"] = assembled["credentials_pack"]
        assembled["cover_letter"] = combo.get("letters", 0) > 0

    if manuals:
        md = os.path.join(dp, "bank_manuals")
        os.makedirs(md, exist_ok=True)
        for mp in manuals:
            shutil.copy2(mp, os.path.join(md, os.path.basename(mp)))
        assembled["manuals"] = len(manuals)

    return assembled


def _link_dir(target: str, link: str) -> bool:
    """Create/refresh a directory junction (Windows) or symlink ``link`` ->
    ``target`` without copying. Idempotent; never deletes ``target``."""
    import subprocess
    try:
        if os.path.islink(link):
            os.unlink(link)
        elif os.path.isdir(link):
            # Existing junction or real dir placeholder — remove the link only.
            subprocess.run(["cmd", "/c", "rmdir", link],
                           capture_output=True, text=True)
    except OSError:
        pass
    try:
        if os.name == "nt":
            r = subprocess.run(["cmd", "/c", "mklink", "/J", link, target],
                               capture_output=True, text=True)
            return r.returncode == 0
        os.symlink(target, link)
        return True
    except Exception:
        return False


def _bank_for_manual(mp: str, banks: list):
    """Best-match a manual file to a committed bank profile by token overlap."""
    mtoks = _norm_tokens(os.path.basename(mp))
    best, best_score = None, 0
    for b in banks:
        score = len(mtoks & _norm_tokens(b["name"]))
        if score > best_score:
            best_score, best = score, b
    return best if best and best_score >= 1 else None


def _build_bank_extras(bank: dict, bdir: str, binder, iso2: str) -> None:
    """Generate per-bank credentials (mTLS .pfx + credentials.json), a welcome
    pack PDF and an overview PDF into the bank pack folder."""
    import json as _json

    name = bank.get("name", "Partner Bank")
    tenant = binder._tenant_id(iso2 or "XX")
    vault_id = binder._vault_id()
    pseudo_nation = {"name": name, "iso2": (iso2 or "ZZ")}

    cred_dir = os.path.join(bdir, "Bank_Credentials")
    os.makedirs(cred_dir, exist_ok=True)
    pfx_pw = binder._build_mtls_pfx(
        pseudo_nation, tenant, vault_id,
        os.path.join(cred_dir, "mtls_client.pfx"))
    creds = {
        "bank": name,
        "swift": bank.get("swift", ""),
        "jurisdiction": bank.get("country", iso2),
        "tenant_id": tenant,
        "vault_id": vault_id,
        "vault_portal": f"{binder.VAULT_URL}/{vault_id}",
        "tenant_portal": f"{binder.TENANT_PORTAL}/{tenant}",
        "api_docs": binder.SWAGGER_URL,
        "mtls_pfx": "mtls_client.pfx",
        "mtls_pfx_passphrase": pfx_pw,
        "lick_signature": binder._lick_sig(f"BANK-{name}-{vault_id}")
        if os.environ.get("KORE_LICK_HMAC_KEY") else "",
        "issued": binder._utcnow(),
    }
    with open(os.path.join(cred_dir, "credentials.json"), "w",
              encoding="utf-8") as f:
        _json.dump(creds, f, indent=2)

    binder._build_bank_welcome_pdf(
        bank, tenant, vault_id,
        os.path.join(bdir, "Bank_Welcome_Pack.pdf"))
    binder._build_bank_overview_pdf(
        bank, os.path.join(bdir, "Bank_Overview.pdf"))


def _collect_packs() -> int:
    """Build clean top-level Country_Packs/ and Bank_Packs/ collection folders
    (directory junctions) over the generated Delivery_Pack tree."""
    country_root = os.path.join(OUTPUT_DIR, "Country_Packs")
    bank_root = os.path.join(OUTPUT_DIR, "Bank_Packs")
    os.makedirs(country_root, exist_ok=True)
    os.makedirs(bank_root, exist_ok=True)

    binder = _load_binder()
    gen = binder.GlobalSovereignBinderGenerator(output_dir=OUTPUT_DIR)

    # iso2 -> (display name, Delivery_Pack path) for every country.
    iso_dp: dict = {}
    n_country = 0
    for region, nats in binder.get_nations_by_region().items():
        for n in nats:
            dp = os.path.join(OUTPUT_DIR, gen._safe_name(region),
                              gen._safe_name(n["name"]), "Delivery_Pack")
            if not os.path.isdir(dp):
                continue
            if _link_dir(dp, os.path.join(country_root, gen._safe_name(n["name"]))):
                n_country += 1
            iso_dp[(n.get("iso2") or "").upper()] = (n["name"], dp)

    # Institutions also get a country-style pack link.
    n_inst = 0
    for inst in binder.KEY_INSTITUTIONS:
        dp = os.path.join(OUTPUT_DIR, "Key_Institutions",
                          gen._safe_name(inst["name"]), "Delivery_Pack")
        if os.path.isdir(dp) and _link_dir(
                dp, os.path.join(country_root, gen._safe_name(inst["name"]))):
            n_inst += 1

    # Bank packs: one folder per bank manual, containing the manual, a junction
    # to the host country's full Delivery_Pack, plus per-bank credentials, a
    # welcome pack and an overview.
    banks = _load_bank_configs()
    manuals_map, _ = _manuals_by_country(banks)
    n_bank = 0
    for iso2, manuals in manuals_map.items():
        host = iso_dp.get(iso2)
        for mp in manuals:
            label = re.sub(r"_Integration_Ops_Technicians_Manual$", "",
                           os.path.splitext(os.path.basename(mp))[0])
            bdir = os.path.join(bank_root, label)
            os.makedirs(bdir, exist_ok=True)
            shutil.copy2(mp, os.path.join(bdir, os.path.basename(mp)))
            if host:
                _link_dir(host[1], os.path.join(bdir, "Sovereign_Country_Pack"))
                # Place the sovereign welcome pack + Infinity Foundation letter
                # directly inside the bank pack (not just via the junction).
                for src_name in ("02_Welcome_Letter.pdf",
                                 "05_Infinity_Foundation_Letter.pdf"):
                    src = os.path.join(host[1], src_name)
                    if os.path.exists(src):
                        shutil.copy2(src, os.path.join(bdir, src_name))
            bank = _bank_for_manual(mp, banks) or {
                "name": label.replace("_", " "), "country": iso2}
            try:
                _build_bank_extras(bank, bdir, binder, iso2)
            except Exception as e:
                print(f"  ! bank extras {label}: {e}")
            n_bank += 1

    print(f"Country_Packs : {country_root}  ({n_country} countries + "
          f"{n_inst} institutions)")
    print(f"Bank_Packs    : {bank_root}  ({n_bank} banks)")
    return 0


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
    ap.add_argument("--combine-existing", action="store_true",
                    help="only (re)build the combined document + Credentials_Pack "
                         "for Delivery_Pack folders that already have a welcome "
                         "pack ZIP (no pack regeneration)")
    ap.add_argument("--collect", action="store_true",
                    help="build clean top-level Country_Packs/ and Bank_Packs/ "
                         "folders (directory junctions, no copying) pointing at "
                         "the generated Delivery_Pack folders")
    args = ap.parse_args()

    if args.collect:
        return _collect_packs()

    if args.combine_existing:
        if pypdf is None:
            ap.error("pypdf is required for --combine-existing")
        done = 0
        for zip_path in glob.glob(
            os.path.join(OUTPUT_DIR, "**", "Delivery_Pack", "*.zip"), recursive=True
        ):
            dp = os.path.dirname(zip_path)
            base = os.path.splitext(os.path.basename(zip_path))[0].replace(
                "KoreNation_Welcome_Pack_", "").replace(
                "KoreNation_Institutional_Pack_", "")
            try:
                combo = combine_from_zip(zip_path, dp, base)
                done += 1
                if done % 25 == 0:
                    print(f"  [{done}] combined documents built...")
            except Exception as e:
                print(f"  ! {base}: ERROR {e}")
        print(f"Combined document + Credentials_Pack built for {done} entities.")
        return 0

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
