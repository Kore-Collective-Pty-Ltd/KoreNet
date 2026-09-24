"""Overdraft facilities schema — fabric (shared ledger / audit) mirror.

Applies the same overdraft system-of-record schema as
``v006_overdraft_facilities`` (which targets the ``crm`` DB) to the ``fabric``
logical database (``korenet_fabric`` — the shared ledger / audit store). The
DDL is reused *verbatim* from v006 so the schema stays a single source of
truth. On the fabric DB the conditional CRM foreign keys are simply skipped
(the ``crm_*`` tables do not live there), leaving the overdraft tables as an
independent ledger mirror.

Record/reporting layer only — no payment execution.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from . import v006_overdraft_facilities as _base

REVISION: str = "20260726000001_OverdraftFacilitiesFabric"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "fabric"
DESCRIPTION: str = (
    "Overdraft system-of-record mirror on the fabric (korenet_fabric) DB — "
    "same tables as v006; CRM FKs are skipped where the crm_* tables are absent."
)


def up() -> List[str]:
    return _base.up()


def down() -> List[str]:
    return _base.down()
