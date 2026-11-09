#!/usr/bin/env node
/**
 * Read-only Ethereum Oracle / Reserve evidence preflight for Omega777.
 * This tool NEVER signs, broadcasts, grants roles, issues ProofOfFunds,
 * updates balances, publishes a vault report, or certifies real-world reserves.
 *
 * Run: MAINNET_RPC_URL=https://<approved-ethereum-rpc> node scripts/audit-ethereum-oracles-readonly.js
 * Requires ethers v6 (already used by the KoreNet.Blockchain scripts).
 */
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const { ethers } = require("ethers");

const manifestPath = path.resolve(__dirname, "../deployments/vault-oracle-1-40067146192.json");
const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
const RPC = process.env.MAINNET_RPC_URL || process.env.ETHEREUM_RPC_URL;
const MAX_STALE_S = Number(process.env.ORACLE_MAX_STALE_SECONDS || "86400");
const registryAddress = "0x7E6382B65e6C799d9302881aE7643e52F2B89DCA";
const registryHash = "a0668674009551ae025df1d367889b2df6e993948e0664dc103a370b3b0bee33";
const attestationId = "0x31ecb2692ec28843deac82c82ce7900edd8e48e054606a8d92687dc5e5264727";
const expectedEvidenceHash = "0xad2dc2f2a3cc67dcc47e883bdaae91c45ef49e10cbc5fc0adc0ec45b8b2057a8";
const roman = ["I","II","III","IV","V","VI","VII","VIII","IX","X","XI","XII","XIII"];
const vaultIds = (process.env.ORACLE_VAULT_IDS || roman.map(i => "ROYAL-DRAGON-VAULT-" + i).join(",")).split(",").map(s => s.trim()).filter(Boolean);
const oracleAbi = [
  "function m1Token() view returns (address)",
  "function paused() view returns (bool)",
  "function hasRole(bytes32,address) view returns (bool)",
  "function vaultCount() view returns (uint256)",
  "function totalVaults() view returns (uint256)",
  "function lastReportAt() view returns (uint64)",
  "function reports(bytes32) view returns (string vaultId,string vaultType,uint256 koreChainValueUsd6,uint256 ethereumValueUsd6,bytes32 currencyContentsHash,bytes32 coinContentsHash,uint256 kusdM1Liquidity,uint256 m1BackingUsd6,uint256 totalValueUsd6,address custody,bytes32 evidenceHash,uint64 reportedAt,uint64 reportNonce)"
];
const registryAbi = ["function getAttestation(bytes32) view returns (tuple(bytes32 attestationId,uint8 kind,uint256 valueUsd6,uint64 issuedAt,uint64 expiresAt,address attestor,bytes32 evidenceHash,uint8 state))"];
const sha = hex => crypto.createHash("sha256").update(Buffer.from(hex.slice(2), "hex")).digest("hex");
const errorText = err => String(err?.shortMessage || err?.message || err).slice(0,300);
const result = {
  kind: "READ_ONLY_ORACLE_PREFLIGHT", verifiedAtUtc: new Date().toISOString(),
  deploymentManifest: path.basename(manifestPath), chainIdExpected: 1,
  oracle: manifest.oracle, reserveRegistry: registryAddress,
  checks: [], vaultReports: [], warnings: [],
  reserveCustodyIndependentlyVerified: false, pledgeAuthorityVerified: false,
  availableLiquidityVerified: false, backingEligible: false, productionCertified: false
};
function check(name, ok, detail) { result.checks.push({ name, status: ok ? "PASS" : "FAIL", detail }); }
async function main() {
  if (!RPC || !/^https:\/\//.test(RPC)) {
    throw new Error("Approved HTTPS Ethereum RPC required; do not use an unapproved endpoint");
  }
  if (!Number.isInteger(MAX_STALE_S) || MAX_STALE_S < 30 || MAX_STALE_S > 604800) {
    throw new Error("ORACLE_MAX_STALE_SECONDS must be 30..604800");
  }
  const p = new ethers.JsonRpcProvider(RPC);
  const net = await p.getNetwork();
  check("ethereum-mainnet-chain", net.chainId === 1n, "actual chainId=" + net.chainId);
  if (net.chainId !== 1n) return;
  const block = await p.getBlock("latest");
  if (!block) throw new Error("No live Ethereum block returned");
  const now = Math.floor(Date.now()/1000);
  check("head-freshness", block.timestamp <= now + 120 && now-block.timestamp < 600, "headAgeS=" + (now-block.timestamp));
  const oracleCode = await p.getCode(manifest.oracle);
  const oracleHash = oracleCode === "0x" ? null : sha(oracleCode);
  check("vault-oracle-runtime-code", oracleHash === manifest.runtimeCodeSha256, "expected="+manifest.runtimeCodeSha256+" actual="+oracleHash);
  const registryCode = await p.getCode(registryAddress);
  const foundRegistryHash = registryCode === "0x" ? null : sha(registryCode);
  check("attestation-registry-runtime-code", foundRegistryHash === registryHash, "expected="+registryHash+" actual="+foundRegistryHash);
  if (oracleCode === "0x" || registryCode === "0x") return;
  const oracle = new ethers.Contract(manifest.oracle, oracleAbi, p);
  const registry = new ethers.Contract(registryAddress, registryAbi, p);
  const [token, paused, vaultCount, totalVaults, last, reporterAllowed] = await Promise.allSettled([
    oracle.m1Token(), oracle.paused(), oracle.vaultCount(), oracle.totalVaults(), oracle.lastReportAt(),
    oracle.hasRole(ethers.keccak256(ethers.toUtf8Bytes("ORACLE_REPORTER_ROLE")), manifest.reporter)
  ]);
  const read = (name, r, fn) => r.status === "fulfilled" ? fn(r.value) : check(name, false, errorText(r.reason));
  read("m1-token-binding", token, v => check("m1-token-binding", v.toLowerCase() === manifest.m1Token.toLowerCase(), "token="+v));
  read("oracle-unpaused", paused, v => check("oracle-unpaused", v === false, "paused="+v));
  read("reporter-role", reporterAllowed, v => check("reporter-role", v === true, "reporter="+manifest.reporter+" hasRole="+v));
  const countReads = [["vaultCount", vaultCount], ["totalVaults", totalVaults]];
  for (const [getter, r] of countReads) {
    if (r.status === "rejected") check("vault-count-read-"+getter, false, errorText(r.reason));
  }
  const counts = countReads.filter(([, r]) => r.status === "fulfilled");
  if (counts.length === 0) {
    check("vault-reports-nonzero", false, "no vault count getter returned a value");
  } else {
    const [getter, r] = counts[0];
    check("vault-reports-nonzero", r.value > 0n, getter+"="+r.value);
    if (counts.length === 2) {
      check("vault-count-consistent", vaultCount.value === totalVaults.value, "vaultCount="+vaultCount.value+" totalVaults="+totalVaults.value);
    }
  }
  read("last-report-freshness", last, v => check("last-report-freshness", v > 0n && now-Number(v) >= 0 && now-Number(v) <= MAX_STALE_S,
    "lastReportAt="+v+" ageS="+(now-Number(v))));
  for (const id of vaultIds) {
    try {
      const report = await oracle.reports(ethers.keccak256(ethers.toUtf8Bytes(id)));
      const present = report.reportNonce > 0n && report.vaultId === id;
      const age = now - Number(report.reportedAt);
      const fresh = present && age >= 0 && age <= MAX_STALE_S;
      const evidenceRef = present && report.evidenceHash !== ethers.ZeroHash;
      result.vaultReports.push({vaultId:id, status: fresh && evidenceRef ? "REPORTED_NOT_CUSTODY_VERIFIED" : "BLOCKED",
        reportNonce:String(report.reportNonce), ageS:present ? age : null,
        evidenceHash: present ? report.evidenceHash : null,
        custody: present ? report.custody : null,
        totalValueUsd6: present ? String(report.totalValueUsd6) : null});
      check("vault-report-"+id, Boolean(fresh && evidenceRef), "present="+present+" ageS="+age+" evidenceHashNonzero="+Boolean(evidenceRef));
    } catch (err) {
      result.vaultReports.push({vaultId:id, status:"BLOCKED",reason:errorText(err)});
      check("vault-report-"+id, false, errorText(err));
    }
  }
  const a = await registry.getAttestation(attestationId);
  const active = BigInt(a.state) === 1n && Number(a.expiresAt) > now;
  check("por-registry-entry-status", active, "state="+a.state+" expiresAt="+a.expiresAt);
  check("por-registry-evidence-commitment", a.evidenceHash.toLowerCase() === expectedEvidenceHash.toLowerCase(), "evidenceHash="+a.evidenceHash);
  result.declaredPor = {attestationId, state:String(a.state), declaredValueUsd6:String(a.valueUsd6),
    attestor:a.attestor, expiresAt:String(a.expiresAt), classification:"OWNER_DECLARED_NOT_INDEPENDENT_CUSTODY"};
  result.warnings.push("POR-20261017-002 is owner-declared in EUR, while the registry value field is denominated USD-6; independent FX and unit reconciliation required.");
  result.warnings.push("On-chain attestation and vault reports do not establish ownership, unencumbered custody, bank credit, pledge rights, NAV or liquid pool depth.");
  result.warnings.push("Verify Genesis burn(s) by correct asset, amount, chain, tx receipt, Burn/Transfer event AND before/after totalSupply; do not equate 500T KORE and 7 KUSDv2 ceremonies.");
  result.warnings.push("Live oracle-health PASS would not authorize ProofOfFunds issuance, pool funding, reserve backing, peg pricing, or vault seeding.");
}
(async () => {
  try { await main(); }
  catch (err) { check("audit-execution", false, errorText(err)); }
  const healthy = result.checks.length > 0 && result.checks.every(c=>c.status==="PASS");
  result.oracleReadiness = healthy ? "OBSERVED_ONCHAIN_READS_PASS" : "BLOCKED";
  result.backingEligible = false; // Never reclassify a declared claim as funded collateral.
  result.productionCertified = false;
  process.stdout.write(JSON.stringify(result,null,2)+"\n");
  if (!healthy) process.exitCode = 1;
})();
