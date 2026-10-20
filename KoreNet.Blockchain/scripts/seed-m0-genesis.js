// seed-m0-genesis.js — seed the M0 sovereign reserve counter on MonetaryLayerV2.
//
// Calls MonetaryLayerV2.seedGenesis(m0Amount) ONCE (contract enforces a genesis
// lock). Signed by the POLICY_ADMIN_ROLE holder (monetary admin wallet), whose
// key arrives via the korechain-genesis-deploy secret — never inline.
//
// Env:
//   KORECHAIN_RPC_URL        - chain RPC (secret: rpcUrl)
//   KORECHAIN_ADMIN_KEY      - POLICY_ADMIN private key hex (secret: adminKey)
//   MONETARY_LAYER_ADDRESS   - MonetaryLayerV2 address (default: live deploy)
//   M0_SEED_AMOUNT           - base units, 6 decimals (default: 5e21 = 5Q)
//   EVIDENCE_CONFIGMAP_NAME      - default 'estate-deploy-evidence' (get/patch scope)
//   EVIDENCE_CONFIGMAP_NAMESPACE - default 'korechain-mainnet'
//   EVIDENCE_STDOUT_ONLY     - 'true' to print evidence instead of CM write
// ---------------------------------------------------------------------------
const fs = require("fs");
const path = require("path");
const https = require("https");
const { ethers } = require("ethers");

const SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token";
const SA_CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt";
const SA_NS_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/namespace";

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

async function patchSeedEvidence(cmName, namespace, seedData) {
  const res = await kubeRequest("PATCH", namespace, cmName, {
    data: { m0SeedEvidence: JSON.stringify(seedData) },
  });
  if (res.status >= 300) throw new Error(`ConfigMap patch failed (${res.status}): ${res.body}`);
}

async function main() {
  const rpcUrl = process.env.KORECHAIN_RPC_URL;
  const adminKey = process.env.KORECHAIN_ADMIN_KEY;
  if (!rpcUrl) throw new Error("KORECHAIN_RPC_URL unset");
  if (!adminKey) throw new Error("KORECHAIN_ADMIN_KEY unset");

  const mlv2Addr = process.env.MONETARY_LAYER_ADDRESS
    || "0xDB1f2eBAC21cF2Fc618a6e558D441b4561fa8A79";
  const m0Amount = process.env.M0_SEED_AMOUNT || "5000000000000000000000";

  const provider = new ethers.JsonRpcProvider(rpcUrl);
  const signer = new ethers.Wallet(adminKey, provider);
  const net = await provider.getNetwork();
  console.log(`[m0-seed] chain=${net.chainId} signer=${signer.address} layer=${mlv2Addr} amount=${m0Amount}`);

  const mlv2 = new ethers.Contract(mlv2Addr, [
    "function seedGenesis(uint256) external",
    "function genesisSeedComplete() view returns (bool)",
    "function genesisM0Amount() view returns (uint256)",
    "function m0SovereignReserves() view returns (uint256)",
    "function POLICY_ADMIN_ROLE() view returns (bytes32)",
    "function hasRole(bytes32,address) view returns (bool)",
  ], signer);

  if (await mlv2.genesisSeedComplete()) {
    const existing = await mlv2.m0SovereignReserves();
    console.log(`[m0-seed] genesis already seeded, m0=${existing}`);
    if (existing.toString() !== m0Amount) {
      throw new Error(`genesis already seeded with different amount (${existing} != ${m0Amount})`);
    }
  } else {
    const role = await mlv2.POLICY_ADMIN_ROLE();
    if (!(await mlv2.hasRole(role, signer.address))) {
      throw new Error(`signer ${signer.address} lacks POLICY_ADMIN_ROLE`);
    }
    const tx = await mlv2.seedGenesis(m0Amount);
    console.log(`[m0-seed] seedGenesis tx=${tx.hash}`);
    const receipt = await tx.wait();
    console.log(`[m0-seed] confirmed block=${receipt.blockNumber} status=${receipt.status}`);
    if (receipt.status !== 1) throw new Error(`seedGenesis reverted (tx ${tx.hash})`);
  }

  const m0 = await mlv2.m0SovereignReserves();
  const complete = await mlv2.genesisSeedComplete();
  const head = await provider.getBlockNumber();
  const seedData = {
    operation: "seedGenesis",
    monetaryLayer: mlv2Addr,
    m0AmountBaseUnits: m0.toString(),
    genesisSeedComplete: complete,
    signer: signer.address,
    chainId: String(net.chainId),
    headBlockAtCompletion: String(head),
    completedAt: new Date().toISOString(),
  };
  console.log(`[m0-seed] verified m0=${m0} complete=${complete}`);
  if (!complete || m0.toString() !== m0Amount) {
    throw new Error(`post-seed verification failed (m0=${m0}, complete=${complete})`);
  }

  const stdoutOnly = process.env.EVIDENCE_STDOUT_ONLY === "true" || !fs.existsSync(SA_TOKEN_PATH);
  const namespace = process.env.EVIDENCE_CONFIGMAP_NAMESPACE
    || (fs.existsSync(SA_NS_PATH) ? fs.readFileSync(SA_NS_PATH, "utf8").trim() : "korechain-mainnet");
  const cmName = process.env.EVIDENCE_CONFIGMAP_NAME || "estate-deploy-evidence";
  if (stdoutOnly) {
    console.log(JSON.stringify({ status: "M0_SEEDED_STDOUT_ONLY", ...seedData }));
  } else {
    await patchSeedEvidence(cmName, namespace, seedData);
    console.log(JSON.stringify({ status: "M0_SEEDED", configMap: `${namespace}/${cmName}`, ...seedData }));
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
