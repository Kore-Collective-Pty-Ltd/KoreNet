"""import_historical_deals.py is a retired PostgreSQL-era tool; KoreNetProd (Azure SQL) is authoritative.

The tool is kept for provenance only and must refuse to load, so it can never
write to a PostgreSQL target again.
"""

import importlib.util
from pathlib import Path

import pytest

TOOL = (
    Path(__file__).resolve().parents[1]
    / "retired/pg-ops-scripts/import_historical_deals.py"
)


def test_retired_tool_fails_closed_on_import():
    spec = importlib.util.spec_from_file_location("import_historical_deals", TOOL)
    module = importlib.util.module_from_spec(spec)
    with pytest.raises(RuntimeError, match="RETIRED: PostgreSQL-era tool"):
        spec.loader.exec_module(module)
