"""Find fabricated financial identifiers across the whole repo, any language.

Flags lines that MINT an identifier which reads as proof of a financial event
(tx hash, transaction/trade/payment/card id) from a random source rather than
from a backend response.

Read-only: prints findings, changes nothing.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Code\korenetnew")

EXTS = {".py", ".js", ".jsx", ".ts", ".tsx", ".cs", ".razor", ".html", ".cshtml", ".vue"}
SKIP_DIRS = {
    "node_modules", "__pycache__", ".git", "dist", "build", ".venv", "bin", "obj",
    "_publish", ".stubs", "package-lock.json",
}

# A random/derived source used to manufacture a value.
RANDOM_SRC = r"(os\.urandom|uuid4\(\)|uuid\.uuid4|randomUUID|Math\.random|secrets\.token|Guid\.NewGuid|RandomNumberGenerator|Random\(\))"

# The value being manufactured looks like financial proof.
FINANCIAL_ID = r"(tx_?hash|txn_?hash|transaction_?hash|tx_?id|txn_?id|transaction_?id|trade_?id|payment_?id|settlement_?id|card_?id|contract_?address|reference|uetr|confirmation)"

# Literal prefixes used in this repo for fabricated ids.
PREFIXED = r"[\"'`](0x|TXN-|TRD-|KORE-TXN-|KORE-CRD-|OPS-CONF-|MT910-|VD-|PAY-)"

line_re = re.compile(RANDOM_SRC, re.IGNORECASE)
fin_re = re.compile(FINANCIAL_ID, re.IGNORECASE)
prefix_re = re.compile(PREFIXED)


def scan(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []

    out: list[dict] = []
    for i, line in enumerate(text.splitlines(), start=1):
        if not line_re.search(line):
            continue
        names_financial = bool(fin_re.search(line))
        has_prefix = bool(prefix_re.search(line))
        if not (names_financial or has_prefix):
            continue
        out.append(
            {
                "file": str(path.relative_to(ROOT)).replace("\\", "/"),
                "line": i,
                "namesFinancialId": names_financial,
                "hasProofPrefix": has_prefix,
                "code": line.strip()[:160],
            }
        )
    return out


def main() -> int:
    findings: list[dict] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in EXTS:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        findings.extend(scan(path))

    findings.sort(key=lambda f: (not f["hasProofPrefix"], f["file"], f["line"]))
    by_file: dict[str, int] = {}
    for f in findings:
        by_file[f["file"]] = by_file.get(f["file"], 0) + 1

    print(json.dumps({"count": len(findings), "byFile": by_file, "findings": findings}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
