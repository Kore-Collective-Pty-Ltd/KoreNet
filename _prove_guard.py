"""Prove the fail-closed guard refuses and names the missing backend."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "services" / "shared"))
from fabricated_write_guard import unimplemented_write  # noqa: E402

payload, status = unimplemented_write(
    "treasury.transfer",
    "KoreTreasury / ULL settlement service",
    previously="EXECUTED with a minted KORE-TXN id",
)

assert status == 501, status
assert payload["status"] == "NOT_IMPLEMENTED"
assert payload["capability"] == "treasury.transfer"
assert "KoreTreasury" in payload["requiredBackend"]
assert "previouslyAsserted" in payload
assert "must not be used for reconciliation" in payload["warning"]

print("  status            :", status)
print("  status field      :", payload["status"])
print("  requiredBackend   :", payload["requiredBackend"])
print("  message           :", payload["message"])

try:
    unimplemented_write("", "backend")
except ValueError as exc:
    print("  empty capability  : refused ->", exc)
else:
    raise SystemExit("FAIL: empty capability was accepted")

print("\nguard behaves correctly")
