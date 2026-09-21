import assert from "node:assert/strict";
import test from "node:test";

import {
  LedgerAdapterError,
  baseUnitsToDecimal,
  encodeBip32Path,
  mapBitcoinTransactions,
  mapEthereumTransactions,
  validateAuthorization,
} from "./ledger_adapter.mjs";

test("converts base units without floating point", () => {
  assert.equal(baseUnitsToDecimal("1234500000000000000", 18), "1.2345");
  assert.equal(baseUnitsToDecimal("100000000", 8), "1");
  assert.equal(baseUnitsToDecimal("1", 8), "0.00000001");
});

test("encodes hardened Ledger derivation paths", () => {
  assert.equal(
    encodeBip32Path("44'/60'/0'/0/0").toString("hex"),
    "058000002c8000003c800000000000000000000000",
  );
});

test("maps Ethereum history to exact shadow entries", () => {
  const account = {
    address: "0xabc",
    chainId: "1",
    decimals: 18,
    currency: "ETH",
  };
  const result = mapEthereumTransactions([
    {
      blockNumber: "10",
      transactionIndex: "2",
      hash: "0x123",
      from: "0xdef",
      to: "0xabc",
      value: "250000000000000000",
      timeStamp: "1787652000",
    },
  ], account);
  assert.equal(result.entries.length, 1);
  assert.equal(result.entries[0].amount, "0.25");
  assert.equal(result.entries[0].entryType, "CHAIN_INCOMING");
  assert.match(result.entries[0].contentHash, /^[0-9a-f]{64}$/);
  assert.deepEqual(result.cursor, { blockNumber: "10", transactionIndex: "2" });
});

test("records failed Ethereum transactions as network fee only", () => {
  const account = { address: "0xabc", chainId: "1", decimals: 18, currency: "ETH" };
  const result = mapEthereumTransactions([{
    blockNumber: "11",
    transactionIndex: "0",
    hash: "0xfailed",
    from: "0xabc",
    to: "0xdef",
    value: "1000000000000000000",
    gasUsed: "21000",
    gasPrice: "20000000000",
    isError: "1",
    timeStamp: "1787652001",
  }], account);
  assert.equal(result.entries.length, 1);
  assert.equal(result.entries[0].entryType, "CHAIN_FEE");
  assert.equal(result.entries[0].amount, "0.00042");
});

test("maps Bitcoin history to net account movement", () => {
  const account = { address: "bc1ledger", currency: "BTC" };
  const result = mapBitcoinTransactions([
    {
      txid: "btc-tx-1",
      status: { confirmed: true, block_time: 1787652000 },
      vin: [{ prevout: { scriptpubkey_address: "external", value: 60000000 } }],
      vout: [
        { scriptpubkey_address: "bc1ledger", value: 50000000 },
        { scriptpubkey_address: "external-change", value: 9000000 },
      ],
    },
  ], account);
  assert.equal(result.entries[0].amount, "0.5");
  assert.equal(result.entries[0].entryType, "CHAIN_INCOMING");
  assert.equal(result.latestTxid, "btc-tx-1");
});

test("rejects an expired or insufficient bridge authorization", () => {
  const config = { deviceId: "ledger-1", authorizationAudience: "korenet-ledger-bridge" };
  assert.throws(
    () => validateAuthorization({
      schemaVersion: "korenet-ledger-auth-bundle/v1",
      deviceId: "ledger-1",
      audience: "korenet-ledger-bridge",
      expiresAt: "2026-01-01T00:00:00Z",
      threshold: 1,
      assertions: [{ providerId: "piv" }],
    }, config, Date.parse("2026-08-25T00:00:00Z")),
    LedgerAdapterError,
  );
  assert.throws(
    () => validateAuthorization({
      schemaVersion: "korenet-ledger-auth-bundle/v1",
      deviceId: "ledger-1",
      audience: "korenet-ledger-bridge",
      expiresAt: "2026-08-25T00:01:00Z",
      threshold: 2,
      assertions: [{ providerId: "piv" }],
    }, config, Date.parse("2026-08-25T00:00:00Z")),
    LedgerAdapterError,
  );
});