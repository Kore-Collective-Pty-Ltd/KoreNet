#!/usr/bin/env node
/* eslint-disable no-console */
/**
 * deploy-vault-oracle.js — Deploy the KoreNet VaultReserveOracle to Ethereum.
 *
 * The oracle is the on-chain read surface for every vault of every type:
 * value on KoreChain and Ethereum, currency/coin contents commitments,
 * M1 (KUSDv2) liquidity backing and total dollar value — all readable on
 * Etherscan, plus revocable proof-of-funds records for lending.
 *
 * Environment:
 *   MAINNET_RPC_URL | ETHEREUM_RPC_URL  - ethereum RPC (default publicnode)
 *   TARGET_CHAIN_ID                    - default 1 (mainnet); 11155111 sepolia
 *   DEPLOYER_PRIVATE_KEY               - deployer key (never logged)
 *   ORACLE_ADMIN_ADDRESS               - final admin (required)
 *   ORACLE_REPORTER_ADDRESS            - EOA/service account granted ORACLE_REPORTER_ROLE
 *   KUSDV2_ADDRESS                     - M1 token (default: mainnet KUSDv2)
 *   MAX_FEE_GWEI                       - hard cap on maxFeePerGas (default 2.0)
 *   DEPLOY_DRY_RUN                     - 'true' prints plan + gas estimates, sends nothing
 *   EVIDENCE_FILE                      - output evidence JSON (default deployments/)
 *   PREDEPLOYED_ORACLE                 - existing oracle address to skip deploy
 */
const { ethers } = require("ethers");
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");

const ARTIFACTS_DIR = process.env.ESTATE_ARTIFACTS_DIR
  || path.join(__dirname, "..", "artifacts_estate");
const RPC = process.env.MAINNET_RPC_URL || process.env.ETHEREUM_RPC_URL
  || "https://ethereum-rpc.publicnode.com";
const ADMIN = process.env.ORACLE_ADMIN_ADDRESS || process.env.MONETARY_ADMIN_ADDRESS;
const REPORTER = process.env.ORACLE_REPORTER_ADDRESS || "";
const KUSDV2 = process.env.KUSDV2_ADDRESS
  || "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1"; // KoreStableV2 mainnet (m1-mainnet deploy evidence)
const MAX_FEE_GWEI = parseFloat(process.env.MAX_FEE_GWEI || "2.0");
const DRY_RUN = process.env.DEPLOY_DRY_RUN === "true";
const CHAIN_ID = parseInt(process.env.TARGET_CHAIN_ID || "1", 10);
const ORACLE_REPORTER_ROLE = ethers.keccak256(ethers.toUtf8Bytes("ORACLE_REPORTER_ROLE"));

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

async function main() {
  if (!ADMIN || !ethers.isAddress(ADMIN)) throw new Error("ORACLE_ADMIN_ADDRESS required (checksummed address)");
  if (!ethers.isAddress(KUSDV2)) throw new Error("KUSDV2_ADDRESS invalid");

  const provider = new ethers.JsonRpcProvider(RPC);
  const net = await provider.getNetwork();
  if (Number(net.chainId) !== CHAIN_ID) throw new Error(`chainId mismatch: got ${net.chainId}, want ${CHAIN_ID}`);

  const key = process.env.DEPLOYER_PRIVATE_KEY;
  if (!key) throw new Error("DEPLOYER_PRIVATE_KEY required");
  const signer = new ethers.Wallet(key.startsWith("0x") ? key : `0x${key}`, provider);
  const balance = await provider.getBalance(signer.address);
  const fee = await provider.getFeeData();
  const maxFeeWei = ethers.parseUnits(String(MAX_FEE_GWEI), "gwei");
  const maxFee = fee.maxFeePerGas && fee.maxFeePerGas < maxFeeWei ? fee.maxFeePerGas : maxFeeWei;
  const tip = fee.maxPriorityFeePerGas || ethers.parseUnits("0.01", "gwei");

  console.log(JSON.stringify({
    event: "vault_oracle_deploy_start", dryRun: DRY_RUN,
    chainId: Number(net.chainId), deployer: signer.address,
    admin: ADMIN, reporter: REPORTER || null, m1Token: KUSDV2,
    balanceEth: ethers.formatEther(balance),
    gasPriceGwei: fee.gasPrice ? ethers.formatUnits(fee.gasPrice, "gwei") : null,
  }));

  // Sanity: M1 token must be a contract on this chain.
  if (!DRY_RUN) {
    const code = await provider.getCode(KUSDV2);
    if (!code || code === "0x") throw new Error(`no KUSDv2 code at ${KUSDV2} on chain ${net.chainId}`);
  }

  let oracleAddress, deployTxHash, codeHash;
  const prior = process.env.PREDEPLOYED_ORACLE;
  if (prior && ethers.isAddress(prior)) {
    codeHash = await runtimeCodeSha256(provider, prior);
    oracleAddress = prior;
    console.log(`  predeployed VaultReserveOracle @ ${prior} codeSha256=${codeHash.slice(0, 16)}…`);
  } else {
    const artifact = loadArtifact("VaultReserveOracle");
    const factory = new ethers.ContractFactory(artifact.abi, artifact.bytecode, signer);
    const deployTx = await factory.getDeployTransaction(ADMIN, KUSDV2);
    const estGas = await signer.estimateGas(deployTx);
    console.log(`  deploying VaultReserveOracle estGas=${estGas} maxFee=${ethers.formatUnits(maxFee, "gwei")}gwei`);
    if (DRY_RUN) {
      console.log(JSON.stringify({ event: "vault_oracle_deploy_dryrun", estGas: estGas.toString() }));
      return;
    }
    const contract = await factory.deploy(ADMIN, KUSDV2, {
      gasLimit: (estGas * 120n) / 100n,
      maxFeePerGas: maxFee,
      maxPriorityFeePerGas: tip < maxFee ? tip : maxFee / 10n,
    });
    const receipt = await contract.deploymentTransaction().wait(2);
    oracleAddress = await contract.getAddress();
    deployTxHash = receipt.hash;
    codeHash = await runtimeCodeSha256(provider, oracleAddress);
    console.log(`  VaultReserveOracle @ ${oracleAddress} tx=${deployTxHash} gasUsed=${receipt.gasUsed}`);
  }

  // Grant ORACLE_REPORTER_ROLE to the off-chain pipeline account. grantReporter
  // is DEFAULT_ADMIN_ROLE-only, and the constructor gives that role to ADMIN, not
  // the deployer; attempting it from a non-admin signer would revert after the
  // deploy and lose the evidence, so record it as pending for the admin instead.
  const grants = [];
  if (!DRY_RUN && REPORTER && ethers.isAddress(REPORTER)) {
    const oracle = new ethers.Contract(oracleAddress, [
      "function hasRole(bytes32,address) view returns (bool)",
      "function grantReporter(address)",
    ], signer);
    if (await oracle.hasRole(ORACLE_REPORTER_ROLE, REPORTER)) {
      grants.push({ action: "grantReporter", to: REPORTER, status: "already-granted" });
    } else if (await oracle.hasRole(ethers.ZeroHash, signer.address)) {
      const tx = await oracle.grantReporter(REPORTER, { maxFeePerGas: maxFee, maxPriorityFeePerGas: tip < maxFee ? tip : maxFee / 10n });
      const r = await tx.wait(2);
      grants.push({ action: "grantReporter", to: REPORTER, status: "granted", txHash: r.hash });
      console.log(`  granted ORACLE_REPORTER_ROLE -> ${REPORTER} tx=${r.hash}`);
    } else {
      grants.push({ action: "grantReporter", to: REPORTER, status: "pending", requiredSigner: ADMIN });
      console.log(JSON.stringify({ event: "vault_oracle_reporter_grant_pending", reporter: REPORTER, requiredSigner: ADMIN }));
    }
  }

  const endBalance = DRY_RUN ? balance : await provider.getBalance(signer.address);
  const evidence = {
    runId: `VAULT-ORACLE-${new Date().toISOString().replace(/[:.]/g, "")}`,
    dryRun: DRY_RUN,
    chainId: Number(net.chainId),
    rpc: RPC.replace(/\/v\d?\/[A-Za-z0-9_-]+$/, "/v*/<redacted>"),
    deployer: signer.address,
    admin: ADMIN,
    reporter: REPORTER || null,
    m1Token: KUSDV2,
    oracle: oracleAddress,
    deployTxHash: deployTxHash || null,
    runtimeCodeSha256: codeHash || null,
    grants,
    spentEth: ethers.formatEther(balance - endBalance),
    verifyCommand: `npx hardhat verify --network ${CHAIN_ID === 1 ? "ethereum" : "sepolia"} ${oracleAddress} ${ADMIN} ${KUSDV2}`,
    explorerUrl: CHAIN_ID === 1
      ? `https://etherscan.io/address/${oracleAddress}`
      : `https://sepolia.etherscan.io/address/${oracleAddress}`,
    completedAt: new Date().toISOString(),
  };
  const evidenceFile = process.env.EVIDENCE_FILE
    || path.join(__dirname, "..", "deployments", `vault-oracle-${net.chainId}-${Date.now()}.json`);
  fs.mkdirSync(path.dirname(evidenceFile), { recursive: true });
  fs.writeFileSync(evidenceFile, `${JSON.stringify(evidence, null, 2)}\n`);
  console.log(JSON.stringify({ event: "vault_oracle_deploy_complete", oracle: oracleAddress, evidenceFile, explorerUrl: evidence.explorerUrl }));
}

main().catch((e) => {
  console.error(JSON.stringify({ event: "vault_oracle_deploy_failed", error: e.message }));
  process.exit(1);
});
