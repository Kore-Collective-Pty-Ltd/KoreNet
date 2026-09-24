"""Mutation-check the KRPT vocabulary guard: both failure modes must trip it."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(".")
BANK = REPO / "config" / "banks" / "fnb.yaml"
GUARD = ["python", "Scripts/check_krpt_trigger_vocabularies.py"]


def run() -> int:
    return subprocess.run(GUARD, capture_output=True).returncode


original = BANK.read_bytes()
text = original.decode("utf-8")
eol = "\r\n" if "\r\n" in text else "\n"
anchor = re.search(r"(?m)^(\s*)krptTriggers:[ \t]*\r?\n", text)
assert anchor, "could not locate the krptTriggers block"
indent = anchor.group(1)
insert_at = anchor.end()

try:
    assert run() == 0, "guard should pass on a clean tree"
    print("  clean tree                      -> PASS (exit 0)")

    for label, entry in (
        ("registry value in a bank list ", '- "ACK.RECEIVED"'),
        ("escalation rule in a bank list", '- "event: LEDGER.POSTED"'),
    ):
        mutated = text[:insert_at] + f"{indent}  {entry}{eol}" + text[insert_at:]
        assert mutated != text
        BANK.write_bytes(mutated.encode("utf-8"))
        code = run()
        print("  %s  -> %s (exit %d)" % (label, "CAUGHT" if code else "MISSED", code))
        assert code != 0, f"{label} was not caught"
finally:
    BANK.write_bytes(original)
    print("  restored fnb.yaml               -> guard exit %d, bytes match %s"
          % (run(), BANK.read_bytes() == original))
