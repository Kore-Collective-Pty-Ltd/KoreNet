"""Overdraft facilities schema — fabric (shared ledger / audit) mirror.

Applies the same overdraft system-of-record schema as
``v006_overdraft_facilities`` (which targets the ``crm`` schema) to the
``fabric`` schema of the consolidated ``KoreNetProd`` Azure SQL database —
the shared ledger / audit store. The DDL is reused *verbatim* from v006 via
``_base.up(schema=TARGET_SCHEMA)`` so the schema stays a single source of
truth. On the fabric schema the conditional CRM foreign keys are skipped
unless the ``crm.*`` tables exist (cross-schema FKs are legal in T-SQL),
leaving the overdraft tables as an independent ledger mirror.

Record/reporting layer only — no payment execution.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from . import v006_overdraft_facilities as _base

REVISION: str = "20260726000001_OverdraftFacilitiesFabric"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "fabric"
TARGET_SCHEMA: str = "fabric"
DESCRIPTION: str = (
    "Overdraft system-of-record mirror in the fabric schema — "
    "same tables as v006; CRM FKs are applied only where the "
    "crm.* tables are present."
)

SCHEMA = TARGET_SCHEMA


def up() -> List[str]:
    return _base.up(schema=TARGET_SCHEMA)


def down() -> List[str]:
    return _base.down(schema=TARGET_SCHEMA)
