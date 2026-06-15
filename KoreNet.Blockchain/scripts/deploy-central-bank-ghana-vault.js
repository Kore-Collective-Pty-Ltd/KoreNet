const { ethers } = require("hardhat");

/**
 * Deploy Central Bank of Ghana Vault System
 * Creates specialized vault contract with 10B reserve and 50B callable capacity
 */
async function main() {
    console.log("🏛️ Starting Central Bank of Ghana Vault Deployment...");
    
    const [deployer] = await ethers.getSigners();
    const network = await ethers.provider.getNetwork();
    
    console.log(`📡 Network: ${network.name} (${network.chainId})`);
    console.log(`👤 Deployer: ${deployer.address}`);
    console.log(`💰 Balance: ${ethers.formatEther(await ethers.provider.getBalance(deployer.address))} ETH`);
    
    // =================================
    // Deploy KoreVault for Central Bank Ghana
    // =================================
    console.log("\n🏦 Deploying Central Bank Ghana KoreVault...");
    
    const KoreVault = await ethers.getContractFactory("KoreVault");
    const centralBankVault = await KoreVault.deploy();
    
    await centralBankVault.waitForDeployment();
    const vaultAddress = await centralBankVault.getAddress();
    
    console.log(`✅ Central Bank Ghana KoreVault deployed at: ${vaultAddress}`);
    
    // =================================
    // Create Central Bank Ghana Vault
    // =================================
    console.log("\n📋 Creating Central Bank Ghana sovereign vault...");
    
    // Vault specifications
    const RESERVE_AMOUNT = ethers.parseEther("10000000000"); // 10B USD equivalent
    const CALLABLE_AMOUNT = ethers.parseEther("50000000000"); // 50B USD equivalent
    const TOTAL_CAPACITY = ethers.parseEther("60000000000"); // 60B USD total
    
    // Central Bank Ghana details
    const centralBankDetails = {
        bankName: "Bank of Ghana",
        swiftCode: "BAGHGHAC",
        centralBankCode: "GH-CB-001",
        country: "Ghana",
        regulatoryAuthority: "Bank of Ghana"
    };
    
    // ABSA Ghana Nostro details
    const absaGhanaNostro = {
        bankName: "ABSA Bank Ghana Limited",
        swiftCode: "BARCGHAC",
        nostroAccount: "ABSA-GHANA-NOSTRO-CBG-001",
        accountName: "Central Bank Ghana Reserve Account"
    };
    
    // Create vault encryption data
    const vaultData = {
        bankName: centralBankDetails.bankName,
        swiftCode: centralBankDetails.swiftCode,
        centralBankCode: centralBankDetails.centralBankCode,
        reserveAmount: RESERVE_AMOUNT.toString(),
        callableAmount: CALLABLE_AMOUNT.toString(),
        totalCapacity: TOTAL_CAPACITY.toString(),
        correspondentBank: absaGhanaNostro.bankName,
        nostroAccount: absaGhanaNostro.nostroAccount,
        timestamp: Math.floor(Date.now() / 1000)
    };
    
    const vaultDataBytes = ethers.toUtf8Bytes(JSON.stringify(vaultData));
    
    // Create vault with quantum-resistant security
    const vaultTx = await centralBankVault.createSecureVault(
        3, // SecurityLevel.QUANTUM_RESISTANT
        vaultDataBytes
    );
    
    const vaultReceipt = await vaultTx.wait();
    
    // Get vault ID from the VaultCreated event
    const vaultCreatedEvent = vaultReceipt.logs.find(
        log => log.fragment && log.fragment.name === 'VaultCreated'
    );
    
    let vaultId;
    if (vaultCreatedEvent) {
        vaultId = vaultCreatedEvent.args[0];
        console.log(`✅ Central Bank Ghana vault created with ID: ${vaultId}`);
    } else {
        console.log("⚠️ Could not extract vault ID from event logs");
    }
    
    // =================================
    // Configure Vault Permissions
    // =================================
    console.log("\n⚙️ Configuring vault permissions and roles...");
    
    // Grant roles to Central Bank officials
    const VAULT_ADMIN_ROLE = await centralBankVault.VAULT_ADMIN_ROLE();
    const SECURITY_MANAGER_ROLE = await centralBankVault.SECURITY_MANAGER_ROLE();
    const QUANTUM_VALIDATOR_ROLE = await centralBankVault.QUANTUM_VALIDATOR_ROLE();
    const EMERGENCY_ROLE = await centralBankVault.EMERGENCY_ROLE();
    
    // Central Bank Ghana officials (using deployer as placeholder)
    const governor = deployer.address; // Dr. Ernest Addison (Governor)
    const deputyGovernor1 = deployer.address; // Elsie Addo Awadzi
    const deputyGovernor2 = deployer.address; // Maxwell Opoku-Afari
    const deputyGovernor3 = deployer.address; // John Gyamfi
    
    // Grant administrative roles
    await centralBankVault.grantRole(VAULT_ADMIN_ROLE, governor);
    await centralBankVault.grantRole(SECURITY_MANAGER_ROLE, deputyGovernor1);
    await centralBankVault.grantRole(QUANTUM_VALIDATOR_ROLE, deputyGovernor2);
    await centralBankVault.grantRole(EMERGENCY_ROLE, deputyGovernor3);
    
    console.log("✅ Vault roles configured for Central Bank Ghana officials");
    
    // =================================
    // Deploy KoreStable for Ghana Operations
    // =================================
    console.log("\n💰 Deploying KoreStable for Ghana operations...");
    
    const KoreStable = await ethers.getContractFactory("KoreStable");
    const ghanaKoreStable = await KoreStable.deploy(
        "KoreStable Ghana", // name
        "KORE-GH", // symbol
        18, // decimals
        TOTAL_CAPACITY, // initial supply (60B tokens)
        ethers.parseEther("100000000000") // max supply (100B tokens)
    );
    
    await ghanaKoreStable.waitForDeployment();
    const koreStableAddress = await ghanaKoreStable.getAddress();
    
    console.log(`✅ KoreStable Ghana deployed at: ${koreStableAddress}`);
    
    // =================================
    // Deploy SplitForwarder for Ghana Operations
    // =================================
    console.log("\n💸 Deploying SplitForwarder for Ghana operations...");
    
    // Ghana-specific recipient configuration
    const ghanaRecipients = [
        {
            address: deployer.address, // Central Bank Ghana Reserve
            bps: 6500, // 65%
            name: "Central Bank Ghana Reserve"
        },
        {
            address: deployer.address, // ABSA Ghana Nostro
            bps: 1000, // 10%
            name: "ABSA Ghana Nostro Account"
        },
        {
            address: deployer.address, // Government Treasury
            bps: 2000, // 20%
            name: "Government of Ghana Treasury"
        },
        {
            address: deployer.address, // Operational Fund
            bps: 500, // 5%
            name: "Operational Fund"
        }
    ];
    
    const addresses = ghanaRecipients.map(r => r.address);
    const bps = ghanaRecipients.map(r => r.bps);
    const names = ghanaRecipients.map(r => r.name);
    
    const SplitForwarder = await ethers.getContractFactory("SplitForwarder");
    const ghanaSplitForwarder = await SplitForwarder.deploy(
        addresses,
        bps,
        names
    );
    
    await ghanaSplitForwarder.waitForDeployment();
    const splitForwarderAddress = await ghanaSplitForwarder.getAddress();
    
    console.log(`✅ Ghana SplitForwarder deployed at: ${splitForwarderAddress}`);
    
    // =================================
    // Verification & Summary
    // =================================
    console.log("\n📊 Central Bank Ghana Deployment Summary:");
    console.log("="*80);
    console.log(`🏛️ Central Bank: Bank of Ghana (BAGHGHAC)`);
    console.log(`🏦 Correspondent: ABSA Bank Ghana Limited (BARCGHAC)`);
    console.log(`🔐 KoreVault: ${vaultAddress}`);
    console.log(`💰 KoreStable Ghana: ${koreStableAddress}`);
    console.log(`💸 Ghana SplitForwarder: ${splitForwarderAddress}`);
    console.log(`🆔 Vault ID: ${vaultId || 'N/A'}`);
    console.log(`🌐 Network: ${network.name} (${network.chainId})`);
    
    // Verify vault information
    if (vaultId) {
        const vaultInfo = await centralBankVault.getVaultInfo(vaultId);
        console.log("\n🔍 Vault Information:");
        console.log(`   Owner: ${vaultInfo[0]}`);
        console.log(`   Security Level: ${vaultInfo[1]} (Quantum Resistant)`);
        console.log(`   Last Accessed: ${new Date(Number(vaultInfo[2]) * 1000).toISOString()}`);
        console.log(`   Is Active: ${vaultInfo[3]}`);
    }
    
    // Verify KoreStable configuration
    const tokenName = await ghanaKoreStable.name();
    const tokenSymbol = await ghanaKoreStable.symbol();
    const totalSupply = await ghanaKoreStable.totalSupply();
    const maxSupply = await ghanaKoreStable.maxTotalSupply();
    
    console.log("\n💰 KoreStable Ghana Configuration:");
    console.log(`   Name: ${tokenName}`);
    console.log(`   Symbol: ${tokenSymbol}`);
    console.log(`   Total Supply: ${ethers.formatEther(totalSupply)} KORE-GH`);
    console.log(`   Max Supply: ${ethers.formatEther(maxSupply)} KORE-GH`);
    
    // Verify split configuration
    const recipientCount = await ghanaSplitForwarder.getRecipientsCount();
    const totalBPS = await ghanaSplitForwarder.getTotalActiveBPS();
    
    console.log("\n💸 Ghana Split Configuration:");
    console.log(`   Recipients: ${recipientCount}`);
    console.log(`   Total BPS: ${totalBPS} (${Number(totalBPS) / 100}%)`);
    
    for (let i = 0; i < recipientCount; i++) {
        const recipient = await ghanaSplitForwarder.getRecipient(i);
        console.log(`   ${i + 1}. ${recipient.name}: ${Number(recipient.bps) / 100}% (${recipient.addr})`);
    }
    
    // =================================
    // Generate Local Bank ID
    // =================================
    const localBankId = `BOG-${absaGhanaNostro.nostroAccount}`;
    
    console.log("\n🏛️ Central Bank Ghana Vault Details:");
    console.log(`   Reserve Vault: ${ethers.formatEther(RESERVE_AMOUNT)} USD equivalent`);
    console.log(`   Callable Vault: ${ethers.formatEther(CALLABLE_AMOUNT)} USD equivalent`);
    console.log(`   Total Capacity: ${ethers.formatEther(TOTAL_CAPACITY)} USD equivalent`);
    console.log(`   Local Bank ID: ${localBankId}`);
    console.log(`   Central Bank Code: ${centralBankDetails.centralBankCode}`);
    console.log(`   SWIFT Code: ${centralBankDetails.swiftCode}`);
    console.log(`   Nostro Account: ${absaGhanaNostro.nostroAccount}`);
    
    // =================================
    // Environment Configuration
    // =================================
    console.log("\n🔧 Environment Configuration:");
    console.log("Add these to your .env file:");
    console.log("="*50);
    console.log(`BOG_VAULT_ADDRESS=${vaultAddress}`);
    console.log(`BOG_VAULT_ID=${vaultId || 'PENDING'}`);
    console.log(`BOG_KORE_STABLE_ADDRESS=${koreStableAddress}`);
    console.log(`BOG_SPLIT_FORWARDER_ADDRESS=${splitForwarderAddress}`);
    console.log(`BOG_LOCAL_BANK_ID=${localBankId}`);
    console.log(`BOG_CENTRAL_BANK_CODE=${centralBankDetails.centralBankCode}`);
    console.log(`BOG_SWIFT_CODE=${centralBankDetails.swiftCode}`);
    console.log(`ABSA_GHANA_NOSTRO_ACCOUNT=${absaGhanaNostro.nostroAccount}`);
    console.log(`NETWORK_NAME=${network.name}`);
    console.log(`CHAIN_ID=${network.chainId}`);
    
    // =================================
    // Next Steps
    // =================================
    console.log("\n📋 Next Steps:");
    console.log("1. Configure Central Bank Ghana official addresses");
    console.log("2. Set up ABSA Ghana nostro account connection");
    console.log("3. Initialize STP (Straight-Through Processing)");
    console.log("4. Enable ledger synchronization");
    console.log("5. Configure escrow facilities");
    console.log("6. Register vault with Bank of Ghana");
    console.log("7. Generate vault certificate");
    console.log("8. Test callable vault functionality");
    console.log("9. Verify quantum-resistant security");
    console.log("10. Conduct operational readiness testing");
    
    console.log("\n🎉 Central Bank of Ghana vault deployment completed successfully!");
    
    return {
        centralBankVault: vaultAddress,
        vaultId: vaultId,
        koreStable: koreStableAddress,
        splitForwarder: splitForwarderAddress,
        localBankId: localBankId,
        centralBankDetails: centralBankDetails,
        absaGhanaNostro: absaGhanaNostro,
        vaultCapacity: {
            reserve: ethers.formatEther(RESERVE_AMOUNT),
            callable: ethers.formatEther(CALLABLE_AMOUNT),
            total: ethers.formatEther(TOTAL_CAPACITY)
        },
        network: network.name,
        chainId: network.chainId
    };
}

// Error handling
main()
    .then((result) => {
        console.log("\n✅ Central Bank Ghana deployment completed successfully");
        console.log(`🏛️ Vault System Ready for ${result.centralBankDetails.bankName}`);
        process.exit(0);
    })
    .catch((error) => {
        console.error("\n❌ Central Bank Ghana deployment failed:");
        console.error(error);
        process.exit(1);
    });

module.exports = main;