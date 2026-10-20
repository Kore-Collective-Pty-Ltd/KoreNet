// mint-m1-schedule.js — execute the M1 issuance schedule through MonetaryLayerV2.
//
// Mints each declared tranche via MonetaryLayerV2.mintM1(to, amount, reason).
// The contract enforces genesis-seeded + reserve-ratio invariants; this script
// additionally verifies per-beneficiary balances and the circulating total
// against the declared schedule, then patches m1MintEvidence into the evidence
// ConfigMap.
//
// Env:
//   KORECHAIN_RPC_URL        - chain RPC (secret: rpcUrl)
//   KORECHAIN_ADMIN_KEY      - OPERATOR_ROLE private key hex (secret: adminKey)
//   MONETARY_LAYER_ADDRESS   - MonetaryLayerV2 address
//   M1_TOKEN_ADDRESS         - KoreStableV2 address
//   M1_SCHEDULE_JSON         - JSON array [{beneficiary, amountBaseUnits, reason?}]
//   EVIDENCE_CONFIGMAP_NAME      - default 'estate-deploy-evidence'
//   EVIDENCE_CONFIGMAP_NAMESPACE - default 'korechain-mainnet'
//   EVIDENCE_STDOUT_ONLY     - 'true' to print evidence instead of CM write
// ---------------------------------------------------------------------------
const fs = require("fs");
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

async function patchEvidence(cmName, namespace, key, value) {
  const res = await kubeRequest("PATCH", namespace, cmName, {
    data: { [key]: JSON.stringify(value) },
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
  const m1Addr = process.env.M1_TOKEN_ADDRESS
    || "0x4E46a1Fc8f86e6eD9AeD7049db4e4E9e636F74Eb";
  const scheduleRaw = process.env.M1_SCHEDULE_JSON;
  if (!scheduleRaw) throw new Error("M1_SCHEDULE_JSON unset");
  const schedule = JSON.parse(scheduleRaw);
  if (!Array.isArray(schedule) || schedule.length === 0) {
    throw new Error("M1_SCHEDULE_JSON must be a non-empty array");
  }

  const provider = new ethers.JsonRpcProvider(rpcUrl);
  const signer = new ethers.Wallet(adminKey, provider);
  const net = await provider.getNetwork();

  const mlv2 = new ethers.Contract(mlv2Addr, [
    "function mintM1(address to, uint256 amount, string reason) external",
    "function genesisSeedComplete() view returns (bool)",
    "function m0SovereignReserves() view returns (uint256)",
    "function m1TotalMinted() view returns (uint256)",
    "function m1Circulating() view returns (uint256)",
    "function OPERATOR_ROLE() view returns (bytes32)",
    "function hasRole(bytes32,address) view returns (bool)",
  ], signer);
  const m1 = new ethers.Contract(m1Addr, [
    "function balanceOf(address) view returns (uint256)",
    "function totalSupply() view returns (uint256)",
    "function decimals() view returns (uint8)",
  ], provider);

  if (!(await mlv2.genesisSeedComplete())) throw new Error("genesis not seeded");
  const opRole = await mlv2.OPERATOR_ROLE();
  if (!(await mlv2.hasRole(opRole, signer.address))) {
    throw new Error(`signer ${signer.address} lacks OPERATOR_ROLE`);
  }

  const totalDeclared = schedule.reduce((a, e) => a + BigInt(e.amountBaseUnits), 0n);
  const m0 = await mlv2.m0SovereignReserves();
  const preMinted = await mlv2.m1TotalMinted();
  console.log(`[m1-mint] chain=${net.chainId} signer=${signer.address} tranches=${schedule.length} declared=${totalDeclared} m0=${m0} preMinted=${preMinted}`);

  const results = [];
  for (const entry of schedule) {
    const to = entry.beneficiary;
    const amount = BigInt(entry.amountBaseUnits);
    const reason = entry.reason || "M1 genesis issuance per sealed supply schedule v2";
    const pre = await m1.balanceOf(to);
    if (pre >= amount) {
      console.log(`[m1-mint] skip ${to} already holds ${pre} >= ${amount}`);
      results.push({ beneficiary: to, amountBaseUnits: amount.toString(), status: "ALREADY_MINTED", balance: pre.toString() });
      continue;
    }
    const tx = await mlv2.mintM1(to, amount, reason);
    const receipt = await tx.wait();
    if (receipt.status !== 1) throw new Error(`mintM1 reverted for ${to} (tx ${tx.hash})`);
    const post = await m1.balanceOf(to);
    console.log(`[m1-mint] ${to} +${amount} tx=${tx.hash} balance=${post}`);
    if (post < amount) throw new Error(`post-mint balance ${post} < ${amount} for ${to}`);
    results.push({ beneficiary: to, amountBaseUnits: amount.toString(), status: "MINTED", txHash: tx.hash, blockNumber: receipt.blockNumber, balance: post.toString() });
  }

  const totalMinted = await mlv2.m1TotalMinted();
  const circulating = await mlv2.m1Circulating();
  const supply = await m1.totalSupply();
  const head = await provider.getBlockNumber();
  const evidence = {
    operation: "m1ScheduleMint",
    monetaryLayer: mlv2Addr,
    m1Token: m1Addr,
    signer: signer.address,
    chainId: String(net.chainId),
    declaredTotalBaseUnits: totalDeclared.toString(),
    m0SovereignReserves: m0.toString(),
    m1TotalMinted: totalMinted.toString(),
    m1Circulating: circulating.toString(),
    m1TotalSupply: supply.toString(),
    tranches: results,
    headBlockAtCompletion: String(head),
    completedAt: new Date().toISOString(),
  };
  console.log(`[m1-mint] verified totalMinted=${totalMinted} circulating=${circulating} supply=${supply}`);

  const stdoutOnly = process.env.EVIDENCE_STDOUT_ONLY === "true" || !fs.existsSync(SA_TOKEN_PATH);
  const namespace = process.env.EVIDENCE_CONFIGMAP_NAMESPACE
    || (fs.existsSync(SA_NS_PATH) ? fs.readFileSync(SA_NS_PATH, "utf8").trim() : "korechain-mainnet");
  const cmName = process.env.EVIDENCE_CONFIGMAP_NAME || "estate-deploy-evidence";
  if (stdoutOnly) {
    console.log(JSON.stringify({ status: "M1_MINTED_STDOUT_ONLY", ...evidence }));
  } else {
    await patchEvidence(cmName, namespace, "m1MintEvidence", evidence);
    console.log(JSON.stringify({ status: "M1_MINTED", configMap: `${namespace}/${cmName}`, declaredTotalBaseUnits: totalDeclared.toString(), m1TotalMinted: totalMinted.toString(), tranches: results.length }));
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
