const { ethers } = require("hardhat");

/**
 * Deploy KoreNet blockchain contracts
 * Deploys KoreStable token, SplitForwarder, and MasterWallet contracts
 */
async function main() {
    console.log("🚀 Starting KoreNet blockchain deployment...");
    
    const [deployer] = await ethers.getSigners();
    const network = await ethers.provider.getNetwork();
    
    console.log(`📡 Network: ${network.name} (${network.chainId})`);
    console.log(`👤 Deployer: ${deployer.address}`);
    console.log(`💰 Balance: ${ethers.formatEther(await ethers.provider.getBalance(deployer.address))} ETH`);
    
    // Get gas price
    const gasPrice = await ethers.provider.getFeeData();
    console.log(`⛽ Gas Price: ${ethers.formatUnits(gasPrice.gasPrice, "gwei")} gwei`);
    
    // =================================
    // Deploy KoreStable Token
    // =================================
    console.log("\n📄 Deploying KoreStable token...");
    
    const KoreStable = await ethers.getContractFactory("KoreStable");
    const koreStable = await KoreStable.deploy(
        "KoreStable", // name
        "KORE", // symbol
        18, // decimals
        ethers.parseEther("1000000"), // initial supply (1M tokens)
        ethers.parseEther("100000000") // max supply (100M tokens)
    );
    
    await koreStable.waitForDeployment();
    const koreStableAddress = await koreStable.getAddress();
    
    console.log(`✅ KoreStable deployed at: ${koreStableAddress}`);
    
    // =================================
    // Setup SplitForwarder Recipients
    // =================================
    console.log("\n👥 Setting up payment split recipients...");
    
    // Default recipient configuration
    // 35% to primary treasury, 5% to fees, 60% to operations
    const recipients = [
        {
            address: deployer.address, // Replace with actual treasury address
            bps: 3500, // 35%
            name: "Primary Treasury"
        },
        {
            address: deployer.address, // Replace with actual fee address
            bps: 500, // 5%
            name: "Platform Fees"
        },
        {
            address: deployer.address, // Replace with actual operations address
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
    const splitForwarder = await SplitForwarder.deploy(
        addresses,
        bps,
        names
    );
    
    await splitForwarder.waitForDeployment();
    const splitForwarderAddress = await splitForwarder.getAddress();
    
    console.log(`✅ SplitForwarder deployed at: ${splitForwarderAddress}`);
    
    // =================================
    // Deploy MasterWallet (5B Token Metadata System)
    // =================================
    console.log("\n🏦 Deploying MasterWallet for 5B metadata tokens...");
    
    const MasterWallet = await ethers.getContractFactory("MasterWallet");
    const masterWallet = await MasterWallet.deploy(
        "KoreNet Master Wallet", // name
        "KORE-MW", // symbol
        deployer.address, // initial owner
        deployer.address // fee recipient
    );
    
    await masterWallet.waitForDeployment();
    const masterWalletAddress = await masterWallet.getAddress();
    
    console.log(`✅ MasterWallet deployed at: ${masterWalletAddress}`);
    
    // =================================
    // Configure Contracts
    // =================================
    console.log("\n⚙️ Configuring contracts...");
    
    // Set SplitForwarder as authorized forwarder for itself
    await splitForwarder.setAuthorizedForwarder(splitForwarderAddress, true);
    console.log("✅ SplitForwarder authorized for forwarding");
    
    // Set minimum forward amount to 1000 wei (very small for testing)
    await splitForwarder.setMinForwardAmount(1000);
    console.log("✅ Minimum forward amount set");
    
    // Set deployer as authorized minter for KoreStable (deployer is already authorized in constructor)
    console.log("✅ Deployer already authorized as KoreStable minter");
    
    // Configure MasterWallet
    await masterWallet.setAuthorizedMinter(deployer.address, true);
    console.log("✅ Deployer authorized as MasterWallet minter");
    
    // Set initial minting fee (0.001 ETH)
    await masterWallet.setMintingFee(ethers.parseEther("0.001"), deployer.address);
    console.log("✅ MasterWallet minting fee set");
    
    // Enable public minting
    await masterWallet.togglePublicMint(true);
    console.log("✅ Public minting enabled for MasterWallet");
    
    // =================================
    // Verification & Summary
    // =================================
    console.log("\n📊 Deployment Summary:");
    console.log("===============================");
    console.log(`🏦 KoreStable Token: ${koreStableAddress}`);
    console.log(`💸 SplitForwarder: ${splitForwarderAddress}`);
    console.log(`🔐 MasterWallet: ${masterWalletAddress}`);
    console.log(`🌐 Network: ${network.name} (${network.chainId})`);
    console.log(`👤 Owner: ${deployer.address}`);
    
    // Verify token configuration
    const tokenName = await koreStable.name();
    const tokenSymbol = await koreStable.symbol();
    const totalSupply = await koreStable.totalSupply();
    const maxSupply = await koreStable.maxTotalSupply();
    
    console.log("\n💰 Token Configuration:");
    console.log(`   Name: ${tokenName}`);
    console.log(`   Symbol: ${tokenSymbol}`);
    console.log(`   Total Supply: ${ethers.formatEther(totalSupply)} KORE`);
    console.log(`   Max Supply: ${ethers.formatEther(maxSupply)} KORE`);
    
    // Verify split configuration
    const recipientCount = await splitForwarder.getRecipientsCount();
    const totalBPS = await splitForwarder.getTotalActiveBPS();
    
    console.log("\n💸 Split Configuration:");
    console.log(`   Recipients: ${recipientCount}`);
    console.log(`   Total BPS: ${totalBPS} (${Number(totalBPS) / 100}%)`);
    
    for (let i = 0; i < recipientCount; i++) {
        const recipient = await splitForwarder.getRecipient(i);
        console.log(`   ${i + 1}. ${recipient.name}: ${Number(recipient.bps) / 100}% (${recipient.addr})`);
    }
    
    // Verify MasterWallet configuration
    const walletName = await masterWallet.name();
    const walletSymbol = await masterWallet.symbol();
    const walletStats = await masterWallet.getContractStats();
    
    console.log("\n🔐 MasterWallet Configuration:");
    console.log(`   Name: ${walletName}`);
    console.log(`   Symbol: ${walletSymbol}`);
    console.log(`   Current Supply: ${walletStats[0]} tokens`);
    console.log(`   Max Supply: ${walletStats[1]} tokens (5 billion capacity)`);
    console.log(`   Total Wallets: ${walletStats[2]}`);
    console.log(`   Minting Fee: ${ethers.formatEther(walletStats[3])} ETH`);
    console.log(`   Public Mint: ${walletStats[4] ? 'Enabled' : 'Disabled'}`);
    console.log(`   Paused: ${walletStats[5] ? 'Yes' : 'No'}`);
    
    // =================================
    // Environment Configuration
    // =================================
    console.log("\n🔧 Environment Configuration:");
    console.log("Add these to your .env file:");
    console.log("===============================");
    console.log(`KORE_STABLE_ADDRESS=${koreStableAddress}`);
    console.log(`SPLIT_FORWARDER_ADDRESS=${splitForwarderAddress}`);
    console.log(`MASTER_WALLET_ADDRESS=${masterWalletAddress}`);
    console.log(`NETWORK_NAME=${network.name}`);
    console.log(`CHAIN_ID=${network.chainId}`);
    
    // =================================
    // Next Steps
    // =================================
    console.log("\n📋 Next Steps:");
    console.log("1. Update recipient addresses in SplitForwarder");
    console.log("2. Transfer ownership to Gnosis Safe multisig");
    console.log("3. Verify contracts on block explorer");
    console.log("4. Configure KorePay server with contract addresses");
    console.log("5. Test payment splitting functionality");
    console.log("6. Create first wallet and mint metadata tokens");
    console.log("7. Test 5B metadata tokenization capacity");
    
    console.log("\n🎉 Deployment completed successfully!");
    
    return {
        koreStable: koreStableAddress,
        splitForwarder: splitForwarderAddress,
        masterWallet: masterWalletAddress,
        network: network.name,
        chainId: network.chainId
    };
}

// Error handling
main()
    .then((result) => {
        console.log("\n✅ Deployment script completed");
        process.exit(0);
    })
    .catch((error) => {
        console.error("\n❌ Deployment failed:");
        console.error(error);
        process.exit(1);
    });

module.exports = main;