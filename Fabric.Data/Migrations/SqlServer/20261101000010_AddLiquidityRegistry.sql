-- Migration: AddLiquidityRegistry
-- Created: 2026-11-01
-- Description: Durable source registries for Liquidity.Oracle â€” replaces the
--   static ConcurrentDictionary seed registries in EvmWalletAdapter,
--   BridgeContractAdapter, MintCapAdapter, and KbtcReserveAdapter so that
--   registered wallet positions, bridge inventory, mint caps and KBTC
--   reserves survive pod restarts.
-- Required by: EfLiquidityRegistryStore (Liquidity.Oracle)

IF OBJECT_ID(N'dbo.LiquiditySourceRegistries', N'U') IS NULL
CREATE TABLE [dbo].[LiquiditySourceRegistries] (
    [Source] nvarchar(32) NOT NULL,
    [LookupKey] nvarchar(128) NOT NULL,
    [PayloadJson] nvarchar(max) NOT NULL DEFAULT '{}',
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [UpdatedAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_LiquiditySourceRegistries] PRIMARY KEY ([Source], [LookupKey])
);
