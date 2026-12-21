/* eslint-disable no-console */
const { ethers } = require("hardhat");
const crypto = require("crypto");
const fs = require("fs");
const https = require("https");
const path = require("path");

/**
 * Genesis M1 deploy job payload (DEPLOY_JOB mode of
 * RB-KORECHAIN-MONETARY-REDEPLOY-001).
 *
 * Deploys KoreStableV2 + the v2 monetary layer inside the early block
 * window (must complete before block 7), then publishes the deployment
 * evidence to a Kubernetes ConfigMap the runbook reads back:
 *
 *   data.m1Address          - deployed M1 contract address
 *   data.deployTxHash       - M1 deployment transaction hash
 *   data.runtimeCodeSha256  - sha256 of on-chain runtime bytecode
 *   data.deployedContracts  - JSON map name -> {address, deployTxHash, runtimeCodeSha256}
 *
 * The ConfigMap is written via the in-cluster API using the pod's
 * service-account token - no kubectl binary required.
 *
 * Environment:
 *   KORECHAIN_RPC_URL            - chain RPC endpoint (or hardhat network env)
 *   MONETARY_ADMIN_ADDRESS       - M1/controller admin (required)
 *   MONETARY_TREASURY_ADDRESS    - optional; defaults to admin
 *   MONETARY_ATTESTOR_ADDRESS    - optional; defaults to admin
 *   EVIDENCE_CONFIGMAP_NAME      - ConfigMap to write (default: m1-genesis-deploy-evidence)
 *   EVIDENCE_CONFIGMAP_NAMESPACE - namespace (default: pod namespace / korenet)
 */

const SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token";
const SA_CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt";
const SA_NS_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/namespace";

function sha256hex(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

async function runtimeCodeSha256(provider, address) {
  const code = await provider.getCode(address);
  if (!code || code === "0x") throw new Error(`no code at ${address}`);
  return sha256hex(Buffer.from(code.slice(2), "hex"));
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
    metadata: { name, labels: { "korenet.io/evidence": "m1-genesis-deploy" } },
    data,
  };
  const put = await kubeRequest("GET", namespace, name);
  const res =
    put.status === 404
      ? await kubeRequest("POST", namespace, "", cm)
      : await kubeRequest("PATCH", namespace, name, { data });
  if (res.status >= 300) throw new Error(`ConfigMap write failed (${res.status}): ${res.body}`);
}

async function deploy(provider, deployer, factoryName, args) {
  const Factory = await ethers.getContractFactory(factoryName);
  const contract = await Factory.deploy(...args);
  const receipt = await contract.deploymentTransaction().wait();
  const address = await contract.getAddress();
  const codeHash = await runtimeCodeSha256(provider, address);
  return { name: factoryName, address, deployTxHash: receipt.hash, runtimeCodeSha256: codeHash };
}

async function main() {
  const hre = require("hardhat");
  const [deployer] = await ethers.getSigners();
  const provider = ethers.provider;
  const admin = process.env.MONETARY_ADMIN_ADDRESS || deployer.address;

  const head = await provider.getBlockNumber();
  if (head >= 7) throw new Error(`chain already at block ${head} - genesis window lost, refusing to deploy`);

  const deployed = {};
  deployed.KoreStableV2 = await deploy(provider, deployer, "KoreStableV2", [admin]);
  deployed.KoreSovereignV2 = await deploy(provider, deployer, "KoreSovereignV2", [admin]);
  deployed.MonetaryLayerV2 = await deploy(provider, deployer, "MonetaryLayerV2", [
    admin, deployed.KoreStableV2.address,
  ]);
  // KoreTimelock holds the 2Q locked sovereign reserve per owner decision.
  // minDelay 0 at genesis (bootstrap); raised post-ceremony by governance.
  const timelockDelay = process.env.GENESIS_TIMELOCK_DELAY || "0";
  deployed.KoreTimelock = await deploy(provider, deployer, "KoreTimelock", [
    timelockDelay, [admin], [admin], admin,
  ]);

  // Wire the controller: MonetaryLayerV2 mints/burns M1 via CONTROLLER_ROLE.
  const CONTROLLER_ROLE = ethers.keccak256(ethers.toUtf8Bytes("CONTROLLER_ROLE"));
  const m1Contract = await ethers.getContractAt("KoreStableV2", deployed.KoreStableV2.address);
  await (await m1Contract.grantRole(CONTROLLER_ROLE, deployed.MonetaryLayerV2.address)).wait();
  const m2Contract = await ethers.getContractAt("KoreSovereignV2", deployed.KoreSovereignV2.address);
  await (await m2Contract.grantRole(CONTROLLER_ROLE, deployed.MonetaryLayerV2.address)).wait();

  const network = await provider.getNetwork();
  const headAfter = await provider.getBlockNumber();
  if (headAfter >= 7) throw new Error(`deployed but chain reached block ${headAfter} - window lost, evidence written for forensics`);

  const stdoutOnly = process.env.EVIDENCE_STDOUT_ONLY === "true"
    || !fs.existsSync(SA_TOKEN_PATH);
  const namespace = process.env.EVIDENCE_CONFIGMAP_NAMESPACE
    || (fs.existsSync(SA_NS_PATH) ? fs.readFileSync(SA_NS_PATH, "utf8").trim() : "korenet");
  const cmName = process.env.EVIDENCE_CONFIGMAP_NAME || "m1-genesis-deploy-evidence";

  const deployedContracts = Object.fromEntries(
    Object.entries(deployed).map(([n, d]) => [n, {
      address: d.address, deployTxHash: d.deployTxHash, runtimeCodeSha256: d.runtimeCodeSha256,
    }])
  );
  const data = {
    m1Address: deployed.KoreStableV2.address,
    deployTxHash: deployed.KoreStableV2.deployTxHash,
    runtimeCodeSha256: deployed.KoreStableV2.runtimeCodeSha256,
    deployedContracts: JSON.stringify(deployedContracts),
    chainId: String(network.chainId),
    headBlockAtCompletion: String(headAfter),
    deployer: deployer.address,
    completedAt: new Date().toISOString(),
  };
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
