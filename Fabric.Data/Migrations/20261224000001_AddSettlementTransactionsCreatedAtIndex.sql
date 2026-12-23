-- Migration: AddSettlementTransactionsCreatedAtIndex
-- Created: 2026-12-24
-- Description: Covers the AML intelligence snapshot trailing-window query.
--   IntelligenceSnapshotController filters and orders settlement_transactions
--   by created_at, then projects payment/customer/bank columns.
-- Required by: KoreNet.API Controllers/IntelligenceSnapshotController

CREATE INDEX IF NOT EXISTS ix_settlement_transactions_created_at_covering
    ON settlement_transactions (created_at)
    INCLUDE (payment_id, amount, currency, customer_id, customer_name, bank_name);
