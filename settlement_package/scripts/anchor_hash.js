import { ethers } from "ethers";
import fs from "fs";

class SecureAnchor {
    constructor(networkConfig) {
        this.provider = new ethers.providers.JsonRpcProvider(networkConfig.rpcUrl);
        this.wallet = new ethers.Wallet(this.getAnchorKey(), this.provider);
        this.anchorContract = networkConfig.anchorContract;
    }

    getAnchorKey() {
        const key = process.env.ANCHOR_KEY;
        if (!key) {
            throw new Error("ANCHOR_KEY environment variable required");
        }
        return key;
    }

    async validateSettlement(settlementData) {
        const required = ['audit.keccak256', 'operations.initiatorSignature', 'settlement.settlementId'];
        for (const path of required) {
            const value = path.split('.').reduce((obj, key) => obj?.[key], settlementData);
            if (!value) throw new Error(`Missing required field: ${path}`);
        }

        const messageHash = settlementData.audit.keccak256;
        const signature = settlementData.operations.initiatorSignature;
        const signer = ethers.utils.verifyMessage(ethers.utils.arrayify('0x' + messageHash), signature);
        
        if (signer.toLowerCase() !== settlementData.operations.initiator.toLowerCase()) {
            throw new Error("Signature verification failed");
        }
    }

    async anchorHash(settlementFile) {
        try {
            const settlementData = JSON.parse(fs.readFileSync(settlementFile, 'utf8'));
            
            await this.validateSettlement(settlementData);
            
            const hash = settlementData.audit.keccak256;
            const settlementId = settlementData.settlement.settlementId;
            
            console.log(`🔗 Anchoring settlement ${settlementId}...`);
            console.log(`📊 Hash: 0x${hash}`);
            
            const tx = await this.wallet.sendTransaction({
                to: ethers.constants.AddressZero,
                value: 0,
                data: '0x' + hash,
                gasLimit: 50000
            });

            console.log(`⏳ Waiting for confirmation: ${tx.hash}...`);
            const receipt = await tx.wait(2);
            
            if (receipt.status === 1) {
                settlementData.audit.anchorTx = tx.hash;
                settlementData.audit.anchorTimestamp = new Date().toISOString();
                settlementData.operations.executionStatus = 'ANCHORED';
                
                fs.writeFileSync(settlementFile, JSON.stringify(settlementData, null, 2));
                
                console.log("✅ Hash successfully anchored on Ethereum");
                console.log(`📄 Transaction: ${tx.hash}`);
                console.log(`📅 Block: ${receipt.blockNumber}`);
                
                return tx.hash;
            } else {
                throw new Error("Transaction failed");
            }
            
        } catch (error) {
            console.error("❌ Anchoring failed:", error.message);
            process.exit(1);
        }
    }
}

const networkConfig = {
    rpcUrl: "https://eth-mainnet.g.alchemy.com/v2/DbrHvHiShGiFUKVMdR48X",
    anchorContract: "0x0000000000000000000000000000000000000000"
};

async function main() {
    const anchor = new SecureAnchor(networkConfig);
    await anchor.anchorHash("settlement_signed.json");
}

main().catch(console.error);
