-- Migration: WidenSettlementGlAccount
-- Created: 2026-12-18
-- Description: Allows settlement_transactions.gl_account to carry the full
--   tier-resolved GL account reference emitted by GlAccountResolutionService.

ALTER TABLE IF EXISTS settlement_transactions
ALTER COLUMN gl_account TYPE character varying(100);
