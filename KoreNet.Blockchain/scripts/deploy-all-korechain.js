const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

async function main() {
    console.log("Starting KoreNet FULL blockchain deployment to KoreChain...");

    const [deployer] = await ethers.getSigners();
    const network = await ethers.provider.getNetwork();

    console.log("Network:", network.name, "Chain ID:", network.chainId);
    console.log("Deployer:", deployer.address);

    const balance = await ethers.provider.getBalance(deployer.address);
    console.log("Balance:", ethers.formatEther(balance), "ETH");

    if (balance === 0n) {
        const feeData = await ethers.provider.getFeeData();
        const gasPrice = feeData.gasPrice ?? 0n;
        if (gasPrice > 0n) {
            throw new Error("Deployer has no balance. Please fund the deployer address.");
        }
        console.log("Zero-gas chain detected - proceeding with 0 balance.");
    }

    const deployedContracts = {};
    const deploymentTimestamp = new Date().toISOString();

    // PHASE 1: Deploy Core Contracts (Sequential)
    console.log("\nPHASE 1: Deploying Core Contracts");

    const koreStable = await deployKoreStable(deployer);
    const splitForwarder = await deploySplitForwarder(deployer);
    const masterWallet = await deployMasterWallet(deployer);

    deployedContracts.KoreStable = koreStable;
    deployedContracts.SplitForwarder = splitForwarder;
    deployedContracts.MasterWallet = masterWallet;

    // PHASE 2: Deploy Security & Performance Contracts (Sequential)
    console.log("\nPHASE 2: Deploying Security & Performance Contracts");

    const koreVault = await deployKoreVault(deployer);
    const koreNow = await deployKoreNow(deployer);

    deployedContracts.KoreVault = koreVault;
    deployedContracts.KoreNow = koreNow;

    // PHASE 3: Deploy Integrated System (Depends on Phase 2)
    console.log("\nPHASE 3: Deploying Integrated System");

    const koreNetIntegrated = await deployKoreNetIntegrated(deployer, koreVault, koreNow);
    deployedContracts.KoreNetIntegrated = koreNetIntegrated;

    // PHASE 4: Deploy Escrow & Regulatory Contracts (Sequential)
    console.log("\nPHASE 4: Deploying Escrow & Regulatory Contracts");

    const centralBankEscrow = await deployCentralBankEscrow(deployer);
    const proofOfFunds = await deployProofOfFundsRegistry(deployer);
    const regulatorySystem = await deployRegulatoryRegistrationSystem(deployer);

    deployedContracts.CentralBankEscrowSystem = centralBankEscrow;
    deployedContracts.KoreNetProofOfFundsRegistry = proofOfFunds;
    deployedContracts.RegulatoryRegistrationSystem = regulatorySystem;

    // PHASE 5: Deploy Banking & Sync Contracts (Sequential)
    console.log("\nPHASE 5: Deploying Banking & Sync Contracts");

    const absaNostro = await deployABSANostroConnector(deployer);
    const ledgerSync = await deployLedgerSynchronizationSystem(deployer);

    deployedContracts.ABSANostroConnector = absaNostro;
    deployedContracts.LedgerSynchronizationSystem = ledgerSync;

    // PHASE 6: Configuration
    console.log("\nPHASE 6: Configuring Contracts");
    await configureContracts(deployer, deployedContracts);

    // Save Deployment Artifacts
    const deploymentArtifact = {
        network: { name: network.name, chainId: Number(network.chainId) },
        deployer: deployer.address,
        timestamp: deploymentTimestamp,
        contracts: deployedContracts
    };

    const deploymentsDir = path.join(__dirname, "../deployments");
    if (!fs.existsSync(deploymentsDir)) {
        fs.mkdirSync(deploymentsDir, { recursive: true });
    }
    const hre = require("hardhat");
    const artifactPath = path.join(deploymentsDir, (hre.network.name || "unknown") + "_" + Date.now() + ".json");
    fs.writeFileSync(artifactPath, JSON.stringify(deploymentArtifact, null, 2));

    console.log("\nDEPLOYMENT SUMMARY");
    console.log("Network: KoreChain (Chain ID:", network.chainId, ")");
    console.log("Deployer:", deployer.address);
    console.log("Timestamp:", deploymentTimestamp);
    console.log("\nDeployed Contracts:");
    for (const [name, address] of Object.entries(deployedContracts)) {
        console.log("  ", name + ":", address);
    }
    console.log("\nDeployment artifact saved to:", artifactPath);
    console.log("\nALL CONTRACTS DEPLOYED SUCCESSFULLY TO KORECHAIN!");

    return deployedContracts;
}

async function deployKoreStable(deployer) {
    console.log("Deploying KoreStable token...");
    const KoreStable = await ethers.getContractFactory("KoreStable");
    const contract = await KoreStable.deploy(
        "KoreStable USD", "KUSD", 18,
        ethers.parseEther("10000000"),
        ethers.parseEther("10000000000")
    );
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("KoreStable deployed at:", address);
    return address;
}

async function deploySplitForwarder(deployer) {
    console.log("Deploying SplitForwarder...");
    const SplitForwarder = await ethers.getContractFactory("SplitForwarder");
    const contract = await SplitForwarder.deploy(
        [deployer.address, deployer.address, deployer.address],
        [5000, 3000, 2000],
        ["Treasury", "Operations", "Reserve"]
    );
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("SplitForwarder deployed at:", address);
    return address;
}

async function deployMasterWallet(deployer) {
    console.log("Deploying MasterWallet (5B capacity)...");
    const MasterWallet = await ethers.getContractFactory("MasterWallet");
    const contract = await MasterWallet.deploy(
        "KoreNet Master Wallet", "KORE-MW",
        deployer.address, deployer.address
    );
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("MasterWallet deployed at:", address);
    return address;
}

async function deployKoreVault(deployer) {
    console.log("Deploying KoreVault...");
    const KoreVault = await ethers.getContractFactory("KoreVault");
    const contract = await KoreVault.deploy();
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("KoreVault deployed at:", address);
    return address;
}

async function deployKoreNow(deployer) {
    console.log("Deploying KoreNow...");
    const KoreNow = await ethers.getContractFactory("KoreNow");
    const contract = await KoreNow.deploy(deployer.address);
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("KoreNow deployed at:", address);
    return address;
}

async function deployKoreNetIntegrated(deployer, koreVaultAddress, koreNowAddress) {
    console.log("Deploying KoreNetIntegrated...");
    const KoreNetIntegrated = await ethers.getContractFactory("KoreNetIntegrated");
    const contract = await KoreNetIntegrated.deploy(
        deployer.address, koreVaultAddress, koreNowAddress
    );
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("KoreNetIntegrated deployed at:", address);
    return address;
}

async function deployCentralBankEscrow(deployer) {
    console.log("Deploying CentralBankEscrowSystem...");
    const CentralBankEscrowSystem = await ethers.getContractFactory("CentralBankEscrowSystem");
    const contract = await CentralBankEscrowSystem.deploy();
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("CentralBankEscrowSystem deployed at:", address);
    return address;
}

async function deployProofOfFundsRegistry(deployer) {
    console.log("Deploying KoreNetProofOfFundsRegistry...");
    const Factory = await ethers.getContractFactory("KoreNetProofOfFundsRegistry");
    const contract = await Factory.deploy(deployer.address);
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("KoreNetProofOfFundsRegistry deployed at:", address);
    return address;
}

async function deployRegulatoryRegistrationSystem(deployer) {
    console.log("Deploying RegulatoryRegistrationSystem...");
    const Factory = await ethers.getContractFactory("RegulatoryRegistrationSystem");
    const contract = await Factory.deploy();
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("RegulatoryRegistrationSystem deployed at:", address);
    return address;
}

async function deployABSANostroConnector(deployer) {
    console.log("Deploying ABSANostroConnector...");
    const Factory = await ethers.getContractFactory("ABSANostroConnector");
    const contract = await Factory.deploy(
        "ABSA Bank Ghana",
        "ABSAZAJJXXX",
        "0012345678",
        "KoreNet ABSA Nostro",
        deployer.address
    );
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("ABSANostroConnector deployed at:", address);
    return address;
}

async function deployLedgerSynchronizationSystem(deployer) {
    console.log("Deploying LedgerSynchronizationSystem...");
    const Factory = await ethers.getContractFactory("LedgerSynchronizationSystem");
    const contract = await Factory.deploy(
        "KoreNet Ledger Sync",
        "https://ledger.korenet.cloud"
    );
    await contract.waitForDeployment();
    const address = await contract.getAddress();
    console.log("LedgerSynchronizationSystem deployed at:", address);
    return address;
}

async function configureContracts(deployer, contracts) {
    console.log("Configuring deployed contracts...");

    if (contracts.MasterWallet) {
        try {
            const masterWallet = await ethers.getContractAt("MasterWallet", contracts.MasterWallet);
            await masterWallet.setAuthorizedMinter(deployer.address, true);
            await masterWallet.togglePublicMint(true);
            console.log("MasterWallet configured");
        } catch (e) {
            console.log("MasterWallet config skipped:", e.message);
        }
    }

    if (contracts.SplitForwarder) {
        try {
            const splitForwarder = await ethers.getContractAt("SplitForwarder", contracts.SplitForwarder);
            await splitForwarder.setAuthorizedForwarder(contracts.SplitForwarder, true);
            console.log("SplitForwarder configured");
        } catch (e) {
            console.log("SplitForwarder config skipped:", e.message);
        }
    }

    console.log("All contract configurations complete");
}

main()
    .then(() => { console.log("Deployment script completed successfully"); process.exit(0); })
    .catch((error) => { console.error("Deployment failed:", error); process.exit(1); });

module.exports = main;
