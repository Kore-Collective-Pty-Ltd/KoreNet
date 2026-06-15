import { DefaultAzureCredential } from "@azure/identity";
import { SecretClient } from "@azure/keyvault-secrets";

class KeyManager {
    constructor(vaultUrl) {
        this.vaultUrl = vaultUrl;
        this.credential = new DefaultAzureCredential();
        this.client = new SecretClient(vaultUrl, this.credential);
    }

    async getSecret(secretName) {
        try {
            const secret = await this.client.getSecret(secretName);
            return secret.value;
        } catch (error) {
            throw new Error(`Failed to retrieve secret ${secretName}: ${error.message}`);
        }
    }

    async setSecret(secretName, secretValue) {
        try {
            await this.client.setSecret(secretName, secretValue);
            console.log(`✅ Secret ${secretName} stored successfully`);
        } catch (error) {
            throw new Error(`Failed to store secret ${secretName}: ${error.message}`);
        }
    }

    async getSettlementKeys() {
        try {
            const keys = {
                initiator: await this.getSecret('settlement-initiator-key'),
                approver: await this.getSecret('settlement-approver-key'),
                operator: await this.getSecret('settlement-operator-key'),
                anchor: await this.getSecret('anchor-key')
            };
            return keys;
        } catch (error) {
            throw new Error(`Failed to retrieve settlement keys: ${error.message}`);
        }
    }

    async rotateKey(keyName) {
        const crypto = await import('crypto');
        const newKey = '0x' + crypto.randomBytes(32).toString('hex');
        
        await this.setSecret(keyName, newKey);
        console.log(`✅ Key ${keyName} rotated successfully`);
        
        return newKey;
    }
}

async function main() {
    const vaultUrl = process.env.AZURE_KEYVAULT_URL || "https://korenet-keys.vault.azure.net/";
    const keyManager = new KeyManager(vaultUrl);
    
    const command = process.argv[2];
    const keyName = process.argv[3];
    
    switch (command) {
        case 'get':
            if (!keyName) {
                console.error("Usage: node key_manager.js get <key-name>");
                process.exit(1);
            }
            const value = await keyManager.getSecret(keyName);
            console.log(`Key ${keyName}: ${value}`);
            break;
            
        case 'rotate':
            if (!keyName) {
                console.error("Usage: node key_manager.js rotate <key-name>");
                process.exit(1);
            }
            await keyManager.rotateKey(keyName);
            break;
            
        case 'list':
            const keys = await keyManager.getSettlementKeys();
            console.log("Settlement Keys:");
            for (const [name, value] of Object.entries(keys)) {
                console.log(`  ${name}: ${value.substring(0, 10)}...`);
            }
            break;
            
        default:
            console.log("Usage:");
            console.log("  node key_manager.js get <key-name>");
            console.log("  node key_manager.js rotate <key-name>");
            console.log("  node key_manager.js list");
            process.exit(1);
    }
}

if (import.meta.url === `file://${process.argv[1]}`) {
    main().catch(console.error);
}

export { KeyManager };
