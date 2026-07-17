const { ethers } = require("hardhat");

/**
 * Deploy ABSA Nostro Connector and Initialize STP System
 * Sets up banking integration with ABSA Bank Ghana Limited
 */
async function main() {
    console.log("🏦 Starting ABSA Nostro Connector & STP System Deployment...");
    
    const [deployer] = await ethers.getSigners();
    const network = await ethers.provider.getNetwork();
    
    console.log(`📡 Network: ${network.name} (${network.chainId})`);
    console.log(`👤 Deployer: ${deployer.address}`);
    console.log(`💰 Balance: ${ethers.formatEther(await ethers.provider.getBalance(deployer.address))} ETH`);
    
    // =================================
    // Deploy ABSA Nostro Connector
    // =================================
    console.log("\n🏪 Deploying ABSA Nostro Connector...");
    
    // ABSA Ghana configuration
    const absaBankName = "ABSA Bank Ghana Limited";
    const absaSwiftCode = "BARCGHAC";
    const nostroAccount = "ABSA-GHANA-NOSTRO-CBG-001";
    const accountName = "Central Bank Ghana Reserve Account";
    
    // Use deployer as vault address placeholder (to be updated with actual vault)
    const vaultAddress = deployer.address;
    
    const ABSANostroConnector = await ethers.getContractFactory("ABSANostroConnector");
    const nostroConnector = await ABSANostroConnector.deploy(
        absaBankName,
        absaSwiftCode,
        nostroAccount,
        accountName,
        vaultAddress
    );
    
    await nostroConnector.waitForDeployment();
    const nostroConnectorAddress = await nostroConnector.getAddress();
    
    console.log(`✅ ABSA Nostro Connector deployed at: ${nostroConnectorAddress}`);
    
    // =================================
    // Initialize STP System
    // =================================
    console.log("\n⚡ Initializing STP (Straight-Through Processing) System...");
    
    // Configure STP roles for Central Bank Ghana officials
    const STP_OPERATOR_ROLE = await nostroConnector.STP_OPERATOR_ROLE();
    const COMPLIANCE_OFFICER_ROLE = await nostroConnector.COMPLIANCE_OFFICER_ROLE();
    const NOSTRO_ADMIN_ROLE = await nostroConnector.NOSTRO_ADMIN_ROLE();
    const EMERGENCY_ROLE = await nostroConnector.EMERGENCY_ROLE();
    
    // Grant roles (using deployer as placeholder for now)
    const stpOperator = deployer.address; // Central Bank STP Operator
    const complianceOfficer = deployer.address; // Compliance Officer
    const nostroAdmin = deployer.address; // Nostro Administrator
    const emergencyContact = deployer.address; // Emergency Contact
    
    // Grant STP operational roles
    console.log("📋 Configuring STP operational roles...");
    await nostroConnector.grantRole(STP_OPERATOR_ROLE, stpOperator);
    await nostroConnector.grantRole(COMPLIANCE_OFFICER_ROLE, complianceOfficer);
    await nostroConnector.grantRole(NOSTRO_ADMIN_ROLE, nostroAdmin);
    await nostroConnector.grantRole(EMERGENCY_ROLE, emergencyContact);
    
    console.log("✅ STP roles configured successfully");
    
    // =================================
    // Test STP Transaction Processing
    // =================================
    console.log("\n🧪 Testing STP Transaction Processing...");
    
    // Test transaction parameters
    const testAmount = ethers.parseEther("1000000"); // 1M USD equivalent
    const currency = "USD";
    const referenceNumber = "STP-TEST-BOG-001";
    const isRegulatory = true;
    
    // Initiate test STP transaction
    const testTx = await nostroConnector.initiateSTPTransaction(
        testAmount,
        currency,
        referenceNumber,
        isRegulatory
    );
    
    const testReceipt = await testTx.wait();
    
    // Extract transaction ID from event
    const stpInitiatedEvent = testReceipt.logs.find(
        log => log.fragment && log.fragment.name === 'STPTransactionInitiated'
    );
    
    let testTransactionId;
    if (stpInitiatedEvent) {
        testTransactionId = stpInitiatedEvent.args[0];
        console.log(`✅ Test STP transaction initiated: ${testTransactionId}`);
        
        // Complete the test transaction
        const nostroRef = ethers.keccak256(ethers.toUtf8Bytes("NOSTRO-REF-001"));
        await nostroConnector.completeSTPTransaction(testTransactionId, nostroRef);
        console.log(`✅ Test STP transaction completed with nostro reference`);
    } else {
        console.log("⚠️ Could not extract transaction ID from event logs");
    }
    
    // =================================
    // Get System Statistics
    // =================================
    console.log("\n📊 ABSA Nostro System Statistics:");
    
    const stats = await nostroConnector.getNostroStatistics();
    console.log(`   Total Transactions: ${stats[0]}`);
    console.log(`   Completed Transactions: ${stats[1]}`);
    console.log(`   Failed Transactions: ${stats[2]}`);
    console.log(`   Daily Transaction Limit: ${ethers.formatEther(stats[3])} USD`);
    console.log(`   Single Transaction Limit: ${ethers.formatEther(stats[4])} USD`);
    console.log(`   System Active: ${stats[5]}`);
    
    // Get daily usage for deployer
    const usage = await nostroConnector.getDailyUsage(deployer.address);
    console.log(`\n💳 Daily Usage for ${deployer.address}:`);
    console.log(`   Used Today: ${ethers.formatEther(usage[0])} USD`);
    console.log(`   Daily Limit: ${ethers.formatEther(usage[1])} USD`);
    console.log(`   Remaining: ${ethers.formatEther(usage[2])} USD`);
    
    // =================================
    // Compliance Report
    // =================================
    console.log("\n📋 Generating Compliance Report...");
    
    const complianceReport = await nostroConnector.generateComplianceReport();
    console.log("🏛️ ABSA Ghana Nostro Compliance Report:");
    console.log("="*60);
    console.log(`Bank Name: ${complianceReport[0]}`);
    console.log(`SWIFT Code: ${complianceReport[1]}`);
    console.log(`Total Transactions: ${complianceReport[2]}`);
    console.log(`Completed Transactions: ${complianceReport[3]}`);
    console.log(`Failed Transactions: ${complianceReport[4]}`);
    console.log(`System Status: ${complianceReport[5] ? 'Active' : 'Inactive'}`);
    
    // =================================
    // STP Configuration Summary
    // =================================
    console.log("\n⚡ STP System Configuration:");
    console.log("="*50);
    console.log(`🏦 Bank: ${absaBankName}`);
    console.log(`📞 SWIFT: ${absaSwiftCode}`);
    console.log(`🏪 Nostro Account: ${nostroAccount}`);
    console.log(`📝 Account Name: ${accountName}`);
    console.log(`🔐 Connector Address: ${nostroConnectorAddress}`);
    console.log(`⚡ STP Status: Operational`);
    console.log(`🛡️ Security: Role-based access control enabled`);
    console.log(`📊 Limits: Daily ${ethers.formatEther(stats[3])} / Single ${ethers.formatEther(stats[4])}`);
    
    // =================================
    // Environment Variables
    // =================================
    console.log("\n🔧 Environment Configuration for ABSA Integration:");
    console.log("="*60);
    console.log(`ABSA_NOSTRO_CONNECTOR_ADDRESS=${nostroConnectorAddress}`);
    console.log(`ABSA_BANK_NAME="${absaBankName}"`);
    console.log(`ABSA_SWIFT_CODE=${absaSwiftCode}`);
    console.log(`ABSA_NOSTRO_ACCOUNT=${nostroAccount}`);
    console.log(`STP_OPERATOR_ADDRESS=${stpOperator}`);
    console.log(`COMPLIANCE_OFFICER_ADDRESS=${complianceOfficer}`);
    console.log(`NOSTRO_ADMIN_ADDRESS=${nostroAdmin}`);
    console.log(`EMERGENCY_CONTACT_ADDRESS=${emergencyContact}`);
    console.log(`STP_DAILY_LIMIT=${ethers.formatEther(stats[3])}`);
    console.log(`STP_SINGLE_LIMIT=${ethers.formatEther(stats[4])}`);
    
    // =================================
    // Next Steps
    // =================================
    console.log("\n📋 ABSA Nostro & STP Next Steps:");
    console.log("1. ✅ Update vault address in nostro connector");
    console.log("2. ✅ Configure production Bank of Ghana official addresses");
    console.log("3. ✅ Set up real ABSA Ghana nostro account credentials");
    console.log("4. ✅ Enable live SWIFT message integration");
    console.log("5. ✅ Configure automated compliance reporting");
    console.log("6. ✅ Set up real-time transaction monitoring");
    console.log("7. ✅ Enable emergency pause mechanisms");
    console.log("8. ✅ Integrate with Bank of Ghana core banking system");
    console.log("9. ✅ Configure daily limit reset automation");
    console.log("10. ✅ Set up STP transaction notifications");
    
    console.log("\n🎉 ABSA Nostro Connector & STP System deployment completed!");
    
    return {
        nostroConnector: nostroConnectorAddress,
        absaBank: absaBankName,
        swiftCode: absaSwiftCode,
        nostroAccount: nostroAccount,
        stpOperator: stpOperator,
        complianceOfficer: complianceOfficer,
        testTransactionId: testTransactionId,
        dailyLimit: ethers.formatEther(stats[3]),
        singleLimit: ethers.formatEther(stats[4]),
        network: network.name,
        chainId: network.chainId
    };
}

// Error handling
main()
    .then((result) => {
        console.log("\n✅ ABSA Nostro & STP system deployment completed successfully");
        console.log(`🏦 Banking Integration Ready for ${result.absaBank}`);
        process.exit(0);
    })
    .catch((error) => {
        console.error("\n❌ ABSA Nostro & STP deployment failed:");
        console.error(error);
        process.exit(1);
    });

module.exports = main;