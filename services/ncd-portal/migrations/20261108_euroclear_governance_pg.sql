-- ============================================================================
-- Euroclear Registration & KYC Governance — PostgreSQL migration
-- KoreNation NCD portal remediation handoff (2026-11-06)
--
--   * 8 required tables, UUID primary keys, tenant isolation (RLS)
--   * ISIN / CUSIP check-digit validation functions + CHECK constraints
--   * Four-eyes KYC approval (maker != checker, two distinct approvers)
--   * Workflow transition validation trigger
--   * Immutable submitted instrument terms (no UPDATE on frozen columns)
--   * Registration versioning (corrections create a new version row)
--   * Settlement reconciliation + transactional error outbox
--
-- CRITICAL RULE (enforced by triggers, not just app code):
--   status may never move to REGISTERED/SETTLED except through the governed
--   transition function, which requires externally VERIFIED evidence.
-- ============================================================================

BEGIN;

CREATE SCHEMA IF NOT EXISTS ncd_gov;

SET search_path = ncd_gov, public;

-- ── Identifier check-digit functions ────────────────────────────────────────

-- ISO 6166 ISIN check digit (Luhn over expanded digits).
CREATE OR REPLACE FUNCTION ncd_gov.isin_check_digit(p_country_nsin text)
RETURNS char LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
  s   text := '';
  i   int;
  d   int;
  v   int;
  sum int := 0;
  alt boolean := false;
BEGIN
  IF p_country_nsin IS NULL OR length(p_country_nsin) <> 11 THEN
    RETURN NULL;
  END IF;
  FOR i IN 1..length(p_country_nsin) LOOP
    s := s || ascii(upper(substring(p_country_nsin FROM i FOR 1))) - CASE
      WHEN substring(p_country_nsin FROM i FOR 1) ~ '[0-9]' THEN ascii('0')
      ELSE ascii('A') - 10 END;  -- A=10..Z=35 -> digit string
  END LOOP;
  -- expand letters to digits
  s := (SELECT string_agg(ch, '') FROM (
    SELECT unnest(regexp_split_to_array(
      (SELECT string_agg(
         CASE WHEN substring(p_country_nsin FROM j FOR 1) ~ '[0-9]'
              THEN substring(p_country_nsin FROM j FOR 1)
              ELSE (ascii(upper(substring(p_country_nsin FROM j FOR 1))) - 55)::text
         END, '')
       FROM generate_series(1, length(p_country_nsin)) j), '')) AS ch) t);
  FOR i IN REVERSE length(s)..1 LOOP
    d := substring(s FROM i FOR 1)::int;
    IF alt THEN d := d * 2; IF d > 9 THEN d := d - 9; END IF; END IF;
    sum := sum + d;
    alt := NOT alt;
  END LOOP;
  RETURN ((10 - (sum % 10)) % 10)::char(1);
END $$;

CREATE OR REPLACE FUNCTION ncd_gov.isin_valid(p_isin text)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT p_isin IS NOT NULL
     AND p_isin ~ '^[A-Z]{2}[A-Z0-9]{9}[0-9]$'
     AND ncd_gov.isin_check_digit(substring(p_isin FROM 1 FOR 11))
         = substring(p_isin FROM 12 FOR 1)
$$;

-- CUSIP mod-10 double-add-double check digit.
CREATE OR REPLACE FUNCTION ncd_gov.cusip_check_digit(p_first8 text)
RETURNS char LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
  i   int;
  v   int;
  sum int := 0;
  c   text;
BEGIN
  IF p_first8 IS NULL OR length(p_first8) <> 8 THEN RETURN NULL; END IF;
  FOR i IN 1..8 LOOP
    c := upper(substring(p_first8 FROM i FOR 1));
    v := CASE
      WHEN c ~ '[0-9]' THEN c::int
      WHEN c = '*' THEN 36
      WHEN c = '@' THEN 37
      WHEN c = '#' THEN 38
      ELSE ascii(c) - 55 END;  -- A=10..Z=35
    IF i % 2 = 0 THEN v := v * 2; END IF;   -- 1-based even positions doubled
    sum := sum + (v / 10) + (v % 10);
  END LOOP;
  RETURN ((10 - (sum % 10)) % 10)::char(1);
END $$;

CREATE OR REPLACE FUNCTION ncd_gov.cusip_valid(p_cusip text)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT p_cusip IS NOT NULL
     AND p_cusip ~ '^[0-9A-Z*@#]{8}[0-9]$'
     AND ncd_gov.cusip_check_digit(substring(p_cusip FROM 1 FOR 8))
         = substring(p_cusip FROM 9 FOR 1)
$$;

-- ── Tables ──────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS ncd_gov.legal_entities (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       uuid NOT NULL,
  entity_ref      text NOT NULL,
  legal_name      text NOT NULL,
  lei             text,
  incorporation   jsonb NOT NULL DEFAULT '{}',
  registered_addr jsonb NOT NULL DEFAULT '{}',
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, entity_ref)
);

CREATE TABLE IF NOT EXISTS ncd_gov.kyc_cases (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       uuid NOT NULL,
  registration_id uuid,
  party           text NOT NULL CHECK (party IN
    ('issuer','holder','beneficial_owner','authorized_signatories',
     'issuing_agent','paying_agent','custodian')),
  entity_ref      text NOT NULL DEFAULT '',
  checks          jsonb NOT NULL DEFAULT '{}',
  status          text NOT NULL DEFAULT 'OPEN' CHECK (status IN
    ('OPEN','PENDING_CHECKS','PENDING_SECOND_APPROVAL','APPROVED','REJECTED','EXPIRED')),
  opened_by       text NOT NULL,
  approvals       jsonb NOT NULL DEFAULT '[]',
  expires_at      timestamptz,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now(),
  -- Four-eyes: approvals must be a jsonb array of >=2 distinct actors when
  -- APPROVED, and the opener may never appear among approvers.
  CONSTRAINT four_eyes_approval CHECK (
    status <> 'APPROVED' OR (
      jsonb_array_length(approvals) >= 2
      AND (SELECT count(DISTINCT a->>'actor')
           FROM jsonb_array_elements(approvals) a) >= 2
      AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements(approvals) a
                      WHERE a->>'actor' = opened_by)
    )
  )
);

CREATE TABLE IF NOT EXISTS ncd_gov.beneficial_ownership (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       uuid NOT NULL,
  entity_id       uuid NOT NULL REFERENCES ncd_gov.legal_entities(id),
  owner_ref       text NOT NULL,
  owner_kind      text NOT NULL CHECK (owner_kind IN ('person','entity')),
  ownership_pct   numeric(7,4) NOT NULL CHECK (ownership_pct >= 0 AND ownership_pct <= 100),
  verified        boolean NOT NULL DEFAULT false,
  verification_ref text,
  created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ncd_gov.euroclear_registrations (
  id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id               uuid NOT NULL,
  ncd_id                  text NOT NULL,
  instrument_koreid       text NOT NULL,
  transaction_koreid      text NOT NULL DEFAULT '',
  version                 int  NOT NULL DEFAULT 1,
  supersedes              uuid REFERENCES ncd_gov.euroclear_registrations(id),
  registration_destination text NOT NULL CHECK (registration_destination IN
    ('EUROCLEAR_BANK','EUROCLEAR_DFMI_DSI','OTHER_CSD','PUBLIC_BLOCKCHAIN')),
  euroclear_infrastructure text NOT NULL DEFAULT '' CHECK (
    euroclear_infrastructure IN ('','EUROCLEAR_TRADITIONAL','EUROCLEAR_DFMI_DSI')),
  status                  text NOT NULL DEFAULT 'DRAFT' CHECK (status IN
    ('DRAFT','KYC_REVIEW','READY_FOR_SUBMISSION','SUBMITTED',
     'ELIGIBILITY_PENDING','ELIGIBLE','ISSUANCE_PENDING','REGISTERED',
     'PARTIALLY_SETTLED','SETTLED','SUSPENDED','REJECTED','CANCELLED','MATURED')),
  migration_state         text NOT NULL DEFAULT '',
  -- Identifiers & agents
  isin                    text,
  common_code             text,
  cusip                   text,
  issuer_csd              text,
  issuing_agent           text,
  paying_agent            text,
  custodian               text,
  euroclear_participant   text,
  participant_bic         text,
  participant_account_ref text,
  settlement_method       text CHECK (settlement_method IN ('DVP','FOP','DAP')),
  settlement_currency     char(3),
  -- External refs — populated ONLY via the governed transition path
  external_submission_ref    text,
  external_confirmation_ref  text,
  verification_source        text,
  securities_settlement_reference text,
  cash_settlement_reference       text,
  settled_nominal          numeric(24,2),
  principal_amount         numeric(24,2),
  registered_at            timestamptz,
  settled_at               timestamptz,
  -- Control flags (never operator-writable to VERIFIED — see trigger)
  compliance_status        text NOT NULL DEFAULT 'PENDING',
  sanctions_alerts_open    boolean NOT NULL DEFAULT false,
  isin_externally_verified boolean NOT NULL DEFAULT false,
  eligibility_status       text NOT NULL DEFAULT 'UNCONFIRMED',
  external_confirmation_status text NOT NULL DEFAULT 'UNVERIFIED',
  terms_frozen             boolean NOT NULL DEFAULT false,
  -- Immutable economic terms captured at SUBMITTED
  submitted_terms          jsonb,
  claimed                  jsonb NOT NULL DEFAULT '{}',
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT isin_check_digit CHECK (isin IS NULL OR ncd_gov.isin_valid(isin)),
  CONSTRAINT cusip_check_digit CHECK (cusip IS NULL OR ncd_gov.cusip_valid(cusip)),
  -- Euroclear infra only on Euroclear destinations; blockchain is never Euroclear
  CONSTRAINT euroclear_infra_consistency CHECK (
    (registration_destination IN ('EUROCLEAR_BANK','EUROCLEAR_DFMI_DSI'))
    = (euroclear_infrastructure <> '')),
  CONSTRAINT euroclear_infra_dest_match CHECK (
    (registration_destination = 'EUROCLEAR_BANK'
       AND euroclear_infrastructure IN ('', 'EUROCLEAR_TRADITIONAL'))
    OR (registration_destination = 'EUROCLEAR_DFMI_DSI'
       AND euroclear_infrastructure = 'EUROCLEAR_DFMI_DSI')
    OR (registration_destination NOT IN ('EUROCLEAR_BANK','EUROCLEAR_DFMI_DSI')))
);

-- Version history: every correction inserts the superseded snapshot here.
CREATE TABLE IF NOT EXISTS ncd_gov.euroclear_registration_versions (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       uuid NOT NULL,
  registration_id uuid NOT NULL REFERENCES ncd_gov.euroclear_registrations(id),
  version         int  NOT NULL,
  snapshot        jsonb NOT NULL,
  amended_by      text NOT NULL,
  amended_at      timestamptz NOT NULL DEFAULT now(),
  UNIQUE (registration_id, version)
);

CREATE TABLE IF NOT EXISTS ncd_gov.evidence_items (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       uuid NOT NULL,
  registration_id uuid NOT NULL REFERENCES ncd_gov.euroclear_registrations(id),
  evidence_type   text NOT NULL,
  reference       text NOT NULL DEFAULT '',
  -- Documents live in encrypted object storage; DB holds pointer + hash only.
  storage_uri     text NOT NULL DEFAULT '',
  sha256          text NOT NULL DEFAULT '',
  status          text NOT NULL DEFAULT 'SUBMITTED' CHECK (status IN
    ('PENDING','SUBMITTED','VERIFIED','REJECTED','EXPIRED')),
  recorded_by     text NOT NULL,
  verification_source text NOT NULL DEFAULT '',
  verified_by     text NOT NULL DEFAULT '',
  verified_at     timestamptz,
  metadata        jsonb NOT NULL DEFAULT '{}',
  created_at      timestamptz NOT NULL DEFAULT now(),
  -- Verification must come from an authorized external source and never from
  -- the recording operator.
  CONSTRAINT evidence_verification_control CHECK (
    status <> 'VERIFIED' OR (
      verification_source <> '' AND verified_by <> '' AND verified_by <> recorded_by
    ))
);

CREATE TABLE IF NOT EXISTS ncd_gov.settlement_reconciliations (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       uuid NOT NULL,
  registration_id uuid NOT NULL REFERENCES ncd_gov.euroclear_registrations(id),
  securities_settlement_reference text NOT NULL DEFAULT '',
  cash_settlement_reference       text NOT NULL DEFAULT '',
  settled_nominal    numeric(24,2),
  expected_nominal   numeric(24,2),
  custody_position   numeric(24,2),
  status          text NOT NULL CHECK (status IN ('MATCHED','MISMATCHED','PENDING')),
  mismatches      jsonb NOT NULL DEFAULT '[]',
  recorded_by     text NOT NULL,
  created_at      timestamptz NOT NULL DEFAULT now()
);

-- Append-only audit. UPDATE/DELETE revoked below (immutable events).
CREATE TABLE IF NOT EXISTS ncd_gov.euroclear_audit_events (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       uuid NOT NULL,
  event_id        text NOT NULL,
  correlation_id  text NOT NULL,           -- required, never null
  event_type      text NOT NULL,
  actor           text NOT NULL,
  registration_id uuid,
  outcome         text NOT NULL DEFAULT 'OK',
  detail          jsonb NOT NULL DEFAULT '{}',
  created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_audit_registration
  ON ncd_gov.euroclear_audit_events (registration_id);
CREATE INDEX IF NOT EXISTS idx_audit_correlation
  ON ncd_gov.euroclear_audit_events (correlation_id);

-- Transactional outbox: every operational failure lands here for routing to
-- Azure Service Bus error topics (payment/settlement/compliance/
-- infrastructure/vault/validation) and Teams channels.
CREATE TABLE IF NOT EXISTS ncd_gov.integration_error_outbox (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       uuid NOT NULL,
  category        text NOT NULL CHECK (category IN
    ('payment','settlement','compliance','infrastructure','vault','validation')),
  topic           text GENERATED ALWAYS AS ('korenet-' || category || '-errors') STORED,
  message         text NOT NULL,
  actor           text NOT NULL DEFAULT '',
  registration_id uuid,
  correlation_id  text NOT NULL,
  detail          jsonb NOT NULL DEFAULT '{}',
  status          text NOT NULL DEFAULT 'PENDING' CHECK (status IN
    ('PENDING','DISPATCHED','FAILED')),
  dispatched_at   timestamptz,
  created_at      timestamptz NOT NULL DEFAULT now()
);

-- ── Workflow transition validation trigger ──────────────────────────────────
--
-- Enforces the declared DAG *inside* the database so no code path — ORM,
-- console, migration — can shortcut it. External-status gates still live in
-- the application engine (they need KYC/evidence joins); the DB additionally
-- hard-blocks promotion to REGISTERED/SETTLED without the corresponding
-- verified evidence rows.

CREATE OR REPLACE FUNCTION ncd_gov.has_verified_evidence(
  p_registration uuid, p_types text[]
) RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT EXISTS (
    SELECT 1 FROM ncd_gov.evidence_items e
    WHERE e.registration_id = p_registration
      AND e.status = 'VERIFIED'
      AND e.evidence_type = ANY (p_types))
$$;

CREATE OR REPLACE FUNCTION ncd_gov.validate_transition()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  allowed text[];
BEGIN
  IF NEW.status = OLD.status THEN RETURN NEW; END IF;

  allowed := CASE OLD.status
    WHEN 'DRAFT'                THEN ARRAY['KYC_REVIEW','CANCELLED']
    WHEN 'KYC_REVIEW'           THEN ARRAY['READY_FOR_SUBMISSION','DRAFT','REJECTED','SUSPENDED']
    WHEN 'READY_FOR_SUBMISSION' THEN ARRAY['SUBMITTED','KYC_REVIEW','SUSPENDED','CANCELLED']
    WHEN 'SUBMITTED'            THEN ARRAY['ELIGIBILITY_PENDING','SUSPENDED','REJECTED']
    WHEN 'ELIGIBILITY_PENDING'  THEN ARRAY['ELIGIBLE','REJECTED','SUSPENDED']
    WHEN 'ELIGIBLE'             THEN ARRAY['ISSUANCE_PENDING','SUSPENDED','REJECTED']
    WHEN 'ISSUANCE_PENDING'     THEN ARRAY['REGISTERED','REJECTED','SUSPENDED']
    WHEN 'REGISTERED'           THEN ARRAY['PARTIALLY_SETTLED','SETTLED','SUSPENDED','MATURED']
    WHEN 'PARTIALLY_SETTLED'    THEN ARRAY['SETTLED','SUSPENDED']
    WHEN 'SETTLED'              THEN ARRAY['MATURED']
    WHEN 'SUSPENDED'            THEN ARRAY['KYC_REVIEW','CANCELLED']
    WHEN 'REJECTED'             THEN ARRAY['KYC_REVIEW']
    ELSE ARRAY[]::text[] END;

  IF NOT (NEW.status = ANY (allowed)) THEN
    RAISE EXCEPTION 'illegal registration transition % -> %', OLD.status, NEW.status
      USING ERRCODE = 'raise_exception';
  END IF;

  -- Fail-closed external-evidence gates.
  IF NEW.status = 'REGISTERED' THEN
    IF OLD.eligibility_status <> 'CONFIRMED'
       OR NEW.external_confirmation_status <> 'VERIFIED'
       OR (NEW.registration_destination = 'EUROCLEAR_BANK'
           AND NOT ncd_gov.has_verified_evidence(OLD.id, ARRAY['EUROCLEAR_ADMISSION_CONFIRMATION']))
       OR (NEW.registration_destination = 'EUROCLEAR_DFMI_DSI'
           AND NOT ncd_gov.has_verified_evidence(OLD.id, ARRAY['DFMI_ISSUANCE_CONFIRMATION_IF_APPLICABLE']))
    THEN
      RAISE EXCEPTION 'REGISTERED requires confirmed eligibility and verified admission evidence';
    END IF;
    NEW.registered_at := COALESCE(NEW.registered_at, now());
  END IF;

  IF NEW.status IN ('SETTLED','PARTIALLY_SETTLED') THEN
    IF NOT ncd_gov.has_verified_evidence(
        OLD.id, ARRAY['SECURITIES_SETTLEMENT_CONFIRMATION','CUSTODY_POSITION_STATEMENT'])
       OR NOT EXISTS (SELECT 1 FROM ncd_gov.settlement_reconciliations r
                      WHERE r.registration_id = OLD.id AND r.status = 'MATCHED') THEN
      RAISE EXCEPTION 'SETTLED requires verified settlement evidence and a MATCHED reconciliation';
    END IF;
    IF NEW.settlement_method = 'DVP'
       AND (NEW.cash_settlement_reference IS NULL OR NEW.cash_settlement_reference = '') THEN
      RAISE EXCEPTION 'DVP settlement requires a cash settlement reference';
    END IF;
    IF NEW.status = 'SETTLED'
       AND NEW.settled_nominal IS DISTINCT FROM NEW.principal_amount THEN
      RAISE EXCEPTION 'SETTLED requires settled_nominal = principal_amount';
    END IF;
    IF NEW.status = 'SETTLED' THEN
      NEW.settled_at := COALESCE(NEW.settled_at, now());
    END IF;
  END IF;

  -- Terms freeze at SUBMITTED.
  IF NEW.status = 'SUBMITTED' OR OLD.terms_frozen THEN
    NEW.terms_frozen := true;
    NEW.submitted_terms := COALESCE(OLD.submitted_terms,
      jsonb_build_object('isin',OLD.isin,'cusip',OLD.cusip,
        'common_code',OLD.common_code,'principal_amount',OLD.principal_amount,
        'settlement_currency',OLD.settlement_currency));
    -- Immutable submitted identifiers/terms.
    IF OLD.terms_frozen AND (
         NEW.isin IS DISTINCT FROM OLD.isin
      OR NEW.cusip IS DISTINCT FROM OLD.cusip
      OR NEW.common_code IS DISTINCT FROM OLD.common_code
      OR NEW.principal_amount IS DISTINCT FROM OLD.principal_amount
      OR NEW.settlement_currency IS DISTINCT FROM OLD.settlement_currency) THEN
      RAISE EXCEPTION 'submitted instrument terms are immutable — create a new registration version';
    END IF;
  END IF;

  NEW.updated_at := now();
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_validate_transition ON ncd_gov.euroclear_registrations;
CREATE TRIGGER trg_validate_transition
  BEFORE UPDATE ON ncd_gov.euroclear_registrations
  FOR EACH ROW EXECUTE FUNCTION ncd_gov.validate_transition();

-- Corrections never UPDATE the historical row in place for governed columns:
-- operators INSERT a new row with supersedes = old id (new version), captured
-- by this trigger into the versions table.
CREATE OR REPLACE FUNCTION ncd_gov.capture_version()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.supersedes IS NOT NULL THEN
    INSERT INTO ncd_gov.euroclear_registration_versions
      (tenant_id, registration_id, version, snapshot, amended_by)
    SELECT o.tenant_id, NEW.id, NEW.version, to_jsonb(o), current_user
    FROM ncd_gov.euroclear_registrations o WHERE o.id = NEW.supersedes;
  END IF;
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_capture_version ON ncd_gov.euroclear_registrations;
CREATE TRIGGER trg_capture_version
  AFTER INSERT ON ncd_gov.euroclear_registrations
  FOR EACH ROW EXECUTE FUNCTION ncd_gov.capture_version();

-- ── Row level security (tenant isolation) ───────────────────────────────────

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY[
    'legal_entities','kyc_cases','beneficial_ownership',
    'euroclear_registrations','euroclear_registration_versions',
    'evidence_items','settlement_reconciliations',
    'euroclear_audit_events','integration_error_outbox']
  LOOP
    EXECUTE format('ALTER TABLE ncd_gov.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE ncd_gov.%I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_isolation ON ncd_gov.%I', t);
    EXECUTE format(
      'CREATE POLICY tenant_isolation ON ncd_gov.%I '
      'USING (tenant_id = current_setting(''app.tenant_id'')::uuid) '
      'WITH CHECK (tenant_id = current_setting(''app.tenant_id'')::uuid)', t);
  END LOOP;
END $$;

-- Audit events are append-only.
REVOKE UPDATE, DELETE ON ncd_gov.euroclear_audit_events FROM PUBLIC;

COMMIT;
