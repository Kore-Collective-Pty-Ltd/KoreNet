/* eslint-disable no-console */
const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

/**
 * Deploys the KoreNet New Monetary Layer v2 (M1 + M2 bi-layer):
 *
 *   ReserveAttestationRegistry   — on-chain registry of real-world reserves
 *                                  (NCDs, Lloyd's surety bonds, nostro balances,
 *                                  sovereign treasury holdings).
 *   KoreStableV2                 — M1 transactional stablecoin (USD-6),
 *                                  controller-only mint/burn.
 *   KoreSovereignV2              — M2 sovereign reserve token, only held by
 *                                  SOVEREIGN_HOLDER_ROLE addresses.
 *   MonetaryLayerV2              — controller that enforces the invariant
 *                                  M1 + M2 ≤ totalAttestedReserve * collat_bps.
 *   DissolutionClaimRegistry     — evidence-anchored non-token claim registry
 *                                  for audited dissolve-to-KoreStable flows.
 *
 * Wires the controller on both tokens (CONTROLLER_ROLE), grants TREASURY_ROLE
 * on the controller to the treasury operator, and writes the deployment
 * registry to deployments/monetary-layer-v2-<network>.json for the Python
 * orchestrator to consume.
 *
 * Environment:
 *   MONETARY_ADMIN_ADDRESS    — optional; defaults to deployer.
 *   MONETARY_TREASURY_ADDRESS — optional; defaults to deployer.
 *   MONETARY_ATTESTOR_ADDRESS — optional; defaults to deployer.
 *   MONETARY_COLLAT_BPS       — optional; defaults to 10000 (100%).
 *   MONETARY_LEGACY_M1_ADDRESS — optional legacy KoreStable-style token.
 *   MONETARY_LEGACY_M0_ADDRESS — optional legacy M0 token for retirement.
 */
async function main() {
  const hre = require("hardhat");
  const [deployer] = await ethers.getSigners();
  const network = await ethers.provider.getNetwork();
  // Use hre.network.name (from hardhat.config.js) as the canonical name —
  // ethers.provider.getNetwork().name returns "unknown" for custom chainIds,
  // which would cause the registry path to diverge from what the Python
  // orchestrator expects (f"monetary-layer-v2-{hardhat_network}.json").

  const admin =
    process.env.MONETARY_ADMIN_ADDRESS &&
    ethers.isAddress(process.env.MONETARY_ADMIN_ADDRESS)
      ? process.env.MONETARY_ADMIN_ADDRESS
      : deployer.address;
  const treasury =
    process.env.MONETARY_TREASURY_ADDRESS &&
    ethers.isAddress(process.env.MONETARY_TREASURY_ADDRESS)
      ? process.env.MONETARY_TREASURY_ADDRESS
      : deployer.address;
  const attestor =
    process.env.MONETARY_ATTESTOR_ADDRESS &&
    ethers.isAddress(process.env.MONETARY_ATTESTOR_ADDRESS)
      ? process.env.MONETARY_ATTESTOR_ADDRESS
      : deployer.address;
  const collatBps = Number(process.env.MONETARY_COLLAT_BPS || "10000");
  const legacyM1 =
    process.env.MONETARY_LEGACY_M1_ADDRESS &&
    ethers.isAddress(process.env.MONETARY_LEGACY_M1_ADDRESS)
      ? process.env.MONETARY_LEGACY_M1_ADDRESS
      : ethers.ZeroAddress;
  const legacyM0 =
    process.env.MONETARY_LEGACY_M0_ADDRESS &&
    ethers.isAddress(process.env.MONETARY_LEGACY_M0_ADDRESS)
      ? process.env.MONETARY_LEGACY_M0_ADDRESS
      : ethers.ZeroAddress;
  if (!Number.isInteger(collatBps) || collatBps < 10000 || collatBps > 20000) {
    throw new Error(
      `MONETARY_COLLAT_BPS must be an integer in [10000,20000]; got ${collatBps}`
    );
  }

  console.log(
    `Deploying Monetary Layer v2 on chainId=${network.chainId} as ${deployer.address}`
  );
  console.log(
    `  admin=${admin}\n  treasury=${treasury}\n  attestor=${attestor}\n  collatBps=${collatBps}\n  legacyM1=${legacyM1}\n  legacyM0=${legacyM0}`
  );

  // Phase 1 — deploy sequentially to avoid nonce collisions on a single-signer chain.
  const reservesF = await ethers.getContractFactory("ReserveAttestationRegistry");
  const reserves = await reservesF.deploy(admin);
  await reserves.waitForDeployment();
  console.log(`  ReserveAttestationRegistry: ${await reserves.getAddress()}`);

  const claimsF = await ethers.getContractFactory("DissolutionClaimRegistry");
  const claims = await claimsF.deploy(admin);
  await claims.waitForDeployment();
  console.log(`  DissolutionClaimRegistry: ${await claims.getAddress()}`);

  const m1F = await ethers.getContractFactory("KoreStableV2");
  const m1 = await m1F.deploy(admin);
  await m1.waitForDeployment();
  console.log(`  KoreStableV2: ${await m1.getAddress()}`);

  const m2F = await ethers.getContractFactory("KoreSovereignV2");
  const m2 = await m2F.deploy(admin);
  await m2.waitForDeployment();
  console.log(`  KoreSovereignV2: ${await m2.getAddress()}`);

  const reservesAddr = await reserves.getAddress();
  const claimsAddr = await claims.getAddress();
  const m1Addr = await m1.getAddress();
  const m2Addr = await m2.getAddress();

  // Phase 2 — controller needs the other three addresses.
  const NML = await ethers.getContractFactory("MonetaryLayerV2");
  const nml = await NML.deploy(admin, m1Addr, m2Addr, reservesAddr, collatBps);
  await nml.waitForDeployment();
  const nmlAddr = await nml.getAddress();

  // Phase 3 — wire roles.
  const CONTROLLER_ROLE = ethers.keccak256(
    ethers.toUtf8Bytes("CONTROLLER_ROLE")
  );
  const TREASURY_ROLE = ethers.keccak256(ethers.toUtf8Bytes("TREASURY_ROLE"));
  const ATTESTOR_ROLE = ethers.keccak256(ethers.toUtf8Bytes("ATTESTOR_ROLE"));

  await (await m1.grantRole(CONTROLLER_ROLE, nmlAddr)).wait();
  await (await m2.grantRole(CONTROLLER_ROLE, nmlAddr)).wait();
  await (await nml.grantRole(TREASURY_ROLE, treasury)).wait();
  await (await nml.setLegacyFiatTokens(legacyM1, legacyM0)).wait();
  await (await nml.setDissolutionClaimRegistry(claimsAddr)).wait();
  // ATTESTOR_ROLE is not granted by the ReserveAttestationRegistry constructor
  // (even to admin), so always grant it to the configured attestor here —
  // otherwise no address can call registerAttestation in the default single-
  // signer deployment where attestor == admin == deployer.
  await (await reserves.grantAttestor(attestor)).wait();
  await (await claims.grantAttestor(attestor)).wait();
  await (await claims.grantConsumer(nmlAddr)).wait();

  const outDir = path.join(__dirname, "..", "deployments");
  fs.mkdirSync(outDir, { recursive: true });
  const networkName = hre.network.name;
  const outPath = path.join(
    outDir,
    `monetary-layer-v2-${networkName}.json`
  );
  const payload = {
    network: networkName,
    chainId: Number(network.chainId),
    deployer: deployer.address,
    admin,
    treasury,
    attestor,
    collateralization_bps: collatBps,
    legacy_fiat: {
      m1: legacyM1,
      m0: legacyM0,
    },
    contracts: {
      ReserveAttestationRegistry: reservesAddr,
      DissolutionClaimRegistry: claimsAddr,
      KoreStableV2: m1Addr,
      KoreSovereignV2: m2Addr,
      MonetaryLayerV2: nmlAddr,
    },
    roles: {
      CONTROLLER_ROLE,
      TREASURY_ROLE,
      ATTESTOR_ROLE,
    },
    timestamp: new Date().toISOString(),
  };
  fs.writeFileSync(outPath, JSON.stringify(payload, null, 2));
  console.log(`Monetary layer deployment written to ${outPath}`);
  console.log(JSON.stringify(payload.contracts, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
