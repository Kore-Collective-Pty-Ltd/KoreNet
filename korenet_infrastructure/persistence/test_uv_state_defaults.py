# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Regression tests: absence of evidence must never read as settlement.

Guards the session-3 remediation — UV/sync ledger defaults, portal-status
mapping and seed rows must fail closed to PENDING/AVAILABLE, never SETTLED
or SPENDABLE, unless a caller explicitly supplies an evidence-backed state.
"""

import inspect
import re
from pathlib import Path

import pytest

from korenet_infrastructure.persistence import sync_ledger_schema, uetr_uv_koreid_store
from korenet_infrastructure import uetr_search


PERSISTENCE_DIR = Path(__file__).resolve().parent


class TestPortalStatusMapping:
    @pytest.mark.parametrize("status", ["POSTED", "COMPLETE", "COMPLETED", "posted", "completed"])
    def test_posted_maps_to_available_not_settled(self, status):
        # A ledger post is not beneficiary-credit evidence.
        assert uetr_uv_koreid_store.map_portal_status_to_uv_state(status) == "AVAILABLE"

    # W18-UPSTREAM-FAB: NOT_POSTED / NOT_EVIDENCED assert the *absence* of a
    # ledger post — they must fail closed to PENDING, never AVAILABLE.
    @pytest.mark.parametrize("status", ["NOT_POSTED", "NOT_EVIDENCED", "IN_PROGRESS", "PROCESSING", "QUEUED", "", None])
    def test_unknown_or_inflight_maps_to_pending(self, status):
        assert uetr_uv_koreid_store.map_portal_status_to_uv_state(status or "") == "PENDING"

    def test_explicit_settled_still_passes_through(self):
        # SETTLED remains a valid UV state — it must be *written* explicitly by
        # an evidence-backed transition, which the defaults/tests below enforce.
        assert uetr_uv_koreid_store.map_portal_status_to_uv_state("SETTLED") == "SETTLED"


class TestPersistDefaults:
    def test_persist_payment_bundle_defaults_are_not_settled(self):
        sig = inspect.signature(uetr_uv_koreid_store.persist_payment_bundle)
        assert sig.parameters["uv_state"].default == "PENDING"
        assert sig.parameters["core_status"].default == "RECORDED"

    def test_persist_uetr_uv_bundle_defaults_are_not_settled(self):
        sig = inspect.signature(uetr_search.persist_uetr_uv_bundle)
        assert sig.parameters["uv_state"].default == "PENDING"
        assert sig.parameters["core_status"].default == "RECORDED"


class TestSeedStatements:
    def test_uv_sync_ledger_seeds_are_pending(self):
        statements = sync_ledger_schema.seed_service_sync_gates_sql("svc-under-test")
        uv_inserts = [
            (sql, params) for sql, params in statements
            if "uv_sync_ledger" in sql and "INSERT" in sql.upper()
        ]
        assert uv_inserts, "expected uv_sync_ledger seed inserts"
        for sql, _params in uv_inserts:
            assert "'SETTLED'" not in sql
            # W20-BOOL: seeds now write 'UNVERIFIED' (was 'PENDING') — both
            # are non-final fail-closed labels; SETTLED remains forbidden.
            assert "'UNVERIFIED'" in sql


class TestSchemaDefaults:
    """Source-level guard: no schema may default settlement state to SETTLED/SPENDABLE."""

    # W18-UPSTREAM-FAB: pg_database.py is a stub with no uv_sync_ledger DDL —
    # the schema lives in sync_ledger_schema.py / sql_database.py only.
    @pytest.mark.parametrize("filename", [
        "sync_ledger_schema.py",
        "sql_database.py",
    ])
    def test_no_settled_default_on_uv_sync_ledger(self, filename):
        text = (PERSISTENCE_DIR / filename).read_text(encoding="utf-8")
        # Locate the CREATE TABLE block for uv_sync_ledger specifically —
        # W20-BOOL added ALTER/upgrade blocks that also mention
        # current_state and would false-positive a bare substring scan.
        m = re.search(
            r"CREATE TABLE\s+(?:\{?s\}\.|N?'|\w+\.)?uv_sync_ledger\s*\((.{0,2000})",
            text,
            re.IGNORECASE | re.DOTALL,
        )
        assert m, f"no uv_sync_ledger CREATE TABLE block in {filename}"
        block = m.group(1)
        create_idx = block.find("current_state")
        default_idx = block.find("DEFAULT", create_idx)
        assert default_idx != -1
        assert "'PENDING'" in block[default_idx:default_idx + 40]
        assert "'SETTLED'" not in block[default_idx:default_idx + 40]
