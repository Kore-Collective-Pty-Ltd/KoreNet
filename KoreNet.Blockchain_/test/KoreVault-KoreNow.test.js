const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("KoreVault Security Enhancement", function () {
    let koreVault;
    let owner;
    let user1;

    beforeEach(async function () {
        [owner, user1] = await ethers.getSigners();
        
        const KoreVault = await ethers.getContractFactory("KoreVault");
        koreVault = await KoreVault.deploy();
        await koreVault.waitForDeployment();
    });

    it("Should deploy with quantum-resistant mode enabled", async function () {
        expect(await koreVault.quantumResistantMode()).to.equal(true);
    });

    it("Should have correct security roles", async function () {
        const VAULT_ADMIN_ROLE = await koreVault.VAULT_ADMIN_ROLE();
        expect(await koreVault.hasRole(VAULT_ADMIN_ROLE, owner.address)).to.equal(true);
    });
});

describe("KoreNow Performance Enhancement", function () {
    let koreNow;
    let owner;

    beforeEach(async function () {
        [owner] = await ethers.getSigners();
        
        const KoreNow = await ethers.getContractFactory("KoreNow");
        koreNow = await KoreNow.deploy(owner.address);
        await koreNow.waitForDeployment();
    });

    it("Should deploy with ultra-high performance mode", async function () {
        const defaultMode = await koreNow.defaultPerformanceMode();
        expect(defaultMode).to.equal(2); // PerformanceMode.ULTRA_HIGH
    });

    it("Should have aggressive caching enabled", async function () {
        expect(await koreNow.aggressiveCachingEnabled()).to.equal(true);
    });

    it("Should have auto-scaling enabled", async function () {
        expect(await koreNow.autoScalingEnabled()).to.equal(true);
    });
});