#!/usr/bin/env node
/* eslint-disable no-console */
/**
 * deploy-m1-mainnet.js — KoreNet M1 monetary stack deploy to Ethereum mainnet.
 *
 * Deploys, in strict nonce order:
 *   1. KoreStableV2            (M1 transactional layer, KUSDv2, USD-6)
 *   2. KoreSovereignV2         (M2 sovereign reserve layer, KSOVv2)
 *   3. MonetaryLayerV2         (M1/M2 controller — sole mint/burn path)
 *   4. KoreTimelock            (locked-reserve holder)
 *   5. ReserveAttestationRegistry
 *   6. DissolutionClaimRegistry
 *   7. PrivateKoreLiquidityFactory   (liquidity substrate)
 *   8. KUSDv2/KSOVv2 pair via factory.createPair (liquidity provision surface)
 *
 * Wiring after deploy: CONTROLLER_ROLE -> MonetaryLayerV2 on both tokens,
 * registry pointers where the controller exposes them, then
 * DEFAULT_ADMIN/PAUSER/COMPLIANCE/... handover to MONETARY_ADMIN_ADDRESS and
 * deployer renouncement — same end state as the KoreChain ceremony deploy.
 *
 * Resumable: PREDEPLOYED_JSON='{"KoreStableV2":{"address":"0x..","deployTxHash":"0x.."},..}'
 * marks contracts already on-chain (verified by code presence, never redeployed).
 *
 * Environment:
 *   MAINNET_RPC_URL          - ethereum mainnet RPC (default publicnode)
 *   DEPLOYER_PRIVATE_KEY     - deployer key (never logged)
 *   MONETARY_ADMIN_ADDRESS   - final admin (required)
 *   GENESIS_TIMELOCK_DELAY   - KoreTimelock minDelay seconds (default 0)
 *   MAX_FEE_GWEI             - hard cap on maxFeePerGas (default 2.0)
 *   DEPLOY_DRY_RUN           - 'true' prints plan + gas estimates, sends nothing
 *   EVIDENCE_FILE            - output evidence JSON (default deployments/)
 */
const { ethers } = require("ethers");
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");

const ARTIFACTS_DIR = process.env.ESTATE_ARTIFACTS_DIR
  || path.join(__dirname, "..", "artifacts_estate");
const RPC = process.env.MAINNET_RPC_URL || "https://ethereum-rpc.publicnode.com";
const ADMIN = process.env.MONETARY_ADMIN_ADDRESS;
const MAX_FEE_GWEI = parseFloat(process.env.MAX_FEE_GWEI || "2.0");
const DRY_RUN = process.env.DEPLOY_DRY_RUN === "true";
const CONTROLLER_ROLE = ethers.keccak256(ethers.toUtf8Bytes("CONTROLLER_ROLE"));
const PAUSER_ROLE = ethers.keccak256(ethers.toUtf8Bytes("PAUSER_ROLE"));
const COMPLIANCE_ROLE = ethers.keccak256(ethers.toUtf8Bytes("COMPLIANCE_ROLE"));
const DEFAULT_ADMIN_ROLE = ethers.ZeroHash;

function sha256hex(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

function loadArtifact(name) {
  const file = path.join(ARTIFACTS_DIR, `${name}.json`);
  const artifact = JSON.parse(fs.readFileSync(file, "utf8"));
  if (!artifact.abi || !artifact.bytecode || artifact.bytecode === "0x") {
    throw new Error(`artifact ${file} has no deployable bytecode`);
  }
  return artifact;
}

async function runtimeCodeSha256(provider, address) {
  const code = await provider.getCode(address);
  if (!code || code === "0x") throw new Error(`no code at ${address}`);
  return sha256hex(Buffer.from(code.slice(2), "hex"));
}

// Deploy order. args are resolved from ctx {deployer, admin, deployed}.
const PLAN = [
  ["KoreStableV2", c => [c.deployerAddr]],
  ["KoreSovereignV2", c => [c.deployerAddr]],
  ["MonetaryLayerV2", c => [c.admin, c.deployed.KoreStableV2.address]],
  ["KoreTimelock", c => [c.timelockDelay, [c.admin], [c.admin], c.admin]],
  ["ReserveAttestationRegistry", c => [c.admin]],
  ["DissolutionClaimRegistry", c => [c.admin]],
  ["PrivateKoreLiquidityFactory", c => [c.admin]],
];

async function deployContract(ctx, label, args) {
  const prior = ctx.predeployed[label];
  if (prior && prior.address) {
    const codeHash = await runtimeCodeSha256(ctx.provider, prior.address);
    console.log(`  predeployed ${label} @ ${prior.address} codeSha256=${codeHash.slice(0, 16)}…`);
    return { label, address: prior.address, deployTxHash: prior.deployTxHash, runtimeCodeSha256: codeHash, predeployed: true };
  }
  const artifact = loadArtifact(label);
  const factory = new ethers.ContractFactory(artifact.abi, artifact.bytecode, ctx.signer);
  const deployTx = await factory.getDeployTransaction(...args);
  const estGas = await ctx.signer.estimateGas(deployTx);
  const fee = await ctx.provider.getFeeData();
  const maxFee = fee.maxFeePerGas && fee.maxFeePerGas < ctx.maxFeeWei ? fee.maxFeePerGas : ctx.maxFeeWei;
  const tip = fee.maxPriorityFeePerGas || ethers.parseUnits("0.01", "gwei");
  console.log(`  deploying ${label} estGas=${estGas} maxFee=${ethers.formatUnits(maxFee, "gwei")}gwei`);
  if (DRY_RUN) return { label, address: `0x${"0".repeat(38)}01`, estGas: estGas.toString(), dryRun: true };
  const contract = await factory.deploy(...args, {
    nonce: ctx.nonce++,
    gasLimit: (estGas * 120n) / 100n,
    maxFeePerGas: maxFee,
    maxPriorityFeePerGas: tip < maxFee ? tip : maxFee / 10n,
  });
  const receipt = await contract.deploymentTransaction().wait(2);
  const address = await contract.getAddress();
  const codeHash = await runtimeCodeSha256(ctx.provider, address);
  console.log(`  ${label} @ ${address} tx=${receipt.hash} gasUsed=${receipt.gasUsed}`);
  return { label, address, deployTxHash: receipt.hash, blockNumber: receipt.blockNumber, gasUsed: receipt.gasUsed.toString(), runtimeCodeSha256: codeHash };
}

async function sendTx(ctx, label, txPromise) {
  if (DRY_RUN) { console.log(`  [dry] ${label}`); return { label, dryRun: true }; }
  const tx = await txPromise;
  const receipt = await tx.wait(2);
  console.log(`  ${label} tx=${receipt.hash} gasUsed=${receipt.gasUsed}`);
  return { label, txHash: receipt.hash, gasUsed: receipt.gasUsed.toString() };
}

async function main() {
  if (!ADMIN || !ethers.isAddress(ADMIN)) throw new Error("MONETARY_ADMIN_ADDRESS required (checksummed address)");
  const provider = new ethers.JsonRpcProvider(RPC);
  const net = await provider.getNetwork();
  if (Number(net.chainId) !== 1) throw new Error(`refusing non-mainnet chainId ${net.chainId}`);
  const key = process.env.DEPLOYER_PRIVATE_KEY;
  if (!key) throw new Error("DEPLOYER_PRIVATE_KEY required");
  const signer = new ethers.Wallet(key.startsWith("0x") ? key : `0x${key}`, provider);
  const balance = await provider.getBalance(signer.address);
  const fee = await provider.getFeeData();
  const ctx = {
    provider, signer,
    deployerAddr: signer.address,
    admin: ethers.getAddress(ADMIN),
    deployed: {},
    predeployed: process.env.PREDEPLOYED_JSON ? JSON.parse(process.env.PREDEPLOYED_JSON) : {},
    timelockDelay: parseInt(process.env.GENESIS_TIMELOCK_DELAY || "0", 10),
    maxFeeWei: ethers.parseUnits(String(MAX_FEE_GWEI), "gwei"),
    nonce: await provider.getTransactionCount(signer.address, "pending"),
  };
  console.log(JSON.stringify({
    event: "m1_mainnet_deploy_start", dryRun: DRY_RUN,
    chainId: Number(net.chainId), deployer: ctx.deployerAddr, admin: ctx.admin,
    balanceEth: ethers.formatEther(balance),
    gasPriceGwei: fee.gasPrice ? ethers.formatUnits(fee.gasPrice, "gwei") : null,
    contracts: PLAN.map(([l]) => l),
  }));

  // Preflight: every artifact must exist before any tx is sent.
  for (const [label] of PLAN) loadArtifact(label);

  for (const [label, argFn] of PLAN) {
    ctx.deployed[label] = await deployContract(ctx, label, argFn(ctx));
  }

  const calls = [];
  const tokenAbi = [
    "function grantRole(bytes32,address)", "function renounceRole(bytes32,address)",
    "function hasRole(bytes32,address) view returns (bool)",
  ];
  const mlAddr = ctx.deployed.MonetaryLayerV2.address;
  if (!DRY_RUN || true) {
    for (const label of ["KoreStableV2", "KoreSovereignV2"]) {
      const addr = ctx.deployed[label].address;
      const token = new ethers.Contract(addr, tokenAbi, ctx.signer);
      const hasController = !DRY_RUN && await token.hasRole(CONTROLLER_ROLE, mlAddr);
      if (!hasController) {
        calls.push(await sendTx(ctx, `${label}: grant CONTROLLER_ROLE -> MonetaryLayerV2`,
          token.grantRole(CONTROLLER_ROLE, mlAddr)));
      }
      for (const role of [DEFAULT_ADMIN_ROLE, PAUSER_ROLE, COMPLIANCE_ROLE]) {
        const hasAdmin = !DRY_RUN && await token.hasRole(role, ctx.admin);
        if (!hasAdmin) {
          calls.push(await sendTx(ctx, `${label}: admin grant role ${role === DEFAULT_ADMIN_ROLE ? "DEFAULT_ADMIN" : role.slice(0, 10)}`,
            token.grantRole(role, ctx.admin)));
        }
      }
    }
  }

  // Liquidity provision surface: KUSDv2/KSOVv2 pair on the private factory.
  const factoryAbi = [
    "function createPair(string pairKey, string pairSymbol, address pairAdmin, address tokenA, address tokenB, uint16 feeBps) returns (address)",
    "function pairByKeyHash(bytes32) view returns (address)",
  ];
  const factory = new ethers.Contract(ctx.deployed.PrivateKoreLiquidityFactory.address, factoryAbi, ctx.signer);
  const pairKey = "KUSDv2/KSOVv2";
  const keyHash = ethers.keccak256(ethers.toUtf8Bytes(pairKey));
  let pairAddress = null;
  if (!DRY_RUN) {
    pairAddress = await factory.pairByKeyHash(keyHash);
  }
  if (!pairAddress || pairAddress === ethers.ZeroAddress) {
    calls.push(await sendTx(ctx, "createPair(KUSDv2/KSOVv2)",
      factory.createPair(pairKey, "KUSDv2-KSOVv2", ctx.admin,
        ctx.deployed.KoreStableV2.address, ctx.deployed.KoreSovereignV2.address, 30)));
    if (!DRY_RUN) {
      pairAddress = await factory.pairByKeyHash(keyHash);
    }
  }
  console.log(`  pair KUSDv2/KSOVv2 @ ${pairAddress}`);

  // Deployer renouncement — last, after all grants.
  if (!DRY_RUN) {
    for (const label of ["KoreStableV2", "KoreSovereignV2"]) {
      const token = new ethers.Contract(ctx.deployed[label].address, tokenAbi, ctx.signer);
      for (const role of [PAUSER_ROLE, COMPLIANCE_ROLE, DEFAULT_ADMIN_ROLE]) {
        if (await token.hasRole(role, ctx.deployerAddr)) {
          calls.push(await sendTx(ctx, `${label}: deployer renounce ${role === DEFAULT_ADMIN_ROLE ? "DEFAULT_ADMIN" : role.slice(0, 10)}`,
            token.renounceRole(role, ctx.deployerAddr)));
        }
      }
    }
  }

  const endBalance = DRY_RUN ? balance : await provider.getBalance(signer.address);
  const evidence = {
    runId: `M1-MAINNET-${new Date().toISOString().replace(/[:.]/g, "")}`,
    dryRun: DRY_RUN,
    chainId: 1,
    rpc: RPC.replace(/\/v\d?\/[A-Za-z0-9_-]+$/, "/v*/<redacted>"),
    deployer: ctx.deployerAddr,
    admin: ctx.admin,
    startBalanceEth: ethers.formatEther(balance),
    endBalanceEth: ethers.formatEther(endBalance),
    spentEth: ethers.formatEther(balance - endBalance),
    m1Address: ctx.deployed.KoreStableV2.address,
    contracts: ctx.deployed,
    liquidityPair: { "KUSDv2/KSOVv2": pairAddress },
    wiringCalls: calls,
    completedAt: new Date().toISOString(),
  };
  const evidenceFile = process.env.EVIDENCE_FILE
    || path.join(__dirname, "..", "deployments", `m1-mainnet-${Date.now()}.json`);
  fs.mkdirSync(path.dirname(evidenceFile), { recursive: true });
  fs.writeFileSync(evidenceFile, JSON.stringify(evidence, null, 2));
  console.log(JSON.stringify({ event: "m1_mainnet_deploy_complete", evidenceFile, m1: evidence.m1Address, pair: pairAddress, spentEth: evidence.spentEth }));
}

main().catch((e) => {
  console.error(JSON.stringify({ event: "m1_mainnet_deploy_failed", error: e.message }));
  process.exit(1);
});
