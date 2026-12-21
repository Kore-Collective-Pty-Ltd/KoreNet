const { expect } = require("chai");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { ethers } = require("hardhat");

const { loadJson } = require("../scripts/lib/dissolution-pack");
const { runDissolutionScript } = require("../scripts/lib/dissolution-executor");

describe("Dissolution executor integration", function () {
  const docsDir = path.resolve(__dirname, "..", "..", "docs", "dissolution_operations");
  const CONTROLLER_ROLE = ethers.keccak256(ethers.toUtf8Bytes("CONTROLLER_ROLE"));

  let tempDir;

  function makeTempPath(fileName) {
    return path.join(tempDir, fileName);
  }

  function writeJson(fileName, value) {
    const filePath = makeTempPath(fileName);
    fs.writeFileSync(filePath, `${JSON.stringify(value, null, 2)}\n`);
    return filePath;
  }

  function loadPack(fileName) {
    return loadJson(path.join(docsDir, fileName));
  }

  async function deployMonetaryLayer() {
    const [admin] = await ethers.getSigners();

    const Reserves = await ethers.getContractFactory("ReserveAttestationRegistry");
    const reserves = await Reserves.deploy(admin.address);
    await reserves.grantAttestor(admin.address);

    const Claims = await ethers.getContractFactory("DissolutionClaimRegistry");
    const claims = await Claims.deploy(admin.address);
    await claims.grantAttestor(admin.address);

    const M1 = await ethers.getContractFactory("KoreStableV2");
    const m1 = await M1.deploy(admin.address);

    const M2 = await ethers.getContractFactory("KoreSovereignV2");
    const m2 = await M2.deploy(admin.address);

    const NML = await ethers.getContractFactory("MonetaryLayerV2");
    const nml = await NML.deploy(
      admin.address,
      await m1.getAddress(),
      await m2.getAddress(),
      await reserves.getAddress(),
      10000
    );

    await m1.grantRole(CONTROLLER_ROLE, await nml.getAddress());
    await m2.grantRole(CONTROLLER_ROLE, await nml.getAddress());
    await nml.setDissolutionClaimRegistry(await claims.getAddress());
    await claims.grantConsumer(await nml.getAddress());

    return {
      contracts: {
        ReserveAttestationRegistry: await reserves.getAddress(),
        DissolutionClaimRegistry: await claims.getAddress(),
        KoreStableV2: await m1.getAddress(),
        KoreSovereignV2: await m2.getAddress(),
        MonetaryLayerV2: await nml.getAddress(),
      },
    };
  }

  beforeEach(async () => {
    tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "korenet-dissolution-"));
  });

  afterEach(async () => {
    fs.rmSync(tempDir, { recursive: true, force: true });
  });

  it("executes the KoreStable path through the shared wrapper against deployed contracts", async () => {
    const deploymentPath = writeJson("deployment.json", await deployMonetaryLayer());
    const pack = {
      ...loadPack("dissolution_claim_evidence_pack.example.json"),
      execution: {
        ...loadPack("dissolution_claim_evidence_pack.example.json").execution,
        network: "hardhat",
        deploymentRegistry: deploymentPath,
        script: "KoreNet.Blockchain/scripts/dissolve-claim.js",
      },
    };
    const packPath = writeJson("korestable-pack.json", pack);

    const summary = await runDissolutionScript({
      argv: ["--pack", packPath, "--deployment", deploymentPath],
    });

    expect(summary.claimState).to.equal("2");
    expect(summary.reserveRegistration).to.not.equal(null);
    expect(summary.beneficiaryBalance).to.equal("125000000");
    expect(summary.outstandingM1Usd6).to.equal("125000000");
    expect(summary.dissolvedClaimsToM1Usd6).to.equal("125000000");
  });

  it("executes the M0 retirement path through the shared wrapper against deployed contracts", async () => {
    const deploymentPath = writeJson("deployment.json", await deployMonetaryLayer());
    const pack = {
      ...loadPack("dissolution_claim_evidence_pack.m0.example.json"),
      execution: {
        ...loadPack("dissolution_claim_evidence_pack.m0.example.json").execution,
        network: "hardhat",
        deploymentRegistry: deploymentPath,
        script: "KoreNet.Blockchain/scripts/dissolve-claim.js",
      },
    };
    const packPath = writeJson("m0-pack.json", pack);

    const summary = await runDissolutionScript({
      argv: ["--pack", packPath, "--deployment", deploymentPath],
    });

    expect(summary.claimState).to.equal("2");
    expect(summary.reserveRegistration).to.equal(null);
    expect(summary.outstandingM1Usd6).to.equal("0");
    expect(summary.dissolvedClaimsToM0Usd6).to.equal("75000000");
  });
});