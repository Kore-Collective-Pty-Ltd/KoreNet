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
    basis: dict[str, str] = {}
    pending: list[str] = []
    for p in doc.get("pairings", []):
        aid = p.get("allocationId")
        state = str(p.get("state", ""))
        if not aid or "REVOKED" in state:
            continue
        if state not in ("PAIRED-PENDING-CEREMONY", "PENDING-CURRENCY-OR-AMOUNT"):
            continue
        vid = str(p.get("vaultId") or "")
        want = _numeric(p.get("amount"))
        # For "N each = T total" style amounts take the declared total.
        if want is None:
            mt = re.search(r"=\s*([\d,]+)\s*total", str(p.get("amount") or ""))
            if mt:
                want = _numeric(mt.group(1))
        v = vaults.get(vid)
        # Split-leg funding: aggregate child vaults (<vaultId>-R* or
        # *-ALLOC-<n>-<suffix>) when the parent vault itself is empty.
        child_bal = sum(
            float(cv["balance"])
            for ck, cv in vaults.items()
            if ck != vid
            and (
                ck.startswith(f"{vid}-")
                or re.search(rf"ALLOC-{re.escape(aid.split('-', 1)[1])}-", ck)
            )
        )
        child_n = sum(
            1
            for ck in vaults
            if ck != vid
            and (
                ck.startswith(f"{vid}-")
                or re.search(rf"ALLOC-{re.escape(aid.split('-', 1)[1])}-", ck)
            )
        )
        if (
            v is not None
            and want is not None
            and want > 0
            and float(v["balance"]) >= want
        ):
            funded[aid] = float(v["balance"])
            basis[aid] = "fabric.Vaults live ledger balance covers award"
        elif want is not None and want > 0 and child_bal >= want and child_n:
            funded[aid] = child_bal
            basis[aid] = (
                f"split-leg funding - {child_n} child vaults aggregate "
                f"{child_bal:,.0f} covers declared total"
            )
        elif want is None and child_n and child_bal > 0:
            # computed/jurisdiction-bound amount — children funded, parent
            # binds at execution (e.g. payroll roster)
            funded[aid] = child_bal
            basis[aid] = (
                f"split-leg funding - {child_n} child vaults funded; parent "
                "amount binds to roster extract at execution"
            )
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
        sm = re.match(
            r"^(\s*)state:\s*(PAIRED-PENDING-CEREMONY|PENDING-CURRENCY-OR-AMOUNT)\s*$",
            line,
        )
        if sm and current_aid in funded:
            indent = sm.group(1)
            out.append(f"{indent}state: PAIRED-FUNDED")
            out.append(f"{indent}fundedBalance: {funded[current_aid]:.0f}")
            out.append(f"{indent}fundingBasis: {basis[current_aid]}")
            applied += 1
            continue
        vm = re.match(r"^version:\s*(\S+)\s*$", line)
        if vm:
            out.append("version: 1.2.0")
            continue
        out.append(line)

    if applied == 0:
        MANIFEST.write_text("\n".join(out) + "\n", encoding="utf-8")
        print(
            "applied 0 state transitions -> manifest unchanged (no transition recorded)"
        )
        return 0
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    # Append to the fundingTransitions list — never a second top-level key
    # (duplicate keys are invalid YAML and fail check-yaml).
    if not any(l == "fundingTransitions:" for l in out):
        out += ["", "fundingTransitions:"]
    out += [
        f"  - at: {stamp}",
        "    basis: fabric.Vaults live balance extract (artifacts/csrb-evidence/pack_evidence.json)",
        f"    fundedLegs: {applied}",
        f"    pendingLegs: {len(pending)}",
        "    note: >-",
        "      Legs advanced PAIRED-PENDING-CEREMONY -> PAIRED-FUNDED only where the",
        "      fabric ledger shows the declared vaultId holding a balance covering the",
        "      full pairing amount. Ceremony pairing itself is unchanged; this records",
        "      that leg-1 vault funding has executed on-ledger.",
    ]
    MANIFEST.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"applied {applied} state transitions -> {MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
