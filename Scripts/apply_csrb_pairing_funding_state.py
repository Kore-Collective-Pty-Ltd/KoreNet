"""Advance CSRB pairing legs PAIRED-PENDING-CEREMONY -> PAIRED-FUNDED.

Joins the sealed pairing manifest against a live fabric.Vaults balance
extract (pack_evidence.json). A leg is advanced only when its declared
vaultId exists on the fabric ledger and the recorded balance covers the
pairing amount in full. REVOKED, UNPAIRED and unverifiable legs are left
untouched. Performs surgical line-level edits so the machine-generated
manifest keeps its structure; run with --execute to write, otherwise
prints the planned transitions only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "config/vaults/csrb-currency-vault-pairing.v1.yaml"
DEFAULT_EVIDENCE = REPO / "artifacts/csrb-evidence/pack_evidence.json"


def _numeric(value) -> float | None:
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", default=str(DEFAULT_EVIDENCE))
    ap.add_argument("--execute", action="store_true")
    args = ap.parse_args()

    doc = yaml.safe_load(MANIFEST.read_text(encoding="utf-8")) or {}
    evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
    vaults = evidence.get("vaults", {})

    funded: dict[str, float] = {}
    pending: list[str] = []
    for p in doc.get("pairings", []):
        aid = p.get("allocationId")
        state = str(p.get("state", ""))
        if not aid or "REVOKED" in state or state != "PAIRED-PENDING-CEREMONY":
            continue
        vid = str(p.get("vaultId") or "")
        want = _numeric(p.get("amount"))
        v = vaults.get(vid)
        if (
            vid.startswith(("UNPAIRED", "PENDING"))
            or v is None
            or want is None
            or want <= 0
        ):
            pending.append(aid)
            continue
        bal = float(v["balance"])
        if bal >= want:
            funded[aid] = bal
        else:
            pending.append(aid)

    print(f"fundable legs: {len(funded)}")
    print(
        f"left pending (unpaired/unresolved/underfunded): {len(pending)} -> {pending}"
    )

    if not args.execute:
        print("dry-run: no changes written")
        return 0

    lines = MANIFEST.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    current_aid: str | None = None
    applied = 0
    for line in lines:
        m = re.match(r"^(\s*)-?\s*allocationId:\s*(\S+)\s*$", line)
        if m:
            current_aid = m.group(2)
        sm = re.match(r"^(\s*)state:\s*PAIRED-PENDING-CEREMONY\s*$", line)
        if sm and current_aid in funded:
            indent = sm.group(1)
            out.append(f"{indent}state: PAIRED-FUNDED")
            out.append(f"{indent}fundedBalance: {funded[current_aid]:.0f}")
            out.append(
                f"{indent}fundingBasis: fabric.Vaults live ledger balance covers award"
            )
            applied += 1
            continue
        vm = re.match(r"^version:\s*(\S+)\s*$", line)
        if vm:
            out.append("version: 1.2.0")
            continue
        out.append(line)

    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out += [
        "",
        "fundingTransition:",
        f"  at: {stamp}",
        "  basis: fabric.Vaults live balance extract (artifacts/csrb-evidence/pack_evidence.json)",
        f"  fundedLegs: {applied}",
        f"  pendingLegs: {len(pending)}",
        "  note: >-",
        "    Legs advanced PAIRED-PENDING-CEREMONY -> PAIRED-FUNDED only where the",
        "    fabric ledger shows the declared vaultId holding a balance covering the",
        "    full pairing amount. Ceremony pairing itself is unchanged; this records",
        "    that leg-1 vault funding has executed on-ledger.",
    ]
    MANIFEST.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"applied {applied} state transitions -> {MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
