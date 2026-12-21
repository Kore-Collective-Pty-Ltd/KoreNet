const { ethers } = require("hardhat");

/**
 * Transfer ownership of deployed contracts to Gnosis Safe multisig
 * This script should be run after deployment to secure the contracts
 */
async function main() {
    console.log("🔐 Starting ownership transfer to Gnosis Safe...");
    
    const [deployer] = await ethers.getSigners();
    const network = await ethers.provider.getNetwork();
    
    console.log(`📡 Network: ${network.name} (${network.chainId})`);
    console.log(`👤 Current Owner: ${deployer.address}`);
    
    // =================================
    // Configuration
    // =================================
    
    // Contract addresses (replace with actual deployed addresses)
    const KORE_STABLE_ADDRESS = process.env.KORE_STABLE_ADDRESS || "";
    const SPLIT_FORWARDER_ADDRESS = process.env.SPLIT_FORWARDER_ADDRESS || "";
    
    // Gnosis Safe addresses for different networks
    const GNOSIS_SAFE_ADDRESSES = {
        // Mainnet
        1: process.env.GNOSIS_SAFE_MAINNET || "",
        // Polygon
        137: process.env.GNOSIS_SAFE_POLYGON || "",
        // BSC
        56: process.env.GNOSIS_SAFE_BSC || "",
        // Testnet addresses
        80001: process.env.GNOSIS_SAFE_MUMBAI || deployer.address, // Mumbai testnet
        11155111: process.env.GNOSIS_SAFE_SEPOLIA || deployer.address, // Sepolia testnet
    };
    
    const gnosisSafeAddress = GNOSIS_SAFE_ADDRESSES[network.chainId];
    
    if (!gnosisSafeAddress) {
        console.error(`❌ No Gnosis Safe address configured for network ${network.chainId}`);
        process.exit(1);
    }
    
    if (!KORE_STABLE_ADDRESS || !SPLIT_FORWARDER_ADDRESS) {
        console.error("❌ Contract addresses not provided");
        console.log("Please set KORE_STABLE_ADDRESS and SPLIT_FORWARDER_ADDRESS environment variables");
        process.exit(1);
    }
    
    console.log(`🏦 KoreStable: ${KORE_STABLE_ADDRESS}`);
    console.log(`💸 SplitForwarder: ${SPLIT_FORWARDER_ADDRESS}`);
    console.log(`🔒 Gnosis Safe: ${gnosisSafeAddress}`);
    
    // =================================
    // Get Contract Instances
    // =================================
    
    const KoreStable = await ethers.getContractFactory("KoreStable");
    const koreStable = KoreStable.attach(KORE_STABLE_ADDRESS);
    
    const SplitForwarder = await ethers.getContractFactory("SplitForwarder");
    const splitForwarder = SplitForwarder.attach(SPLIT_FORWARDER_ADDRESS);
    
    // =================================
    // Verify Current Ownership
    // =================================
    
    console.log("\n🔍 Verifying current ownership...");
    
    const koreStableOwner = await koreStable.owner();
    const splitForwarderOwner = await splitForwarder.owner();
    
    console.log(`KoreStable current owner: ${koreStableOwner}`);
    console.log(`SplitForwarder current owner: ${splitForwarderOwner}`);
    
    if (koreStableOwner !== deployer.address) {
        console.log("⚠️  KoreStable already transferred or not owned by deployer");
    }
    
    if (splitForwarderOwner !== deployer.address) {
        console.log("⚠️  SplitForwarder already transferred or not owned by deployer");
    }
    
    // =================================
    // Transfer KoreStable Ownership
    // =================================
    
    if (koreStableOwner === deployer.address) {
        console.log("\n📄 Transferring KoreStable ownership...");
        
        try {
            // First, ensure the safe has the necessary roles before transferring ownership
            const DEFAULT_ADMIN_ROLE = await koreStable.DEFAULT_ADMIN_ROLE();
            const MINTER_ROLE = await koreStable.MINTER_ROLE();
            const PAUSER_ROLE = await koreStable.PAUSER_ROLE();
            
            // Grant all roles to Gnosis Safe
            console.log("   Granting roles to Gnosis Safe...");
            await koreStable.grantRole(DEFAULT_ADMIN_ROLE, gnosisSafeAddress);
            await koreStable.grantRole(MINTER_ROLE, gnosisSafeAddress);
            await koreStable.grantRole(PAUSER_ROLE, gnosisSafeAddress);
            
            console.log("   ✅ Roles granted to Gnosis Safe");
            
            // Transfer ownership
            console.log("   Transferring ownership...");
            await koreStable.transferOwnership(gnosisSafeAddress);
            
            console.log("   ✅ KoreStable ownership transferred");
            
            // Optionally revoke roles from deployer (recommended for security)
            console.log("   Revoking deployer roles...");
            await koreStable.revokeRole(MINTER_ROLE, deployer.address);
            await koreStable.revokeRole(PAUSER_ROLE, deployer.address);
            // Note: Don't revoke DEFAULT_ADMIN_ROLE as it will prevent further role management
            
            console.log("   ✅ Deployer roles revoked");
            
        } catch (error) {
            console.error("   ❌ Failed to transfer KoreStable ownership:", error.message);
        }
    }
    
    // =================================
    // Transfer SplitForwarder Ownership
    // =================================
    
    if (splitForwarderOwner === deployer.address) {
        console.log("\n💸 Transferring SplitForwarder ownership...");
        
        try {
            await splitForwarder.transferOwnership(gnosisSafeAddress);
            console.log("   ✅ SplitForwarder ownership transferred");
        } catch (error) {
            console.error("   ❌ Failed to transfer SplitForwarder ownership:", error.message);
        }
    }
    
    // =================================
    // Verify Final Ownership
    // =================================
    
    console.log("\n🔍 Verifying final ownership...");
    
    const finalKoreStableOwner = await koreStable.owner();
    const finalSplitForwarderOwner = await splitForwarder.owner();
    
    console.log(`KoreStable final owner: ${finalKoreStableOwner}`);
    console.log(`SplitForwarder final owner: ${finalSplitForwarderOwner}`);
    
    // =================================
    // Summary
    // =================================
    
    console.log("\n📊 Ownership Transfer Summary:");
    console.log("===============================");
    
    const koreStableTransferred = finalKoreStableOwner === gnosisSafeAddress;
    const splitForwarderTransferred = finalSplitForwarderOwner === gnosisSafeAddress;
    
    console.log(`🏦 KoreStable: ${koreStableTransferred ? '✅ Transferred' : '❌ Not Transferred'}`);
    console.log(`💸 SplitForwarder: ${splitForwarderTransferred ? '✅ Transferred' : '❌ Not Transferred'}`);
    console.log(`🔒 New Owner: ${gnosisSafeAddress}`);
    
    if (koreStableTransferred && splitForwarderTransferred) {
        console.log("\n🎉 All contracts successfully transferred to Gnosis Safe!");
        
        console.log("\n📋 Next Steps:");
        console.log("1. Verify the Gnosis Safe can interact with contracts");
        console.log("2. Test critical functions through Safe interface");
        console.log("3. Update recipient addresses if needed");
        console.log("4. Configure KorePay server with Safe integration");
        console.log("5. Document Safe transaction procedures for team");
        
    } else {
        console.log("\n⚠️  Some contracts were not transferred. Please check errors above.");
    }
    
    return {
        koreStableTransferred,
        splitForwarderTransferred,
        gnosisSafeAddress,
        network: network.name
    };
}

// Error handling
main()
    .then((result) => {
        console.log("\n✅ Ownership transfer script completed");
        process.exit(0);
    })
    .catch((error) => {
        console.error("\n❌ Ownership transfer failed:");
        console.error(error);
        process.exit(1);
    });

module.exports = main;