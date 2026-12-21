-- Migration: AddLiquidityRegistry
-- Created: 2026-11-01
-- Description: Durable source registries for Liquidity.Oracle — replaces the
--   static ConcurrentDictionary seed registries in EvmWalletAdapter,
--   BridgeContractAdapter, MintCapAdapter, and KbtcReserveAdapter so that
--   registered wallet positions, bridge inventory, mint caps and KBTC
--   reserves survive pod restarts.
-- Required by: EfLiquidityRegistryStore (Liquidity.Oracle)

CREATE TABLE IF NOT EXISTS "LiquiditySourceRegistries" (
    "Source" character varying(32) NOT NULL,
    "LookupKey" character varying(128) NOT NULL,
    "PayloadJson" text NOT NULL DEFAULT '{}',
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "UpdatedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_LiquiditySourceRegistries" PRIMARY KEY ("Source", "LookupKey")
);
