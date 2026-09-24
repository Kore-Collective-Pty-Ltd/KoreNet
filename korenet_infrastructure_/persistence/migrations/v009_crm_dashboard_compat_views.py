"""CRM dashboard compatibility views — map real ``crm_*`` tables to the names
the KoreNet tools dashboard endpoints query.

The dashboard controller (``KoreNet.API/Controllers/KoreNetToolsController.cs``)
queries ``bank_accounts`` / ``cards`` / ``ncd_instruments`` / ``crm_entities``.
The CRM system-of-record stores that data under ``crm_``-prefixed names with
different column spellings, so the endpoints returned ``42P01 undefined_table``.
These views adapt the real tables to the shape the endpoints expect.

Each view is created defensively:

* skipped when its source table is absent (environments without the CRM schema);
* skipped when a **non-view** relation already owns the target name, so a real
  system-of-record table is never clobbered. ``overdraft_facilities`` is exactly
  that case — it is a real table owned by v006 and the overdraft-dashboard
  service, so it is deliberately NOT viewed here.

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
DESCRIPTION: str = (
    "Compatibility views (bank_accounts/cards/ncd_instruments/crm_entities) "
    "mapping the crm_* system-of-record tables to the column names the KoreNet "
    "tools dashboard endpoints query. Never replaces a non-view relation."
)

# view name -> (source table, view body)
_VIEWS: Tuple[Tuple[str, str, str], ...] = (
    (
        "bank_accounts",
        "crm_banking_accounts",
        """
        SELECT id,
               bank_name,
               bank_name                            AS account_name,
               ('****' || right(account_number, 4)) AS account_number_masked,
               NULL::text                           AS sort_code,
               swift_bic,
               ('****' || right(iban, 4))           AS iban_masked,
               currency,
               balance,
               (status = 'active')                  AS is_active,
               NULL::text                           AS corridor,
               account_type,
               updated_at                           AS last_activity_at
        FROM public.crm_banking_accounts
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
        FROM public.crm_cards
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
               NULL::numeric AS balance,
               updated_at    AS last_revalued_at
        FROM public.crm_instruments
        WHERE instrument_type ILIKE '%ncd%'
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
        FROM public.crm_contacts
        """,
    ),
)

_GUARDED_VIEW = """
DO $$
BEGIN
    IF to_regclass('public.{source}') IS NULL THEN
        RAISE NOTICE 'skip view public.{name}: source table public.{source} is absent';
    ELSIF EXISTS (
        SELECT 1 FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relname = '{name}' AND c.relkind <> 'v'
    ) THEN
        RAISE NOTICE 'skip view public.{name}: a non-view relation already owns that name';
    ELSE
        EXECUTE $v$
        CREATE OR REPLACE VIEW public.{name} AS
        {body}
        $v$;
    END IF;
END $$;
"""


def up() -> List[str]:
    return [
        _GUARDED_VIEW.format(name=name, source=source, body=body.strip()).strip()
        for name, source, body in _VIEWS
    ]


def down() -> List[str]:
    # Only ever drops relations that are views, so a real table sharing the
    # name (e.g. a future system-of-record) survives a downgrade.
    return [
        f"""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = '{name}' AND c.relkind = 'v'
            ) THEN
                EXECUTE 'DROP VIEW public.{name}';
            END IF;
        END $$;
        """.strip()
        for name, _, _ in reversed(_VIEWS)
    ]
