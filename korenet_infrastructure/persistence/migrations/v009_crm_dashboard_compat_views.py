"""CRM dashboard compatibility views — map real ``crm_*`` tables to the names
the KoreNet tools dashboard endpoints query.

The dashboard controller (``KoreNet.API/Controllers/KoreNetToolsController.cs``)
queries ``bank_accounts`` / ``cards`` / ``ncd_instruments`` / ``crm_entities``.
The CRM system-of-record stores that data under ``crm_``-prefixed names with
different column spellings, so the endpoints hit "undefined table" errors.
These views adapt the real tables to the shape the endpoints expect. On the
consolidated ``KoreNetProd`` Azure SQL database the former ``public.*`` /
``crm`` logical DB is the ``crm`` schema.

Each view is created defensively:

* skipped when its source table is absent (environments without the CRM schema);
* skipped when a **non-view** relation already owns the target name, so a real
  system-of-record table is never clobbered. ``overdraft_facilities`` is exactly
  that case — it is a real table owned by v006 and the overdraft-dashboard
  service, so it is deliberately NOT viewed here.

``CREATE OR ALTER VIEW`` must be the first statement in a T-SQL batch, so the
guarded path issues it through ``EXEC`` — keeping the source-absent skip and
the non-view-clobber protection.

Columns with no CRM source (``corridor``, ``sort_code``) are cast NULL rather
than derived, so no value is invented. Account numbers and IBANs are exposed
last-4 only.

Record/reporting layer only — no payment execution.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20260802000000_CrmDashboardCompatViews"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "crm"
TARGET_SCHEMA: str = "crm"
DESCRIPTION: str = (
    "Compatibility views (bank_accounts/cards/ncd_instruments/crm_entities) "
    "mapping the crm_* system-of-record tables to the column names the KoreNet "
    "tools dashboard endpoints query. Never replaces a non-view relation."
)

SCHEMA = TARGET_SCHEMA

# view name -> (source table, view body). ``{schema}`` is substituted at call
# time so the TARGET_SCHEMA override path (and v006-style reuse) keeps working.
_VIEWS: Tuple[Tuple[str, str, str], ...] = (
    (
        "bank_accounts",
        "crm_banking_accounts",
        """
        SELECT id,
               bank_name,
               bank_name                            AS account_name,
               ('****' + RIGHT(account_number, 4))  AS account_number_masked,
               CAST(NULL AS NVARCHAR(64))           AS sort_code,
               swift_bic,
               ('****' + RIGHT(iban, 4))            AS iban_masked,
               currency,
               balance,
               CAST(CASE WHEN status = 'active'
                         THEN 1 ELSE 0 END AS BIT)  AS is_active,
               CAST(NULL AS NVARCHAR(64))           AS corridor,
               account_type,
               updated_at                           AS last_activity_at
        FROM {schema}.crm_banking_accounts
        """,
    ),
    (
        "cards",
        "crm_cards",
        """
        SELECT id,
               card_type,
               status            AS card_status,
               currency,
               available_balance AS balance,
               credit_limit      AS limit_amount
        FROM {schema}.crm_cards
        """,
    ),
    (
        "ncd_instruments",
        "crm_instruments",
        """
        SELECT id,
               instrument_id AS instrument_code,
               issuer,
               currency,
               face_value,
               maturity_date,
               coupon_rate,
               status,
               CAST(NULL AS NUMERIC(20,2)) AS balance,
               updated_at    AS last_revalued_at
        FROM {schema}.crm_instruments
        WHERE instrument_type LIKE '%ncd%'
        """,
    ),
    (
        "crm_entities",
        "crm_contacts",
        """
        SELECT id,
               segment,
               status,
               country,
               total_payment_value_zar AS total_volume,
               updated_at              AS last_active_at
        FROM {schema}.crm_contacts
        """,
    ),
)

# T-SQL port of the former PostgreSQL anonymous-block guard: skip when the
# absent, skip when a non-view relation already owns the target name, else
# CREATE OR ALTER the view (issued via EXEC because CREATE VIEW must be the
# first statement in a batch).
_GUARDED_VIEW = """
IF OBJECT_ID(N'{schema}.{source}', 'U') IS NULL
    PRINT 'skip view {schema}.{name}: source table {schema}.{source} is absent';
ELSE IF OBJECT_ID(N'{schema}.{name}', 'V') IS NULL
    AND OBJECT_ID(N'{schema}.{name}') IS NOT NULL
    PRINT 'skip view {schema}.{name}: a non-view relation already owns that name';
ELSE
    EXEC(N'CREATE OR ALTER VIEW {schema}.{name} AS
{body}');
"""


def _render_guarded_view(name: str, source: str, body: str, schema: str) -> str:
    # Single quotes inside the EXEC'd dynamic SQL literal must be doubled.
    body_sql = body.strip().format(schema=schema).replace("'", "''")
    return _GUARDED_VIEW.format(
        schema=schema, name=name, source=source, body=body_sql
    ).strip()


def up() -> List[str]:
    schema = SCHEMA
    return [
        _render_guarded_view(name, source, body, schema)
        for name, source, body in _VIEWS
    ]


def down() -> List[str]:
    # Only ever drops relations that are views, so a real table sharing the
    # name (e.g. a future system-of-record) survives a downgrade.
    schema = SCHEMA
    return [
        f"IF OBJECT_ID(N'{schema}.{name}', 'V') IS NOT NULL DROP VIEW {schema}.{name}"
        for name, _, _ in reversed(_VIEWS)
    ]
