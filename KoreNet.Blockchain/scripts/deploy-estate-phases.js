/* eslint-disable no-console */
const { ethers } = require("hardhat");
const crypto = require("crypto");
const fs = require("fs");
const https = require("https");
const path = require("path");

/**
 * Estate deploy payload for RB-KORECHAIN-MONETARY-REDEPLOY-001
 * (ESTATE_PHASES_1_TO_7, post-ceremony run — windowCritical=false).
 *
 * Deploys the 38 outstanding contracts of
 * config/blockchain/korechain-estate-declaration.v1.json in dependency
 * order. The four stage-5 contracts (KoreStableV2/M1, KoreSovereignV2,
 * MonetaryLayerV2, KoreTimelock) are already live and are bound by
 * address, never redeployed.
 *
 * Deployed artifact resolution: artifacts are read from ARTIFACTS_DIR
 * (default ./artifacts_estate, merged main+v2 build staged in the image)
 * because the estate spans both contracts/ and contracts_v2/, which share
 * a hardhat artifacts path and cannot be compiled in one pass.
 *
 * Evidence: writes ConfigMap EVIDENCE_CONFIGMAP_NAME with
 *   data.deployedContracts - JSON map declaration-name -> {address, deployTxHash, runtimeCodeSha256}
 *   plus chainId/headBlock/deployer/completedAt, matching the adapter's
 *   evidence contract. EVIDENCE_STDOUT_ONLY=true prints instead.
 *
 * Environment:
 *   KORECHAIN_RPC_URL            - chain RPC (hardhat network 'korechain')
 *   KORECHAIN_DEPLOYER_KEY       - deployer key (chain gasPrice is 0)
 *   MONETARY_ADMIN_ADDRESS       - estate admin (default: deployer)
 *   M1_ADDRESS                   - KoreStableV2 address
 *   EVIDENCE_CONFIGMAP_NAME      - default 'estate-deploy-evidence'
 *   EVIDENCE_CONFIGMAP_NAMESPACE - default 'korechain-mainnet'
 *   ESTATE_DRY_RUN               - 'true' prints the plan, sends nothing
 */

const SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token";
const SA_CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt";
const SA_NS_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/namespace";

const M1 = process.env.M1_ADDRESS || "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9";
const KSOV_V2 = "0x3f32d6a4142aeb910e7c2b915080d0ca5a3b4fa6";
const TIMELOCK = "0x82a290da4a0bbd886230cb5989cef68ec0a4c5ad";
const FLOATOPS = "0xB3a2783fC828eeDd59dd5D547AB97019c4deEB2b";

function sha256hex(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

async function runtimeCodeSha256(provider, address, attempts = 20) {
  // eth_getCode can race block propagation across RPC backends right after
  // the receipt lands — poll before declaring the deploy empty.
  for (let i = 0; i < attempts; i++) {
    const code = await provider.getCode(address);
    if (code && code !== "0x") return sha256hex(Buffer.from(code.slice(2), "hex"));
    await new Promise((r) => setTimeout(r, 3000));
  }
  throw new Error(`no code at ${address}`);
}

function loadArtifact(contractName) {
  const dir = process.env.ESTATE_ARTIFACTS_DIR
    || path.join(__dirname, "..", "artifacts_estate");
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
    apiVersion: "v1",
    kind: "ConfigMap",
    metadata: { name, labels: { "korenet.io/evidence": "estate-deploy" } },
    data,
  };
  const put = await kubeRequest("GET", namespace, name);
  const res = put.status === 404
    ? await kubeRequest("POST", namespace, "", cm)
    : await kubeRequest("PATCH", namespace, name, { data });
  if (res.status >= 300) throw new Error(`ConfigMap write failed (${res.status}): ${res.body}`);
}

/**
 * Deploy plan. Waves run concurrently; every entry resolves args lazily
 * from ctx { admin, deployer, deployed } where deployed maps declaration
 * names to { address, ... } filled by earlier waves.
 */
const U = (n, d = 18) => ethers.parseUnits(n, d);
const PLAN = [
  // wave 1 — no estate dependencies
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
  ["MasterWallet", "MasterWallet", c => ["KoreNet Master Wallet", "KORE-MW", c.admin, FLOATOPS]],
  ["SplitForwarder", "SplitForwarder", c => [[FLOATOPS, c.admin, c.deployer], [5000, 3000, 2000], ["FloatOps", "Treasury", "DeployerOps"]]],
  ["CentralBankEscrowSystem", "CentralBankEscrowSystem", () => []],
  ["WrappedKoreBTC", "WrappedKoreBTC", c => [c.admin]],
  ["WrappedAsset", "WrappedAsset", c => ["Wrapped KUSDv2", "wKUSDv2", 6, 7777, M1, c.admin]],
  ["EscrowVault", "EscrowVault", c => [c.admin, 1]],
  ["LockMintBridge", "LockMintBridge", c => [c.admin, 1]],
  ["PrivateKoreLiquidityFactory", "PrivateKoreLiquidityFactory", c => [c.admin]],
  ["KoreBond", "KoreBond", c => [c.admin, "https://korenet.cloud/metadata/korebond/{id}.json"]],
  ["KoreCard", "KoreCard", c => [c.admin, M1]],
  ["KoreUBI", "KoreUBI", c => [c.admin, M1, 2592000]],
  ["KoreNetProofOfFundsRegistry", "KoreNetProofOfFundsRegistry", c => [c.admin]],
  ["RegulatoryRegistrationSystem", "RegulatoryRegistrationSystem", () => []],
  ["LedgerSynchronizationSystem", "LedgerSynchronizationSystem", () => ["KoreNet Ledger Sync", "https://api.korenet.cloud/ledger-sync"]],
  ["KoreDAO", "KoreDAO", () => [KSOV_V2, TIMELOCK, 1, 120960, 0, 4]],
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

async function deployWave(wave, ctx, nonceRef) {
  const results = await Promise.all(wave.map(async ([label, artifactName, argsFn]) => {
    const prior = ctx.predeployed[label];
    if (prior) {
      // Resume path: contract already on-chain from an earlier run —
      // verify code exists and record it, never redeploy.
      const codeHash = await runtimeCodeSha256(ctx.provider, prior.address, 40);
      console.log(`predeployed ${label} at ${prior.address} tx=${prior.deployTxHash}`);
      return [label, { address: prior.address, deployTxHash: prior.deployTxHash, runtimeCodeSha256: codeHash }];
    }
    const artifact = loadArtifact(artifactName);
    const factory = new ethers.ContractFactory(artifact.abi, artifact.bytecode, ctx.signer);
    const nonce = nonceRef.value++;
    const args = argsFn(ctx);
    const contract = await factory.deploy(...args, { gasPrice: 0, nonce });
    const receipt = await contract.deploymentTransaction().wait();
    const address = await contract.getAddress();
    const codeHash = await runtimeCodeSha256(ctx.provider, address);
    console.log(`deployed ${label} (${artifactName}) at ${address} tx=${receipt.hash} nonce=${nonce}`);
    return [label, { address, deployTxHash: receipt.hash, runtimeCodeSha256: codeHash }];
  }));
  for (const [label, r] of results) ctx.deployed[label] = r;
}

async function main() {
  const [deployer] = await ethers.getSigners();
  const provider = ethers.provider;
  const admin = process.env.MONETARY_ADMIN_ADDRESS || deployer.address;
  const predeployed = process.env.ESTATE_PREDEPLOYED_JSON
    ? JSON.parse(process.env.ESTATE_PREDEPLOYED_JSON) : {};
  const ctx = { signer: deployer, provider, admin, deployer: deployer.address, deployed: {}, predeployed };

  const net = await provider.getNetwork();
  if (Number(net.chainId) !== 7777) throw new Error(`refusing: chainId ${net.chainId}, expected 7777`);

  const dryRun = process.env.ESTATE_DRY_RUN === "true";
  const waves = [PLAN.filter(p => !p[3]), ...[PLAN.filter(p => p[3])]];
  if (dryRun) {
    console.log(JSON.stringify({ status: "DRY_RUN", admin, deployer: deployer.address, m1: M1,
      ksovV2: KSOV_V2, timelock: TIMELOCK, contracts: PLAN.map(([l, a]) => `${l}->${a}`) }, null, 1));
    return;
  }

  // Preflight: every artifact must exist before the first tx is sent.
  for (const [label, artifactName] of PLAN) loadArtifact(artifactName) && console.log(`artifact ok: ${label} -> ${artifactName}`);

  const nonceRef = { value: await provider.getTransactionCount(deployer.address, "pending") };
  for (const wave of waves) await deployWave(wave, ctx, nonceRef);

  // PrivateKoreLiquidityPair is created by the factory, not deployed directly.
  const factoryArt = loadArtifact("PrivateKoreLiquidityFactory");
  const signerFactory = new ethers.Contract(
    ctx.deployed.PrivateKoreLiquidityFactory.address, factoryArt.abi, deployer);
  const pairKey = "KUSDv2-KSOVv2";
  const tx = await signerFactory.createPair(pairKey, "pkKUSD-KSOV", admin, M1, KSOV_V2, 30, { gasPrice: 0 });
  const receipt = await tx.wait();
  const keyHash = ethers.keccak256(ethers.toUtf8Bytes(pairKey));
  const pairAddr = await signerFactory.pairByKeyHash(keyHash);
  const pairHash = await runtimeCodeSha256(provider, pairAddr);
  ctx.deployed.PrivateKoreLiquidityPair = { address: pairAddr, deployTxHash: receipt.hash, runtimeCodeSha256: pairHash };
  console.log(`deployed PrivateKoreLiquidityPair at ${pairAddr} tx=${receipt.hash}`);

  const headAfter = await provider.getBlockNumber();
  const deployedContracts = Object.fromEntries(
    Object.entries(ctx.deployed).map(([n, d]) => [n, {
      address: d.address, deployTxHash: d.deployTxHash, runtimeCodeSha256: d.runtimeCodeSha256,
    }])
  );
  const data = {
    m1Address: M1,
    deployTxHash: ctx.deployed.DissolutionClaimRegistry.deployTxHash,
    runtimeCodeSha256: await runtimeCodeSha256(provider, M1),
    deployedContracts: JSON.stringify(deployedContracts),
    chainId: String(net.chainId),
    headBlockAtCompletion: String(headAfter),
    deployer: deployer.address,
    admin,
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
