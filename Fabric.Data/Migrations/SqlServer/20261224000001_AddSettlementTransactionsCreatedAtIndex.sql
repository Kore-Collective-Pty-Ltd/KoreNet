-- Migration: AddSettlementTransactionsCreatedAtIndex (SQL Server)
-- Created: 2026-12-24
-- Description: Covers the AML intelligence snapshot trailing-window query.
--   IntelligenceSnapshotController filters and orders settlement_transactions
--   by created_at, then projects payment/customer/bank columns. Without this
--   index the endpoint scans and sorts the settlement table under production
--   volume, which caused the 30-second publisher read timeout.
-- Required by: KoreNet.API Controllers/IntelligenceSnapshotController

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'ix_settlement_transactions_created_at_covering'
      AND object_id = OBJECT_ID(N'fabric.settlement_transactions'))
CREATE NONCLUSTERED INDEX [ix_settlement_transactions_created_at_covering]
    ON [fabric].[settlement_transactions] ([created_at])
    INCLUDE (
        [payment_id],
        [amount],
        [currency],
        [customer_id],
        [customer_name],
        [bank_name]);
