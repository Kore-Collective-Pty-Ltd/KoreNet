"""Convert the approved, hash-bound legacy script set to offline proposal adapters.

This development utility reads source as data, never imports it. Application
requires an explicit flag and retains byte-exact originals outside tracked output.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import re
import tokenize
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PILOT = "execute_bofa_treasury_100k_usd_mlg_iolta_journal_entry_t0.py"
MANIFEST = ROOT / "docs/omega-gap-matrix/REMAINING_INPUT_BLOCKERS.json"
FIELD_LINE = re.compile(r"^\s*(?:(?:self\.)?([A-Za-z_][A-Za-z_0-9]*)\s*(?::[^=]+)?=|[\"']([A-Za-z_][A-Za-z_0-9]*)[\"']\s*:)\s*(.*)$")
ALLOWED_FIELDS = frozenset({
    "amount", "amountusd", "amountzar", "amounteur", "amountgbp", "amountbtc", "transferamount",
    "currency", "sourceaccount", "sourceaccountholder", "destinationaccount", "destinationaccountholder",
    "beneficiary", "beneficiaryname", "beneficiaryaccount", "beneficiaryiban", "beneficiarybank",
    "beneficiaryswift", "beneficiarybic", "beneficiarycountry", "beneficiaryref", "sourcevaultid",
    "sourcevault", "destinationvault", "purpose", "reference", "settlementrail", "rail", "railtype",
    "settlementpolicy", "settlement", "valuedate", "corridor", "corridorcode", "journaltype",
    "name", "description",
})


def scalar_literal(expression: str) -> tuple[str, str] | None:
    try:
        tokens = []
        depth = 0
        for token in tokenize.generate_tokens(io.StringIO(expression).readline):
            if token.type in (tokenize.COMMENT, tokenize.NL):
                continue
            if depth == 0 and (token.type in (tokenize.NEWLINE, tokenize.ENDMARKER) or token.string == ","):
                break
            if token.string in ("(", "[", "{"):
                depth += 1
            elif token.string in (")", "]", "}"):
                if depth == 0:
                    break
                depth -= 1
            tokens.append(token)
        fragment = tokenize.untokenize(tokens).strip()
        node = ast.parse(fragment, mode="eval").body
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            value = node.value
            return "string", value
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return "numericLexeme", ast.get_source_segment(fragment, node)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)) and isinstance(node.operand, ast.Constant) and type(node.operand.value) in (int, float):
            return "numericLexeme", ast.get_source_segment(fragment, node)
    except (ValueError, SyntaxError, tokenize.TokenError, StopIteration):
        return None
    return None


def unresolved_reason(expression: str) -> str:
    try:
        node = ast.parse(expression.rstrip().removesuffix(","), mode="eval").body
    except SyntaxError:
        return "Incomplete or unsupported source syntax; inspect original source"
    reasons = {
        ast.Name: "Symbol reference; binding and value require source review",
        ast.Attribute: "Object attribute; runtime object value required",
        ast.Subscript: "Indexed lookup; source record and key context required",
        ast.Call: "Function call; not executed; verified result or reviewed input required",
        ast.JoinedStr: "Interpolated text; referenced values require review",
        ast.Dict: "Structured mapping; review fields together, not as one scalar",
        ast.List: "Structured sequence; review each record separately",
        ast.Tuple: "Structured sequence; review each record separately",
        ast.BinOp: "Computed expression; operands and calculation require review",
        ast.IfExp: "Conditional value; branch condition requires evidence",
        ast.Constant: "Null, boolean or unsupported literal; not a financial scalar",
    }
    return reasons.get(type(node), "Unsupported expression; explicit source review required")


def extract_definition(name: str, raw: bytes) -> dict:
    text = raw.decode("utf-8-sig")
    candidates = []
    unresolved = []
    lines = text.splitlines()
    for number, line in enumerate(lines, 1):
        match = FIELD_LINE.match(line)
        if not match:
            continue
        field = match.group(1) or match.group(2)
        normalized = field.replace("_", "").lower()
        if normalized not in ALLOWED_FIELDS:
            continue
        scalar = scalar_literal(match.group(3))
        if scalar is None and match.group(3).strip() == "(":
            scalar = scalar_literal("\n".join([match.group(3), *lines[number:number + 30]]))
        if scalar is None:
            unresolved.append({"field": field, "line": number, "reason": unresolved_reason(match.group(3))})
        else:
            kind, value = scalar
            candidates.append({"field": field, "line": number, "literalType": kind, "value": value,
                               "role": "UNCLASSIFIED_SOURCE_CANDIDATE"})
    return {"source": name, "sha256BeforeConversion": hashlib.sha256(raw).hexdigest(),
            "candidates": candidates, "unresolvedFields": unresolved}


def render_adapter(definition: dict) -> str:
    serialized = json.dumps(definition, ensure_ascii=True, separators=(",", ":"))
    return (
        '#!/usr/bin/env python3\n"""Offline proposal adapter; historical filename, no execution capability."""\n\n'
        'import json\nfrom offline_financial_proposal import build_proposal as _build_proposal, run_cli\n\n'
        f'DEFINITION = json.loads({serialized!r})\n\n'
        'def build_proposal(*, correlation_id: str, timestamp_utc: str):\n'
        '    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)\n\n'
        'def main(argv=None):\n    return run_cli(DEFINITION, argv)\n\n'
        'if __name__ == "__main__":\n    raise SystemExit(main())\n'
    )


def plan(manifest: dict, root: Path = ROOT) -> list[tuple[dict, bytes, bytes]]:
    planned = []
    seen = set()
    for entry in manifest["entries"]:
        name = entry["path"]
        if name in (PILOT, "_korenet_api_openapi.json"):
            continue
        if name in seen or Path(name).name != name or not name.endswith(".py"):
            raise ValueError("Manifest scope contains duplicate or non-root script paths")
        seen.add(name)
        raw = (root / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError(f"Source changed since reviewed manifest: {name}")
        definition = extract_definition(name, raw)
        if not definition["candidates"]:
            raise ValueError(f"No reviewable literal inputs extracted: {name}")
        adapter = render_adapter(definition).encode("utf-8")
        ast.parse(adapter)
        planned.append((definition, raw, adapter))
    return planned


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--refresh", action="store_true", help="Re-extract verified originals and refresh existing adapters")
    args = parser.parse_args()
    output = ROOT / "docs/omega-gap-matrix/OFFLINE_CONVERSION_RECEIPT.json"
    archive = ROOT / ".tmp/offline-proposal-originals"
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    prior = None
    current_sources = {}
    if args.refresh:
        prior_bytes = output.read_bytes()
        prior = json.loads(prior_bytes)
        planned = plan(manifest, archive)
        expected = {item[0]["source"] for item in planned}
        if len(prior["scripts"]) != len(expected) or {item["path"] for item in prior["scripts"]} != expected:
            raise ValueError("Receipt scope does not match approved source scope")
        for item in prior["scripts"]:
            current = (ROOT / item["path"]).read_bytes()
            if hashlib.sha256(current).hexdigest() != item["adapterSha256"]:
                raise ValueError("Adapter changed since conversion receipt; refusing overwrite")
            current_sources[item["path"]] = current
    else:
        planned = plan(manifest, ROOT)
    if not args.apply:
        print(json.dumps({"scripts": len(planned), "candidates": sum(len(item[0]["candidates"]) for item in planned),
                          "unresolvedFields": sum(len(item[0]["unresolvedFields"]) for item in planned),
                          "sourceModified": False}))
        return 0
    if output.exists() and not args.refresh:
        raise ValueError("Conversion receipt already exists; refusing overwrite")
    archive.mkdir(parents=True, exist_ok=True)
    if args.refresh:
        prior_path = archive / ("receipt-" + hashlib.sha256(prior_bytes).hexdigest() + ".json")
        if not prior_path.exists():
            with prior_path.open("xb") as stream:
                stream.write(prior_bytes)
        if prior_path.read_bytes() != prior_bytes:
            raise ValueError("Previous receipt backup differs")
    for definition, raw, _adapter in planned:
        backup = archive / definition["source"]
        if backup.exists():
            if backup.read_bytes() != raw:
                raise ValueError("Existing backup differs; refusing overwrite")
        else:
            with backup.open("xb") as stream:
                stream.write(raw)
        if backup.read_bytes() != raw:
            raise ValueError("Original-source backup verification failed")
    for definition, raw, _adapter in planned:
        if (ROOT / definition["source"]).read_bytes() != current_sources.get(definition["source"], raw):
            raise ValueError("Concurrent source change; no adapters written")
    def convert_one(item):
        definition, raw, adapter = item
        path = ROOT / definition["source"]
        if path.read_bytes() != current_sources.get(definition["source"], raw):
            raise ValueError(f"Concurrent source change: {definition['source']}")
        path.write_bytes(adapter)
        if path.read_bytes() != adapter:
            raise ValueError("Adapter write verification failed")
        return {
            "path": definition["source"],
            "sourceSha256": definition["sha256BeforeConversion"],
            "adapterSha256": hashlib.sha256(adapter).hexdigest(),
            "candidateCount": len(definition["candidates"]),
            "unresolvedFieldCount": len(definition["unresolvedFields"]),
        }

    with ThreadPoolExecutor(max_workers=8) as workers:
        receipt = list(workers.map(convert_one, planned))
    if args.refresh and output.read_bytes() != prior_bytes:
        raise ValueError("Receipt changed concurrently; inspect written adapters")
    with output.open("w" if args.refresh else "x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps({"mode": "OFFLINE_PROPOSAL_ONLY", "executionPerformed": False,
                                 "originalsLocation": ".tmp/offline-proposal-originals (local only)",
                                 "previousReceiptSha256": hashlib.sha256(prior_bytes).hexdigest() if prior else None,
                                 "scripts": receipt}, indent=2) + "\n")
    print(json.dumps({"converted": len(receipt), "executionPerformed": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())