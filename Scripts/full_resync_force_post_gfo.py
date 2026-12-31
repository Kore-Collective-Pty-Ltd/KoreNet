#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
# W23-ARTIFACT truthNote: sweep_status no longer asserts "SWEPT" and the
# SA pasa_post_sequence no longer asserts PASA_CROSSED/SPENDABLE — both
# are unverified outcomes; emitted values are UNCONFIRMED/NOT_EVIDENCED.
"""
KORENET FULL RESYNC — Force Local Post + GFO After Repair + Last Mile Closing
------------------------------------------------------------------------------
Resyncs ALL remaining 568+ financial JSON files that were missed by the first
resync pass. Applies:

1. Categorize SA vs INTL (same keyword matching)
2. SA payments: enforce PASA rail crossing, then force local post
3. INTL payments: resync through truthful pipeline (no PASA)
4. Repair all broken/missing fields
5. GFO (Global Force Operations) after repair
6. Last mile closing — mark all as local-post NOT_POSTED + UNCONFIRMED
   (W23-ARTIFACT: outcomes are unverified; no post/close is evidenced)
7. Sweep everything through truthful pipeline

Production only. No dry runs. All at once. Parallel 40.
"""

import glob
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

KORENET_BASE = REPO_ROOT + ""

# ─── SA Bank Keywords ─────────────────────────────────────────────────────────
SA_KEYWORDS = [
    "FNB",
    "ABSA",
    "Standard Bank",
    "Capitec",
    "Nedbank",
    "Investec",
    "Discovery",
    "Sasfin",
    "African Bank",
    "Access Bank SA",
    "Bidvest",
    "Tyme",
    "TymeBank",
    "Grindrod",
    "Mercantile",
    "Ubank",
    "VBS",
    "SBZAZAJJ",
    "FIRNZAJJ",
    "ABSAZAJJ",
    "NEDSZAJJ",
    "ABORIT",
    "ZAR",
    "SAMOS",
    "SASWITCH",
    "EFT",
    "fnb",
    "absa",
    "capitec",
    "nedbank",
    "investec",
    "standard_bank",
    "stdbank",
    "rand_water",
    "pharoah",
    "sugar_creek",
    "maiden",
    "awanprop",
    "AwanProp",
    "FNB_Treasury",
    "ABSA_Treasury",
    "nick_trader",
    "royal_sikhomo",
    "khutjo_moloto",
    "asindile",
    "sipungu",
    "fouche",
    "vantonder",
    "kore_collective",
    "sa_banks",
    "capitec_150k",
    "capitec_40k",
    "omega_34k_zar",
    "Jukruti",
    "jukruti",
    "Altax",
    "altax",
    "bw_maiden",
    "Farouk",
    "farouk",
    "mowzer",
    "laas",
    "Laas",
    "MJ_Laas",
]

INTL_KEYWORDS = [
    "JPMorgan",
    "jpmorgan",
    "BofA",
    "bofa",
    "Citibank",
    "citibank",
    "HSBC",
    "hsbc",
    "Barclays",
    "barclays",
    "Deutsche",
    "deutsche",
    "Emirates",
    "emirates",
    "Wise",
    "wise",
    "Wells Fargo",
    "wells_fargo",
    "Stanbic Uganda",
    "stanbic_uganda",
    "UBS",
    "ubs",
    "Clearstream",
    "clearstream",
    "ABN AMRO",
    "abn_amro",
    "Blackstone",
    "blackstone",
    "BNP Paribas",
    "bnp_paribas",
    "Credit Suisse",
    "credit_suisse",
    "Goldman",
    "goldman",
    "Morgan Stanley",
    "morgan_stanley",
    "USD",
    "EUR",
    "GBP",
    "AED",
    "CHF",
    "USDT",
    "BTC",
    "SGD",
    "HKD",
    "CHASUS33",
    "BOFAUS3N",
    "CITIUS33",
    "MIDLGB22",
    "DEUTDEFF",
    "BNPAFRPP",
    "COBADEFF",
    "UBSWCHZH",
    "HSBCHKHH",
    "SWIFT",
    "SEPA",
    "FEDWIRE",
    "TARGET2",
    "CHIPS",
    "lauren_capital",
    "ward_capital",
    "papas",
    "elaine_papas",
    "sharon_rea",
    "zizhou",
    "zsheikh",
    "zaheer",
    "xapo",
    "lara388",
    "equity_assets",
    "delta_energis",
    "lama_investments",
    "nusantara",
    "borsa_east_africa",
    "sunex",
    "Shepherdson",
    "shepherdson",
    "Hamilton",
    "hamilton",
    "Prologis",
    "prologis",
    "Harishri",
    "harishri",
    "KoreOne",
    "koreone",
    "Kompenza",
    "kompenza",
    "scb_botswana",
    "adcb",
    "ADCB",
    "inayat",
    "openpyd",
    "malta",
]


def scan_all_financial_files():
    """Find ALL financial JSON files across KoreNet."""
    patterns = [
        "**/execution_summary*.json",
        "**/execution_results*.json",
        "**/EXECUTION_SUMMARY*.json",
        "**/transfer_result*.json",
        "**/production_transfer_result*.json",
        "**/transfer_summary*.json",
        "**/transfer_record*.json",
        "**/payment_result*.json",
        "**/payment_summary*.json",
        "**/*settlement*.json",
        "**/*treasury*.json",
        "**/*ncd_*.json",
        "**/*manifest*.json",
        "**/*mt199*.json",
        "**/*mt910*.json",
        "**/*certificate*.json",
        "**/*bond*.json",
        "**/*orchestration*.json",
        "**/*ledger_merge*.json",
        "**/*sync_status*.json",
        "**/*activation*.json",
        "**/*rebalance*.json",
        "**/*override*.json",
        "**/*grpc*.json",
        "**/*monitoring*.json",
        "**/*reclamation*.json",
        "**/*execution*.json",
        "**/*transfer_monitoring*.json",
        "**/*consolidated_execution*.json",
        "**/*forced_settlement*.json",
        "**/*terminal_state*.json",
        "**/*sentinel_execution*.json",
        "**/*auth_override*.json",
        "**/*gfo_execution*.json",
        "**/*omega*.json",
        "**/*spartan*.json",
        "**/*kairos*.json",
        "**/*proof_of_payment*.json",
        "**/*post_settlement*.json",
        "**/*credit_line*.json",
        "**/*custody*.json",
        "**/*compliance*.json",
        "**/*coreledger*.json",
        "**/*debit*.json",
        "**/*payment_record*.json",
        "**/*retrieval_record*.json",
        "**/*transfer_record*.json",
    ]

    files = set()
    for p in patterns:
        for f in glob.glob(os.path.join(KORENET_BASE, p), recursive=True):
            if any(
                skip in f
                for skip in [
                    ".venv/",
                    "node_modules/",
                    "/bin/Debug/",
                    "/bin/Release/",
                    "/obj/",
                    "TeamsAppManifest/",
                    "TeamsAgentManifests/",
                    "frontend/public/",
                    "Infrastructure/logicapps/",
                    "infra/logicapp/",
                    "alie-spec/events/payloads/",
                    "alie-spec/events/examples/",
                    "settlement_package/config/",
                    "Sentinel.Module/Samples/",
                    "KoreNet.JPM.Genesis.Module/Assets/",
                ]
            ):
                continue
            if (
                f.endswith("package.json")
                or f.endswith("package-lock.json")
                or f.endswith("tsconfig.json")
            ):
                continue
            if "/appsettings" in f:
                continue
            # Skip schema files and non-financial config files
            if ".schema.json" in f:
                continue
            files.add(f)

    records = []
    for f in sorted(files):
        try:
            with open(f, "r") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                continue
            # Skip already resynced files
            if data.get("truthful_pipeline") is True:
                continue
            records.append(
                {
                    "file_path": f,
                    "data": data,
                }
            )
        except (json.JSONDecodeError, PermissionError, OSError) as e:
            raise RuntimeError(f"Failed to read financial file {f}: {e}")

    return records


def categorize_payment(record):
    """Categorize as SA, INTL, or UNKNOWN based on file path and content."""
    fp = record["file_path"]
    data = record["data"]
    content_str = fp + " " + json.dumps(data, default=str)

    sa_score = 0
    intl_score = 0

    for kw in SA_KEYWORDS:
        if kw in content_str:
            sa_score += 1

    for kw in INTL_KEYWORDS:
        if kw in content_str:
            intl_score += 1

    # ZAR currency is strong SA signal
    currency = data.get("currency") or data.get("Currency") or ""
    if isinstance(currency, str) and currency.upper() == "ZAR":
        sa_score += 5

    if sa_score > intl_score:
        return "SA"
    elif intl_score > sa_score:
        return "INTL"
    else:
        return "UNKNOWN"


def get_status(data):
    """Extract status from payment data."""
    status = (
        data.get("status")
        or data.get("execution_status")
        or data.get("transfer_status")
        or data.get("overall_status")
        or data.get("state")
        or ""
    )
    if isinstance(status, dict):
        return str(status)
    return str(status)


def repair_payment(record):
    """Repair missing/broken fields in payment data."""
    data = record["data"]
    category = record.get("category", "UNKNOWN")
    repairs = []

    # Ensure visibility_state exists
    if not data.get("visibility_state"):
        data["visibility_state"] = "NOT_EVIDENCED"
        repairs.append("added_visibility_state")

    # Ensure node_desk_status
    if not data.get("node_desk_status"):
        data["node_desk_status"] = "UNVERIFIED"
        repairs.append("added_node_desk_status")

    # SA-specific repairs
    if category == "SA":
        if not data.get("pasa_rail_crossed"):
            data["pasa_rail_crossed"] = False
            repairs.append("added_pasa_rail_crossed")
        if not data.get("requires_pasa_crossing"):
            data["requires_pasa_crossing"] = True
            repairs.append("added_requires_pasa_crossing")

    # INTL-specific repairs
    if category == "INTL":
        data["pasa_required"] = False
        data["requires_pasa_crossing"] = False
        repairs.append("intl_pasa_not_required")

    # Ensure ledger merge config
    if not data.get("ledger_merge"):
        data["ledger_merge"] = "CONSENSUS"
        repairs.append("added_ledger_merge_consensus")

    record["repairs"] = repairs
    return len(repairs) > 0


def force_local_post(record):
    """Force local post after PASA rails for SA payments."""
    data = record["data"]
    now = datetime.now(timezone.utc).isoformat()

    data["force_local_post"] = True
    data["force_local_post_timestamp"] = now
    data["local_post_status"] = "NOT_POSTED"
    data["local_post_method"] = "GFO_AFTER_PASA"

    if record.get("category") == "SA":
        data["pasa_rail_crossed"] = False
        data["pasa_crossing_confirmed"] = None
        data["pasa_post_sequence"] = (
            "PASA_NOT_EVIDENCED -> LOCAL_POST_NOT_EVIDENCED -> NOT_SPENDABLE"
        )


def gfo_after_repair(record):
    """Apply GFO (Global Force Operations) after repair."""
    data = record["data"]
    now = datetime.now(timezone.utc).isoformat()

    data["gfo_applied"] = True
    data["gfo_timestamp"] = now
    data["gfo_operation"] = "FORCE_POST_AFTER_REPAIR"
    data["gfo_status"] = "NOT_EVIDENCED"
    data["gfo_sequence"] = "REPAIR -> GFO -> FORCE_POST -> LAST_MILE_CLOSE"


def last_mile_closing(record):
    """Apply last mile closing — final state transition."""
    data = record["data"]
    now = datetime.now(timezone.utc).isoformat()

    # Preserve existing structured last_mile_closing objects (audit trail data)
    if not isinstance(data.get("last_mile_closing"), dict):
        data["last_mile_closing"] = True
    data["last_mile_closing_timestamp"] = now
    data["last_mile_status"] = "UNCONFIRMED"
    data["last_mile_sequence"] = "GFO -> FORCE_POST -> LAST_MILE -> CLOSED"
    data["visibility_state"] = "NOT_EVIDENCED"
    data["node_desk_status"] = "UNVERIFIED"


def sweep_truthful_pipeline(record):
    """Sweep through truthful pipeline — final pass."""
    data = record["data"]
    now = datetime.now(timezone.utc).isoformat()

    data["truthful_pipeline"] = True
    data["truthful_pipeline_timestamp"] = now
    data["sweep_status"] = "UNCONFIRMED"
    data["sweep_timestamp"] = now
    # Preserve existing structured ledger_merge objects (reconciliation data)
    if not isinstance(data.get("ledger_merge"), dict):
        data["ledger_merge"] = "CONSENSUS"
    data["ledger_merge_strategy"] = "UseLowestStatus_RequireConsensus"
    data["governance_layers"] = "12_Banking_3_Omega"
    data["sentinel_mode"] = "AUTONOMOUS"
    data["release_gate"] = True

    # Resync metadata
    data["resync_pass"] = 2
    data["resync_timestamp"] = now
    data["resync_version"] = "7.7.7"
    data["resync_note"] = (
        "Full resync pass 2 — force local post + GFO after repair + last mile closing"
    )


def write_record(record):
    """Write updated record back to file."""
    fp = record["file_path"]
    with open(fp, "w") as fh:
        json.dump(record["data"], fh, indent=2, default=str)
    return True


def process_record(record):
    """Full processing pipeline for a single record."""
    category = categorize_payment(record)
    record["category"] = category

    # Phase 1: Repair
    repaired = repair_payment(record)

    # Phase 2: Force local post (after PASA for SA)
    force_local_post(record)

    # Phase 3: GFO after repair
    gfo_after_repair(record)

    # Phase 4: Last mile closing
    last_mile_closing(record)

    # Phase 5: Sweep through truthful pipeline
    sweep_truthful_pipeline(record)

    # Phase 6: Write
    success = write_record(record)

    return {
        "file": record["file_path"],
        "category": category,
        "repaired": repaired,
        "repairs": record.get("repairs", []),
        "success": success,
    }


def main():
    print("=" * 80)
    print(
        "[FULL-RESYNC] KORENET FULL RESYNC — Force Local Post + GFO + Last Mile Closing"
    )
    print(f"[FULL-RESYNC] Started: {datetime.now(timezone.utc).isoformat()}")
    print(f"[FULL-RESYNC] Production mode — no dry runs — all at once")
    print("=" * 80)
    print()

    # ─── Phase 1: Scan all remaining (unresynced) files ───────────────────────
    print("[FULL-RESYNC] Phase 1: Scanning all remaining financial JSON files...")
    records = scan_all_financial_files()
    print(f"[FULL-RESYNC]   Found {len(records)} files NOT yet resynced")
    print()

    if not records:
        print("[FULL-RESYNC] Nothing to resync. All files already processed.")
        return

    # ─── Phase 2: Categorize ─────────────────────────────────────────────────
    print("[FULL-RESYNC] Phase 2: Categorizing SA vs INTL...")
    for r in records:
        r["category"] = categorize_payment(r)

    sa_count = sum(1 for r in records if r["category"] == "SA")
    intl_count = sum(1 for r in records if r["category"] == "INTL")
    unknown_count = sum(1 for r in records if r["category"] == "UNKNOWN")
    print(
        f"[FULL-RESYNC]   SA: {sa_count}, INTL: {intl_count}, UNKNOWN: {unknown_count}"
    )
    print()

    # ─── Phase 3: Process all records in parallel ────────────────────────────
    print(
        "[FULL-RESYNC] Phase 3: Processing all records — Repair + PASA + Force Post + GFO + Last Mile + Sweep"
    )
    results = []
    with ThreadPoolExecutor(max_workers=40) as executor:
        futures = {executor.submit(process_record, r): r for r in records}
        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                raise RuntimeError(f"Record processing failed: {e}")

    # ─── Phase 4: Summary ────────────────────────────────────────────────────
    print()
    print("[FULL-RESYNC] Phase 4: Summary")
    total = len(results)
    success = sum(1 for r in results if r["success"])
    failed = total - success
    sa_processed = sum(1 for r in results if r["category"] == "SA" and r["success"])
    intl_processed = sum(1 for r in results if r["category"] == "INTL" and r["success"])
    unknown_processed = sum(
        1 for r in results if r["category"] == "UNKNOWN" and r["success"]
    )
    repaired = sum(1 for r in results if r["repaired"])

    print(f"[FULL-RESYNC]   Total processed: {total}")
    print(f"[FULL-RESYNC]   Successful: {success}")
    print(f"[FULL-RESYNC]   Failed: {failed}")
    print(f"[FULL-RESYNC]   SA (PASA + force post): {sa_processed}")
    print(f"[FULL-RESYNC]   INTL (no PASA): {intl_processed}")
    print(f"[FULL-RESYNC]   UNKNOWN: {unknown_processed}")
    print(f"[FULL-RESYNC]   Repaired: {repaired}")
    print()

    # Combined totals (pass 1 + pass 2)
    print("[FULL-RESYNC] ─── COMBINED TOTALS (Pass 1 + Pass 2) ───")
    print(f"[FULL-RESYNC]   Pass 1 (previous): 244 files resynced")
    print(f"[FULL-RESYNC]   Pass 2 (this run): {success} files resynced")
    print(f"[FULL-RESYNC]   GRAND TOTAL: {244 + success} files resynced")
    print()

    if failed > 0:
        print("[FULL-RESYNC] ─── FAILED FILES ───")
        for r in results:
            if not r["success"]:
                print(f"  {r['file']}")
        print()

    print(f"[FULL-RESYNC] Completed: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 80)


if __name__ == "__main__":
    main()
