"""KoreNet SQL Server migrations — versioned, idempotent.

Each migration module exposes:
  * ``REVISION``        — unique migration id (timestamp-prefixed)
  * ``DOWN_REVISION``   — predecessor revision (None for the bootstrap)
  * ``DEPENDS_ON``      — list of other revisions that must apply first
  * ``TARGET_DATABASE`` — logical DB key (``"fabric"`` / ``"entities"`` / ...)
  * ``DESCRIPTION``     — human-readable summary
  * ``up()``            — list of T-SQL statements to apply forward
  * ``down()``          — list of T-SQL statements to roll back

Orchestrator: ``Scripts/orchestrate_migrations.py`` walks the registry in
dependency order, opens a pyodbc connection per target database, executes
each pending revision inside a transaction, and inserts a row into
``__ef_migrations_history`` so re-runs are idempotent.
"""

from __future__ import annotations

from typing import Any, Dict, List

from . import v001_bootstrap_history  # noqa: F401
from . import v002_add_entities_schema  # noqa: F401
from . import v003_add_citibank_ny_sovereign_backfill  # noqa: F401
from . import v004_fix_credit_lines_precision  # noqa: F401
from . import v005_transaction_party_references  # noqa: F401
from . import v006_overdraft_facilities  # noqa: F401
from . import v007_overdraft_facilities_fabric  # noqa: F401
from . import v008_overdraft_facilities_korenet  # noqa: F401
from . import v009_crm_dashboard_compat_views  # noqa: F401
from . import v010_bank_statements  # noqa: F401
from . import v011_mesh_memory_mirror  # noqa: F401

MIGRATIONS: List[Dict[str, Any]] = [
    {
        "revision": v001_bootstrap_history.REVISION,
        "down_revision": v001_bootstrap_history.DOWN_REVISION,
        "depends_on": v001_bootstrap_history.DEPENDS_ON,
        "target_database": v001_bootstrap_history.TARGET_DATABASE,
        "description": v001_bootstrap_history.DESCRIPTION,
        "module": v001_bootstrap_history,
    },
    {
        "revision": v002_add_entities_schema.REVISION,
        "down_revision": v002_add_entities_schema.DOWN_REVISION,
        "depends_on": v002_add_entities_schema.DEPENDS_ON,
        "target_database": v002_add_entities_schema.TARGET_DATABASE,
        "description": v002_add_entities_schema.DESCRIPTION,
        "module": v002_add_entities_schema,
    },
    {
        "revision": v003_add_citibank_ny_sovereign_backfill.REVISION,
        "down_revision": v003_add_citibank_ny_sovereign_backfill.DOWN_REVISION,
        "depends_on": v003_add_citibank_ny_sovereign_backfill.DEPENDS_ON,
        "target_database": v003_add_citibank_ny_sovereign_backfill.TARGET_DATABASE,
        "description": v003_add_citibank_ny_sovereign_backfill.DESCRIPTION,
        "module": v003_add_citibank_ny_sovereign_backfill,
    },
    {
        "revision": v004_fix_credit_lines_precision.REVISION,
        "down_revision": v004_fix_credit_lines_precision.DOWN_REVISION,
        "depends_on": v004_fix_credit_lines_precision.DEPENDS_ON,
        "target_database": v004_fix_credit_lines_precision.TARGET_DATABASE,
        "description": v004_fix_credit_lines_precision.DESCRIPTION,
        "module": v004_fix_credit_lines_precision,
    },
    {
        "revision": v005_transaction_party_references.REVISION,
        "down_revision": v005_transaction_party_references.DOWN_REVISION,
        "depends_on": v005_transaction_party_references.DEPENDS_ON,
        "target_database": v005_transaction_party_references.TARGET_DATABASE,
        "description": v005_transaction_party_references.DESCRIPTION,
        "module": v005_transaction_party_references,
    },
    {
        "revision": v006_overdraft_facilities.REVISION,
        "down_revision": v006_overdraft_facilities.DOWN_REVISION,
        "depends_on": v006_overdraft_facilities.DEPENDS_ON,
        "target_database": v006_overdraft_facilities.TARGET_DATABASE,
        "description": v006_overdraft_facilities.DESCRIPTION,
        "module": v006_overdraft_facilities,
    },
    {
        "revision": v007_overdraft_facilities_fabric.REVISION,
        "down_revision": v007_overdraft_facilities_fabric.DOWN_REVISION,
        "depends_on": v007_overdraft_facilities_fabric.DEPENDS_ON,
        "target_database": v007_overdraft_facilities_fabric.TARGET_DATABASE,
        "description": v007_overdraft_facilities_fabric.DESCRIPTION,
        "module": v007_overdraft_facilities_fabric,
    },
    {
        "revision": v008_overdraft_facilities_korenet.REVISION,
        "down_revision": v008_overdraft_facilities_korenet.DOWN_REVISION,
        "depends_on": v008_overdraft_facilities_korenet.DEPENDS_ON,
        "target_database": v008_overdraft_facilities_korenet.TARGET_DATABASE,
        "description": v008_overdraft_facilities_korenet.DESCRIPTION,
        "module": v008_overdraft_facilities_korenet,
    },
    {
        "revision": v009_crm_dashboard_compat_views.REVISION,
        "down_revision": v009_crm_dashboard_compat_views.DOWN_REVISION,
        "depends_on": v009_crm_dashboard_compat_views.DEPENDS_ON,
        "target_database": v009_crm_dashboard_compat_views.TARGET_DATABASE,
        "description": v009_crm_dashboard_compat_views.DESCRIPTION,
        "module": v009_crm_dashboard_compat_views,
    },
    {
        "revision": v010_bank_statements.REVISION,
        "down_revision": v010_bank_statements.DOWN_REVISION,
        "depends_on": v010_bank_statements.DEPENDS_ON,
        "target_database": v010_bank_statements.TARGET_DATABASE,
        "description": v010_bank_statements.DESCRIPTION,
        "module": v010_bank_statements,
    },
    {
        "revision": v011_mesh_memory_mirror.REVISION,
        "down_revision": v011_mesh_memory_mirror.DOWN_REVISION,
        "depends_on": v011_mesh_memory_mirror.DEPENDS_ON,
        "target_database": v011_mesh_memory_mirror.TARGET_DATABASE,
        "description": v011_mesh_memory_mirror.DESCRIPTION,
        "module": v011_mesh_memory_mirror,
    },
]


def list_migrations() -> List[Dict[str, Any]]:
    """Return the migration registry in declaration order."""
    return list(MIGRATIONS)


def topological_order() -> List[Dict[str, Any]]:
    """Return migrations sorted so each migration's dependencies precede it."""
    by_revision = {m["revision"]: m for m in MIGRATIONS}
    ordered: List[Dict[str, Any]] = []
    visited: set = set()
    visiting: set = set()

    def visit(rev: str) -> None:
        if rev in visited:
            return
        if rev in visiting:
            raise RuntimeError(f"Migration dependency cycle detected at revision {rev}")
        visiting.add(rev)
        m = by_revision[rev]
        for dep in m.get("depends_on") or []:
            if dep in by_revision:
                visit(dep)
        down = m.get("down_revision")
        if down and down in by_revision:
            visit(down)
        visiting.discard(rev)
        visited.add(rev)
        ordered.append(m)

    for m in MIGRATIONS:
        visit(m["revision"])
    return ordered


__all__ = [
    "MIGRATIONS",
    "list_migrations",
    "topological_order",
]
