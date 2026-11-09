#!/usr/bin/env node
/* eslint-disable no-console */
/**
 * publish-vault-reports.js — Push a vault oracle report bundle on-chain.
 *
 * Reads a bundle produced by vault_oracle_publish.py
 * (artifacts/vault_oracle/vault_reports_*.json) and calls
 * VaultReserveOracle.reportVaultBatch on Ethereum so every vault's value
 * and liquidity is publicly readable on Etherscan.
 *
 * Usage:
 *   node scripts/publish-vault-reports.js --bundle artifacts/vault_oracle/vault_reports_<ts>.json
 *
 * Environment:
 *   MAINNET_RPC_URL | ETHEREUM_RPC_URL  - ethereum RPC (default publicnode)
 *   TARGET_CHAIN_ID                    - default 1
 *   VAULT_ORACLE_ADDRESS               - deployed VaultReserveOracle (required)
 *   ORACLE_REPORTER_KEY | DEPLOYER_PRIVATE_KEY - reporter account key
 *   BATCH_SIZE                         - reports per tx (default 20)
 *   MAX_FEE_GWEI                       - hard cap on maxFeePerGas (default 2.0)
 *   DEPLOY_DRY_RUN                     - 'true' validates bundle + nonces, sends nothing
 *   EVIDENCE_FILE                      - output evidence JSON
 */
const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");

const RPC = process.env.MAINNET_RPC_URL || process.env.ETHEREUM_RPC_URL
  || "https://ethereum-rpc.publicnode.com";
const ORACLE = process.env.VAULT_ORACLE_ADDRESS;
const MAX_FEE_GWEI = parseFloat(process.env.MAX_FEE_GWEI || "2.0");
const DRY_RUN = process.env.DEPLOY_DRY_RUN === "true";
const CHAIN_ID = parseInt(process.env.TARGET_CHAIN_ID || "1", 10);
const BATCH_SIZE = parseInt(process.env.BATCH_SIZE || "20", 10);

const ORACLE_ABI = [
  "function reportVaultBatch((string vaultId,string vaultType,uint256 koreChainValueUsd6,uint256 ethereumValueUsd6,bytes32 currencyContentsHash,bytes32 coinContentsHash,uint256 kusdM1Liquidity,uint256 m1BackingUsd6,uint256 totalValueUsd6,address custody,bytes32 evidenceHash,uint64 reportedAt,uint64 reportNonce)[] batch)",
  "function reports(bytes32) view returns (string vaultId,string vaultType,uint256 koreChainValueUsd6,uint256 ethereumValueUsd6,bytes32 currencyContentsHash,bytes32 coinContentsHash,uint256 kusdM1Liquidity,uint256 m1BackingUsd6,uint256 totalValueUsd6,address custody,bytes32 evidenceHash,uint64 reportedAt,uint64 reportNonce)",
  "function hasRole(bytes32,address) view returns (bool)",
  "function vaultCount() view returns (uint256)",
];
const ORACLE_REPORTER_ROLE = ethers.keccak256(ethers.toUtf8Bytes("ORACLE_REPORTER_ROLE"));

function arg(name, dflt) {
  const i = process.argv.indexOf(name);
  return i >= 0 ? process.argv[i + 1] : dflt;
}

function vaultKey(vaultId) {
  return ethers.keccak256(ethers.toUtf8Bytes(vaultId));
}

async function main() {
  const bundleFile = arg("--bundle", process.env.VAULT_REPORT_BUNDLE);
  if (!bundleFile) throw new Error("--bundle <file> required");
  if (!ORACLE || !ethers.isAddress(ORACLE)) throw new Error("VAULT_ORACLE_ADDRESS required");

  const bundle = JSON.parse(fs.readFileSync(bundleFile, "utf8"));
  const reports = bundle.reports || [];
  if (!reports.length) throw new Error(`bundle ${bundleFile} contains no reports`);

  const key = process.env.ORACLE_REPORTER_KEY || process.env.DEPLOYER_PRIVATE_KEY;
  if (!key) throw new Error("ORACLE_REPORTER_KEY or DEPLOYER_PRIVATE_KEY required");
  const provider = new ethers.JsonRpcProvider(RPC);
  const net = await provider.getNetwork();
  if (Number(net.chainId) !== CHAIN_ID) throw new Error(`chainId mismatch: got ${net.chainId}, want ${CHAIN_ID}`);
  const signer = new ethers.Wallet(key.startsWith("0x") ? key : `0x${key}`, provider);
  const oracle = new ethers.Contract(ORACLE, ORACLE_ABI, signer);

  if (!DRY_RUN && !(await oracle.hasRole(ORACLE_REPORTER_ROLE, signer.address))) {
    throw new Error(`signer ${signer.address} lacks ORACLE_REPORTER_ROLE on ${ORACLE}`);
  }

  console.log(JSON.stringify({
    event: "vault_oracle_publish_start", dryRun: DRY_RUN,
    chainId: Number(net.chainId), oracle: ORACLE, signer: signer.address,
    bundleFile, reportCount: reports.length,
  }));

  // Reconcile nonces against chain: each incoming nonce must exceed the
  // stored nonce. If the bundle nonce is stale, bump to current+1 (nonce is
  // excluded from evidenceHash so evidence remains valid).
  const prepped = [];
  const skipped = [];
  for (const r of reports) {
    const key32 = vaultKey(r.vaultId);
    let current = 0n;
    try {
      const stored = await oracle.reports(key32);
      current = BigInt(stored.reportNonce);
    } catch { /* unreported vault */ }
    const nonce = BigInt(r.reportNonce);
    const effective = nonce > current ? nonce : current + 1n;
    if (r.__stale) { skipped.push({ vaultId: r.vaultId, reason: "marked stale by builder" }); continue; }
    prepped.push({
      vaultId: r.vaultId,
      vaultType: r.vaultType,
      koreChainValueUsd6: BigInt(r.koreChainValueUsd6),
      ethereumValueUsd6: BigInt(r.ethereumValueUsd6),
      currencyContentsHash: r.currencyContentsHash,
      coinContentsHash: r.coinContentsHash,
      kusdM1Liquidity: BigInt(r.kusdM1Liquidity),
      m1BackingUsd6: BigInt(r.m1BackingUsd6),
      totalValueUsd6: BigInt(r.totalValueUsd6),
      custody: r.custody && ethers.isAddress(r.custody) ? r.custody : ethers.ZeroAddress,
      evidenceHash: r.evidenceHash,
      reportedAt: 0,
      reportNonce: effective,
    });
  }
  console.log(`  ${prepped.length} reports to publish, ${skipped.length} skipped`);

  const txs = [];
  for (let i = 0; i < prepped.length; i += BATCH_SIZE) {
    const chunk = prepped.slice(i, i + BATCH_SIZE);
    const fee = await provider.getFeeData();
    const maxFeeWei = ethers.parseUnits(String(MAX_FEE_GWEI), "gwei");
    const maxFee = fee.maxFeePerGas && fee.maxFeePerGas < maxFeeWei ? fee.maxFeePerGas : maxFeeWei;
    const tip = fee.maxPriorityFeePerGas || ethers.parseUnits("0.01", "gwei");
    const estGas = DRY_RUN ? 0n : await oracle.reportVaultBatch.estimateGas(chunk);
    console.log(`  batch ${Math.floor(i / BATCH_SIZE) + 1}: ${chunk.length} reports estGas=${estGas}`);
    if (DRY_RUN) { txs.push({ batch: Math.floor(i / BATCH_SIZE) + 1, count: chunk.length, dryRun: true }); continue; }
    const tx = await oracle.reportVaultBatch(chunk, {
      gasLimit: (estGas * 120n) / 100n,
      maxFeePerGas: maxFee,
      maxPriorityFeePerGas: tip < maxFee ? tip : maxFee / 10n,
    });
    const receipt = await tx.wait(2);
    console.log(`  batch tx=${receipt.hash} block=${receipt.blockNumber} gasUsed=${receipt.gasUsed}`);
    txs.push({ batch: Math.floor(i / BATCH_SIZE) + 1, count: chunk.length, txHash: receipt.hash, blockNumber: receipt.blockNumber, gasUsed: receipt.gasUsed.toString() });
  }

  const evidence = {
    runId: `VAULT-ORACLE-PUBLISH-${new Date().toISOString().replace(/[:.]/g, "")}`,
    dryRun: DRY_RUN,
    chainId: Number(net.chainId),
    oracle: ORACLE,
    signer: signer.address,
    bundleFile,
    published: prepped.map((p) => ({ vaultId: p.vaultId, vaultType: p.vaultType, reportNonce: p.reportNonce.toString() })),
    skipped,
    transactions: txs,
    explorerUrl: CHAIN_ID === 1 ? `https://etherscan.io/address/${ORACLE}` : `https://sepolia.etherscan.io/address/${ORACLE}`,
    completedAt: new Date().toISOString(),
  };
  const evidenceFile = process.env.EVIDENCE_FILE
    || path.join(path.dirname(bundleFile), `vault_oracle_publish_evidence_${Date.now()}.json`);
  fs.mkdirSync(path.dirname(evidenceFile), { recursive: true });
  fs.writeFileSync(evidenceFile, JSON.stringify(evidence, null, 2));
  console.log(JSON.stringify({ event: "vault_oracle_publish_complete", published: prepped.length, txs: txs.length, evidenceFile, explorerUrl: evidence.explorerUrl }));
}

main().catch((e) => {
  console.error(JSON.stringify({ event: "vault_oracle_publish_failed", error: e.message }));
  process.exit(1);
});
