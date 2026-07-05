#!/usr/bin/env node

/**
 * Secure Mainnet Deployment Script
 * Handles KoreNet blockchain deployment to Ethereum mainnet
 */

const { ethers } = require("hardhat");
const fs = require('fs');
const path = require('path');

async function validateEnvironment() {
    console.log("🔍 Validating environment configuration...");

    // Check required environment variables
    const required = [
        'ETHEREUM_RPC_URL',
        'PRIVATE_KEY',
        'ETHERSCAN_API_KEY'
    ];

    const missing = required.filter(key => {
        const value = process.env[key];
        return !value || value.includes('your_') || value.includes('YOUR_');
    });

    if (missing.length > 0) {
        console.error("❌ Missing or placeholder environment variables:");
        missing.forEach(key => console.error(`   - ${key}`));
        console.error("\n📝 Please update your .env file with actual values:");
        console.error("   1. ETHEREUM_RPC_URL - Your Infura mainnet endpoint");
        console.error("   2. PRIVATE_KEY - Your wallet private key (without 0x prefix)");
        console.error("   3. ETHERSCAN_API_KEY - Your Etherscan API key");
        process.exit(1);
    }

    // Validate private key format
    if (!/^([0-9a-f]{64})$/i.test(process.env.PRIVATE_KEY)) {
        console.error("❌ Invalid PRIVATE_KEY format. Must be 64 hexadecimal characters.");
        process.exit(1);
    }

    // Test RPC connection
    try {
        const provider = new ethers.JsonRpcProvider(process.env.ETHEREUM_RPC_URL);
        const network = await provider.getNetwork();

        if (network.chainId !== 1) {
            console.error(`❌ Wrong network. Expected mainnet (1), got ${network.chainId}`);
            process.exit(1);
        }

        console.log(`✅ Connected to Ethereum mainnet (${network.name})`);
    } catch (error) {
        console.error("❌ Failed to connect to Ethereum RPC:", error.message);
        process.exit(1);
    }

    // Check wallet balance
    try {
        const wallet = new ethers.Wallet(process.env.PRIVATE_KEY);
        const provider = new ethers.JsonRpcProvider(process.env.ETHEREUM_RPC_URL);
        const signer = wallet.connect(provider);

        const balance = await provider.getBalance(wallet.address);
        const balanceEth = ethers.formatEther(balance);

        console.log(`👤 Deployer: ${wallet.address}`);
        console.log(`💰 Balance: ${balanceEth} ETH`);

        if (balance < ethers.parseEther("1")) {
            console.error("❌ Insufficient balance. Need at least 1 ETH for deployment.");
            process.exit(1);
        }

        console.log("✅ Environment validation passed");
        return signer;
    } catch (error) {
        console.error("❌ Failed to validate wallet:", error.message);
        process.exit(1);
    }
}

async function deployContracts(signer) {
    console.log("\n🚀 Starting mainnet deployment...");

    const results = {};

    try {
        // =================================
        // Deploy KoreStable Token
        // =================================
        console.log("\n📄 Deploying KoreStable token...");

        const KoreStable = await ethers.getContractFactory("KoreStable");
        const koreStable = await KoreStable.connect(signer).deploy(
            signer.address, // initial owner
            ethers.parseEther("1000000"), // initial supply (1M tokens)
            ethers.parseEther("100000000") // max supply (100M tokens)
        );

        console.log("⏳ Waiting for KoreStable deployment...");
        await koreStable.waitForDeployment();
        const koreStableAddress = await koreStable.getAddress();

        console.log(`✅ KoreStable deployed at: ${koreStableAddress}`);
        results.koreStable = koreStableAddress;

        // =================================
        // Setup SplitForwarder Recipients
        // =================================
        console.log("\n👥 Setting up payment split recipients...");

        const recipients = [
            {
                address: signer.address, // Replace with actual treasury address
                bps: 3500, // 35%
                name: "Primary Treasury"
            },
            {
                address: signer.address, // Replace with actual fee address
                bps: 500, // 5%
                name: "Platform Fees"
            },
            {
                address: signer.address, // Replace with actual operations address
                bps: 6000, // 60%
                name: "Operations Fund"
            }
        ];

        const addresses = recipients.map(r => r.address);
        const bps = recipients.map(r => r.bps);
        const names = recipients.map(r => r.name);

        // =================================
        // Deploy SplitForwarder
        // =================================
        console.log("\n💸 Deploying SplitForwarder contract...");

        const SplitForwarder = await ethers.getContractFactory("SplitForwarder");
        const splitForwarder = await SplitForwarder.connect(signer).deploy(
            addresses,
            bps,
            names
        );

        console.log("⏳ Waiting for SplitForwarder deployment...");
        await splitForwarder.waitForDeployment();
        const splitForwarderAddress = await splitForwarder.getAddress();

        console.log(`✅ SplitForwarder deployed at: ${splitForwarderAddress}`);
        results.splitForwarder = splitForwarderAddress;

        // =================================
        // Deploy MasterWallet (5B Token Metadata System)
        // =================================
        console.log("\n🏦 Deploying MasterWallet for 5B metadata tokens...");

        const MasterWallet = await ethers.getContractFactory("MasterWallet");
        const masterWallet = await MasterWallet.connect(signer).deploy(
            "KoreNet Master Wallet", // name
            "KORE-MW", // symbol
            signer.address, // initial owner
            signer.address // fee recipient
        );

        console.log("⏳ Waiting for MasterWallet deployment...");
        await masterWallet.waitForDeployment();
        const masterWalletAddress = await masterWallet.getAddress();

        console.log(`✅ MasterWallet deployed at: ${masterWalletAddress}`);
        results.masterWallet = masterWalletAddress;

        // =================================
        // Configure Contracts
        // =================================
        console.log("\n⚙️ Configuring contracts...");

        // Set SplitForwarder as authorized forwarder
        await splitForwarder.setAuthorizedForwarder(splitForwarderAddress, true);
        console.log("✅ SplitForwarder authorized for forwarding");

        // Set minimum forward amount
        await splitForwarder.setMinForwardAmount(1000);
        console.log("✅ Minimum forward amount set");

        // Grant minter role for KoreStable
        const MINTER_ROLE = await koreStable.MINTER_ROLE();
        await koreStable.grantRole(MINTER_ROLE, signer.address);
        console.log("✅ Minter role granted to deployer");

        // Configure MasterWallet
        await masterWallet.setAuthorizedMinter(signer.address, true);
        console.log("✅ Deployer authorized as MasterWallet minter");

        // Set initial minting fee (0.001 ETH)
        await masterWallet.setMintingFee(ethers.parseEther("0.001"), signer.address);
        console.log("✅ MasterWallet minting fee set");

        // Enable public minting
        await masterWallet.togglePublicMint(true);
        console.log("✅ Public minting enabled for MasterWallet");

        return results;

    } catch (error) {
        console.error("❌ Deployment failed:", error.message);
        throw error;
    }
}

async function updateEnvironmentFile(results) {
    console.log("\n📝 Updating .env file with deployed addresses...");

    const envPath = path.join(__dirname, '.env');
    let envContent = fs.readFileSync(envPath, 'utf8');

    // Update contract addresses
    envContent = envContent.replace(
        /KORE_STABLE_ADDRESS=.*/,
        `KORE_STABLE_ADDRESS=${results.koreStable}`
    );
    envContent = envContent.replace(
        /SPLIT_FORWARDER_ADDRESS=.*/,
        `SPLIT_FORWARDER_ADDRESS=${results.splitForwarder}`
    );
    envContent = envContent.replace(
        /MASTER_WALLET_ADDRESS=.*/,
        `MASTER_WALLET_ADDRESS=${results.masterWallet}`
    );

    fs.writeFileSync(envPath, envContent);
    console.log("✅ .env file updated with contract addresses");
}

async function generateDeploymentReport(results) {
    console.log("\n📊 Generating deployment report...");

    const report = {
        timestamp: new Date().toISOString(),
        network: "ethereum-mainnet",
        contracts: {
            koreStable: {
                address: results.koreStable,
                type: "ERC-20 Token",
                features: ["Mintable", "Burnable", "Access Control", "Compliance"]
            },
            splitForwarder: {
                address: results.splitForwarder,
                type: "Payment Splitter",
                features: ["Multi-recipient", "Configurable BPS", "Emergency Controls"]
            },
            masterWallet: {
                address: results.masterWallet,
                type: "NFT Metadata Wallet",
                features: ["5B Token Capacity", "On-chain JSON", "Batch Minting", "Wallet Management"]
            }
        },
        capabilities: {
            totalTokenCapacity: "5,000,000,000",
            metadataStorage: "10KB per token",
            batchSize: "1000 tokens",
            estimatedStorage: "~50GB"
        },
        nextSteps: [
            "Verify contracts on Etherscan",
            "Transfer ownership to Gnosis Safe",
            "Update recipient addresses in SplitForwarder",
            "Deploy KorePay server to Kubernetes",
            "Configure monitoring and alerts"
        ]
    };

    const reportPath = path.join(__dirname, 'deployment-report.json');
    fs.writeFileSync(reportPath, JSON.stringify(report, null, 2));

    console.log(`✅ Deployment report saved to: ${reportPath}`);
    return report;
}

async function main() {
    console.log("🚀 KoreNet Mainnet Deployment Script");
    console.log("====================================");

    try {
        // Validate environment
        const signer = await validateEnvironment();

        // Deploy contracts
        const results = await deployContracts(signer);

        // Update environment file
        await updateEnvironmentFile(results);

        // Generate report
        const report = await generateDeploymentReport(results);

        // Final summary
        console.log("\n🎉 DEPLOYMENT SUCCESSFUL!");
        console.log("=========================");
        console.log(`🏦 KoreStable Token: ${results.koreStable}`);
        console.log(`💸 SplitForwarder: ${results.splitForwarder}`);
        console.log(`🔐 MasterWallet: ${results.masterWallet}`);
        console.log(`🌐 Network: Ethereum Mainnet`);
        console.log(`👤 Owner: ${await signer.getAddress()}`);

        console.log("\n📋 Next Steps:");
        console.log("1. Verify contracts on Etherscan");
        console.log("2. Transfer ownership to Gnosis Safe multisig");
        console.log("3. Update recipient addresses in SplitForwarder");
        console.log("4. Deploy KorePay server to Kubernetes");
        console.log("5. Start metadata tokenization operations");

        console.log("\n🔒 Security Recommendations:");
        console.log("- Transfer contract ownership to Gnosis Safe immediately");
        console.log("- Set up monitoring for all contract events");
        console.log("- Configure proper access controls and authorizations");
        console.log("- Keep multiple secure backups of deployment information");

    } catch (error) {
        console.error("\n❌ Deployment failed:");
        console.error(error.message);
        process.exit(1);
    }
}

// Run deployment if called directly
if (require.main === module) {
    main().catch(console.error);
}

module.exports = main;</content>
<parameter name="filePath">C:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet\KoreNet.Blockchain\scripts\deploy-mainnet.js