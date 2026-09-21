-- Records which settlement rows are superseded by an authoritative twin.
--
-- The estate wrote some payments twice: a complete VFC row carrying the UETR,
-- beneficiary and account number, and a degraded TT copy with those columns
-- NULL but the same amount, vault, GL account, settlement reference and
-- timestamps. Summing the table therefore counts those payments twice.
--
-- The linkage is recorded HERE rather than by editing the duplicate, because
-- changing a status or metadata on a financial row alters what that row claims
-- and cannot be cleanly undone. This table is purely additive: readers exclude
-- duplicates with an anti-join, nothing existing is touched, and reverting is
-- a DELETE from a control table rather than a financial correction.

CREATE SCHEMA IF NOT EXISTS kore_control;

CREATE TABLE IF NOT EXISTS kore_control.settlement_supersession (
    duplicate_id      uuid        PRIMARY KEY
                                  REFERENCES public.settlement_transactions (id),
    authoritative_id  uuid        NOT NULL
                                  REFERENCES public.settlement_transactions (id),
    uetr              text        NOT NULL,
    currency          text        NOT NULL,
    amount            numeric     NOT NULL,
    reason            text        NOT NULL,
    recorded_at_utc   timestamptz NOT NULL DEFAULT now(),
    recorded_by       text        NOT NULL,

    -- A row cannot supersede itself, and the authoritative row must not itself
    -- be recorded as a duplicate elsewhere -- that is enforced by the runbook,
    -- which refuses rather than building a supersession chain.
    CONSTRAINT supersession_distinct CHECK (duplicate_id <> authoritative_id)
);

CREATE INDEX IF NOT EXISTS idx_supersession_authoritative
    ON kore_control.settlement_supersession (authoritative_id);

COMMENT ON TABLE kore_control.settlement_supersession IS
    'Duplicate settlement rows and the authoritative row each defers to. '
    'Totals must anti-join this table; see RB-SETTLEMENT-SUPERSESSION-001.';
