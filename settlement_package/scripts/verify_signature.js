import { ethers } from "ethers";
import fs from "fs";

class SignatureVerifier {
    async verifySettlement(settlementFile) {
        try {
            const settlementData = JSON.parse(fs.readFileSync(settlementFile, 'utf8'));
            
            console.log("🔍 Verifying settlement signatures...");
            console.log(`📊 Settlement ID: ${settlementData.settlement.settlementId}`);
            
            const hash = settlementData.audit.keccak256;
            if (!hash) {
                throw new Error("No hash found in settlement data");
            }
            
            const initiatorSig = settlementData.operations.initiatorSignature;
            const initiatorAddr = settlementData.operations.initiator;
            
            if (initiatorSig && initiatorAddr) {
                const recoveredInitiator = ethers.utils.verifyMessage(
                    ethers.utils.arrayify('0x' + hash),
                    initiatorSig
                );
                
                if (recoveredInitiator.toLowerCase() === initiatorAddr.toLowerCase()) {
                    console.log("✅ Initiator signature valid");
                    console.log(`   Address: ${initiatorAddr}`);
                } else {
                    throw new Error("Initiator signature verification failed");
                }
            } else {
                console.log("⚠️  No initiator signature to verify");
            }
            
            const approverSig = settlementData.operations.approverSignature;
            const approverAddr = settlementData.operations.approver;
            
            if (approverSig && approverAddr) {
                const recoveredApprover = ethers.utils.verifyMessage(
                    ethers.utils.arrayify('0x' + hash),
                    approverSig
                );
                
                if (recoveredApprover.toLowerCase() === approverAddr.toLowerCase()) {
                    console.log("✅ Approver signature valid");
                    console.log(`   Address: ${approverAddr}`);
                } else {
                    throw new Error("Approver signature verification failed");
                }
            } else {
                console.log("ℹ️  No approver signature (not required for this transaction)");
            }
            
            console.log("\n✅ All signature verifications passed");
            return true;
            
        } catch (error) {
            console.error("❌ Signature verification failed:", error.message);
            process.exit(1);
        }
    }
}

async function main() {
    const verifier = new SignatureVerifier();
    const settlementFile = process.argv[2] || "settlement_signed.json";
    await verifier.verifySettlement(settlementFile);
}

main().catch(console.error);
