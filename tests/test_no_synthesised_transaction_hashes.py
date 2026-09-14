"""A transaction hash must come from a chain, not from us.

No settlement hash this estate has produced has ever reached KoreChain, yet the
estate is full of values named ``tx_hash`` that look exactly like receipts. They
are HMACs, SHA-256 digests, random UUIDs and literal strings. A synthesised hash
is indistinguishable downstream from a real one, which is why nobody noticed
that settlement anchoring has never worked.

An earlier version of this docstring said the chain had produced 744,479 blocks
"containing zero transactions". That was wrong, and worth recording because of
how it was reached: seven blocks were sampled out of 744,479 on a Clique chain
that mines mostly-empty blocks. The chain does carry transactions - token
deployments, mints and burns around blocks 237k-260k. What is true, and what
this guard exists for, is narrower and was established by looking the hashes up
BY HASH rather than by sampling: the settlement hashes are absent from the chain
because they were never submitted to it.

The anchoring contract already says this plainly - "Returning null means the
anchor did not land, callers fail closed and must never synthesise a hash in its
place" - and ``EconomicFinalityService`` honours it, refusing to record an
unanchored proof as anchored. This test enforces the same rule everywhere else,
because the services that bypass that path are the ones that misled us.

Detection targets the ASSIGNMENT, not the mention: a value flowing into a
tx-hash-shaped name from a local computation. Reading a hash out of a chain
response is the correct pattern and is not flagged.

The estate starts with a large known set, so this is a ratchet against
``synthesised_tx_hash_baseline.txt``: a new synthesis fails the build, and
removing one requires deleting its line.

Regenerate after fixing a path::

    python tests/test_no_synthesised_transaction_hashes.py --update-baseline
"""

from __future__ import annotations

import ast
import json
import logging
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = Path(__file__).with_name("synthesised_tx_hash_baseline.txt")

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "obj",
    "bin",
    "__pycache__",
    "dist",
    "build",
    "site-packages",
    "tests",
    "test",
}

# A name that a reader will take to mean "a transaction on a chain".
_TARGET = r"(?:tx_?hash|transaction_?hash|txid|tx_id|blockchain_tx\w*|chain_tx\w*|anchor_?tx\w*)"

# Each pattern matches a synthesised value being assigned into such a name.
_SYNTHETIC: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "random",
        re.compile(
            rf"(?i)\b{_TARGET}\s*=\s*[^=\n]{{0,60}}?(uuid4\(\)|token_hex|urandom|GenerateSecureHex|RandomNumberGenerator)"
        ),
    ),
    (
        "digest",
        re.compile(
            rf"(?i)\b{_TARGET}\s*=\s*[^=\n]{{0,60}}?(hashlib\.sha256|hashlib\.sha512|HMACSHA256|hmac\.new|SHA256\.Create|ComputeHash)"
        ),
    ),
    (
        "local-generator",
        re.compile(rf"(?i)\b{_TARGET}\s*=\s*generate_(?:transaction|tx)_hash\s*\("),
    ),
    (
        "literal-fallback",
        re.compile(
            rf'(?i)\b{_TARGET}\s*=\s*[^=\n]{{0,60}}?\.get\(\s*["\'][^"\']+["\']\s*,\s*["\'][A-Za-z0-9_\- ]{{4,}}["\']\s*\)'
        ),
    ),
)

# Reading a hash back from a real chain call is the correct pattern.
_REAL_SOURCE = re.compile(
    r"(?i)(send_raw_transaction|sendRawTransaction|eth_sendTransaction|eth_sendRawTransaction|"
    r"wait_for_transaction_receipt|getTransactionReceipt|SubmitAnchorAsync)"
)


def _is_excluded_dir(name: str) -> bool:
    return name in EXCLUDED_DIRS or name.startswith(".") or name.startswith("_")


def _source_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not _is_excluded_dir(d)]
        for fn in filenames:
            if fn.endswith((".py", ".cs", ".ts", ".js")):
                yield Path(dirpath) / fn


def _strip_comment(line: str) -> str:
    """Drop trailing comments so commented-out code is not counted as live."""
    for marker in ("#", "//"):
        idx = line.find(marker)
        if idx != -1:
            line = line[:idx]
    return line


def find_synthesised(root: Path) -> dict[str, str]:
    """Map ``path::line`` -> kind, for each synthesised transaction hash."""
    findings: dict[str, str] = {}
    for path in _source_files(root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if not re.search(r"(?i)tx_?hash|transaction_?hash|txid|tx_id", text):
            continue

        rel = path.relative_to(root).as_posix()
        for lineno, raw in enumerate(text.splitlines(), 1):
            line = _strip_comment(raw).strip()
            if not line or line.startswith(("*", '"""', "'''")):
                continue
            # A hash taken from a chain response on the same line is legitimate.
            if _REAL_SOURCE.search(line):
                continue
            for kind, pattern in _SYNTHETIC:
                if pattern.search(line):
                    findings[f"{rel}::{lineno}"] = kind
                    break
    return findings


def _read_baseline() -> set[str]:
    if not BASELINE_PATH.exists():
        return set()
    return {
        line.split("  ")[0].strip()
        for line in BASELINE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def test_no_new_synthesised_transaction_hash() -> None:
    current = find_synthesised(REPO_ROOT)
    new = sorted(set(current) - _read_baseline())
    assert not new, (
        f"{len(new)} synthesised transaction hash(es) not in the baseline. A hash "
        "that did not come from a chain must never be stored in a field named like "
        "a chain transaction - downstream cannot tell the difference. Take the value "
        "from the chain receipt, or name it integrity_digest:\n  "
        + "\n  ".join(f"{k} ({current[k]})" for k in new)
    )


def test_tpm_constructor_refuses_before_registry_or_certificate_side_effects(
    caplog,
) -> None:
    source = REPO_ROOT / "generate_tpm_registration_certificates.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    assert not any(
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Attribute)
        and node.value.func.attr in {"mkdir", "makedirs"}
        for node in tree.body
    )
    constructor_class = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "TPMBondData"
    )
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    isolated = ast.Module(body=[constructor_class, main], type_ignores=[])
    namespace = {"logger": logging.getLogger("tpm-containment-test"), "json": json}
    exec(compile(isolated, str(source), "exec"), namespace)
    for entrypoint in ("TPMBondData", "main"):
        try:
            namespace[entrypoint]()
        except RuntimeError as error:
            assert "TPM_REGISTRATION_EVIDENCE_UNVERIFIED" in str(error)
        else:
            raise AssertionError("Unverified certificate generation must be refused")
    event = json.loads(caplog.records[-1].message)
    assert event["eventType"] == "certificate.generation.rejected"
    assert event["correlationId"] == event["causationId"]
    assert event["timestampUtc"]
    assert event["severity"] == "HIGH"


def test_korechain_unverified_mutations_use_fail_closed_resolver() -> None:
    controller = (
        REPO_ROOT / "KoreNet.API/Controllers/KoreChainController.cs"
    ).read_text()
    resolver = (
        REPO_ROOT / "KoreNet.API/Services/ProductionEndpointResolver.cs"
    ).read_text()
    assert (
        'return FailClosed(operation, serviceName, "no-matching-handler");' in resolver
    )
    assert "StatusCode = 501" in resolver
    assert "success = false" in resolver
    operations = {
        "SettlementInitiate": "settlement/initiate",
        "SettlementFinalize": "settlement/finalize",
        "AtomicSwapInitiate": "atomicswap/initiate",
        "AtomicSwapComplete": "atomicswap/complete",
        "AtomicSwapRefund": "atomicswap/refund",
    }
    for method, operation in operations.items():
        assert f'case "{operation}":' not in resolver
        assert re.search(
            rf'\[HttpPost\("{re.escape(operation)}"\)\]\s*'
            rf"public IActionResult {method}\(\[FromBody\] object request\)\s*"
            rf'=> ProductionEndpointHelper.Resolve\(this, "{re.escape(operation)}"\);',
            controller,
        ), method


def test_baseline_has_no_stale_entries() -> None:
    current = find_synthesised(REPO_ROOT)
    stale = sorted(_read_baseline() - set(current))
    assert not stale, (
        f"{len(stale)} baseline entry/entries no longer match. Remove them so the "
        "baseline keeps shrinking:\n  " + "\n  ".join(stale)
    )


def test_detector_separates_real_from_synthetic(tmp_path: Path) -> None:
    """Anchored on a synthetic probe, so fixing the last real site cannot blind it."""
    probe = tmp_path / "probe"
    probe.mkdir()
    (probe / "sample.py").write_text(
        "import hashlib, uuid\n"
        "def synthesise_random():\n"
        '    tx_hash = f"0x{uuid.uuid4().hex[:64]}"\n'
        "    return tx_hash\n"
        "def synthesise_digest(payload):\n"
        "    transaction_hash = hashlib.sha256(payload).hexdigest()\n"
        "    return transaction_hash\n"
        "def take_from_chain(w3, signed):\n"
        "    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)\n"
        "    return tx_hash\n"
        "def read_receipt(response):\n"
        '    tx_hash = response["result"]["transactionHash"]\n'
        "    return tx_hash\n",
        encoding="utf-8",
    )

    found = find_synthesised(probe)
    lines = {int(k.split("::")[1]) for k in found}

    assert 3 in lines, "a random uuid formatted as a tx hash was not detected"
    assert 6 in lines, "a sha256 digest stored as a transaction hash was not detected"
    assert 9 not in lines, "a hash returned by send_raw_transaction was wrongly flagged"
    assert 12 not in lines, "a hash read from a chain response was wrongly flagged"


def test_commented_out_code_is_not_counted(tmp_path: Path) -> None:
    probe = tmp_path / "probe"
    probe.mkdir()
    (probe / "sample.py").write_text(
        "import uuid\n"
        '# tx_hash = f"0x{uuid.uuid4().hex[:64]}"\n'
        "def live():\n"
        "    return None\n",
        encoding="utf-8",
    )
    assert not find_synthesised(probe), "a commented-out line was counted as live code"


def _update_baseline() -> None:
    findings = find_synthesised(REPO_ROOT)
    lines = [
        "# Synthesised transaction hashes: values that look like a chain receipt but",
        "# were computed locally. Ratchet - this list may shrink, never grow.",
        f"# {len(findings)} entries.",
    ]
    lines += [f"{key}  {findings[key]}" for key in sorted(findings)]
    BASELINE_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(findings)} entries to {BASELINE_PATH}")


if __name__ == "__main__":
    if "--update-baseline" in sys.argv:
        _update_baseline()
    else:
        found = find_synthesised(REPO_ROOT)
        print(f"{len(found)} synthesised transaction hashes")
        by_kind: dict[str, int] = {}
        for kind in found.values():
            by_kind[kind] = by_kind.get(kind, 0) + 1
        for kind, n in sorted(by_kind.items(), key=lambda kv: -kv[1]):
            print(f"   {kind:18} {n}")
