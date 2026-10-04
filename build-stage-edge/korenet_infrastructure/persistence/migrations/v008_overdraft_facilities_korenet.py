"""Overdraft facilities schema — korenet (main application) DB.

Applies the same overdraft system-of-record schema as
``v006_overdraft_facilities`` (which targets the ``crm`` DB) to the
``korenet`` logical database (the main KoreNet application DB reached via
``KORENET_PG_CONNECTION_STRING``). The DDL is reused *verbatim* from v006 so
the schema stays a single source of truth. Conditional CRM foreign keys are
skipped where the ``crm_*`` tables are absent.

NOTE: in the current deployment ``KORENET_PG_CONNECTION_STRING`` resolves to
the same physical database as the ``fabric`` target (``korenet_fabric``); the
DDL is idempotent (``CREATE TABLE IF NOT EXISTS``), so applying both logical
revisions is safe and documents that the overdraft schema is expected in both
logical targets even if/when they are split onto separate physical databases.

Record/reporting layer only — no payment execution.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from . import v006_overdraft_facilities as _base

REVISION: str = "20260726000002_OverdraftFacilitiesKorenet"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "korenet"
DESCRIPTION: str = (
    "Overdraft system-of-record on the korenet main DB "
    "(KORENET_PG_CONNECTION_STRING) — same tables as v006; CRM FKs skipped "
    "where the crm_* tables are absent."
)


def up() -> List[str]:
    return _base.up()


def down() -> List[str]:
    return _base.down()
