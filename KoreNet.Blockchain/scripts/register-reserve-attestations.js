// register-reserve-attestations.js — register the reserve-attestation set on
// ReserveAttestationRegistry and verify the resulting active totals.
//
// Flow (fail-closed, idempotent):
//   1. Resolve signer; require DEFAULT_ADMIN_ROLE for the grant step.
//   2. If signer lacks ATTESTOR_ROLE -> governed grantAttestor(signer) tx.
//   3. For each attestation entry: getAttestation(id).
//      - state None            -> registerAttestation(id, kind, value, expiry, hash)
//      - state Active + match  -> skip (idempotent re-run)
//      - state Active + mismatch, or Revoked/Slashed/Expired -> FAIL.
//        The contract forbids re-registration of a used id; we never overwrite.
//   4. Post-verify: each attestation Active with exact fields, and
//      totalActiveValueUsd6 == expected sum of active entries.
//   5. Patch reserveAttestationEvidence into the evidence ConfigMap.
//
// Env:
//   KORECHAIN_RPC_URL        - chain RPC (secret: rpcUrl)
//   KORECHAIN_ADMIN_KEY      - admin private key hex (secret: adminKey)
//   REGISTRY_ADDRESS         - ReserveAttestationRegistry address
//   ATTESTATIONS_JSON        - JSON array [{attestationId, kindIndex, valueUsd6,
//                              expiresAt, evidenceHash, slug?}]
//   EXPECTED_TOTAL_USD6      - optional hard check on the post-run active total
//   MONETARY_LAYER_ADDRESS   - optional: reads m0SovereignReserves for evidence
//   DRY_RUN                  - 'true' prints calldata plan without sending txs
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

const STATE = { 0: "None", 1: "Active", 2: "Expired", 3: "Revoked", 4: "Slashed" };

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

function assertBytes32(v, field) {
  if (typeof v !== "string" || !/^0x[0-9a-fA-F]{64}$/.test(v)) {
    throw new Error(`${field} must be 0x-prefixed 32-byte hex, got ${v}`);
  }
}

async function main() {
  const rpcUrl = process.env.KORECHAIN_RPC_URL;
  const adminKey = process.env.KORECHAIN_ADMIN_KEY;
  if (!rpcUrl) throw new Error("KORECHAIN_RPC_URL unset");
  if (!adminKey) throw new Error("KORECHAIN_ADMIN_KEY unset");

  const registryAddr = process.env.REGISTRY_ADDRESS
    || "0xdD83410759485F0890D5F8b82093ae69700f69CE";
  const raw = process.env.ATTESTATIONS_JSON;
  if (!raw) throw new Error("ATTESTATIONS_JSON unset");
  const entries = JSON.parse(raw);
  if (!Array.isArray(entries) || entries.length === 0) {
    throw new Error("ATTESTATIONS_JSON must be a non-empty array");
  }
  for (const e of entries) {
    assertBytes32(e.attestationId, "attestationId");
    assertBytes32(e.evidenceHash, "evidenceHash");
    if (e.kindIndex < 0 || e.kindIndex > 4) throw new Error(`bad kindIndex ${e.kindIndex}`);
    if (BigInt(e.valueUsd6) <= 0n) throw new Error(`non-positive valueUsd6 for ${e.slug || e.attestationId}`);
    if (Number(e.expiresAt) <= Math.floor(Date.now() / 1000)) {
      throw new Error(`expiresAt in the past for ${e.slug || e.attestationId}`);
    }
  }

  const dryRun = process.env.DRY_RUN === "true";
  const provider = new ethers.JsonRpcProvider(rpcUrl);
  const signer = new ethers.Wallet(adminKey, provider);
  const net = await provider.getNetwork();
  if (net.chainId !== 7777n) throw new Error(`expected chain 7777, got ${net.chainId}`);

  const registry = new ethers.Contract(registryAddr, [
    "function DEFAULT_ADMIN_ROLE() view returns (bytes32)",
    "function ATTESTOR_ROLE() view returns (bytes32)",
    "function hasRole(bytes32,address) view returns (bool)",
    "function grantAttestor(address) external",
    "function registerAttestation(bytes32 attestationId, uint8 kind, uint256 valueUsd6, uint64 expiresAt, bytes32 evidenceHash) external",
    "function getAttestation(bytes32) view returns (tuple(bytes32 attestationId, uint8 kind, uint256 valueUsd6, uint64 issuedAt, uint64 expiresAt, address attestor, bytes32 evidenceHash, uint8 state))",
    "function totalActiveValueUsd6() view returns (uint256)",
    "function totalByKind(uint8) view returns (uint256)",
    "function attestationCount() view returns (uint256)",
  ], signer);

  const adminRole = await registry.DEFAULT_ADMIN_ROLE();
  const attestorRole = await registry.ATTESTOR_ROLE();
  const isAdmin = await registry.hasRole(adminRole, signer.address);
  const isAttestor = await registry.hasRole(attestorRole, signer.address);
  console.log(`[attest] chain=${net.chainId} registry=${registryAddr} signer=${signer.address} admin=${isAdmin} attestor=${isAttestor} entries=${entries.length} dryRun=${dryRun}`);

  if (!isAttestor && !isAdmin) {
    throw new Error(`signer ${signer.address} lacks ATTESTOR_ROLE and cannot self-grant (no DEFAULT_ADMIN_ROLE)`);
  }

  // Step 1: attestor grant (idempotent).
  let grantTx = null;
  if (!isAttestor) {
    if (dryRun) {
      console.log(`[attest] DRY-RUN would grantAttestor(${signer.address})`);
    } else {
      const tx = await registry.grantAttestor(signer.address);
      const rc = await tx.wait();
      if (rc.status !== 1) throw new Error(`grantAttestor reverted (tx ${tx.hash})`);
      grantTx = tx.hash;
      console.log(`[attest] granted ATTESTOR_ROLE tx=${tx.hash} block=${rc.blockNumber}`);
    }
  }

  // Step 2: register entries (skip already-active identical rows; fail on conflict).
  const results = [];
  let expectedActiveDelta = 0n;
  for (const e of entries) {
    const existing = await registry.getAttestation(e.attestationId);
    const st = Number(existing.state);
    if (st === 1) {
      const match = Number(existing.kind) === e.kindIndex
        && existing.valueUsd6 === BigInt(e.valueUsd6)
        && Number(existing.expiresAt) === Number(e.expiresAt)
        && existing.evidenceHash.toLowerCase() === e.evidenceHash.toLowerCase();
      if (!match) {
        throw new Error(`attestation ${e.attestationId} already Active with different fields (id reuse conflict)`);
      }
      console.log(`[attest] skip ${e.slug || e.attestationId} already Active`);
      results.push({ slug: e.slug, attestationId: e.attestationId, status: "ALREADY_ACTIVE" });
      continue;
    }
    if (st !== 0) {
      throw new Error(`attestation ${e.attestationId} in terminal state ${STATE[st]} — cannot re-register same id`);
    }
    if (dryRun) {
      const data = registry.interface.encodeFunctionData("registerAttestation", [
        e.attestationId, e.kindIndex, e.valueUsd6, e.expiresAt, e.evidenceHash,
      ]);
      console.log(`[attest] DRY-RUN register ${e.slug || e.attestationId} kind=${e.kindIndex} value=${e.valueUsd6} calldata=${data.slice(0, 74)}…`);
      expectedActiveDelta += BigInt(e.valueUsd6);
      results.push({ slug: e.slug, attestationId: e.attestationId, status: "DRY_RUN" });
      continue;
    }
    const tx = await registry.registerAttestation(
      e.attestationId, e.kindIndex, e.valueUsd6, e.expiresAt, e.evidenceHash
    );
    const rc = await tx.wait();
    if (rc.status !== 1) throw new Error(`registerAttestation reverted for ${e.slug || e.attestationId} (tx ${tx.hash})`);
    expectedActiveDelta += BigInt(e.valueUsd6);
    console.log(`[attest] registered ${e.slug || e.attestationId} tx=${tx.hash} block=${rc.blockNumber}`);
    results.push({ slug: e.slug, attestationId: e.attestationId, status: "REGISTERED", txHash: tx.hash, blockNumber: rc.blockNumber });
  }

  // Step 3: post-verify — read every entry back and check the aggregate.
  const totalActive = await registry.totalActiveValueUsd6();
  const count = await registry.attestationCount();
  const verify = [];
  if (!dryRun) {
    for (const e of entries) {
      const a = await registry.getAttestation(e.attestationId);
      const ok = Number(a.state) === 1
        && Number(a.kind) === e.kindIndex
        && a.valueUsd6 === BigInt(e.valueUsd6)
        && Number(a.expiresAt) === Number(e.expiresAt)
        && a.evidenceHash.toLowerCase() === e.evidenceHash.toLowerCase();
      verify.push({ slug: e.slug, attestationId: e.attestationId, onChain: ok });
      if (!ok) throw new Error(`post-verify failed for ${e.slug || e.attestationId}`);
    }
    const expectedTotal = process.env.EXPECTED_TOTAL_USD6;
    if (expectedTotal && totalActive !== BigInt(expectedTotal)) {
      throw new Error(`totalActiveValueUsd6 ${totalActive} != expected ${expectedTotal}`);
    }
    console.log(`[attest] verified count=${count} totalActiveValueUsd6=${totalActive}`);
  } else {
    console.log(`[attest] DRY-RUN expectedActiveDelta=${expectedActiveDelta} currentTotal=${totalActive}`);
  }

  let m0 = null;
  if (process.env.MONETARY_LAYER_ADDRESS) {
    const ml = new ethers.Contract(process.env.MONETARY_LAYER_ADDRESS, [
      "function m0SovereignReserves() view returns (uint256)",
    ], provider);
    m0 = (await ml.m0SovereignReserves()).toString();
  }

  const evidence = {
    operation: "reserveAttestationRegister",
    registry: registryAddr,
    monetaryLayer: process.env.MONETARY_LAYER_ADDRESS || null,
    signer: signer.address,
    chainId: String(net.chainId),
    attestorGrantTx: grantTx,
    dryRun,
    entries: results,
    verify,
    totalActiveValueUsd6: totalActive.toString(),
    attestationCount: count.toString(),
    m0SovereignReserves: m0,
    completedAt: new Date().toISOString(),
  };

  const stdoutOnly = process.env.EVIDENCE_STDOUT_ONLY === "true" || !fs.existsSync(SA_TOKEN_PATH);
  const namespace = process.env.EVIDENCE_CONFIGMAP_NAMESPACE
    || (fs.existsSync(SA_NS_PATH) ? fs.readFileSync(SA_NS_PATH, "utf8").trim() : "korechain-mainnet");
  const cmName = process.env.EVIDENCE_CONFIGMAP_NAME || "estate-deploy-evidence";
  if (stdoutOnly || dryRun) {
    console.log(JSON.stringify({ status: dryRun ? "ATTESTATION_DRY_RUN" : "ATTESTATIONS_STDOUT_ONLY", ...evidence }));
  } else {
    await patchEvidence(cmName, namespace, "reserveAttestationEvidence", evidence);
    console.log(JSON.stringify({ status: "ATTESTATIONS_REGISTERED", configMap: `${namespace}/${cmName}`, totalActiveValueUsd6: totalActive.toString(), registered: results.filter(r => r.status === "REGISTERED").length }));
  }
}

main().catch((err) => {
  console.error(JSON.stringify({ status: "ATTESTATION_FAILED", error: String(err && err.message || err) }));
  process.exit(1);
});
