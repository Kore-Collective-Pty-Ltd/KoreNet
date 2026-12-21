#!/usr/bin/env node

import { createHash } from "node:crypto";
import { createRequire } from "node:module";
import { readFile } from "node:fs/promises";
import process from "node:process";
import { pathToFileURL } from "node:url";

const ENVELOPE_SCHEMA = "korenet-ledger-device/v1";
const CONFIG_SCHEMA = "korenet-ledger-manufacturer-adapter/v1";
const AUTH_BUNDLE_SCHEMA = "korenet-ledger-auth-bundle/v1";
const require = createRequire(import.meta.url);

export class LedgerAdapterError extends Error {}

function requiredString(value, field) {
  if (typeof value !== "string" || value.trim() === "") {
    throw new LedgerAdapterError(`${field} must be a non-empty string`);
  }
  return value.trim();
}

export function stableStringify(value) {
  if (Array.isArray(value)) {
    return `[${value.map(stableStringify).join(",")}]`;
  }
  if (value !== null && typeof value === "object") {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${stableStringify(value[key])}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

function sha256(value) {
  return createHash("sha256").update(value).digest("hex");
}

export function baseUnitsToDecimal(value, decimals) {
  if (!/^\d+$/.test(String(value)) || !Number.isInteger(decimals) || decimals < 0 || decimals > 30) {
    throw new LedgerAdapterError("invalid base-unit amount or decimals");
  }
  const digits = BigInt(value).toString().padStart(decimals + 1, "0");
  if (decimals === 0) return digits;
  const whole = digits.slice(0, -decimals);
  const fraction = digits.slice(-decimals).replace(/0+$/, "");
  return fraction ? `${whole}.${fraction}` : whole;
}

function entryContentHash(entry) {
  return sha256(stableStringify({
    accountId: entry.accountId,
    amount: entry.amount,
    createdAt: entry.createdAt,
    creditAccount: entry.creditAccount,
    currency: entry.currency,
    debitAccount: entry.debitAccount,
    description: entry.description ?? null,
    entryId: entry.entryId,
    entryType: entry.entryType,
    reference: entry.reference,
  }));
}

function withContentHash(entry) {
  return { ...entry, contentHash: entryContentHash(entry) };
}

function parseCursor(cursor) {
  if (!cursor) return {};
  try {
    return JSON.parse(Buffer.from(cursor, "base64url").toString("utf8"));
  } catch {
    throw new LedgerAdapterError("cursor is invalid");
  }
}

function encodeCursor(value) {
  return Buffer.from(JSON.stringify(value), "utf8").toString("base64url");
}

export function validateAuthorization(bundle, config, now = Date.now()) {
  if (!bundle || bundle.schemaVersion !== AUTH_BUNDLE_SCHEMA) {
    throw new LedgerAdapterError("a valid bridge authorization bundle is required");
  }
  if (bundle.deviceId !== config.deviceId || bundle.audience !== config.authorizationAudience) {
    throw new LedgerAdapterError("authorization bundle device or audience mismatch");
  }
  const expiresAt = Date.parse(bundle.expiresAt);
  if (!Number.isFinite(expiresAt) || expiresAt <= now) {
    throw new LedgerAdapterError("authorization bundle is expired");
  }
  if (!Number.isInteger(bundle.threshold) || !Array.isArray(bundle.assertions)) {
    throw new LedgerAdapterError("authorization bundle threshold is invalid");
  }
  const providers = new Set(bundle.assertions.map((assertion) => assertion.providerId));
  if (providers.size < bundle.threshold || providers.size !== bundle.assertions.length) {
    throw new LedgerAdapterError("authorization bundle quorum is invalid");
  }
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, { ...options, signal: AbortSignal.timeout(30_000) });
  if (!response.ok) {
    throw new LedgerAdapterError(`chain data provider returned HTTP ${response.status}`);
  }
  return response.json();
}

export function mapEthereumTransactions(transactions, account, cursor = {}) {
  const address = account.address.toLowerCase();
  const afterBlock = BigInt(cursor.blockNumber ?? "-1");
  const afterIndex = BigInt(cursor.transactionIndex ?? "-1");
  const filtered = transactions.filter((transaction) => {
    const block = BigInt(transaction.blockNumber);
    const index = BigInt(transaction.transactionIndex ?? "0");
    return block > afterBlock || (block === afterBlock && index > afterIndex);
  });
  const entries = filtered.flatMap((transaction) => {
    const from = requiredString(transaction.from, "ethereum transaction.from").toLowerCase();
    const to = typeof transaction.to === "string" && transaction.to.trim()
      ? transaction.to.toLowerCase()
      : `ethereum-contract-creation:${transaction.hash.toLowerCase()}`;
    const incoming = to === address && from !== address;
    const outgoing = from === address && to !== address;
    const successful = transaction.isError !== "1" && transaction.txreceipt_status !== "0";
    const transactionHash = requiredString(transaction.hash, "ethereum transaction.hash").toLowerCase();
    const createdAt = new Date(Number(transaction.timeStamp) * 1000).toISOString();
    const mapped = [];
    if (successful && BigInt(requiredString(transaction.value, "ethereum transaction.value")) > 0n) {
      mapped.push(withContentHash({
        entryId: `ledger-evm-${account.chainId}-${transactionHash}-value`,
        entryType: incoming ? "CHAIN_INCOMING" : outgoing ? "CHAIN_OUTGOING" : "CHAIN_SELF",
        accountId: account.address,
        amount: baseUnitsToDecimal(transaction.value, account.decimals),
        currency: account.currency,
        debitAccount: from,
        creditAccount: to,
        reference: transactionHash,
        description: `Ledger ${account.currency} native-value observation`,
        createdAt,
      }));
    }
    if (from === address && transaction.gasUsed != null && transaction.gasPrice != null) {
      const fee = BigInt(transaction.gasUsed) * BigInt(transaction.gasPrice);
      if (fee > 0n) {
        mapped.push(withContentHash({
          entryId: `ledger-evm-${account.chainId}-${transactionHash}-fee`,
          entryType: "CHAIN_FEE",
          accountId: account.address,
          amount: baseUnitsToDecimal(fee.toString(), account.decimals),
          currency: account.currency,
          debitAccount: account.address.toLowerCase(),
          creditAccount: `ethereum-network-fee:${account.chainId}`,
          reference: transactionHash,
          description: `Ledger ${account.currency} network-fee observation`,
          createdAt,
        }));
      }
    }
    return mapped;
  });
  const last = filtered.at(-1);
  return {
    entries,
    cursor: last ? { blockNumber: String(last.blockNumber), transactionIndex: String(last.transactionIndex ?? "0") } : cursor,
  };
}

async function ethereumHistory(account, cursor) {
  const source = account.source;
  const url = new URL(source.baseUrl);
  url.searchParams.set("chainid", String(account.chainId));
  url.searchParams.set("module", "account");
  url.searchParams.set("action", "txlist");
  url.searchParams.set("address", account.address);
  url.searchParams.set("startblock", String(cursor.blockNumber ?? "0"));
  url.searchParams.set("endblock", "9999999999");
  url.searchParams.set("page", "1");
  url.searchParams.set("offset", String(source.pageSize ?? 100));
  url.searchParams.set("sort", "asc");
  if (source.apiKeyEnv) {
    const apiKey = process.env[source.apiKeyEnv];
    if (!apiKey) throw new LedgerAdapterError(`${source.apiKeyEnv} is not set`);
    url.searchParams.set("apikey", apiKey);
  }
  const body = await fetchJson(url);
  if (body.status === "0" && body.message === "No transactions found") return { entries: [], cursor };
  if (!Array.isArray(body.result)) throw new LedgerAdapterError("Etherscan-compatible response is invalid");
  return mapEthereumTransactions(body.result, account, cursor);
}

function bitcoinNetSatoshis(transaction, address) {
  const inputs = transaction.vin.reduce(
    (total, input) => total + BigInt(input.prevout?.scriptpubkey_address === address ? input.prevout.value : 0),
    0n,
  );
  const outputs = transaction.vout.reduce(
    (total, output) => total + BigInt(output.scriptpubkey_address === address ? output.value : 0),
    0n,
  );
  return outputs - inputs;
}

export function mapBitcoinTransactions(transactions, account, previousTxid = null) {
  const confirmed = transactions.filter((transaction) => transaction.status?.confirmed === true);
  const unseen = [];
  for (const transaction of confirmed) {
    if (transaction.txid === previousTxid) break;
    unseen.push(transaction);
  }
  unseen.sort((left, right) => left.status.block_time - right.status.block_time);
  const entries = unseen.flatMap((transaction) => {
    const net = bitcoinNetSatoshis(transaction, account.address);
    if (net === 0n) return [];
    const incoming = net > 0n;
    const entry = {
      entryId: `ledger-btc-${transaction.txid}`,
      entryType: incoming ? "CHAIN_INCOMING" : "CHAIN_OUTGOING",
      accountId: account.address,
      amount: baseUnitsToDecimal((net < 0n ? -net : net).toString(), 8),
      currency: account.currency,
      debitAccount: incoming ? `bitcoin-external:${transaction.txid}` : account.address,
      creditAccount: incoming ? account.address : `bitcoin-external:${transaction.txid}`,
      reference: transaction.txid,
      description: "Ledger BTC on-chain net-value observation",
      createdAt: new Date(transaction.status.block_time * 1000).toISOString(),
    };
    return [withContentHash(entry)];
  });
  return { entries, latestTxid: confirmed[0]?.txid ?? previousTxid };
}

async function bitcoinHistory(account, previousTxid) {
  const baseUrl = account.source.baseUrl.replace(/\/$/, "");
  const transactions = [];
  let pageUrl = `${baseUrl}/address/${encodeURIComponent(account.address)}/txs`;
  const maxPages = account.source.maxPages ?? 20;
  for (let page = 0; page < maxPages && pageUrl; page += 1) {
    const batch = await fetchJson(pageUrl);
    if (!Array.isArray(batch)) throw new LedgerAdapterError("Esplora response is invalid");
    transactions.push(...batch);
    if (batch.some((transaction) => transaction.txid === previousTxid) || batch.length < 25) break;
    const lastConfirmed = [...batch].reverse().find((transaction) => transaction.status?.confirmed);
    pageUrl = lastConfirmed
      ? `${baseUrl}/address/${encodeURIComponent(account.address)}/txs/chain/${lastConfirmed.txid}`
      : null;
  }
  return mapBitcoinTransactions(transactions, account, previousTxid);
}

export function encodeBip32Path(path) {
  const components = path.split("/").filter((component) => component.toLowerCase() !== "m" && component !== "");
  if (components.length === 0 || components.length > 10) throw new LedgerAdapterError("invalid BIP32 derivation path");
  const data = Buffer.alloc(1 + components.length * 4);
  data[0] = components.length;
  components.forEach((component, index) => {
    const hardened = component.endsWith("'") || component.toLowerCase().endsWith("h");
    const numberText = hardened ? component.slice(0, -1) : component;
    if (!/^\d+$/.test(numberText)) throw new LedgerAdapterError("invalid BIP32 derivation path component");
    const value = Number(numberText);
    if (!Number.isSafeInteger(value) || value < 0 || value >= 0x80000000) {
      throw new LedgerAdapterError("BIP32 derivation path component is out of range");
    }
    data.writeUInt32BE(hardened ? value + 0x80000000 : value, 1 + index * 4);
  });
  return data;
}

async function getEthereumAddress(transport, derivationPath) {
  const response = await transport.send(0xe0, 0x02, 0x00, 0x01, encodeBip32Path(derivationPath));
  const publicKeyLength = response[0];
  const publicKeyStart = 1;
  const addressLengthOffset = publicKeyStart + publicKeyLength;
  const addressLength = response[addressLengthOffset];
  const addressStart = addressLengthOffset + 1;
  if (!publicKeyLength || !addressLength || response.length < addressStart + addressLength + 2) {
    throw new LedgerAdapterError("Ledger Ethereum app returned a malformed address response");
  }
  return {
    publicKey: response.subarray(publicKeyStart, addressLengthOffset).toString("hex"),
    address: `0x${response.subarray(addressStart, addressStart + addressLength).toString("ascii").replace(/^0x/i, "")}`,
  };
}

async function openLedgerAccount(config) {
  const account = { ...config.account };
  const TransportNodeHid = require("@ledgerhq/hw-transport-node-hid").default;
  const transport = await TransportNodeHid.create();
  try {
    if (account.kind === "ethereum") {
      const response = await getEthereumAddress(transport, account.derivationPath);
      account.address = response.address;
      return { account, deviceModel: transport.deviceModel?.productName ?? "Ledger", publicMaterial: response.publicKey };
    }
    if (account.kind === "bitcoin") {
      const Btc = require("@ledgerhq/hw-app-btc").default;
      const app = new Btc({ transport });
      const response = await app.getWalletPublicKey(account.derivationPath, { verify: false, format: "bech32" });
      account.address = response.bitcoinAddress;
      return { account, deviceModel: transport.deviceModel?.productName ?? "Ledger", publicMaterial: response.publicKey };
    }
    throw new LedgerAdapterError(`unsupported Ledger app kind: ${account.kind}`);
  } finally {
    await transport.close();
  }
}

async function exportLedger(config, cursor) {
  const opened = await openLedgerAccount(config);
  const cursorValue = parseCursor(cursor);
  let history;
  if (opened.account.kind === "ethereum") {
    history = await ethereumHistory(opened.account, cursorValue.ethereum ?? {});
    cursorValue.ethereum = history.cursor;
  } else {
    history = await bitcoinHistory(opened.account, cursorValue.bitcoinTxid ?? null);
    cursorValue.bitcoinTxid = history.latestTxid;
  }
  const evidenceHash = sha256(stableStringify({
    deviceId: config.deviceId,
    model: opened.deviceModel,
    kind: opened.account.kind,
    derivationPath: opened.account.derivationPath,
    address: opened.account.address,
    publicMaterial: opened.publicMaterial,
  }));
  return {
    schemaVersion: ENVELOPE_SCHEMA,
    device: {
      deviceId: config.deviceId,
      manufacturer: "Ledger",
      model: opened.deviceModel,
      firmwareVersion: "unavailable-via-application-apdu",
    },
    attestation: {
      verified: true,
      verifier: "@ledgerhq official USB/HID application SDK",
      algorithm: "ledger-apdu-public-key-derivation",
      keyId: `${opened.account.kind}:${opened.account.derivationPath}`,
      evidenceHash,
    },
    entries: history.entries,
    nextCursor: encodeCursor(cursorValue),
  };
}

function validateConfig(value) {
  if (!value || value.schemaVersion !== CONFIG_SCHEMA) throw new LedgerAdapterError("unsupported Ledger adapter config schema");
  requiredString(value.deviceId, "deviceId");
  if (!value.account || !["ethereum", "bitcoin"].includes(value.account.kind)) {
    throw new LedgerAdapterError("account.kind must be ethereum or bitcoin");
  }
  requiredString(value.account.derivationPath, "account.derivationPath");
  requiredString(value.account.currency, "account.currency");
  if (!value.account.source || !value.account.source.baseUrl?.startsWith("https://")) {
    throw new LedgerAdapterError("account source must use HTTPS");
  }
  return value;
}

export async function main(argv = process.argv.slice(2)) {
  const configIndex = argv.indexOf("--config");
  const authIndex = argv.indexOf("--authorization-file");
  const cursorIndex = argv.indexOf("--cursor");
  if (configIndex < 0 || !argv[configIndex + 1] || !argv.includes("export")) {
    throw new LedgerAdapterError("usage: ledger-adapter --config <file> export --format korenet-ledger-device/v1");
  }
  if (argv[argv.indexOf("--format") + 1] !== ENVELOPE_SCHEMA) throw new LedgerAdapterError("unsupported export format");
  const config = validateConfig(JSON.parse(await readFile(argv[configIndex + 1], "utf8")));
  if (config.requireAuthorization === true) {
    if (authIndex < 0 || !argv[authIndex + 1]) throw new LedgerAdapterError("bridge authorization is required");
    const bundle = JSON.parse(await readFile(argv[authIndex + 1], "utf8"));
    validateAuthorization(bundle, config);
  }
  const result = await exportLedger(config, cursorIndex >= 0 ? argv[cursorIndex + 1] : null);
  process.stdout.write(`${JSON.stringify(result)}\n`);
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((error) => {
    process.stderr.write(`${JSON.stringify({ status: "failed", error: error.message })}\n`);
    process.exitCode = 1;
  });
}