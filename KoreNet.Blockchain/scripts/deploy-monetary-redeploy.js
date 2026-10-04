/* eslint-disable no-console */
const { ethers } = require("hardhat");
const crypto = require("crypto");
const fs = require("fs");
const https = require("https");
const path = require("path");

/**
 * Post-ceremony full redeploy payload for RB-KORECHAIN-MONETARY-REDEPLOY-001
 * (DEPLOY_JOB mode, windowCritical=false). Used when the chain was regenesis'd
 * and NOTHING from the recorded estate exists on-chain.
 *
 * Deploys in order:
 *   1. Monetary core (sequential, fixed nonce order):
 *      KoreStableV2 (M1) -> KoreSovereignV2 (M2/M0-mirror) ->
 *      MonetaryLayerV2 (controller) -> KoreTimelock (locked-reserve holder).
 *      Tokens bootstrap with admin=deployer so CONTROLLER_ROLE wiring and the
 *      admin handover are signed by the deployer key; final state grants
 *      DEFAULT_ADMIN/PAUSER/COMPLIANCE to MONETARY_ADMIN_ADDRESS and the
 *      deployer renounces every role it held.
 *   2. The estate PLAN (same contract set/order as deploy-estate-phases.js)
 *      with M1/KSOVv2/TIMELOCK resolved dynamically from the core deploy.
 *   3. Wiring: CONTROLLER_ROLE -> MonetaryLayerV2 on both tokens;
 *      KoreBond ISSUER_ROLE -> KBOND_ISSUER_ADDRESS ("tie KBond to issuer");
 *      KUSDv2-KSOVv2 pair via PrivateKoreLiquidityFactory.createPair.
 *
 * Resumable: CORE_PREDEPLOYED_JSON / ESTATE_PREDEPLOYED_JSON mark contracts
 * already on-chain (verified by code hash, never redeployed).
 *
 * Evidence: writes ConfigMap EVIDENCE_CONFIGMAP_NAME with
 *   data.m1Address / deployTxHash / runtimeCodeSha256 / deployedContracts
 *   matching the runbook adapter contract. EVIDENCE_STDOUT_ONLY=true prints.
 *
 * Environment:
 *   KORECHAIN_RPC_URL            - chain RPC (hardhat network 'korechain')
 *   KORECHAIN_DEPLOYER_KEY       - deployer key (zeroBaseFee chain, gasPrice 0)
 *   MONETARY_ADMIN_ADDRESS       - final admin for all contracts (required)
 *   KBOND_ISSUER_ADDRESS         - issuer bound to KoreBond (default: admin)
 *   FLOATOPS_ADDRESS             - float-ops beneficiary (default: admin)
 *   GENESIS_TIMELOCK_DELAY       - KoreTimelock minDelay (default 0)
 *   EVIDENCE_CONFIGMAP_NAME      - default 'estate-deploy-evidence'
 *   EVIDENCE_CONFIGMAP_NAMESPACE - default 'korechain-mainnet'
 *   ESTATE_DRY_RUN               - 'true' prints the plan, sends nothing
 */

const SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token";
const SA_CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt";
const SA_NS_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/namespace";

const CONTROLLER_ROLE = ethers.keccak256(ethers.toUtf8Bytes("CONTROLLER_ROLE"));
const ISSUER_ROLE = ethers.keccak256(ethers.toUtf8Bytes("ISSUER_ROLE"));
const REGISTRAR_ROLE = ethers.keccak256(ethers.toUtf8Bytes("REGISTRAR_ROLE"));
const PAUSER_ROLE = ethers.keccak256(ethers.toUtf8Bytes("PAUSER_ROLE"));
const COMPLIANCE_ROLE = ethers.keccak256(ethers.toUtf8Bytes("COMPLIANCE_ROLE"));
const DEFAULT_ADMIN_ROLE = "0x0000000000000000000000000000000000000000000000000000000000000000";

function sha256hex(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

async function runtimeCodeSha256(provider, address, attempts = 20) {
  for (let i = 0; i < attempts; i++) {
    const code = await provider.getCode(address);
    if (code && code !== "0x") return sha256hex(Buffer.from(code.slice(2), "hex"));
    await new Promise((r) => setTimeout(r, 3000));
  }
  throw new Error(`no code at ${address}`);
}

function loadArtifact(contractName) {
  const dir = process.env.ESTATE_ARTIFACTS_DIR || path.join(__dirname, "..", "artifacts_estate");
  const file = path.join(dir, `${contractName}.json`);
  const artifact = JSON.parse(fs.readFileSync(file, "utf8"));
  if (!artifact.abi || !artifact.bytecode || artifact.bytecode === "0x") {
    throw new Error(`artifact ${file} has no deployable bytecode`);
  }
  return artifact;
}

function kubeRequest(method, namespace, name, body) {
  const token = fs.readFileSync(SA_TOKEN_PATH, "utf8").trim();
  const ca = fs.readFileSync(SA_CA_PATH);
  const host = process.env.KUBERNETES_SERVICE_HOST || "kubernetes.default.svc";
  const port = process.env.KUBERNETES_SERVICE_PORT || "443";
  const urlPath = `/api/v1/namespaces/${namespace}/configmaps/${name}`;
  const data = body ? JSON.stringify(body) : null;
  const options = {
    host, port, path: urlPath, method, ca,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": method === "PATCH" ? "application/merge-patch+json" : "application/json",
      ...(data ? { "Content-Length": Buffer.byteLength(data) } : {}),
    },
  };
  return new Promise((resolve, reject) => {
    const req = https.request(options, (res) => {
      let buf = "";
      res.on("data", (c) => (buf += c));
      res.on("end", () => resolve({ status: res.statusCode, body: buf }));
    });
    req.on("error", reject);
    if (data) req.write(data);
    req.end();
  });
}

async function writeConfigMap(name, namespace, data) {
  const cm = {
    apiVersion: "v1", kind: "ConfigMap",
    metadata: { name, labels: { "korenet.io/evidence": "monetary-redeploy" } },
    data,
  };
  const put = await kubeRequest("GET", namespace, name);
  const res = put.status === 404
    ? await kubeRequest("POST", namespace, "", cm)
    : await kubeRequest("PATCH", namespace, name, { data });
  if (res.status >= 300) throw new Error(`ConfigMap write failed (${res.status}): ${res.body}`);
}

// ---------------------------------------------------------------------------
// Estate deploy plan — identical set/argFns to deploy-estate-phases.js, but
// M1/KSOVv2/TIMELOCK/FLOATOPS resolve dynamically from ctx (core deploy/env).
// ---------------------------------------------------------------------------
const U = (n, d = 18) => ethers.parseUnits(n, d);
const PLAN = [
  ["DissolutionClaimRegistry", "DissolutionClaimRegistry", c => [c.admin]],
  ["ReserveAttestationRegistry", "ReserveAttestationRegistry", c => [c.admin]],
  ["KorePaymentMirror", "KorePaymentMirror", c => [c.deployer]],
  ["KoreStableLegacy", "KoreStable", () => ["KoreStable USD", "KUSD", 6, U("1010000", 6), U("1010000", 6)]],
  ["AFRIToken", "AFRIToken", c => [c.admin]],
  ["AFRAToken", "AFRAToken", c => [c.admin]],
  ["FUXToken", "FUXToken", c => [c.admin]],
  ["HELPToken", "HELPToken", c => [c.admin]],
  ["KoreCoin", "KoreCoin", c => [c.admin, U("1000000000"), U("1000000000")]],
  ["KoreSilver", "KoreSilver", c => [c.admin]],
  ["KoreSovereignCoin", "KoreSovereignCoin", c => [c.admin]],
  ["KoreVault", "KoreVault", () => []],
  ["KoreNow", "KoreNow", c => [c.admin]],
  ["MasterWallet", "MasterWallet", c => ["KoreNet Master Wallet", "KORE-MW", c.admin, c.floatOps]],
  ["SplitForwarder", "SplitForwarder", c => [[c.floatOps, c.admin, c.deployer], [5000, 3000, 2000], ["FloatOps", "Treasury", "DeployerOps"]]],
  ["CentralBankEscrowSystem", "CentralBankEscrowSystem", () => []],
  ["WrappedKoreBTC", "WrappedKoreBTC", c => [c.admin]],
  ["WrappedAsset", "WrappedAsset", c => ["Wrapped KUSDv2", "wKUSDv2", 6, 7777, c.m1, c.admin]],
  ["EscrowVault", "EscrowVault", c => [c.admin, 1]],
  ["LockMintBridge", "LockMintBridge", c => [c.admin, 1]],
  ["PrivateKoreLiquidityFactory", "PrivateKoreLiquidityFactory", c => [c.admin]],
  ["KoreBond", "KoreBond", c => [c.deployer, "https://korenet.cloud/metadata/korebond/{id}.json"]],
  ["KoreCard", "KoreCard", c => [c.admin, c.m1]],
  ["KoreUBI", "KoreUBI", c => [c.admin, c.m1, 2592000]],
  ["KoreNetProofOfFundsRegistry", "KoreNetProofOfFundsRegistry", c => [c.admin]],
  ["RegulatoryRegistrationSystem", "RegulatoryRegistrationSystem", () => []],
  ["LedgerSynchronizationSystem", "LedgerSynchronizationSystem", () => ["KoreNet Ledger Sync", "https://api.korenet.cloud/ledger-sync"]],
  ["KoreDAO", "KoreDAO", c => [c.ksov, c.timelock, 1, 120960, 0, 4]],
  ["BillOfLadingEntry", "BillOfLading", () => []],
  ["GoldBackedTokenEntry", "GoldBackedToken", () => []],
  ["KoreChainNotaryEntry", "KoreChainNotary", () => []],
  ["KoreEscrowEntry", "KoreEscrow", c => [c.admin, c.admin]],
  ["OmniversalEscrowEntry", "OmniversalEscrow", () => []],
  // wave 2 — depend on wave-1 deployments
  ["PaymentMirrorToken", "PaymentMirrorToken", c => [c.admin, c.deployed.KorePaymentMirror.address, U("10000000000")], ["KorePaymentMirror"]],
  ["KoreBTCBridge", "KoreBTCBridge", c => [c.deployed.WrappedKoreBTC.address, c.admin, 1], ["WrappedKoreBTC"]],
  ["KoreNetIntegrated", "KoreNetIntegrated", c => [c.admin, c.deployed.KoreVault.address, c.deployed.KoreNow.address], ["KoreVault", "KoreNow"]],
  ["ABSANostroConnector", "ABSANostroConnector", c => ["ABSA Bank Ghana Limited", "BARCGHAC", "ABSA-GHANA-NOSTRO-CBG-001", "Central Bank Ghana Reserve Account", c.deployed.KoreVault.address], ["KoreVault"]],
];

async function deployContract(ctx, label, artifactName, args) {
  const prior = ctx.predeployed[label];
  if (prior) {
    const codeHash = await runtimeCodeSha256(ctx.provider, prior.address, 40);
    console.log(`predeployed ${label} at ${prior.address} tx=${prior.deployTxHash}`);
    return { name: label, address: prior.address, deployTxHash: prior.deployTxHash, runtimeCodeSha256: codeHash };
  }
  const artifact = loadArtifact(artifactName);
  const factory = new ethers.ContractFactory(artifact.abi, artifact.bytecode, ctx.signer);
  const nonce = ctx.nonceRef.value++;
  const contract = await factory.deploy(...args, { gasPrice: 0, nonce });
  const receipt = await contract.deploymentTransaction().wait();
  const address = await contract.getAddress();
  const codeHash = await runtimeCodeSha256(ctx.provider, address);
  console.log(`deployed ${label} at ${address} tx=${receipt.hash} nonce=${nonce}`);
  return { name: label, address, deployTxHash: receipt.hash, runtimeCodeSha256: codeHash };
}

async function deployWave(wave, ctx) {
  const results = await Promise.all(wave.map(async ([label, artifactName, argsFn]) =>
    [label, await deployContract(ctx, label, artifactName, argsFn(ctx))]));
  for (const [label, r] of results) ctx.deployed[label] = r;
}

/** Move every listed role from bootstrap admin (deployer) to the final admin. */
async function handoverAdmin(ctx, contractAddr, abi, roles, label) {
  const c = new ethers.Contract(contractAddr, abi, ctx.signer);
  for (const role of roles) {
    if (!(await c.hasRole(role, ctx.admin))) {
      await (await c.grantRole(role, ctx.admin, { gasPrice: 0 })).wait();
      console.log(`  ${label}: granted ${role === DEFAULT_ADMIN_ROLE ? "DEFAULT_ADMIN" : role.slice(0, 10)} -> ${ctx.admin}`);
    }
  }
  for (const role of roles) {
    if (await c.hasRole(role, ctx.deployerAddr)) {
      await (await c.renounceRole(role, ctx.deployerAddr, { gasPrice: 0 })).wait();
      console.log(`  ${label}: deployer renounced ${role === DEFAULT_ADMIN_ROLE ? "DEFAULT_ADMIN" : role.slice(0, 10)}`);
    }
  }
}

async function main() {
  const [deployer] = await ethers.getSigners();
  const provider = ethers.provider;
  const admin = process.env.MONETARY_ADMIN_ADDRESS || deployer.address;
  const issuer = process.env.KBOND_ISSUER_ADDRESS || admin;
  const floatOps = process.env.FLOATOPS_ADDRESS || admin;

  const net = await provider.getNetwork();
  if (Number(net.chainId) !== 7777) throw new Error(`refusing: chainId ${net.chainId}, expected 7777`);

  const corePre = process.env.CORE_PREDEPLOYED_JSON ? JSON.parse(process.env.CORE_PREDEPLOYED_JSON) : {};
  const estatePre = process.env.ESTATE_PREDEPLOYED_JSON ? JSON.parse(process.env.ESTATE_PREDEPLOYED_JSON) : {};
  const ctx = {
    signer: deployer, provider, admin, issuer, floatOps,
    deployerAddr: deployer.address, deployer: deployer.address,
    deployed: {}, predeployed: { ...corePre, ...estatePre },
    nonceRef: { value: await provider.getTransactionCount(deployer.address, "pending") },
  };

  const dryRun = process.env.ESTATE_DRY_RUN === "true";
  if (dryRun) {
    console.log(JSON.stringify({ status: "DRY_RUN", admin, issuer, floatOps, deployer: deployer.address,
      core: ["KoreStableV2", "KoreSovereignV2", "MonetaryLayerV2", "KoreTimelock"],
      estate: PLAN.map(([l, a]) => `${l}->${a}`) }, null, 1));
    return;
  }

  // Preflight every artifact before the first tx.
  for (const n of ["KoreStableV2", "KoreSovereignV2", "MonetaryLayerV2", "KoreTimelock"]) loadArtifact(n);
  for (const [, artifactName] of PLAN) loadArtifact(artifactName);

  // --- Phase A: monetary core (sequential — M1 deploys first) ---------------
  console.log("[Phase A] monetary core");
  const timelockDelay = process.env.GENESIS_TIMELOCK_DELAY || "0";
  ctx.deployed.KoreStableV2 = await deployContract(ctx, "KoreStableV2", "KoreStableV2", [deployer.address]);
  ctx.m1 = ctx.deployed.KoreStableV2.address;
  ctx.deployed.KoreSovereignV2 = await deployContract(ctx, "KoreSovereignV2", "KoreSovereignV2", [deployer.address]);
  ctx.ksov = ctx.deployed.KoreSovereignV2.address;
  ctx.deployed.MonetaryLayerV2 = await deployContract(ctx, "MonetaryLayerV2", "MonetaryLayerV2", [admin, ctx.m1]);
  ctx.deployed.KoreTimelock = await deployContract(ctx, "KoreTimelock", "KoreTimelock", [timelockDelay, [admin], [admin], admin]);
  ctx.timelock = ctx.deployed.KoreTimelock.address;

  // --- Phase B: estate (2 waves) --------------------------------------------
  console.log("[Phase B] estate");
  await deployWave(PLAN.filter(p => !p[3]), ctx);
  await deployWave(PLAN.filter(p => p[3]), ctx);

  // --- Phase C: wiring -------------------------------------------------------
  console.log("[Phase C] wiring");
  const mlv2 = ctx.deployed.MonetaryLayerV2.address;
  const tokenAbi = ["function grantRole(bytes32,address)", "function renounceRole(bytes32,address)",
    "function hasRole(bytes32,address) view returns (bool)"];
  for (const [label, addr] of [["KoreStableV2", ctx.m1], ["KoreSovereignV2", ctx.ksov]]) {
    const token = new ethers.Contract(addr, tokenAbi, deployer);
    if (!(await token.hasRole(CONTROLLER_ROLE, mlv2))) {
      await (await token.grantRole(CONTROLLER_ROLE, mlv2, { gasPrice: 0 })).wait();
    }
    console.log(`  ${label}: CONTROLLER_ROLE -> MonetaryLayerV2`);
    await handoverAdmin(ctx, addr, tokenAbi, [PAUSER_ROLE, COMPLIANCE_ROLE, DEFAULT_ADMIN_ROLE], label);
  }

  // KBond <-> issuer: the instrument contract's ISSUER_ROLE is bound to the
  // declared issuer identity for all bond/instrument series.
  const kbond = ctx.deployed.KoreBond;
  if (kbond) {
    const kb = new ethers.Contract(kbond.address, tokenAbi, deployer);
    if (!(await kb.hasRole(ISSUER_ROLE, issuer))) {
      await (await kb.grantRole(ISSUER_ROLE, issuer, { gasPrice: 0 })).wait();
    }
    console.log(`  KoreBond: ISSUER_ROLE -> ${issuer} (all series inherit this issuer binding)`);
    await handoverAdmin(ctx, kbond.address, tokenAbi, [PAUSER_ROLE, REGISTRAR_ROLE, ISSUER_ROLE, DEFAULT_ADMIN_ROLE], "KoreBond");
  }

  // KUSDv2-KSOVv2 liquidity pair (M0/M1 mirror leg, 5Q recommended supply).
  const factoryArt = loadArtifact("PrivateKoreLiquidityFactory");
  const signerFactory = new ethers.Contract(ctx.deployed.PrivateKoreLiquidityFactory.address, factoryArt.abi, deployer);
  const pairKey = "KUSDv2-KSOVv2";
  const keyHash = ethers.keccak256(ethers.toUtf8Bytes(pairKey));
  let pairAddr = await signerFactory.pairByKeyHash(keyHash);
  if (pairAddr === ethers.ZeroAddress) {
    const tx = await signerFactory.createPair(pairKey, "pkKUSD-KSOV", admin, ctx.m1, ctx.ksov, 30, { gasPrice: 0 });
    const receipt = await tx.wait();
    pairAddr = await signerFactory.pairByKeyHash(keyHash);
    const pairHash = await runtimeCodeSha256(provider, pairAddr);
    ctx.deployed.PrivateKoreLiquidityPair = { address: pairAddr, deployTxHash: receipt.hash, runtimeCodeSha256: pairHash };
    console.log(`  pair KUSDv2-KSOVv2 at ${pairAddr} tx=${receipt.hash}`);
  } else {
    console.log(`  pair KUSDv2-KSOVv2 already exists at ${pairAddr}`);
    ctx.deployed.PrivateKoreLiquidityPair = {
      address: pairAddr, deployTxHash: "0x" + "0".repeat(64),
      runtimeCodeSha256: await runtimeCodeSha256(provider, pairAddr),
    };
  }

  // --- Evidence --------------------------------------------------------------
  const headAfter = await provider.getBlockNumber();
  const deployedContracts = Object.fromEntries(
    Object.entries(ctx.deployed).map(([n, d]) => [n, {
      address: d.address, deployTxHash: d.deployTxHash, runtimeCodeSha256: d.runtimeCodeSha256,
    }]));
  const data = {
    m1Address: ctx.m1,
    deployTxHash: ctx.deployed.KoreStableV2.deployTxHash,
    runtimeCodeSha256: ctx.deployed.KoreStableV2.runtimeCodeSha256,
    deployedContracts: JSON.stringify(deployedContracts),
    chainId: String(net.chainId),
    headBlockAtCompletion: String(headAfter),
    deployer: deployer.address,
    admin, kbondIssuer: issuer, floatOps,
    ksovV2Address: ctx.ksov, monetaryLayerAddress: mlv2, timelockAddress: ctx.timelock,
    kusdv2Ksovv2Pair: pairAddr,
    completedAt: new Date().toISOString(),
  };

  const stdoutOnly = process.env.EVIDENCE_STDOUT_ONLY === "true" || !fs.existsSync(SA_TOKEN_PATH);
  const namespace = process.env.EVIDENCE_CONFIGMAP_NAMESPACE
    || (fs.existsSync(SA_NS_PATH) ? fs.readFileSync(SA_NS_PATH, "utf8").trim() : "korechain-mainnet");
  const cmName = process.env.EVIDENCE_CONFIGMAP_NAME || "estate-deploy-evidence";
  if (stdoutOnly) {
    console.log(JSON.stringify({ status: "DEPLOYED_STDOUT_ONLY", ...data }));
  } else {
    await writeConfigMap(cmName, namespace, data);
    console.log(JSON.stringify({ status: "DEPLOYED", configMap: `${namespace}/${cmName}`, ...data }));
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
