#!/usr/bin/env python3
"""Scan the KoreNet workspace for bank-related artifacts and merge them into
site/registry.json.

Rules (conservative — never upgrade a claim to verified):
  - scripts/code (.py/.sh/.ps1/.sql/.cs)          -> korenet-hosted / unverified
  - .pdf/.docx claiming issued/proof/confirmation -> unknown prov / pending-claim
  - .txt/.json/.xml/.md/.log/.csv records         -> korenet-hosted / unverified
  - txt claiming bank-issued/slip/pop             -> korenet-hosted / unverified
    (a text file stored by us is not a bank artifact)

Existing curated entries are preserved; new artifacts are appended, capped per
bank (pending-claim candidates first). Total observed counts are recorded.
"""
import json, os, re, sys

ROOT = r"C:\Code\KoreNetFinal\KoreNet"
REG = os.path.join(ROOT, "bank-acceptance-factory", "site", "registry.json")
CAP_PER_BANK = 80

BANK_PATTERNS = {
    "standard-bank": [r"standard_bank", r"stdbank", r"std_bank", r"standardbank"],
    "fnb": [r"\bfnb\b", r"fnb_"],
    "absa": [r"\babsa\b", r"absa_"],
    "capitec": [r"capitec"],
    "investec": [r"investec"],
    "nedbank": [r"nedbank"],
    "tymebank": [r"tymebank", r"tyme_"],
    "abn-amro": [r"abn_?amro", r"abnamro"],
    "metro-bank": [r"metrobank", r"metro_bank"],
    "lloyds": [r"lloyds"],
    "barclays": [r"barclays"],
    "wells-fargo": [r"wells_fargo", r"wellsfargo", r"\bwf_to_", r"_wf_"],
    "bank-of-america": [r"\bbofa\b", r"bofa_", r"bank_of_america"],
    "citibank": [r"citibank", r"citi_"],
    "jpmorgan": [r"jpmorgan", r"jp_morgan", r"spartan", r"\bjpm\b"],
    "rbc": [r"\brbc\b", r"_rbc_"],
    "cibc": [r"\bcibc\b", r"_cibc_"],
    "stanbic": [r"stanbic"],
    "bank-windhoek": [r"bank_windhoek", r"windhoek"],
    "us-bank": [r"usbank", r"us_bank", r"u\.?s\.?\s?bank"],
    "ubs": [r"[_/]ubs[_/.\s]", r"ubs_"],
    "emirates-islamic": [r"emirates.?islamic", r"\beib\b"],
    "emirates-nbd": [r"emirates.?nbd", r"al_khaleej.*emirates"],
    "hsbc-hk": [r"hsbc"],
    "wise": [r"\bwise\b", r"wise_"],
    "revolut": [r"revolut"],
}
NEW_BANKS = {
    "cibc": ("CIBC", "Canada", "canada"),
    "stanbic": ("Stanbic Bank", "Uganda", "other-eligible"),
    "bank-windhoek": ("Bank Windhoek", "Namibia", "other-eligible"),
    "emirates-islamic": ("Emirates Islamic", "UAE", "other-eligible"),
    "emirates-nbd": ("Emirates NBD", "UAE", "other-eligible"),
    "us-bank": ("U.S. Bank", "United States", "united-states"),
    "ubs": ("UBS", "Switzerland", "europe-wider"),
}
SCRIPT_EXT = {".py", ".sh", ".ps1", ".sql", ".cs", ".js", ".ts"}
RECORD_EXT = {".json", ".xml", ".txt", ".md", ".log", ".csv", ".html", ".htm"}
CLAIM_DOC_EXT = {".pdf", ".docx", ".doc", ".png", ".jpg", ".jpeg"}
CLAIM_WORDS = re.compile(r"issued|proof|pop|confirmation|certificate|slip|ack|statement|letter|pack", re.I)
MT_WORDS = re.compile(r"mt103|mt910|mt199|mt202|pacs\.?00[28]|camt\.?0(53|54)|pain\.?00[28]", re.I)

def classify(fn):
    ext = os.path.splitext(fn)[1].lower()
    is_msg = bool(MT_WORDS.search(fn))
    if ext in SCRIPT_EXT:
        t = "Message script" if is_msg else "Internal script"
        return t, "korenet-hosted", "unverified"
    if ext in CLAIM_DOC_EXT:
        if CLAIM_WORDS.search(fn):
            t = "SWIFT/ISO message" if is_msg else "Claimed bank document"
            return t, "unknown", "pending-claim"
        return "Document", "unknown", "unknown"
    if ext in RECORD_EXT:
        if is_msg:
            return "Message capture", "korenet-hosted", "unverified"
        if CLAIM_WORDS.search(fn):
            return "Claimed confirmation record", "korenet-hosted", "unverified"
        return "Internal record", "korenet-hosted", "unverified"
    return "File", "unknown", "unknown"

def main():
    reg = json.load(open(REG, encoding="utf-8"))
    banks = {b["id"]: b for b in reg["banks"]}
    for bid, (name, country, corr) in NEW_BANKS.items():
        if bid not in banks:
            b = {
                "id": bid, "name": name, "country": country, "corridor": corr,
                "stage": "evidence-collection", "acceptanceStatus": "pending-claim",
                "productionOnly": True,
                "confirmations": {"mt910": "unknown", "camt054": "unknown", "equivalent": "unknown", "equivalentNote": ""},
                "traceability": {"uetrStatus": "unknown", "trn": "unknown", "note": ""},
                "evidence": [], "dependencies": [], "blockers": [],
                "decisionsRequired": [], "nextActions": [],
                "lastReviewed": None,
                "notes": "Auto-registered by workspace evidence scan; review classification.",
            }
            reg["banks"].append(b); banks[bid] = b

    files = [f for f in os.listdir(ROOT) if os.path.isfile(os.path.join(ROOT, f))]
    # also one level of subdirs (flat store has sibling dirs with artifacts)
    for d in os.listdir(ROOT):
        p = os.path.join(ROOT, d)
        if os.path.isdir(p) and d not in ("bank-acceptance-factory", ".git", "bin", "obj", "node_modules"):
            try:
                for f in os.listdir(p):
                    if os.path.isfile(os.path.join(p, f)):
                        files.append(f"{d}/{f}")
            except OSError:
                pass

    counts = {bid: 0 for bid in banks}
    matched = {bid: [] for bid in banks}
    for f in files:
        fl = f.lower()
        for bid, pats in BANK_PATTERNS.items():
            if any(re.search(p, fl) for p in pats):
                counts[bid] += 1
                matched[bid].append(f)
                break  # first match wins to avoid double counting

    added = 0
    for bid, fns in matched.items():
        b = banks[bid]
        existing = {e["artifact"] for e in b.get("evidence", [])}
        # keep only top-level names already curated; subdir files stored with prefix
        new_items = []
        for f in fns:
            if f in existing or os.path.basename(f) in existing:
                continue
            typ, prov, tier = classify(f)
            new_items.append({"artifact": f, "type": typ, "provenance": prov,
                              "tier": tier, "date": "", "note": "auto-classified"})
        # prioritize pending-claim / unknown-prov docs, then the rest
        order = {"pending-claim": 0, "unknown": 1, "unverified": 2, "verified": 3}
        new_items.sort(key=lambda e: order.get(e["tier"], 4))
        room = max(0, CAP_PER_BANK - len(b["evidence"]))
        b["evidence"].extend(new_items[:room])
        b["observedArtifactCount"] = counts[bid]
        added += min(room, len(new_items))

    reg["meta"]["scanNote"] = ("Evidence auto-classified by tools/scan_evidence.py; "
        "curated entries preserved. 'observedArtifactCount' = files matching the bank in the workspace.")
    json.dump(reg, open(REG, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"scanned {len(files)} files; added {added} artifacts")
    for bid in sorted(counts, key=lambda x: -counts[x]):
        if counts[bid]:
            print(f"  {bid}: {counts[bid]} files -> {len(banks[bid]['evidence'])} evidence items")

if __name__ == "__main__":
    main()
