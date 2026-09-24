#!/usr/bin/env node

/**
 * Deploy 2 x 5B Master Wallets for KoreNet
 * Creates two separate MasterWallet contracts, each with 5 billion token capacity
 */

const { ethers } = require("hardhat");
const fs = require('fs');
const path = require('path');

async function main() {
    console.log("🚀 Deploying 2 x 5B Master Wallets for KoreNet...");
    console.log("====================================================");
    
    const [deployer] = await ethers.getSigners();
    const network = await ethers.provider.getNetwork();
    
    console.log(`📡 Network: ${network.name} (${network.chainId})`);
    console.log(`👤 Deployer: ${deployer.address}`);
    console.log(`💰 Balance: ${ethers.formatEther(await ethers.provider.getBalance(deployer.address))} ETH`);
    
    const gasPrice = await ethers.provider.getFeeData();
    console.log(`⛽ Gas Price: ${ethers.formatUnits(gasPrice.gasPrice, "gwei")} gwei`);
    
    const results = {
        network: network.name,
        chainId: network.chainId.toString(),
        deployer: deployer.address,
        timestamp: new Date().toISOString(),
        masterWallets: []
    };

    // =================================
    // =================================
    console.log("\n🏦 Deploying Master Wallet #1 (5B capacity)...");
    
    const MasterWallet = await ethers.getContractFactory("MasterWallet");
    const masterWallet1 = await MasterWallet.deploy(
        "KoreNet Master Wallet #1", // name
        "KORE-MW1", // symbol
        deployer.address, // initial owner
        deployer.address // fee recipient
    );
    
    await masterWallet1.waitForDeployment();
    const masterWallet1Address = await masterWallet1.getAddress();
    
    console.log(`✅ Master Wallet #1 deployed at: ${masterWallet1Address}`);
    
    console.log("⚙️ Configuring Master Wallet #1...");
    await masterWallet1.setAuthorizedMinter(deployer.address, true);
    await masterWallet1.setMintingFee(ethers.parseEther("0.001"), deployer.address);
    await masterWallet1.togglePublicMint(true);
    console.log("✅ Master Wallet #1 configured");
    
    const stats1 = await masterWallet1.getContractStats();
    const wallet1Info = {
        name: "KoreNet Master Wallet #1",
        symbol: "KORE-MW1",
        address: masterWallet1Address,
        maxSupply: stats1[1].toString(),
        currentSupply: stats1[0].toString(),
        totalWallets: stats1[2].toString(),
        mintingFee: ethers.formatEther(stats1[3]),
        publicMintEnabled: stats1[4],
        paused: stats1[5]
    };
    
    results.masterWallets.push(wallet1Info);

    // =================================
    // =================================
    console.log("\n🏦 Deploying Master Wallet #2 (5B capacity)...");
    
    const masterWallet2 = await MasterWallet.deploy(
        "KoreNet Master Wallet #2", // name
        "KORE-MW2", // symbol
        deployer.address, // initial owner
        deployer.address // fee recipient
    );
    
    await masterWallet2.waitForDeployment();
    const masterWallet2Address = await masterWallet2.getAddress();
    
    console.log(`✅ Master Wallet #2 deployed at: ${masterWallet2Address}`);
    
    console.log("⚙️ Configuring Master Wallet #2...");
    await masterWallet2.setAuthorizedMinter(deployer.address, true);
    await masterWallet2.setMintingFee(ethers.parseEther("0.001"), deployer.address);
    await masterWallet2.togglePublicMint(true);
    console.log("✅ Master Wallet #2 configured");
    
    const stats2 = await masterWallet2.getContractStats();
    const wallet2Info = {
        name: "KoreNet Master Wallet #2",
        symbol: "KORE-MW2",
        address: masterWallet2Address,
        maxSupply: stats2[1].toString(),
        currentSupply: stats2[0].toString(),
        totalWallets: stats2[2].toString(),
        mintingFee: ethers.formatEther(stats2[3]),
        publicMintEnabled: stats2[4],
        paused: stats2[5]
    };
    
    results.masterWallets.push(wallet2Info);

    // =================================
    // Verification & Summary
    // =================================
    console.log("\n📊 Deployment Summary:");
    console.log("===============================");
    console.log(`🏦 Master Wallet #1: ${masterWallet1Address}`);
    console.log(`🏦 Master Wallet #2: ${masterWallet2Address}`);
    console.log(`🌐 Network: ${network.name} (${network.chainId})`);
    console.log(`👤 Owner: ${deployer.address}`);
    
    console.log("\n💰 Master Wallet #1 Configuration:");
    console.log(`   Name: ${wallet1Info.name}`);
    console.log(`   Symbol: ${wallet1Info.symbol}`);
    console.log(`   Address: ${wallet1Info.address}`);
    console.log(`   Max Supply: ${parseInt(wallet1Info.maxSupply).toLocaleString()} tokens (5 billion)`);
    console.log(`   Current Supply: ${wallet1Info.currentSupply} tokens`);
    console.log(`   Total Wallets: ${wallet1Info.totalWallets}`);
    console.log(`   Minting Fee: ${wallet1Info.mintingFee} ETH`);
    console.log(`   Public Mint: ${wallet1Info.publicMintEnabled ? 'Enabled' : 'Disabled'}`);
    
    console.log("\n💰 Master Wallet #2 Configuration:");
    console.log(`   Name: ${wallet2Info.name}`);
    console.log(`   Symbol: ${wallet2Info.symbol}`);
    console.log(`   Address: ${wallet2Info.address}`);
    console.log(`   Max Supply: ${parseInt(wallet2Info.maxSupply).toLocaleString()} tokens (5 billion)`);
    console.log(`   Current Supply: ${wallet2Info.currentSupply} tokens`);
    console.log(`   Total Wallets: ${wallet2Info.totalWallets}`);
    console.log(`   Minting Fee: ${wallet2Info.mintingFee} ETH`);
    console.log(`   Public Mint: ${wallet2Info.publicMintEnabled ? 'Enabled' : 'Disabled'}`);
    
    // =================================
    // =================================
    const totalCapacity = parseInt(wallet1Info.maxSupply) + parseInt(wallet2Info.maxSupply);
    console.log("\n🎯 Total System Capacity:");
    console.log(`   Combined Max Supply: ${totalCapacity.toLocaleString()} tokens (10 billion total)`);
    console.log(`   Master Wallet #1: ${parseInt(wallet1Info.maxSupply).toLocaleString()} tokens`);
    console.log(`   Master Wallet #2: ${parseInt(wallet2Info.maxSupply).toLocaleString()} tokens`);
    
    // =================================
    // =================================
    const reportPath = path.join(__dirname, 'dual-master-wallets-deployment.json');
    fs.writeFileSync(reportPath, JSON.stringify(results, null, 2));
    console.log(`\n📄 Deployment report saved to: ${reportPath}`);
    
    // =================================
    // Environment Configuration
    // =================================
    console.log("\n🔧 Environment Configuration:");
    console.log("Add these to your .env file:");
    console.log("===============================");
    console.log(`MASTER_WALLET_1_ADDRESS=${masterWallet1Address}`);
    console.log(`MASTER_WALLET_2_ADDRESS=${masterWallet2Address}`);
    console.log(`NETWORK_NAME=${network.name}`);
    console.log(`CHAIN_ID=${network.chainId}`);
    
    // =================================
    // Next Steps
    // =================================
    console.log("\n📋 Next Steps:");
    console.log("1. Verify both contracts on block explorer");
    console.log("2. Transfer ownership to Gnosis Safe multisig");
    console.log("3. Configure KorePay server with both wallet addresses");
    console.log("4. Test metadata token minting on both wallets");
    console.log("5. Set up monitoring for both wallet contracts");
    console.log("6. Configure load balancing between the two wallets");
    console.log("7. Test 10B combined metadata tokenization capacity");
    
    console.log("\n🎉 Dual Master Wallet deployment completed successfully!");
    console.log(`🏆 Total capacity: ${totalCapacity.toLocaleString()} metadata tokens across 2 wallets`);
    
    return results;
}

// Error handling
main()
    .then((result) => {
        console.log("\n✅ Dual Master Wallet deployment script completed");
        process.exit(0);
    })
    .catch((error) => {
        console.error("\n❌ Deployment failed:");
        console.error(error);
        process.exit(1);
    });

module.exports = main;
