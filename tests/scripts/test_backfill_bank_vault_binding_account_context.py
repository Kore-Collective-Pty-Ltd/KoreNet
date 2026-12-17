"""Retirement contract for the archived legacy scripts.

The former executable contract remains in Git history. Do not import or restore
archived financial tooling: it uses a retired persistence backend.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RETIRED_SCRIPTS = (
    "backfill_bank_vault_binding_account_context.py",
)


@pytest.mark.parametrize("filename", RETIRED_SCRIPTS)
def test_retired_script_is_not_available_for_active_execution(filename):
    assert not (ROOT / "Scripts" / filename).exists()
    assert (ROOT / "retired" / "pg-scripts" / filename).is_file()
