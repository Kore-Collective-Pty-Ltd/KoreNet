#!/usr/bin/env node
/* eslint-disable no-console */
/**
 * circulate-m1.js — OmegaPrime/OmegaFinal M1 (KUSDv2) circulation engine.
 *
 * Puts M1 into circulation through the only legitimate path:
 *   reserve attestation -> MonetaryLayerV2.mintM1 -> beneficiary/vault custody.
 *
 * M1 can only mint against attested reserves, so the script:
 *   1. Reads MonetaryLayerV2 + ReserveAttestationRegistry state -> mint headroom
 *   2. Optionally registers reserve attestations (ATTESTATIONS_JSON, ATTESTOR_ROLE)
 *   3. Mints M1 to beneficiary wallets / vault custody addresses
 *      (M1_ALLOCATIONS_JSON, TREASURY_ROLE)
 *
 * SAFE BY DEFAULT: without CIRCULATE_EXECUTE=true it prints the plan and
 * sends nothing (arm != launch — minting is a treasury state change).
 *
 * Environment:
 *   TARGET_CHAIN_ID                    - 7777 korechain (default) | 1 ethereum
 *   KORECHAIN_RPC_URL                  - korechain RPC
 *   MAINNET_RPC_URL | ETHEREUM_RPC_URL - ethereum RPC
 *   TREASURY_KEY | DEPLOYER_PRIVATE_KEY- TREASURY_ROLE signer
 *   M1_TOKEN                           - KUSDv2 address (defaults per chain)
 *   M1_MONETARY_LAYER                  - MonetaryLayerV2 address
 *   M1_RESERVE_REGISTRY                - ReserveAttestationRegistry address
 *   ATTESTATIONS_JSON                  - file or inline JSON [{attestationId,kind,valueUsd6,expiresAt,evidenceHash}]
 *   M1_ALLOCATIONS_JSON                - file or inline JSON {labelOrAddr: usdAmount}
 *   M1_BENEFICIARIES_FILE              - label->address map (default deployments/m1-beneficiary-wallets.json)
 *   MAX_FEE_GWEI                       - hard cap on maxFeePerGas (default 2.0)
 *   CIRCULATE_EXECUTE                  - 'true' actually sends transactions
 *   EVIDENCE_FILE                      - output evidence JSON
 */
const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");

const CHAIN_ID = parseInt(process.env.TARGET_CHAIN_ID || "7777", 10);
const IS_KORECHAIN = CHAIN_ID === 7777;
const RPC = IS_KORECHAIN
  ? (process.env.KORECHAIN_RPC_URL || "https://rpc.korenet.cloud")
  : (process.env.MAINNET_RPC_URL || process.env.ETHEREUM_RPC_URL || "https://ethereum-rpc.publicnode.com");
const DEFAULTS = IS_KORECHAIN
  ? {
      // Onchain-verified live deployment, chain 7777 (deployments/korechain-live-verified-20261011.json)
      m1: process.env.M1_TOKEN || "0x4E46a1Fc8f86e6eD9AeD7049db4e4E9e636F74Eb",
      ml: process.env.M1_MONETARY_LAYER || "0xDB1f2eBAC21cF2Fc618a6e558D441b4561fa8A79",
      reserves: process.env.M1_RESERVE_REGISTRY || "0xdD83410759485F0890D5F8b82093ae69700f69CE",
    }
  : {
      m1: "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1",   // KUSDv2 mainnet
      ml: "0xb28c23931275AbA9C791Ee6Eaa7A0dEF168C01D3",   // MonetaryLayerV2 mainnet
      reserves: "0x7E6382B65e6C799d9302881aE7643e52F2B89DCA",
    };
const M1 = process.env.M1_TOKEN || DEFAULTS.m1;
const ML = process.env.M1_MONETARY_LAYER || DEFAULTS.ml;
const RESERVES = process.env.M1_RESERVE_REGISTRY || DEFAULTS.reserves;
const EXECUTE = process.env.CIRCULATE_EXECUTE === "true";
const MAX_FEE_GWEI = parseFloat(process.env.MAX_FEE_GWEI || "2.0");
const USD6 = (x) => ethers.parseUnits(String(x), 6);

const ML_ABI = [
  "function outstandingM1Usd6() view returns (uint256)",
  "function outstandingM2Usd6() view returns (uint256)",
  "function collateralizationBps() view returns (uint16)",
  "function totalReserveUsd6() view returns (uint256)",
  "function freeReserveUsd6() view returns (uint256)",
  "function mintM1(address to, uint256 amountUsd6, string reason)",
  "function hasRole(bytes32,address) view returns (bool)",
];
const RES_ABI = [
  "function totalActiveValueUsd6() view returns (uint256)",
  "function registerAttestation(bytes32 attestationId, uint8 kind, uint256 valueUsd6, uint64 expiresAt, bytes32 evidenceHash)",
  "function hasRole(bytes32,address) view returns (bool)",
];
const TREASURY_ROLE = ethers.keccak256(ethers.toUtf8Bytes("TREASURY_ROLE"));
const ATTESTOR_ROLE = ethers.keccak256(ethers.toUtf8Bytes("ATTESTOR_ROLE"));

const KIND = { NCD: 0, SuretyBond: 1, NostroBalance: 2, SovereignTreasury: 3, PhysicalBullion: 4 };

function loadJson(spec, dflt) {
  if (!spec) return dflt;
  if (fs.existsSync(spec)) return JSON.parse(fs.readFileSync(spec, "utf8"));
  return JSON.parse(spec);
}

async function main() {
  const key = process.env.TREASURY_KEY || process.env.DEPLOYER_PRIVATE_KEY;
  if (!key) throw new Error("TREASURY_KEY or DEPLOYER_PRIVATE_KEY required");
  const provider = new ethers.JsonRpcProvider(RPC);
  const net = await provider.getNetwork();
  if (Number(net.chainId) !== CHAIN_ID) throw new Error(`chainId mismatch: got ${net.chainId}, want ${CHAIN_ID}`);
  if (!M1 || !ethers.isAddress(M1)) throw new Error("M1_TOKEN required (no KUSDv2 deployed on chain 7777 yet)");
  if (!ML || !ethers.isAddress(ML)) throw new Error("M1_MONETARY_LAYER required (no MonetaryLayerV2 deployed on chain 7777 yet)");
  const signer = new ethers.Wallet(key.startsWith("0x") ? key : `0x${key}`, provider);

  const ml = new ethers.Contract(ML, ML_ABI, signer);
  const reserves = RESERVES ? new ethers.Contract(RESERVES, RES_ABI, signer) : null;

  const [m1Out, m2Out, bps, reserveTotal, freeReserve] = await Promise.all([
    ml.outstandingM1Usd6(), ml.outstandingM2Usd6(), ml.collateralizationBps(),
    ml.totalReserveUsd6(), ml.freeReserveUsd6(),
  ]);
  const headroom = freeReserve;
  console.log(JSON.stringify({
    event: "m1_circulation_state", execute: EXECUTE, chainId: Number(net.chainId),
    signer: signer.address, m1Token: M1, monetaryLayer: ML, reserves: RESERVES || null,
    outstandingM1Usd: ethers.formatUnits(m1Out, 6),
    outstandingM2Usd: ethers.formatUnits(m2Out, 6),
    reserveTotalUsd: ethers.formatUnits(reserveTotal, 6),
    collateralizationBps: Number(bps),
    mintHeadroomUsd: ethers.formatUnits(headroom, 6),
  }));

  // ── optional: register reserve attestations ─────────────────────────────
  const attestations = loadJson(process.env.ATTESTATIONS_JSON, []);
  const txs = [];
  if (attestations.length) {
    if (!reserves) throw new Error("M1_RESERVE_REGISTRY required for attestations");
    if (EXECUTE && !(await reserves.hasRole(ATTESTOR_ROLE, signer.address)))
      throw new Error(`signer ${signer.address} lacks ATTESTOR_ROLE`);
    for (const a of attestations) {
      const kind = typeof a.kind === "string" ? KIND[a.kind] : a.kind;
      if (kind === undefined) throw new Error(`unknown reserve kind ${a.kind}`);
      const id = a.attestationId.startsWith("0x") ? a.attestationId : ethers.keccak256(ethers.toUtf8Bytes(a.attestationId));
      const ev = a.evidenceHash.startsWith("0x") ? a.evidenceHash : ethers.keccak256(ethers.toUtf8Bytes(a.evidenceHash));
      const args = [id, kind, USD6(a.valueUsd6), a.expiresAt, ev];
      if (!EXECUTE) { txs.push({ action: "registerAttestation", attestationId: id, valueUsd6: a.valueUsd6, dryRun: true }); continue; }
      const tx = await reserves.registerAttestation(...args);
      const r = await tx.wait(2);
      txs.push({ action: "registerAttestation", attestationId: id, valueUsd6: a.valueUsd6, txHash: r.hash });
      console.log(`  attested ${a.attestationId} $${a.valueUsd6} tx=${r.hash}`);
    }
  }

  // ── allocation plan ─────────────────────────────────────────────────────
  const allocFile = process.env.M1_ALLOCATIONS_JSON;
  const beneficiariesFile = process.env.M1_BENEFICIARIES_FILE
    || path.join(__dirname, "..", "deployments", "m1-beneficiary-wallets.json");
  const beneficiaries = fs.existsSync(beneficiariesFile)
    ? (JSON.parse(fs.readFileSync(beneficiariesFile, "utf8")).wallets || {})
    : {};
  const allocations = loadJson(allocFile, {});
  const plan = [];
  let totalUsd6 = 0n;
  for (const [label, usd] of Object.entries(allocations)) {
    const addr = ethers.isAddress(label) ? label : beneficiaries[label]?.address;
    if (!addr || !ethers.isAddress(addr)) throw new Error(`cannot resolve allocation target "${label}"`);
    const amountUsd6 = USD6(usd);
    totalUsd6 += amountUsd6;
    plan.push({ label, to: addr, usd, amountUsd6 });
  }
  if (plan.length) {
    if (EXECUTE && !(await ml.hasRole(TREASURY_ROLE, signer.address)))
      throw new Error(`signer ${signer.address} lacks TREASURY_ROLE`);
    const newReserveTotal = attestations.length
      ? reserveTotal + BigInt(attestations.reduce((s, a) => s + Number(a.valueUsd6) * 1e6, 0).toFixed(0))
      : reserveTotal;
    const required = ((m1Out + m2Out + totalUsd6) * BigInt(bps)) / 10000n;
    if (required > newReserveTotal)
      throw new Error(`insufficient reserves: need ${ethers.formatUnits(required, 6)} USD-6, have ${ethers.formatUnits(newReserveTotal, 6)}`);

    for (const p of plan) {
      const reason = `OMEGAFINAL-M1-CIRCULATION:${p.label}`;
      if (!EXECUTE) { txs.push({ action: "mintM1", ...p, amountUsd6: p.amountUsd6.toString(), dryRun: true }); continue; }
      const fee = await provider.getFeeData();
      const maxFeeWei = ethers.parseUnits(String(MAX_FEE_GWEI), "gwei");
      const maxFee = fee.maxFeePerGas && fee.maxFeePerGas < maxFeeWei ? fee.maxFeePerGas : maxFeeWei;
      const tip = fee.maxPriorityFeePerGas || ethers.parseUnits("0.01", "gwei");
      const tx = await ml.mintM1(p.to, p.amountUsd6, reason, {
        maxFeePerGas: maxFee, maxPriorityFeePerGas: tip < maxFee ? tip : maxFee / 10n,
      });
      const r = await tx.wait(2);
      txs.push({ action: "mintM1", ...p, amountUsd6: p.amountUsd6.toString(), txHash: r.hash, blockNumber: r.blockNumber });
      console.log(`  minted $${p.usd} M1 -> ${p.label} (${p.to}) tx=${r.hash}`);
    }
  }

  const evidence = {
    runId: `M1-CIRCULATION-${new Date().toISOString().replace(/[:.]/g, "")}`,
    tier: "OmegaPrime/OmegaFinal",
    execute: EXECUTE,
    chainId: Number(net.chainId),
    signer: signer.address,
    m1Token: M1,
    monetaryLayer: ML,
    reserves: RESERVES || null,
    stateBefore: {
      outstandingM1Usd6: m1Out.toString(),
      outstandingM2Usd6: m2Out.toString(),
      reserveTotalUsd6: reserveTotal.toString(),
      mintHeadroomUsd6: headroom.toString(),
    },
    plan, transactions: txs,
    completedAt: new Date().toISOString(),
  };
  const evidenceFile = process.env.EVIDENCE_FILE
    || path.join(__dirname, "..", "deployments", `m1-circulation-${net.chainId}-${Date.now()}.json`);
  fs.mkdirSync(path.dirname(evidenceFile), { recursive: true });
  fs.writeFileSync(evidenceFile, JSON.stringify(evidence, null, 2));
  console.log(JSON.stringify({
    event: "m1_circulation_complete", execute: EXECUTE,
    mints: plan.length, totalUsd6: totalUsd6.toString(), evidenceFile,
  }));
}

main().catch((e) => {
  console.error(JSON.stringify({ event: "m1_circulation_failed", error: e.message }));
  process.exit(1);
});
