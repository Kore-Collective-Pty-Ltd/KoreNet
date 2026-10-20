"""Overdraft facilities schema — korenet (main application) logical target.

Applies the same overdraft system-of-record schema as
``v006_overdraft_facilities`` (which targets the ``crm`` schema) to the
``korenet`` logical database. PostgreSQL is retired: under the consolidated
``KoreNetProd`` Azure SQL database the ``korenet`` logical DB maps onto the
same physical schema as ``fabric`` — so ``TARGET_SCHEMA = "fabric"`` and the
DDL lands in ``fabric.*`` (idempotent, so applying alongside v007 is a
no-op). The DDL is reused *verbatim* from v006 via
``_base.up(schema=TARGET_SCHEMA)`` so the schema stays a single source of
truth. Conditional CRM foreign keys are applied only where the ``crm.*``
tables exist.

Record/reporting layer only — no payment execution.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from . import v006_overdraft_facilities as _base

REVISION: str = "20260726000002_OverdraftFacilitiesKorenet"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "korenet"
# The former ``korenet`` logical DB shared the physical database with
# ``fabric``; under KoreNetProd both map to the ``fabric`` schema.
TARGET_SCHEMA: str = "fabric"
DESCRIPTION: str = (
    "Overdraft system-of-record for the korenet main logical DB — "
    "mapped to the fabric schema on KoreNetProd; same tables as v006; "
    "CRM FKs applied only where the crm.* tables are present."
)

SCHEMA = TARGET_SCHEMA


def up() -> List[str]:
    return _base.up(schema=TARGET_SCHEMA)


def down() -> List[str]:
    return _base.down(schema=TARGET_SCHEMA)
