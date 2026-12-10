"""Every registered runbook must resolve to a real handler.

G-P1-004: registration (runbooks_listRegistered / config/runbooks YAML) does not
imply an executable handler. RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001 was
registered executable:true / READY while its handler was absent; it was later
demoted to inert. This check computes the set difference between what the
executor registers and what the dispatch chain can actually reach, then verifies
script handlers exist in the repo AND are copied into the image.

    python Scripts/check_runbook_dispatch_coverage.py

Exit 0 = every executable registration has a reachable handler (or is explicitly
inert). Exit 1 = at least one registered runbook claims READY/executable but has
no dispatch branch and no present handler script.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Tools" / "runbook-executor" / "src"
INDEX = SRC / "index.ts"
REGISTRY_TS = SRC / "scriptRunbookRegistry.ts"
GLOBALPI_TS = SRC / "globalPiOutboundRunbook.ts"
SNAPSHOT = ROOT / "artifacts" / "library_scan" / "registered_runbooks.json"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"

# Runbook ids are not uniformly RB- prefixed ('sovereign-cutover-v1',
# 'rb-autonomous-operator-access-v1', 'RUNBOOK-INST-WALLET-ACCESS-...').
# Plausible id shape: no spaces/template syntax, and either dashed or RB- prefixed
# (filters out note-text literals like 'pending implementation' or 'live').
_PLAUSIBLE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{2,119}$")


def plausible_id(v: str) -> bool:
    return bool(_PLAUSIBLE_ID.fullmatch(v)) and ("-" in v or v.startswith("RB"))


ID_LITERAL = r"'([^'\n]{3,120})'|\"([^\"\n]{3,120})\""


def _lit(m: re.Match) -> str:
    return m.group(1) if m.group(1) is not None else m.group(2)


def load_sources() -> dict[Path, str]:
    texts: dict[Path, str] = {}
    for p in sorted(SRC.glob("*.ts")):
        if p.name.endswith(".test.ts"):
            continue
        texts[p] = p.read_text(encoding="utf-8", errors="replace")
    return texts


def const_literals(texts: dict[Path, str]) -> dict[str, str]:
    """NAME -> string literal for const/export const declarations across src/."""
    pending: dict[str, str] = {}
    for text in texts.values():
        for m in re.finditer(
            r"(?:export\s+)?const\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\n?\s*"
            r"'([^'\n]+)'|(?:export\s+)?const\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\n?\s*"
            r'"([^"\n]+)"',
            text,
        ):
            name = m.group(1) or m.group(3)
            val = m.group(2) if m.group(2) is not None else m.group(4)
            pending[name] = val
    out = dict(pending)
    for _ in range(4):  # resolve const -> const indirections
        for name, val in list(out.items()):
            if val in pending:
                out[name] = pending[val]
    return out


def script_runbook_scripts(text: str) -> dict[str, str]:
    return {
        m.group(1): m.group(2)
        for m in re.finditer(r"'([^']+)':\s*'([^']+\.(?:py|ts|js|sh|ps1))'", text)
    }


def collection_tuple_ids(index_text: str, marker: str, end_marker: str) -> set[str]:
    start = index_text.index(marker)
    end = index_text.index(end_marker, start)
    return set(re.findall(r"\[\s*'([^']+)'", index_text[start:end]))


def dispatch_region(index_text: str) -> str:
    """The execute-time if/else chain plus the early-return handlers."""
    start = index_text.index("if (runbookId === FNB_SYNC_PREREQUISITES_ID)")
    end = index_text.index("No dispatcher for runbookId")
    return index_text[start:end]


def dispatched_ids(region: str, index_text: str, consts: dict[str, str]) -> set[str]:
    ids: set[str] = set()

    # runbookId === 'id'  /  'id' === runbookId  (single or double quotes)
    for m in re.finditer(
        rf"runbookId\s*===?\s*{ID_LITERAL}", region
    ):
        ids.add(_lit(m))
    for m in re.finditer(
        rf"{ID_LITERAL}\s*===?\s*runbookId", region
    ):
        ids.add(_lit(m))
    # runbookId === SOME_CONST / SOME_CONST === runbookId
    for name in re.findall(r"runbookId\s*===\s*([A-Za-z_][A-Za-z0-9_]*)", region):
        if name in consts:
            ids.add(consts[name])
    for name in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*===\s*runbookId", region):
        if name in consts:
            ids.add(consts[name])
    # COLLECTION.has(runbookId) / COLLECTION.includes(runbookId)
    for coll in set(
        re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\.(?:has|includes)\(runbookId\)", region)
    ):
        for m in re.finditer(rf"{coll}\s*=\s*new Set\(\[([^\]]+)\]", index_text):
            for name in re.findall(r"([A-Za-z_][A-Za-z0-9_]+)", m.group(1)):
                if name in consts:
                    ids.add(consts[name])
        for m in re.finditer(rf"{coll}\s*=\s*\[([^\]]+)\]", index_text):
            ids.update(re.findall(r"'([^']+)'", m.group(1)))

    if "PIPELINE_PROJECT_INDEX_RUNBOOKS.some" in region:
        ids.update(PIPELINE_INDEX_IDS)
    if "GLOBALPI_OUTBOUND_SPECS.some" in region:
        ids.update(GLOBALPI_IDS)
    if "lookupGodmodeRunbook(runbookId)" in region:
        ids.update(GODMODE_IDS)
    # Predicate-dispatched families: resolve the consts they test.
    if "isEmergencyPayrollRunbookId(runbookId)" in region:
        for name in (
            "EMERGENCY_PAYROLL_NEW_RUN_T0_RUNBOOK_ID",
            "EMERGENCY_PAYROLL_OVERRIDE_BATCH_RUNBOOK_ID",
            "EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID",
            "CRM_INITIATED_PAYROLL_RUNBOOK_ID",
        ):
            if name in consts:
                ids.add(consts[name])
        ids.add("<pattern:RB-EMERGENCY-PAYROLL-MORGAN_US_CA-*>")
        ids.add("<pattern:RB-EMERGENCY-PAYROLL-ZA_STANDARD-*>")
    if "isIngressWaveRunbookId(runbookId)" in region:
        ids.add("<pattern:RB-INGRESS-WAVE*-PARALLEL30-*>")
    return ids


def copied_sources(dockerfile: str, manifest: str) -> list[str]:
    sources: list[str] = []
    for line in re.findall(r"^\s*COPY\s+(.+?)\s*$", dockerfile, re.MULTILINE):
        tokens = [t for t in line.split() if not t.startswith("--")]
        if len(tokens) >= 2:
            sources.extend(t.replace("\\", "/") for t in tokens[:-1])
    for line in manifest.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            dst = line.split("|")[-1].strip().replace("\\", "/")
            if dst:
                sources.append(dst)
    return sources


def covered_by_image(handler: str, sources: list[str]) -> bool:
    for src in sources:
        if src == handler:
            return True
        if src.endswith("/") and handler.startswith(src):
            return True
        if not src.endswith("/") and handler.startswith(src.rstrip("/") + "/"):
            return True
    return False


def registered_ids(index_text: str, consts: dict[str, str], scripts: dict[str, str]) -> dict[str, str]:
    """runbookId -> source tag, from registration declarations in index.ts."""
    reg: dict[str, str] = {}
    for m in re.finditer(rf"runbookId:\s*{ID_LITERAL}", index_text):
        v = _lit(m)
        if plausible_id(v):
            reg.setdefault(v, "index-literal")
    for m in re.finditer(r"runbookId:\s*([A-Za-z_][A-Za-z0-9_]*)\b", index_text):
        name = m.group(1)
        if name in consts:
            reg.setdefault(consts[name], f"index-const:{name}")
    for rid in PENDING_IDS | PIPELINE_INDEX_IDS | GLOBALPI_IDS | GODMODE_IDS:
        reg.setdefault(rid, "index-collection")
    for rid in scripts:
        reg.setdefault(rid, "SCRIPT_RUNBOOK_SCRIPTS")
    return reg


def is_inert_registration(entry: dict) -> bool:
    return (
        entry.get("implementationStatus")
        in ("PENDING", "AUTHORED_INERT", "BLOCKED_IMPLEMENTATION_NOT_BUILT")
        or entry.get("executionPath") == "registration-only"
        or entry.get("executable") is False
        or entry.get("disabledForExecution") is True
    )


def main() -> int:
    global PIPELINE_INDEX_IDS, PENDING_IDS, GLOBALPI_IDS, GODMODE_IDS
    texts = load_sources()
    index_text = texts[INDEX]
    consts = const_literals(texts)
    scripts = script_runbook_scripts(texts[REGISTRY_TS])
    PIPELINE_INDEX_IDS = collection_tuple_ids(
        index_text, "const PIPELINE_PROJECT_INDEX_RUNBOOKS", "function isEmergencyPayrollRunbookId"
    )
    PENDING_IDS = collection_tuple_ids(
        index_text, "const PENDING_SPEC_RUNBOOKS", "const pendingBoundarySentinel"
    )
    GLOBALPI_IDS = set(
        re.findall(rf"runbookId:\s*{ID_LITERAL}", texts[GLOBALPI_TS])
    )
    # globalPi file uses both quote styles; normalize
    GLOBALPI_IDS = {
        (m.group(1) or m.group(2))
        for m in re.finditer(rf"runbookId:\s*{ID_LITERAL}", texts[GLOBALPI_TS])
    }
    gm_start = index_text.index("const GODMODE_EXECUTABLE_RUNBOOKS")
    gm_end = index_text.index("];", gm_start)
    GODMODE_IDS = {
        (m.group(1) or m.group(2))
        for m in re.finditer(rf"runbookId:\s*{ID_LITERAL}", index_text[gm_start:gm_end])
    }

    region = dispatch_region(index_text)
    dispatched = dispatched_ids(region, index_text, consts)
    dispatched.update(scripts.keys())

    registered = registered_ids(index_text, consts, scripts)

    snapshot_ids: set[str] = set()
    snapshot_entries: dict[str, dict] = {}
    if SNAPSHOT.exists():
        for entry in json.loads(SNAPSHOT.read_text(encoding="utf-8"))["runbooks"]:
            rid = entry.get("runbookId")
            if rid:
                snapshot_ids.add(rid)
                snapshot_entries[rid] = entry
                registered.setdefault(rid, "snapshot-only")

    sources = copied_sources(
        DOCKERFILE.read_text(encoding="utf-8", errors="replace"),
        PAYLOAD_MANIFEST.read_text(encoding="utf-8", errors="replace")
        if PAYLOAD_MANIFEST.exists()
        else "",
    )

    missing_dispatch: list[tuple[str, str, dict]] = []
    script_missing_repo: list[tuple[str, str]] = []
    script_not_in_image: list[tuple[str, str]] = []
    inert: list[str] = []
    snapshot_only: list[str] = []

    for rid in sorted(registered):
        src_tag = registered[rid]
        entry = snapshot_entries.get(rid, {})
        sp = scripts.get(rid) or entry.get("scriptPath")
        if sp:
            rel = sp.replace("\\", "/")
            candidates = [ROOT / rel, ROOT / "Tools" / "runbook-executor" / rel]
            if not any(c.exists() for c in candidates):
                script_missing_repo.append((rid, rel))
            elif rid in scripts and not covered_by_image(rel, sources):
                script_not_in_image.append((rid, rel))
        if rid in dispatched:
            continue
        if is_inert_registration(entry):
            inert.append(rid)
        else:
            missing_dispatch.append((rid, src_tag, entry))
        if src_tag == "snapshot-only":
            snapshot_only.append(rid)

    print(f"registered runbook ids (parsed+snapshot) : {len(registered)}")
    print(f"  from artifacts snapshot               : {len(snapshot_ids)}")
    print(f"  snapshot ids absent from index.ts    : {len(snapshot_only)}")
    print(f"dispatch-covered ids                   : {len(dispatched)}")
    print(f"explicitly inert (fail-closed)         : {len(inert)}")
    print(f"registered WITHOUT reachable handler   : {len(missing_dispatch)}")
    print(f"script handlers absent from repo       : {len(script_missing_repo)}")
    print(f"script handlers not copied to image    : {len(script_not_in_image)}")

    for rid in snapshot_only:
        print(f"\n  SNAPSHOT-ONLY (verify drift)  {rid}")
    for rid, tag, entry in missing_dispatch:
        print(
            f"\n  HANDLERLESS  {rid}  [{tag}]"
            f"  executable={entry.get('executable')}"
            f"  impl={entry.get('implementationStatus')}"
            f"  path={entry.get('executionPath')}"
            f"  disabled={entry.get('disabledForExecution')}"
            f"  spec={entry.get('specPath')}"
        )
    for rid, sp in script_missing_repo:
        print(f"\n  SCRIPT ABSENT FROM REPO  {rid} -> {sp}")
    for rid, sp in script_not_in_image:
        print(f"\n  SCRIPT NOT IN IMAGE      {rid} -> {sp}")

    print("\n  pattern-registered families dispatched by regex:")
    print("    RB-EMERGENCY-PAYROLL-MORGAN_US_CA-<ts>  -> dispatchEmergencyPayrollRunbook")
    print("    RB-EMERGENCY-PAYROLL-ZA_STANDARD-<ts>  -> dispatchEmergencyPayrollRunbook")
    print("    RB-INGRESS-WAVE<n>-PARALLEL30-<date>   -> dispatchIngressWaveRunbook")

    return 1 if (missing_dispatch or script_missing_repo or script_not_in_image or snapshot_only) else 0


if __name__ == "__main__":
    sys.exit(main())
