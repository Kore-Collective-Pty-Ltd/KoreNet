-- Migration: AddGlAccountMappings
-- Created: 2026-12-18
-- Description: Registered GL account mappings used by tiered settlement posting.
--   Exact payment and bank+currency mappings, currency-level defaults, and the
--   global suspense account are operational data so unresolved postings can degrade
--   gracefully with complete provenance instead of blocking.
-- Required by: KoreNet.API Services/GlAccountResolutionService

CREATE TABLE IF NOT EXISTS gl_account_mappings (
    id character varying(100) NOT NULL,
    payment_reference character varying(100) NULL,
    bank_code character varying(100) NULL,
    currency character varying(10) NOT NULL,
    account_code character varying(100) NOT NULL,
    account_name character varying(200) NOT NULL,
    mapping_type character varying(30) NOT NULL,
    priority integer NOT NULL DEFAULT 0,
    is_active boolean NOT NULL DEFAULT TRUE,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    CONSTRAINT pk_gl_account_mappings PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS ix_gl_account_mappings_type_currency_active
    ON gl_account_mappings (mapping_type, currency, is_active);
CREATE INDEX IF NOT EXISTS ix_gl_account_mappings_payment_currency_active
    ON gl_account_mappings (payment_reference, currency, is_active);
CREATE INDEX IF NOT EXISTS ix_gl_account_mappings_bank_currency_active
    ON gl_account_mappings (bank_code, currency, is_active);

-- Global suspense registration. This is an internal GL/clearing account code,
-- not a credential or secret. Deployments may re-point it by updating this row
-- or inserting a higher-priority active SUSPENSE mapping.
INSERT INTO gl_account_mappings
    (id, payment_reference, bank_code, currency, account_code, account_name,
     mapping_type, priority, is_active, created_at, updated_at)
VALUES
    ('GLMAP-SUSPENSE-GLOBAL', NULL, NULL, '*', 'GL-SUSPENSE-UNALLOCATED',
     'GL suspense / unallocated settlement postings', 'SUSPENSE', 0, TRUE,
     NOW(), NOW())
ON CONFLICT (id) DO NOTHING;
