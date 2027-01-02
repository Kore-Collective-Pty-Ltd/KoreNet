"""Shadow-mode settlement → CRM payment projection for the CRM portal (READ-ONLY).

``korenet_crm`` is a separate database with its own ``crm_payments`` table. Its only
linkage to settlement is the push-based payroll status update already present in
``app.py``; there is no event subscription, scheduled pull or shared schema, so
customer-facing payment state can diverge from settlement state indefinitely.

This module makes that divergence *visible* without changing it:

- Settlement state is projected into the ``crm_payments_shadow`` shape, keyed by UETR.
- Live ``crm_payments`` is read only, and compared against the projection.
- Divergence is reported as ``korenet-settlement-errors`` events carrying a
  ``correlationId``. It is never corrected here.

Live CRM write-back stays disabled. :data:`LIVE_WRITE_BACK_ENABLED` is a statement of
the current authority position, not a switch: nothing in this module writes to any
database, and the only rendered SQL targets the shadow table (the renderer refuses any
other target). Enabling write-back is an owner decision and a separate, gated change.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Sequence

from korenet_infrastructure.reconciliation.payments_convergence import (
    CRM_PAYMENTS_READ_SQL,
    ERROR_TOPIC,
    LIVE_CRM_TABLE,
    SHADOW_CRM_TABLE,
    AsyncSqlCrmPaymentReader,
    CrmPaymentReader,
    LiveCrmWriteBlocked,
    PaymentStoreReader,
    ShadowCrmProjection,
    ShadowCrmRow,
    assert_read_only_sql,
    assert_shadow_target,
    build_shadow_projection,
    render_shadow_upsert,
)

log = logging.getLogger("crm-portal")

SOURCE = "crm-portal.shadow-payment-projection"

#: Shadow mode is the operating mode of this module, not a configurable one.
SHADOW_MODE = True

#: Live ``crm_payments`` write-back remains an owner decision. This module never writes.
LIVE_WRITE_BACK_ENABLED = False

__all__ = [
    "SHADOW_MODE",
    "LIVE_WRITE_BACK_ENABLED",
    "SHADOW_CRM_TABLE",
    "LIVE_CRM_TABLE",
    "LiveCrmWriteBlocked",
    "AsyncSqlCrmPaymentReader",
    "CRM_PAYMENTS_READ_SQL",
    "projection_status",
    "build_shadow_report",
    "shadow_upsert_plan",
]


def projection_status() -> dict[str, Any]:
    """The projection's operating posture, for the portal to surface honestly."""
    return {
        "shadowMode": SHADOW_MODE,
        "liveWriteBackEnabled": LIVE_WRITE_BACK_ENABLED,
        "targetTable": SHADOW_CRM_TABLE,
        "liveCrmTable": LIVE_CRM_TABLE,
        "liveCrmWritten": False,
        "keyedBy": "uetr",
        "errorTopic": ERROR_TOPIC,
        "readOnlySql": assert_read_only_sql(CRM_PAYMENTS_READ_SQL),
        "writeBackAuthority": "owner-decision",
    }


def shadow_upsert_plan(
    rows: Sequence[ShadowCrmRow],
    *,
    target_table: str = SHADOW_CRM_TABLE,
    correlation_id: str | None = None,
) -> list[tuple[str, tuple]]:
    """Render the upserts that WOULD materialise the projection. Never executed.

    Raises :class:`LiveCrmWriteBlocked` for any target other than the shadow table.
    """
    assert_shadow_target(target_table)
    return render_shadow_upsert(
        rows, target_table=target_table, correlation_id=correlation_id
    )


def build_shadow_report(
    settlement_reader: PaymentStoreReader,
    crm_reader: CrmPaymentReader,
    *,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    """Build the shadow projection report: summary, drift events and the dry-run plan.

    Returns the constructed events rather than publishing them; the caller decides
    where they go. Nothing is written to ``crm_payments`` or ``crm_payments_shadow``.
    """
    cid = correlation_id or str(uuid.uuid4())
    projection: ShadowCrmProjection = build_shadow_projection(
        settlement_reader, crm_reader, correlation_id=cid
    )

    summary = projection.summary_event(cid)
    drift_events = projection.to_events(cid)
    plan = shadow_upsert_plan(projection.rows, correlation_id=cid)

    log.info(
        json.dumps(
            {
                "event": "crm.shadow_projection.completed",
                "correlationId": cid,
                "severity": "HIGH" if projection.drift else "INFO",
                "source": SOURCE,
                "timestamp": summary["timestampUtc"],
                "shadowMode": SHADOW_MODE,
                "liveWriteBackEnabled": LIVE_WRITE_BACK_ENABLED,
                "liveCrmWritten": False,
                "projectedRows": len(projection.rows),
                "matched": projection.matched,
                "driftCount": len(projection.drift),
                "matchesLiveCrm": projection.matches_live_crm,
            },
            sort_keys=True,
        )
    )

    return {
        "correlationId": cid,
        "status": projection_status(),
        "summaryEvent": summary,
        "driftEvents": drift_events,
        "plannedShadowUpserts": len(plan),
        "matchesLiveCrm": projection.matches_live_crm,
        "matchRate": str(projection.match_rate),
        "driftCount": len(projection.drift),
    }
